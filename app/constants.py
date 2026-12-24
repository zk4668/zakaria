"""القيم الثابتة (الأدوار والحالات)."""
from __future__ import annotations

from datetime import time


class Role:
    PATIENT = "patient"
    DOCTOR = "doctor"
    NURSE = "nurse"
    PHARMACIST = "pharmacist"
    ADMIN = "admin"
    LAB = "lab"
    REGISTRATION = "registration"
    ALL = (PATIENT, DOCTOR, NURSE, PHARMACIST, ADMIN, LAB, REGISTRATION)


class UserStatus:
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class Sex:
    MALE = "male"
    FEMALE = "female"


class InsuranceStatus:
    ACTIVE = "active"
    EXPIRED = "expired"
    NONE = "none"


class VitalFlag:
    NORMAL = "normal"
    ABNORMAL = "abnormal"
    CRITICAL = "critical"


class LabFlag:
    NORMAL = "normal"
    LOW = "low"
    HIGH = "high"
    CRITICAL = "critical"


class AppointmentStatus:
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"
    ALL = (SCHEDULED, COMPLETED, CANCELLED, NO_SHOW)


class PrescriptionStatus:
    ACTIVE = "active"
    DISPENSED = "dispensed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class InteractionSeverity:
    MINOR = "minor"
    MODERATE = "moderate"
    MAJOR = "major"
    CONTRAINDICATED = "contraindicated"
    BLOCKING = (MAJOR, CONTRAINDICATED)


class NotificationType:
    APPOINTMENT = "appointment"
    PRESCRIPTION = "prescription"
    LAB = "lab"
    VITALS = "vitals"
    MESSAGE = "message"
    INVENTORY = "inventory"
    REFILL = "refill"
    SYSTEM = "system"


# نفس شرط الـ unique index في القاعدة: الموعد يحجز الـ slot طالما scheduled أو completed
SLOT_BLOCKING = ("scheduled", "completed")


CLINIC_CLOSED_WEEKDAYS = (4, 5)          # الجمعة والسبت (Python: Mon=0)


CLINIC_OPEN, CLINIC_CLOSE, SLOT_MINUTES = time(9, 0), time(17, 0), 30


STAFF = (Role.DOCTOR, Role.NURSE, Role.PHARMACIST, Role.ADMIN)


ALL_STAFF = STAFF + (Role.LAB, Role.REGISTRATION)


DEMOGRAPHICS_HIDDEN = ("risk_score", "care_plan")
