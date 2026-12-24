"""التسجيل، طلبات المختبر، التمريض، التحويلات."""
from __future__ import annotations

from datetime import date
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.engine import CursorResult
from typing import Annotated, Any, cast

from app.constants import Role
from app.core import Db, app
from app.deps import CurrentUser, audit, notify, patient_for, require, rows
from app.models import User
from app.repositories import PatientRepository, UserRepository
from app.schemas import NoteCreate
from app.security import hash_password


# ============================================================== UDMSS: signup, lab requests, nursing, referrals
class SignupBody(BaseModel):
    first_name: str = Field(min_length=2, max_length=45)
    last_name: str = Field(min_length=2, max_length=45)
    date_of_birth: date
    sex: str = Field(pattern="^(male|female)$")
    national_number: str = Field(pattern=r"^[0-9]{10}$")
    phone: str = Field(pattern=r"^\+?[0-9]{8,15}$")
    login_id: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class ResetBody(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class LabRequestBody(BaseModel):
    test_type: str = Field(min_length=1, max_length=60)
    priority: str = Field(default="routine", pattern="^(routine|urgent)$")


class LabRequestStatus(BaseModel):
    status: str = Field(pattern="^(collected|cancelled)$")


class ReferralBody(BaseModel):
    specialty: str = Field(min_length=2, max_length=60)
    reason: str = Field(min_length=3)
    priority: str = Field(default="routine", pattern="^(routine|urgent)$")


@app.post("/auth/signup", tags=["auth"], status_code=201)
def signup(body: SignupBody, db: Db):
    full_name = f"{body.first_name.strip()} {body.last_name.strip()}"
    repo = PatientRepository(db)
    # لا نربط حساب جديد بملف مريض موجود: هذا يسمح بانتحال الهوية
    if (repo.find_duplicates(national_number=body.national_number, full_name=full_name,
                             date_of_birth=body.date_of_birth)
            or UserRepository(db).get_by_login_id(body.login_id)):
        raise HTTPException(409, "Could not create the account. Please visit the registration desk.")
    acct = UserRepository(db).create(login_id=body.login_id, password_hash=hash_password(body.password),
                                     full_name=full_name, role=Role.PATIENT)
    p = repo.create(user_id=acct.user_id, national_number=body.national_number, full_name=full_name,
                    date_of_birth=body.date_of_birth, sex=body.sex, phone=body.phone)
    audit(db, acct, "SIGNUP", f"patient:{p.patient_id}")
    db.commit()
    return {"ok": True}


@app.post("/users/{user_id}/reset-password", tags=["users"])
def reset_password(user_id: int, body: ResetBody,
                   admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    u.password_hash, u.failed_logins, u.locked_until = hash_password(body.new_password), 0, None
    audit(db, admin, "RESET_PASSWORD", f"user:{user_id}")
    db.commit()
    return {"ok": True}


@app.get("/directory", tags=["users"], summary="من يمكنك مراسلته")
def directory(user: CurrentUser, db: Db):
    stmt = select(User).where(User.status == "active", User.user_id != user.user_id).order_by(User.full_name)
    if user.role == Role.PATIENT:
        stmt = stmt.where(User.role.in_((Role.DOCTOR, Role.NURSE)))
    return [{"user_id": u.user_id, "full_name": u.full_name, "role": u.role} for u in db.scalars(stmt)]


@app.get("/lab-requests", tags=["laboratory"])
def lab_requests(user: Annotated[User, Depends(require(Role.DOCTOR, Role.LAB, Role.NURSE, Role.ADMIN))], db: Db):
    sql = """SELECT r.*, p.full_name AS patient, d.full_name AS doctor FROM lab_requests r
             JOIN patients p USING (patient_id) JOIN users d ON d.user_id = r.doctor_id"""
    if user.role == Role.DOCTOR:
        return rows(db, sql + " WHERE r.doctor_id = :u ORDER BY r.request_id DESC", u=user.user_id)
    return rows(db, sql + " ORDER BY (r.status IN ('completed','cancelled')), (r.priority='urgent') DESC, r.request_id")


@app.post("/patients/{patient_id}/lab-requests", tags=["laboratory"], status_code=201)
def request_lab(patient_id: int, body: LabRequestBody,
                user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    patient_for(db, user, patient_id)
    rid = db.execute(text("INSERT INTO lab_requests (patient_id, doctor_id, test_type, priority) "
                          "VALUES (:p, :d, :t, :pr) RETURNING request_id"),
                     {"p": patient_id, "d": user.user_id, "t": body.test_type, "pr": body.priority}).scalar()
    for u in UserRepository(db).list_by_role(Role.LAB):
        notify(db, u.user_id, "lab", f"New {body.priority} test request: {body.test_type}")
    audit(db, user, "REQUEST_LAB", f"patient:{patient_id}")
    db.commit()
    return {"request_id": rid}


@app.patch("/lab-requests/{request_id}", tags=["laboratory"])
def lab_request_status(request_id: int, body: LabRequestStatus,
                       user: Annotated[User, Depends(require(Role.LAB, Role.DOCTOR))], db: Db):
    sql = "UPDATE lab_requests SET status=:s WHERE request_id=:r AND status IN ('requested','collected')"
    if user.role == Role.DOCTOR:
        if body.status != "cancelled":
            raise HTTPException(403, "Doctors can only cancel requests")
        sql += " AND doctor_id=:u"
    result = db.execute(text(sql), {"s": body.status, "r": request_id, "u": user.user_id})
    if not cast("CursorResult[Any]", result).rowcount:
        raise HTTPException(409, "Request cannot be changed")
    audit(db, user, f"LAB_REQUEST_{body.status.upper()}", f"lab_request:{request_id}")
    db.commit()
    return {"ok": True}


@app.get("/patients/{patient_id}/nursing-notes", tags=["clinical"])
def nursing_notes(patient_id: int,
                  user: Annotated[User, Depends(require(Role.DOCTOR, Role.NURSE, Role.ADMIN))], db: Db):
    patient_for(db, user, patient_id)
    return rows(db, "SELECT n.*, u.full_name AS nurse FROM nursing_notes n JOIN users u ON u.user_id=n.nurse_id "
                    "WHERE patient_id=:p ORDER BY n.note_id DESC", p=patient_id)


@app.post("/patients/{patient_id}/nursing-notes", tags=["clinical"], status_code=201)
def add_nursing_note(patient_id: int, body: NoteCreate,
                     user: Annotated[User, Depends(require(Role.NURSE))], db: Db):
    patient_for(db, user, patient_id)
    db.execute(text("INSERT INTO nursing_notes (patient_id, nurse_id, note_text) VALUES (:p, :n, :t)"),
               {"p": patient_id, "n": user.user_id, "t": body.note_text})
    audit(db, user, "ADD_NURSING_NOTE", f"patient:{patient_id}")
    db.commit()
    return {"ok": True}


@app.get("/referrals", tags=["clinical"])
def referrals(user: Annotated[User, Depends(require(Role.DOCTOR, Role.ADMIN))], db: Db):
    return rows(db, "SELECT r.*, p.full_name AS patient, d.full_name AS doctor FROM referrals r "
                    "JOIN patients p USING (patient_id) JOIN users d ON d.user_id=r.doctor_id "
                    "ORDER BY r.referral_id DESC")


@app.post("/patients/{patient_id}/referrals", tags=["clinical"], status_code=201)
def add_referral(patient_id: int, body: ReferralBody,
                 user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    p = patient_for(db, user, patient_id)
    db.execute(text("INSERT INTO referrals (patient_id, doctor_id, specialty, reason, priority) "
                    "VALUES (:p, :d, :s, :r, :pr)"),
               {"p": patient_id, "d": user.user_id, "s": body.specialty, "r": body.reason, "pr": body.priority})
    notify(db, p.user_id, "system", f"You have been referred to {body.specialty}")
    for d in UserRepository(db).list_doctors_by_specialty(body.specialty):
        notify(db, d.user_id, "system", f"New {body.priority} referral: {p.full_name}")
    audit(db, user, "ADD_REFERRAL", f"patient:{patient_id}")
    db.commit()
    return {"ok": True}
