"""تحويل أخطاء القاعدة لردود واضحة."""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

from app.core import app


# ============================================================== معالجة أخطاء القاعدة
CONSTRAINT_MESSAGES = {
    "appointments_doctor_slot": "This doctor already has an appointment at that time",
    "appointments_patient_slot": "The patient already has an appointment at that time",
    "allergies_unique": "Allergy already recorded for this patient",
    "conditions_unique": "Condition already recorded for this patient",
    "interaction_pair_unique": "Interaction rule already exists",
    "inventory_drug_lower": "Drug already exists in inventory",
}


@app.exception_handler(DBAPIError)
async def db_error_handler(request: Request, exc: DBAPIError):
    orig = exc.orig
    code = getattr(orig, "sqlstate", None)
    diag = getattr(orig, "diag", None)
    constraint = getattr(diag, "constraint_name", None) or ""
    message = CONSTRAINT_MESSAGES.get(constraint) or getattr(diag, "message_primary", None) or "Database error"
    status = {"23505": 409, "23503": 409, "23514": 422, "23502": 422, "22P02": 422, "22007": 422,
              "42501": 403}.get(code or "", 500)
    if status == 500:
        message = "Internal database error"
    return JSONResponse(status_code=status, content={"detail": message, "constraint": constraint or None})
