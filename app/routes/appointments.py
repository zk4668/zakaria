"""المواعيد."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from fastapi import HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import AppointmentStatus, CLINIC_CLOSE, CLINIC_CLOSED_WEEKDAYS, CLINIC_OPEN, Role, SLOT_MINUTES
from app.core import Db, app
from app.deps import CurrentUser, audit, notify, own_patient, ser
from app.models import Appointment, Patient, User
from app.repositories import AppointmentRepository
from app.schemas import AppointmentCreate, AppointmentStatusBody


# ============================================================== Appointments
def _slots_for(db: Session, doctor_id: int, day: date) -> list[str]:
    if day.weekday() in CLINIC_CLOSED_WEEKDAYS:
        return []
    taken = {a.appt_time for a in AppointmentRepository(db).list_for_doctor_on(doctor_id, day)}
    out, cur = [], datetime.combine(day, CLINIC_OPEN)
    end = datetime.combine(day, CLINIC_CLOSE)
    while cur < end:
        if cur.time() not in taken:
            out.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=SLOT_MINUTES)
    return out


@app.get("/doctors/{doctor_id}/slots", tags=["appointments"])
def free_slots(doctor_id: int, day: date, user: CurrentUser, db: Db):
    doc = db.get(User, doctor_id)
    if not doc or doc.role != Role.DOCTOR:
        raise HTTPException(404, "Doctor not found")
    return {"doctor_id": doctor_id, "date": day, "free_slots": _slots_for(db, doctor_id, day)}


@app.get("/appointments", tags=["appointments"])
def list_appointments(user: CurrentUser, db: Db, patient_id: int | None = None, doctor_id: int | None = None,
                      day: date | None = None, status: str | None = None, limit: int = Query(100, le=300)):
    stmt = select(Appointment).order_by(Appointment.appt_date.desc(), Appointment.appt_time).limit(limit)
    if user.role == Role.PATIENT:
        patient_id = own_patient(db, user).patient_id
    elif user.role == Role.DOCTOR and not (patient_id or doctor_id):
        doctor_id = user.user_id
    if patient_id:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if doctor_id:
        stmt = stmt.where(Appointment.doctor_id == doctor_id)
    if day:
        stmt = stmt.where(Appointment.appt_date == day)
    if status:
        stmt = stmt.where(Appointment.status == status)
    return [ser(a) for a in db.scalars(stmt)]


@app.post("/appointments", tags=["appointments"], status_code=201)
def book_appointment(body: AppointmentCreate, user: CurrentUser, db: Db):
    if user.role == Role.PATIENT:
        patient = own_patient(db, user)
    elif user.role in (Role.ADMIN, Role.NURSE, Role.DOCTOR, Role.REGISTRATION):
        if not body.patient_id:
            raise HTTPException(422, "patient_id is required")
        patient = db.get(Patient, body.patient_id)
        if not patient:
            raise HTTPException(404, "Patient not found")
    else:
        raise HTTPException(403, "Not allowed to book appointments")
    doc = db.get(User, body.doctor_id)
    if not doc or doc.role != Role.DOCTOR or doc.status != "active":
        raise HTTPException(404, "Active doctor not found")
    if body.appt_date.weekday() in CLINIC_CLOSED_WEEKDAYS:
        raise HTTPException(422, "The clinic is closed on Friday and Saturday")
    if not (CLINIC_OPEN <= body.appt_time < CLINIC_CLOSE):
        raise HTTPException(422, f"Appointments are between {CLINIC_OPEN:%H:%M} and {CLINIC_CLOSE:%H:%M}")
    if datetime.combine(body.appt_date, body.appt_time) <= datetime.now():
        raise HTTPException(422, "Appointment must be in the future")
    appt = AppointmentRepository(db).create(patient_id=patient.patient_id, doctor_id=doc.user_id,
                                            appt_date=body.appt_date, appt_time=body.appt_time,
                                            specialty=doc.specialty, reason=body.reason)
    when = f"{body.appt_date} {body.appt_time:%H:%M}"
    notify(db, patient.user_id, "appointment", f"Appointment booked with {doc.full_name} on {when}")
    notify(db, doc.user_id, "appointment", f"New appointment with {patient.full_name} on {when}")
    audit(db, user, "BOOK_APPOINTMENT", f"appointment:{appt.appointment_id}")
    db.commit()
    return ser(appt)


@app.patch("/appointments/{appointment_id}/status", tags=["appointments"])
def set_appointment_status(appointment_id: int, body: AppointmentStatusBody, user: CurrentUser, db: Db):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(404, "Appointment not found")
    if user.role == Role.PATIENT:
        if own_patient(db, user).patient_id != appt.patient_id or body.status != AppointmentStatus.CANCELLED:
            raise HTTPException(403, "Patients can only cancel their own appointments")
    elif user.role in (Role.PHARMACIST, Role.LAB):
        raise HTTPException(403, "Not allowed")
    AppointmentRepository(db).set_status(appt, body.status)
    audit(db, user, f"APPOINTMENT_{body.status.upper()}", f"appointment:{appointment_id}")
    db.commit()
    return ser(appt)
