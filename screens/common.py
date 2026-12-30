"""أدوات مشتركة بين الشاشات."""
from __future__ import annotations

from rules import session
from widgets import Field, options

EVERYONE = ("patient", "doctor", "nurse", "pharmacist", "admin", "lab", "registration")


def mine(alias: str) -> tuple:
    """المريض بشوف صفوفه فقط."""
    if session["role"] == "patient":
        return f"WHERE {alias}.patient_id = %s", (session["patient_id"],)
    return "", ()


def patient_field(default=None) -> Field:
    return Field("patient_id", "Patient", choices=options(
        "SELECT patient_id, full_name FROM patients ORDER BY full_name"), required=True, default=default)


def doctor_field(default=None, name="doctor_id", label="Doctor") -> Field:
    return Field(name, label, choices=options(
        "SELECT user_id, full_name || ' - ' || specialty FROM users WHERE role = 'doctor' AND status = 'active' "
        "ORDER BY full_name"), required=True, default=default)


def pick(*values) -> list:
    return [(v, v) for v in values]
