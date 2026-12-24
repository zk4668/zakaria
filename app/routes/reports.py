"""التقارير وسجل التدقيق."""
from __future__ import annotations

from fastapi import Depends, Query
from typing import Annotated

from app.constants import ALL_STAFF, Role, STAFF
from app.core import Db, app
from app.deps import require, rows, ser
from app.models import User
from app.repositories import AuditLogRepository


# ============================================================== Reports (views) + Audit
@app.get("/reports/upcoming-appointments", tags=["reports"])
def rep_upcoming(user: Annotated[User, Depends(require(*ALL_STAFF))], db: Db):
    return rows(db, "SELECT * FROM v_upcoming_appointments")


@app.get("/reports/active-prescriptions", tags=["reports"])
def rep_active_rx(user: Annotated[User, Depends(require(*STAFF))], db: Db, refill_due_only: bool = False):
    sql = "SELECT * FROM v_active_prescriptions" + (" WHERE refill_due_soon" if refill_due_only else "")
    return rows(db, sql)


@app.get("/reports/patients", tags=["reports"])
def rep_patients(user: Annotated[User, Depends(require(Role.DOCTOR, Role.NURSE, Role.ADMIN))], db: Db,
                 risk_level: str | None = Query(None, pattern="^(low|medium|high)$")):
    if risk_level:
        return rows(db, "SELECT * FROM v_patient_summary WHERE risk_level = :r ORDER BY risk_score DESC", r=risk_level)
    return rows(db, "SELECT * FROM v_patient_summary ORDER BY risk_score DESC")


@app.get("/audit", tags=["audit"])
def audit_log(admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db,
              user_id: int | None = None, limit: int = Query(100, le=500)):
    repo = AuditLogRepository(db)
    entries = repo.list_for_user(user_id, limit=limit) if user_id else repo.list_recent(limit=limit)
    return [ser(e) for e in entries]


@app.get("/audit/verify", tags=["audit"], summary="التحقق من سلامة سلسلة التدقيق")
def audit_verify(admin: Annotated[User, Depends(require(Role.ADMIN))], db: Db):
    broken = AuditLogRepository(db).verify_chain()
    return {"intact": broken is None, "first_broken_audit_id": broken}
