"""شكل البيانات اللي بتوصل للـ API."""
from __future__ import annotations

from datetime import date, time
from pydantic import BaseModel, Field


# ============================================================== Schemas
class LoginBody(BaseModel):
    login_id: str
    password: str


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserCreate(BaseModel):
    login_id: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)
    role: str
    specialty: str | None = Field(default=None, max_length=60)


class UserPatch(BaseModel):
    status: str | None = Field(default=None, pattern="^(active|inactive|suspended)$")
    full_name: str | None = Field(default=None, max_length=100)
    specialty: str | None = Field(default=None, max_length=60)
    unlock: bool = False


class PatientCreate(BaseModel):
    national_number: str = Field(pattern=r"^[0-9]{10}$")
    full_name: str = Field(min_length=2, max_length=100)
    date_of_birth: date
    sex: str = Field(pattern="^(male|female)$")
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{8,15}$")
    primary_doctor_id: int | None = None
    insurance_provider: str | None = None
    policy_no: str | None = None
    insurance_status: str = Field(default="none", pattern="^(active|expired|none)$")
    care_plan: str | None = None
    login_id: str | None = Field(default=None, min_length=3, max_length=20, description="لإنشاء حساب دخول للمريض")
    password: str | None = Field(default=None, min_length=8, max_length=128)


class PatientPatch(BaseModel):
    full_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{8,15}$")
    primary_doctor_id: int | None = None
    insurance_provider: str | None = None
    policy_no: str | None = None
    insurance_status: str | None = Field(default=None, pattern="^(active|expired|none)$")
    care_plan: str | None = None


class NameBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class VitalCreate(BaseModel):
    blood_pressure: str | None = Field(default=None, pattern=r"^[0-9]{2,3}/[0-9]{2,3}$")
    heart_rate: int | None = Field(default=None, ge=20, le=250)
    temp_c: float | None = Field(default=None, ge=30, le=45)
    spo2: int | None = Field(default=None, ge=50, le=100)
    flag: str | None = Field(default=None, pattern="^(normal|abnormal|critical)$",
                             description="اختياري: إذا تُرك يُحسب تلقائياً")


class LabCreate(BaseModel):
    lab_type: str = Field(min_length=1, max_length=60)
    value: str = Field(min_length=1, max_length=40)
    value_num: float | None = None
    ref_range: str | None = Field(default=None, max_length=60, description='مثل "<130" أو "13.5-17.5"')
    flag: str | None = Field(default=None, pattern="^(normal|low|high|critical)$")
    result_date: date | None = None


class NoteCreate(BaseModel):
    note_text: str = Field(min_length=1)
    visit_date: date | None = None


class AppointmentCreate(BaseModel):
    patient_id: int | None = Field(default=None, description="يُتجاهل للمريض (يحجز لنفسه)")
    doctor_id: int
    appt_date: date
    appt_time: time
    reason: str | None = Field(default=None, max_length=200)


class AppointmentStatusBody(BaseModel):
    status: str = Field(pattern="^(scheduled|completed|cancelled|no_show)$")


class RxCreate(BaseModel):
    patient_id: int
    inventory_id: int
    dosage: str = Field(min_length=1, max_length=80)
    quantity: int = Field(default=1, gt=0)
    days_valid: int = Field(default=180, gt=0, le=730)
    is_chronic: bool = False
    refill_days: int = Field(default=30, gt=0, le=365)
    pharmacy: str | None = Field(default=None, max_length=80)
    override_reason: str | None = Field(default=None, description="مطلوب عند وجود حساسية أو تداخل major/contraindicated")


class RxCheck(BaseModel):
    patient_id: int
    inventory_id: int


class RenewBody(BaseModel):
    days: int = Field(default=180, gt=0, le=730)


class InventoryCreate(BaseModel):
    drug_name: str = Field(min_length=1, max_length=80)
    stock: int = Field(default=0, ge=0)
    reorder_threshold: int = Field(default=0, ge=0)
    unit: str = Field(min_length=1, max_length=20)
    generic_name: str | None = None
    drug_class: str | None = None


class RestockBody(BaseModel):
    quantity: int = Field(gt=0)


class MessageCreate(BaseModel):
    to_user_id: int
    body: str = Field(min_length=1, max_length=2000)
