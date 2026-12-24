"""الدخول وكلمة السر."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text
from sqlalchemy.orm import Session
from typing import Annotated

from app.constants import Role
from app.core import Db, app
from app.deps import CurrentUser, audit, ser
from app.repositories import PatientRepository, UserRepository
from app.schemas import LoginBody, PasswordChange
from app.security import LOCK_MINUTES, MAX_FAILED_LOGINS, _DUMMY_HASH, hash_password, make_token, verify_password


# ============================================================== Health + Auth
@app.get("/health", tags=["system"])
def health(db: Db):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "time": datetime.now(timezone.utc)}


def _login(db: Session, login_id: str, password: str) -> dict:
    user = UserRepository(db).get_by_login_id(login_id)
    now = datetime.now(timezone.utc)
    if not user:
        verify_password(password, _DUMMY_HASH)
        raise HTTPException(401, "Invalid login or password")
    if user.locked_until and user.locked_until > now:
        raise HTTPException(423, f"Account locked until {user.locked_until.isoformat()}")
    if not verify_password(password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            user.failed_logins = 0
        audit(db, user, "LOGIN_FAILED", f"user:{user.user_id}")
        db.commit()                      # نثبّت العداد قبل رفع الخطأ
        raise HTTPException(401, "Invalid login or password")
    if user.status != "active":
        raise HTTPException(403, f"Account is {user.status}")
    user.failed_logins, user.locked_until = 0, None
    audit(db, user, "LOGIN", f"user:{user.user_id}")
    db.commit()
    return {"access_token": make_token(user), "token_type": "bearer",
            "user": ser(user, "password_hash", "failed_logins", "locked_until")}


@app.post("/auth/login", tags=["auth"])
def login(body: LoginBody, db: Db):
    return _login(db, body.login_id, body.password)


@app.post("/auth/token", tags=["auth"], include_in_schema=True,
          summary="OAuth2 form login (لزر Authorize في Swagger)")
def login_form(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db):
    return _login(db, form.username, form.password)


@app.get("/auth/me", tags=["auth"])
def me(user: CurrentUser, db: Db):
    out = ser(user, "password_hash", "failed_logins", "locked_until")
    patient = PatientRepository(db).get_by_user_id(user.user_id) if user.role == Role.PATIENT else None
    out["patient_id"] = patient.patient_id if patient else None
    return out


@app.post("/auth/change-password", tags=["auth"])
def change_password(body: PasswordChange, user: CurrentUser, db: Db):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(401, "Old password is incorrect")
    user.password_hash = hash_password(body.new_password)
    audit(db, user, "CHANGE_PASSWORD", f"user:{user.user_id}")
    db.commit()
    return {"ok": True}
