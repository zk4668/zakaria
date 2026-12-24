"""جداول قاعدة البيانات (ORM)."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from sqlalchemy import Boolean, CHAR, Date, DateTime, FetchedValue, ForeignKey, Integer, Numeric, SmallInteger, String, Text, Time, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


TS = DateTime(timezone=True)


# ---------------------------------------------------------------- users
class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    login_id: Mapped[str] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    specialty: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    failed_logins: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    locked_until: Mapped[dt.datetime | None] = mapped_column(TS)
    created_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())

    def __repr__(self) -> str:
        return f"<User {self.user_id} {self.login_id} ({self.role})>"


# ------------------------------------------------------------- patients
class Patient(Base):
    __tablename__ = "patients"

    patient_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), unique=True)
    national_number: Mapped[str] = mapped_column(CHAR(10), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[dt.date] = mapped_column(Date)
    sex: Mapped[str] = mapped_column(String(10))
    phone: Mapped[str | None] = mapped_column(String(20))
    risk_score: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    primary_doctor_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    insurance_provider: Mapped[str | None] = mapped_column(String(80))
    policy_no: Mapped[str | None] = mapped_column(String(30))
    insurance_status: Mapped[str] = mapped_column(String(20), server_default="none")
    care_plan: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())

    user: Mapped[User | None] = relationship(foreign_keys=[user_id])
    primary_doctor: Mapped[User | None] = relationship(foreign_keys=[primary_doctor_id])
    allergies: Mapped[list[Allergy]] = relationship(back_populates="patient")
    conditions: Mapped[list[Condition]] = relationship(back_populates="patient")
    lab_results: Mapped[list[LabResult]] = relationship(back_populates="patient")
    vitals: Mapped[list[Vital]] = relationship(back_populates="patient")
    visit_notes: Mapped[list[VisitNote]] = relationship(back_populates="patient")
    appointments: Mapped[list[Appointment]] = relationship(back_populates="patient")
    prescriptions: Mapped[list[Prescription]] = relationship(back_populates="patient")

    def __repr__(self) -> str:
        return f"<Patient {self.patient_id} {self.full_name}>"


class Allergy(Base):
    __tablename__ = "allergies"

    allergy_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    substance: Mapped[str] = mapped_column(String(80))

    patient: Mapped[Patient] = relationship(back_populates="allergies")


class Condition(Base):
    __tablename__ = "conditions"

    condition_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    name: Mapped[str] = mapped_column(String(80))

    patient: Mapped[Patient] = relationship(back_populates="conditions")


class LabResult(Base):
    __tablename__ = "lab_results"

    lab_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    ordered_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    lab_type: Mapped[str] = mapped_column(String(60))
    value: Mapped[str] = mapped_column(String(40))
    value_num: Mapped[Decimal | None] = mapped_column(Numeric)
    ref_range: Mapped[str | None] = mapped_column(String(60))
    flag: Mapped[str] = mapped_column(String(10), server_default="normal")
    result_date: Mapped[dt.date] = mapped_column(Date, server_default=FetchedValue())

    patient: Mapped[Patient] = relationship(back_populates="lab_results")


class Vital(Base):
    __tablename__ = "vitals"

    vital_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    recorded_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())
    blood_pressure: Mapped[str | None] = mapped_column(String(7))   # "120/80"
    heart_rate: Mapped[int | None] = mapped_column(SmallInteger)
    temp_c: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    spo2: Mapped[int | None] = mapped_column(SmallInteger)
    flag: Mapped[str] = mapped_column(String(10), server_default="normal")

    patient: Mapped[Patient] = relationship(back_populates="vitals")


class VisitNote(Base):
    __tablename__ = "visit_notes"

    note_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    visit_date: Mapped[dt.date] = mapped_column(Date)
    note_text: Mapped[str] = mapped_column(Text)

    patient: Mapped[Patient] = relationship(back_populates="visit_notes")


class Appointment(Base):
    __tablename__ = "appointments"

    appointment_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    appt_date: Mapped[dt.date] = mapped_column(Date)
    appt_time: Mapped[dt.time] = mapped_column(Time)
    specialty: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(15), server_default="scheduled")
    reason: Mapped[str | None] = mapped_column(String(200))
    reminder_sent: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())

    patient: Mapped[Patient] = relationship(back_populates="appointments")


# ----------------------------------------------------- pharmacy support
class InventoryItem(Base):
    __tablename__ = "inventory"

    inventory_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    drug_name: Mapped[str] = mapped_column(String(80), unique=True)
    stock: Mapped[int] = mapped_column(Integer, server_default="0")
    reorder_threshold: Mapped[int] = mapped_column(Integer, server_default="0")
    unit: Mapped[str] = mapped_column(String(20))
    generic_name: Mapped[str | None] = mapped_column(String(80))
    drug_class: Mapped[str | None] = mapped_column(String(60))


class InventoryMovement(Base):
    """يُعبّأ تلقائياً بالـ trigger عند أي تغيير على inventory.stock (للقراءة فقط)."""

    __tablename__ = "inventory_movements"

    movement_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.inventory_id"))
    delta: Mapped[int] = mapped_column(Integer)
    stock_after: Mapped[int] = mapped_column(Integer)
    moved_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())


class Prescription(Base):
    __tablename__ = "prescriptions"

    rx_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.inventory_id"))
    medication: Mapped[str] = mapped_column(String(80))
    dosage: Mapped[str] = mapped_column(String(80))
    quantity: Mapped[int] = mapped_column(Integer, server_default="1")
    status: Mapped[str] = mapped_column(String(15), server_default="active")
    issued_on: Mapped[dt.date] = mapped_column(Date, server_default=FetchedValue())
    expires_on: Mapped[dt.date] = mapped_column(Date)
    is_chronic: Mapped[bool] = mapped_column(Boolean, server_default="false")
    refill_days: Mapped[int] = mapped_column(SmallInteger, server_default="30")
    next_renewal: Mapped[dt.date | None] = mapped_column(Date)
    last_dispensed_on: Mapped[dt.date | None] = mapped_column(Date)
    dispensed_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    pharmacy: Mapped[str | None] = mapped_column(String(80))
    override_reason: Mapped[str | None] = mapped_column(Text)

    patient: Mapped[Patient] = relationship(back_populates="prescriptions")
    inventory: Mapped[InventoryItem] = relationship()


# ------------------------------------------------------ communication
class Message(Base):
    __tablename__ = "messages"

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    from_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    to_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())
    read_at: Mapped[dt.datetime | None] = mapped_column(TS)

    sender: Mapped[User] = relationship(foreign_keys=[from_user_id])
    recipient: Mapped[User] = relationship(foreign_keys=[to_user_id])


class Notification(Base):
    __tablename__ = "notifications"

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    type: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())


class InteractionRule(Base):
    __tablename__ = "interaction_rules"

    rule_id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=FetchedValue())
    substance_a: Mapped[str] = mapped_column(String(80))
    substance_b: Mapped[str] = mapped_column(String(80))
    severity: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)


# -------------------------------------------------------------- audit
class AuditLog(Base):
    """سجل تدقيق append-only. الـ trigger في القاعدة يحسب audit_id / logged_at / prev_hash / hash (SHA-256).

    من التطبيق: أدخل فقط user_id, role, action, resource. للتحقق: SELECT verify_audit_chain().
    """

    __tablename__ = "audit_log"

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False,
                                          server_default=FetchedValue())
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    role: Mapped[str | None] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(60))
    resource: Mapped[str] = mapped_column(String(120))
    logged_at: Mapped[dt.datetime] = mapped_column(TS, server_default=FetchedValue())
    prev_hash: Mapped[str] = mapped_column(CHAR(64), server_default=FetchedValue())
    hash: Mapped[str] = mapped_column(CHAR(64), server_default=FetchedValue())


@event.listens_for(AuditLog, "before_update")
def _audit_no_update(mapper, connection, target):  # noqa: ANN001
    raise PermissionError("audit_log is append-only: UPDATE is not allowed")


@event.listens_for(AuditLog, "before_delete")
def _audit_no_delete(mapper, connection, target):  # noqa: ANN001
    raise PermissionError("audit_log is append-only: DELETE is not allowed")
