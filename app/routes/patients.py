"""المرضى وسجلاتهم."""
from __future__ import annotations

from datetime import date
from fastapi import Depends, HTTPException, Query
from sqlalchemy import func, select, text
from typing import Annotated

from app.constants import ALL_STAFF, DEMOGRAPHICS_HIDDEN, LabFlag, Role, STAFF, VitalFlag
from app.core import Db, app
from app.deps import CurrentUser, audit, must_get, notify, patient_for, recalc_risk, require, rows, ser
from app.flags import classify_lab, classify_vitals
from app.models import Allergy, Condition, Patient, User
from app.repositories import AllergyRepository, AppointmentRepository, ConditionRepository, LabResultRepository, PatientRepository, UserRepository, VisitNoteRepository, VitalRepository
from app.schemas import LabCreate, NameBody, NoteCreate, PatientCreate, PatientPatch, VitalCreate
from app.security import hash_password


# ============================================================== Patients
@app.get("/patients", tags=["patients"])
def search_patients(user: Annotated[User, Depends(require(*ALL_STAFF))], db: Db,
                    q: str | None = Query(None, description="جزء من الاسم"),
                    national_number: str | None = None, doctor_id: int | None = None,
                    limit: int = Query(50, le=200), offset: int = 0):
    stmt = select(Patient).order_by(Patient.full_name).limit(limit).offset(offset)
    if national_number:
        stmt = stmt.where(Patient.national_number == national_number)
    if q:
        stmt = stmt.where(func.lower(Patient.full_name).like(f"%{q.lower()}%"))
    if doctor_id:
        stmt = stmt.where(Patient.primary_doctor_id == doctor_id)
    hidden = () if user.role in STAFF else DEMOGRAPHICS_HIDDEN
    return [ser(p, *hidden) for p in db.scalars(stmt)]


@app.get("/patients/high-risk", tags=["patients"])
def high_risk(user: Annotated[User, Depends(require(Role.DOCTOR, Role.NURSE, Role.ADMIN))], db: Db,
              min_score: int = Query(60, ge=0, le=100), mine: bool = False):
    doctor_id = user.user_id if (mine and user.role == Role.DOCTOR) else None
    return [ser(p) for p in PatientRepository(db).list_high_risk(min_score=min_score, doctor_id=doctor_id)]


@app.post("/patients", tags=["patients"], status_code=201)
def create_patient(body: PatientCreate,
                   user: Annotated[User, Depends(require(Role.ADMIN, Role.NURSE, Role.DOCTOR, Role.REGISTRATION))],
                   db: Db):
    repo = PatientRepository(db)
    dups = repo.find_duplicates(national_number=body.national_number, full_name=body.full_name,
                                date_of_birth=body.date_of_birth)
    if dups:
        raise HTTPException(409, f"Possible duplicate patient (id {dups[0].patient_id})")
    user_id = None
    if body.login_id:
        if not body.password:
            raise HTTPException(422, "password is required with login_id")
        acct = UserRepository(db).create(login_id=body.login_id, password_hash=hash_password(body.password),
                                         full_name=body.full_name, role=Role.PATIENT)
        user_id = acct.user_id
    data = body.model_dump(exclude={"login_id", "password"})
    p = repo.create(user_id=user_id, **data)
    p.risk_score = recalc_risk(db, p.patient_id)
    audit(db, user, "CREATE_PATIENT", f"patient:{p.patient_id}")
    db.commit()
    return ser(p)


@app.get("/patients/{patient_id}", tags=["patients"])
def get_patient(patient_id: int, user: CurrentUser, db: Db):
    p = patient_for(db, user, patient_id, ALL_STAFF)
    if user.role in (Role.LAB, Role.REGISTRATION):
        return ser(p, *DEMOGRAPHICS_HIDDEN)
    summary = rows(db, "SELECT * FROM v_patient_summary WHERE patient_id = :p", p=patient_id)[0]
    audit(db, user, "VIEW_PATIENT", f"patient:{patient_id}")
    db.commit()
    return {**ser(p), "summary": summary,
            "allergies": [ser(a) for a in AllergyRepository(db).list_for_patient(patient_id)],
            "conditions": [ser(c) for c in ConditionRepository(db).list_for_patient(patient_id)]}


@app.patch("/patients/{patient_id}", tags=["patients"])
def update_patient(patient_id: int, body: PatientPatch,
                   user: Annotated[User, Depends(require(Role.ADMIN, Role.NURSE, Role.DOCTOR, Role.REGISTRATION))],
                   db: Db):
    p = patient_for(db, user, patient_id, ALL_STAFF)
    if user.role == Role.REGISTRATION and "care_plan" in body.model_fields_set:
        raise HTTPException(403, "Registration staff cannot edit the care plan")
    PatientRepository(db).update(p, **body.model_dump(exclude_unset=True))
    audit(db, user, "UPDATE_PATIENT", f"patient:{patient_id}")
    db.commit()
    return ser(p, *(() if user.role in STAFF else DEMOGRAPHICS_HIDDEN))


@app.get("/patients/{patient_id}/record", tags=["patients"], summary="السجل الكامل (FR1)")
def full_record(patient_id: int, user: CurrentUser, db: Db):
    patient_for(db, user, patient_id)
    p = PatientRepository(db).get_full_record(patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found")
    audit(db, user, "VIEW_RECORD", f"patient:{patient_id}")
    db.commit()
    key = lambda items, attr: sorted(items, key=lambda x: getattr(x, attr), reverse=True)
    return {
        "patient": ser(p),
        "allergies": [ser(a) for a in p.allergies],
        "conditions": [ser(c) for c in p.conditions],
        "vitals": [ser(v) for v in key(p.vitals, "recorded_at")[:20]],
        "lab_results": [ser(l) for l in key(p.lab_results, "result_date")[:50]],
        "visit_notes": [] if user.role == Role.PHARMACIST else [ser(n) for n in key(p.visit_notes, "visit_date")[:20]],
        "prescriptions": [ser(r) for r in key(p.prescriptions, "issued_on")],
        "appointments": [ser(a) for a in AppointmentRepository(db).list_for_patient(patient_id)],
    }


# ---- allergies / conditions
@app.get("/patients/{patient_id}/allergies", tags=["clinical"])
def get_allergies(patient_id: int, user: CurrentUser, db: Db):
    patient_for(db, user, patient_id)
    return [ser(a) for a in AllergyRepository(db).list_for_patient(patient_id)]


@app.post("/patients/{patient_id}/allergies", tags=["clinical"], status_code=201)
def add_allergy(patient_id: int, body: NameBody,
                user: Annotated[User, Depends(require(Role.DOCTOR, Role.NURSE, Role.PHARMACIST, Role.ADMIN))], db: Db):
    patient_for(db, user, patient_id)
    a = AllergyRepository(db).create(patient_id=patient_id, substance=body.name.strip())
    audit(db, user, "ADD_ALLERGY", f"patient:{patient_id}")
    db.commit()
    return ser(a)


@app.delete("/allergies/{allergy_id}", tags=["clinical"])
def delete_allergy(allergy_id: int, user: Annotated[User, Depends(require(Role.DOCTOR, Role.ADMIN))], db: Db):
    a = db.get(Allergy, allergy_id)
    if not a:
        raise HTTPException(404, "Allergy not found")
    AllergyRepository(db).delete(a)
    audit(db, user, "DELETE_ALLERGY", f"patient:{a.patient_id}")
    db.commit()
    return {"ok": True}


@app.get("/patients/{patient_id}/conditions", tags=["clinical"])
def get_conditions(patient_id: int, user: CurrentUser, db: Db):
    patient_for(db, user, patient_id)
    return [ser(c) for c in ConditionRepository(db).list_for_patient(patient_id)]


@app.post("/patients/{patient_id}/conditions", tags=["clinical"], status_code=201)
def add_condition(patient_id: int, body: NameBody, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    patient_for(db, user, patient_id)
    c = ConditionRepository(db).create(patient_id=patient_id, name=body.name.strip())
    recalc_risk(db, patient_id)
    audit(db, user, "ADD_CONDITION", f"patient:{patient_id}")
    db.commit()
    return ser(c)


@app.delete("/conditions/{condition_id}", tags=["clinical"])
def delete_condition(condition_id: int, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    c = db.get(Condition, condition_id)
    if not c:
        raise HTTPException(404, "Condition not found")
    ConditionRepository(db).delete(c)
    recalc_risk(db, c.patient_id)
    audit(db, user, "DELETE_CONDITION", f"patient:{c.patient_id}")
    db.commit()
    return {"ok": True}


# ---- vitals
@app.get("/patients/{patient_id}/vitals", tags=["clinical"])
def get_vitals(patient_id: int, user: CurrentUser, db: Db, limit: int = Query(50, le=200)):
    patient_for(db, user, patient_id)
    return [ser(v) for v in VitalRepository(db).list_for_patient(patient_id, limit=limit)]


@app.post("/patients/{patient_id}/vitals", tags=["clinical"], status_code=201)
def add_vitals(patient_id: int, body: VitalCreate,
               user: Annotated[User, Depends(require(Role.NURSE, Role.DOCTOR))], db: Db):
    patient_for(db, user, patient_id)
    if all(v is None for v in (body.blood_pressure, body.heart_rate, body.temp_c, body.spo2)):
        raise HTTPException(422, "At least one vital sign is required")
    flag = body.flag or classify_vitals(body.blood_pressure, body.heart_rate, body.temp_c, body.spo2)
    v = VitalRepository(db).create(patient_id=patient_id, recorded_by=user.user_id, flag=flag,
                                   **body.model_dump(exclude={"flag"}))
    if flag == VitalFlag.CRITICAL:   # FR13: تنبيه للطبيب المسؤول
        p = must_get(db, Patient, patient_id)
        notify(db, p.primary_doctor_id, "vitals", f"Critical vitals recorded for {p.full_name}")
    risk = recalc_risk(db, patient_id)
    audit(db, user, "ADD_VITALS", f"patient:{patient_id}")
    db.commit()
    return {**ser(v), "patient_risk_score": risk}


# ---- labs
@app.get("/patients/{patient_id}/labs", tags=["clinical"])
def get_labs(patient_id: int, user: CurrentUser, db: Db, abnormal_only: bool = False,
             limit: int = Query(100, le=300)):
    patient_for(db, user, patient_id, STAFF + (Role.LAB,))
    repo = LabResultRepository(db)
    labs = repo.list_abnormal(patient_id) if abnormal_only else repo.list_for_patient(patient_id, limit=limit)
    return [ser(l) for l in labs]


@app.post("/patients/{patient_id}/labs", tags=["clinical"], status_code=201)
def add_lab(patient_id: int, body: LabCreate,
            user: Annotated[User, Depends(require(Role.DOCTOR, Role.LAB))], db: Db,
            request_id: int | None = None):
    p = patient_for(db, user, patient_id, STAFF + (Role.LAB,))
    ordered_by = user.user_id if user.role == Role.DOCTOR else None
    lab_type = body.lab_type
    if request_id:
        req = db.execute(text("SELECT * FROM lab_requests WHERE request_id=:r FOR UPDATE"),
                         {"r": request_id}).mappings().first()
        if not req or req["patient_id"] != patient_id or req["status"] not in ("requested", "collected"):
            raise HTTPException(409, "Lab request is not open for this patient")
        ordered_by, lab_type = req["doctor_id"], req["test_type"]
    flag = body.flag or classify_lab(body.value_num, body.ref_range)
    data = body.model_dump(exclude={"flag", "result_date", "lab_type"})
    if body.result_date:
        data["result_date"] = body.result_date
    lab = LabResultRepository(db).create(patient_id=patient_id, ordered_by=ordered_by, flag=flag,
                                         lab_type=lab_type, **data)
    if request_id:
        db.execute(text("UPDATE lab_requests SET status='completed', lab_id=:l WHERE request_id=:r"),
                   {"l": lab.lab_id, "r": request_id})
    notify(db, p.user_id, "lab", f"New lab result available: {lab_type}")
    if ordered_by != user.user_id:
        word = "CRITICAL result" if flag == LabFlag.CRITICAL else "Result ready"
        notify(db, ordered_by or p.primary_doctor_id, "lab", f"{word}: {lab_type} for {p.full_name}")
    risk = recalc_risk(db, patient_id)
    audit(db, user, "ADD_LAB", f"patient:{patient_id}")
    db.commit()
    return {**ser(lab), "patient_risk_score": risk}


# ---- visit notes
@app.get("/patients/{patient_id}/notes", tags=["clinical"])
def get_notes(patient_id: int, user: Annotated[User, Depends(require(Role.DOCTOR, Role.NURSE, Role.ADMIN))], db: Db):
    patient_for(db, user, patient_id)
    return [ser(n) for n in VisitNoteRepository(db).list_for_patient(patient_id)]


@app.post("/patients/{patient_id}/notes", tags=["clinical"], status_code=201)
def add_note(patient_id: int, body: NoteCreate, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    patient_for(db, user, patient_id)
    n = VisitNoteRepository(db).create(patient_id=patient_id, doctor_id=user.user_id,
                                       visit_date=body.visit_date or date.today(), note_text=body.note_text)
    audit(db, user, "ADD_NOTE", f"patient:{patient_id}")
    db.commit()
    return ser(n)
