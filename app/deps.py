"""الصلاحيات وأدوات مشتركة."""
from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException
from sqlalchemy import inspect as sa_inspect, text, update
from sqlalchemy.orm import Session
from typing import Annotated, Any, TypeVar

from app.constants import Role, STAFF
from app.core import Db, oauth2
from app.models import Patient, User
from app.repositories import AuditLogRepository, NotificationRepository, PatientRepository
from app.security import SECRET


# ============================================================== أدوات مشتركة
def ser(obj: Any, *exclude: str) -> dict:
    """ORM object -> dict (أعمدة فقط)."""
    return {a.key: getattr(obj, a.key) for a in sa_inspect(obj).mapper.column_attrs if a.key not in exclude}


def rows(db: Session, sql: str, **params) -> list[dict]:
    return [dict(r) for r in db.execute(text(sql), params).mappings()]


def audit(db: Session, user: User | None, action: str, resource: str) -> None:
    AuditLogRepository(db).append(user_id=user.user_id if user else None,
                                  role=user.role if user else None, action=action, resource=resource[:120])


def notify(db: Session, user_id: int | None, ntype: str, msg: str) -> None:
    if user_id is not None:
        NotificationRepository(db).create(user_id=user_id, type=ntype, text=msg[:255])


def recalc_risk(db: Session, patient_id: int) -> int:
    score = db.execute(text("SELECT patient_risk_score(:p)"), {"p": patient_id}).scalar()
    db.execute(update(Patient).where(Patient.patient_id == patient_id).values(risk_score=score))
    return int(score or 0)


def current_user(db: Db, token: Annotated[str, Depends(oauth2)]) -> User:
    try:
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except Exception:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    if not user or user.status != "active":
        raise HTTPException(401, "Account is not active")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require(*roles: str):
    def dep(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(403, f"Requires role: {', '.join(roles)}")
        return user
    return dep


def patient_for(db: Session, user: User, patient_id: int, allow: tuple = STAFF) -> Patient:
    """المريض يرى سجله فقط؛ الكادر حسب الأدوار المسموحة للعملية."""
    patient = db.get(Patient, patient_id)
    if user.role == Role.PATIENT:
        if not patient or patient.user_id != user.user_id:
            raise HTTPException(403, "You can only access your own record")
        return patient
    if user.role not in allow:
        raise HTTPException(403, "Your role cannot access this data")
    if not patient:
        raise HTTPException(404, "Patient not found")
    return patient


T = TypeVar("T")


def must_get(db: Session, model: type[T], key: int, lock: bool = False) -> T:
    """db.get الذي لا يرجّع None: يرد 404 إذا السجل غير موجود."""
    obj = db.get(model, key, with_for_update=True if lock else None)
    if obj is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return obj


def own_patient(db: Session, user: User) -> Patient:
    patient = PatientRepository(db).get_by_user_id(user.user_id)
    if not patient:
        raise HTTPException(404, "No patient record linked to this account")
    return patient
