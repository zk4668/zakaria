"""المستخدمين والأطباء."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Query
from sqlalchemy import select
from typing import Annotated

from app.constants import Role
from app.core import Db, app
from app.deps import CurrentUser, audit, require, ser
from app.models import User
from app.repositories import UserRepository
from app.schemas import UserCreate, UserPatch
from app.security import hash_password


# ============================================================== Users (admin) + doctors
@app.get("/doctors", tags=["users"])
def list_doctors(user: CurrentUser, db: Db, specialty: str | None = None):
    repo = UserRepository(db)
    docs = repo.list_doctors_by_specialty(specialty) if specialty else repo.list_by_role(Role.DOCTOR)
    return [{"user_id": d.user_id, "full_name": d.full_name, "specialty": d.specialty} for d in docs]


@app.get("/users", tags=["users"])
def list_users(admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db,
               role: str | None = None, limit: int = Query(100, le=500), offset: int = 0):
    stmt = select(User).order_by(User.user_id).limit(limit).offset(offset)
    if role:
        stmt = stmt.where(User.role == role)
    return [ser(u, "password_hash") for u in db.scalars(stmt)]


@app.post("/users", tags=["users"], status_code=201)
def create_user(body: UserCreate, admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db):
    if body.role not in Role.ALL:
        raise HTTPException(422, f"role must be one of {Role.ALL}")
    u = UserRepository(db).create(login_id=body.login_id, password_hash=hash_password(body.password),
                                  full_name=body.full_name, role=body.role, specialty=body.specialty)
    audit(db, admin, "CREATE_USER", f"user:{u.user_id}")
    db.commit()
    return ser(u, "password_hash")


@app.patch("/users/{user_id}", tags=["users"])
def patch_user(user_id: int, body: UserPatch, admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    for field in ("status", "full_name", "specialty"):
        value = getattr(body, field)
        if value is not None:
            setattr(u, field, value)
    if body.unlock:
        u.failed_logins, u.locked_until = 0, None
    audit(db, admin, "UPDATE_USER", f"user:{user_id}")
    db.commit()
    return ser(u, "password_hash")
