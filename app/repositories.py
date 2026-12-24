"""عمليات القاعدة لكل جدول."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from typing import Any, Generic, TypeVar, cast

from app.constants import SLOT_BLOCKING
from app.models import Allergy, Appointment, AuditLog, Condition, InteractionRule, InventoryItem, InventoryMovement, LabResult, Message, Notification, Patient, Prescription, User, VisitNote, Vital


T = TypeVar("T")


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> T | None:
        return self.session.get(self.model, entity_id)

    def list(self, *, limit: int = 100, offset: int = 0) -> list[T]:
        stmt = select(self.model).limit(limit).offset(offset)
        return list(self.session.scalars(stmt))

    def add(self, obj: T) -> T:
        self.session.add(obj)
        self.session.flush()          # بيعطي الـ id بدون commit
        return obj

    def create(self, **data: Any) -> T:
        return self.add(self.model(**data))

    def update(self, obj: T, **data: Any) -> T:
        for key, value in data.items():
            if not hasattr(obj, key):
                raise AttributeError(f"{self.model.__name__} has no field '{key}'")
            setattr(obj, key, value)
        self.session.flush()
        return obj

    def delete(self, obj: T) -> None:
        self.session.delete(obj)
        self.session.flush()


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_login_id(self, login_id: str) -> User | None:
        return self.session.scalars(select(User).where(User.login_id == login_id)).first()

    def list_by_role(self, role: str, *, only_active: bool = True) -> list[User]:
        stmt = select(User).where(User.role == role)
        if only_active:
            stmt = stmt.where(User.status == "active")
        return list(self.session.scalars(stmt.order_by(User.full_name)))

    def list_doctors_by_specialty(self, specialty: str) -> list[User]:
        """يُستخدم مع ميزة اقتراح التخصص (FR6)."""
        stmt = select(User).where(
            User.role == "doctor", User.status == "active", User.specialty == specialty
        )
        return list(self.session.scalars(stmt))


class PatientRepository(BaseRepository[Patient]):
    model = Patient

    # FR11: بحث سريع بالرقم الوطني
    def get_by_national_number(self, national_number: str) -> Patient | None:
        stmt = select(Patient).where(Patient.national_number == national_number)
        return self.session.scalars(stmt).first()

    def get_by_user_id(self, user_id: int) -> Patient | None:
        return self.session.scalars(select(Patient).where(Patient.user_id == user_id)).first()

    def search_by_name(self, text: str, *, limit: int = 20) -> list[Patient]:
        stmt = (
            select(Patient)
            .where(func.lower(Patient.full_name).like(f"%{text.lower()}%"))
            .order_by(Patient.full_name)
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    # FR12: كشف التكرار (نفس الرقم الوطني، أو نفس الاسم + تاريخ الميلاد)
    def find_duplicates(
        self, *, national_number: str, full_name: str, date_of_birth: date
    ) -> list[Patient]:
        stmt = select(Patient).where(
            or_(
                Patient.national_number == national_number,
                (func.lower(Patient.full_name) == full_name.lower())
                & (Patient.date_of_birth == date_of_birth),
            )
        )
        return list(self.session.scalars(stmt))

    # FR3: لوحة المرضى عالية الخطورة
    def list_high_risk(
        self, *, min_score: int = 70, doctor_id: int | None = None, limit: int = 50
    ) -> list[Patient]:
        stmt = select(Patient).where(Patient.risk_score >= min_score)
        if doctor_id is not None:
            stmt = stmt.where(Patient.primary_doctor_id == doctor_id)
        stmt = stmt.order_by(Patient.risk_score.desc()).limit(limit)
        return list(self.session.scalars(stmt))

    def list_by_primary_doctor(self, doctor_id: int) -> list[Patient]:
        stmt = select(Patient).where(Patient.primary_doctor_id == doctor_id)
        return list(self.session.scalars(stmt.order_by(Patient.full_name)))

    def is_doctor_of_patient(self, doctor_id: int, patient_id: int) -> bool:
        """للتحقق من صلاحية الدكتور (يستخدمها الـ Business layer)."""
        stmt = select(Patient.patient_id).where(
            Patient.patient_id == patient_id, Patient.primary_doctor_id == doctor_id
        )
        return self.session.scalars(stmt).first() is not None

    def get_full_record(self, patient_id: int) -> Patient | None:
        """السجل الكامل لتغذية الـ AI summary (FR1): المريض + كل العلاقات."""
        from sqlalchemy.orm import selectinload

        stmt = (
            select(Patient)
            .where(Patient.patient_id == patient_id)
            .options(
                selectinload(Patient.allergies),
                selectinload(Patient.conditions),
                selectinload(Patient.lab_results),
                selectinload(Patient.vitals),
                selectinload(Patient.visit_notes),
                selectinload(Patient.prescriptions),
            )
        )
        return self.session.scalars(stmt).first()


class AllergyRepository(BaseRepository[Allergy]):
    model = Allergy

    def list_for_patient(self, patient_id: int) -> list[Allergy]:
        return list(self.session.scalars(select(Allergy).where(Allergy.patient_id == patient_id)))

    def substances_for_patient(self, patient_id: int) -> list[str]:
        stmt = select(Allergy.substance).where(Allergy.patient_id == patient_id)
        return list(self.session.scalars(stmt))


class ConditionRepository(BaseRepository[Condition]):
    model = Condition

    def list_for_patient(self, patient_id: int) -> list[Condition]:
        stmt = select(Condition).where(Condition.patient_id == patient_id)
        return list(self.session.scalars(stmt))


class LabResultRepository(BaseRepository[LabResult]):
    model = LabResult

    def list_for_patient(self, patient_id: int, *, limit: int = 100) -> list[LabResult]:
        stmt = (
            select(LabResult)
            .where(LabResult.patient_id == patient_id)
            .order_by(LabResult.result_date.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    # FR2: النتائج الشاذة
    def list_abnormal(self, patient_id: int) -> list[LabResult]:
        stmt = (
            select(LabResult)
            .where(LabResult.patient_id == patient_id, LabResult.flag.in_(["low", "high", "critical"]))
            .order_by(LabResult.result_date.desc())
        )
        return list(self.session.scalars(stmt))


class VitalRepository(BaseRepository[Vital]):
    model = Vital

    def list_for_patient(self, patient_id: int, *, limit: int = 50) -> list[Vital]:
        stmt = (
            select(Vital)
            .where(Vital.patient_id == patient_id)
            .order_by(Vital.recorded_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def latest_for_patient(self, patient_id: int) -> Vital | None:
        stmt = (
            select(Vital)
            .where(Vital.patient_id == patient_id)
            .order_by(Vital.recorded_at.desc())
            .limit(1)
        )
        return self.session.scalars(stmt).first()

    # FR13: تنبيهات العلامات الحيوية للتمريض
    def list_abnormal_since(self, since: datetime) -> list[Vital]:
        stmt = (
            select(Vital)
            .where(Vital.recorded_at >= since, Vital.flag.in_(["abnormal", "critical"]))
            .order_by(Vital.recorded_at.desc())
        )
        return list(self.session.scalars(stmt))


class VisitNoteRepository(BaseRepository[VisitNote]):
    model = VisitNote

    def list_for_patient(self, patient_id: int, *, limit: int = 50) -> list[VisitNote]:
        stmt = (
            select(VisitNote)
            .where(VisitNote.patient_id == patient_id)
            .order_by(VisitNote.visit_date.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))


class AppointmentRepository(BaseRepository[Appointment]):
    model = Appointment

    def list_for_patient(self, patient_id: int, *, only_scheduled: bool = False) -> list[Appointment]:
        stmt = select(Appointment).where(Appointment.patient_id == patient_id)
        if only_scheduled:
            stmt = stmt.where(Appointment.status == "scheduled")
        stmt = stmt.order_by(Appointment.appt_date.desc(), Appointment.appt_time.desc())
        return list(self.session.scalars(stmt))

    def list_for_doctor_on(self, doctor_id: int, day: date) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.appt_date == day,
                Appointment.status.in_(SLOT_BLOCKING),
            )
            .order_by(Appointment.appt_time)
        )
        return list(self.session.scalars(stmt))

    def is_slot_taken(self, doctor_id: int, day: date, at: time) -> bool:
        """FR7: قبل الحجز، تأكد إنه الموعد مش محجوز."""
        stmt = select(Appointment.appointment_id).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appt_date == day,
            Appointment.appt_time == at,
            Appointment.status.in_(SLOT_BLOCKING),
        )
        return self.session.scalars(stmt).first() is not None

    def set_status(self, appointment: Appointment, status: str) -> Appointment:
        """FR7: scheduled / completed / cancelled / no_show."""
        return self.update(appointment, status=status)

    def list_between(self, start: date, end: date) -> list[Appointment]:
        """FR9: المواعيد القادمة التي لم يُرسل لها تذكير بعد."""
        stmt = (
            select(Appointment)
            .where(
                Appointment.appt_date >= start,
                Appointment.appt_date <= end,
                Appointment.status == "scheduled",
                Appointment.reminder_sent.is_(False),
            )
            .order_by(Appointment.appt_date, Appointment.appt_time)
        )
        return list(self.session.scalars(stmt))


class PrescriptionRepository(BaseRepository[Prescription]):
    model = Prescription

    def list_for_patient(self, patient_id: int, *, only_active: bool = False) -> list[Prescription]:
        stmt = select(Prescription).where(Prescription.patient_id == patient_id)
        if only_active:
            stmt = stmt.where(Prescription.status == "active")
        return list(self.session.scalars(stmt.order_by(Prescription.issued_on.desc(), Prescription.rx_id.desc())))

    def active_inventory_items(self, patient_id: int) -> list[InventoryItem]:
        """الأدوية الفعالة للمريض كعناصر مخزون (generic_name / drug_class) لفحص التداخل (FR16)."""
        stmt = (select(InventoryItem)
                .join(Prescription, Prescription.inventory_id == InventoryItem.inventory_id)
                .where(Prescription.patient_id == patient_id, Prescription.status == "active",
                       Prescription.expires_on >= date.today()))
        return list(self.session.scalars(stmt).unique())

    # FR17: تذكيرات التجديد
    def chronic_due_for_renewal(self, on_or_before: date) -> list[Prescription]:
        stmt = (select(Prescription)
                .where(Prescription.is_chronic.is_(True), Prescription.status == "active",
                       Prescription.next_renewal.is_not(None), Prescription.next_renewal <= on_or_before)
                .order_by(Prescription.next_renewal))
        return list(self.session.scalars(stmt))


class InventoryRepository(BaseRepository[InventoryItem]):
    model = InventoryItem

    def get_by_drug_name(self, drug_name: str) -> InventoryItem | None:
        stmt = select(InventoryItem).where(func.lower(InventoryItem.drug_name) == drug_name.lower())
        return self.session.scalars(stmt).first()

    # FR15: أدوية وصل مخزونها لحد إعادة الطلب (نفس منطق v_low_stock)
    def list_low_stock(self) -> list[InventoryItem]:
        stmt = (select(InventoryItem)
                .where(InventoryItem.stock <= InventoryItem.reorder_threshold)
                .order_by(InventoryItem.stock))
        return list(self.session.scalars(stmt))

    def adjust_stock(self, item: InventoryItem, delta: int) -> InventoryItem:
        """delta سالب عند الصرف. بيرفض لو المخزون يصير بالسالب. الحركة تُسجَّل بالـ trigger."""
        new_stock = item.stock + delta
        if new_stock < 0:
            raise ValueError(f"Insufficient stock for {item.drug_name}: have {item.stock}, need {-delta}")
        return self.update(item, stock=new_stock)

    def movements(self, inventory_id: int, *, limit: int = 100) -> list[InventoryMovement]:
        stmt = (select(InventoryMovement).where(InventoryMovement.inventory_id == inventory_id)
                .order_by(InventoryMovement.moved_at.desc(), InventoryMovement.movement_id.desc())
                .limit(limit))
        return list(self.session.scalars(stmt))


class InteractionRuleRepository(BaseRepository[InteractionRule]):
    model = InteractionRule

    def find_between(self, existing: list[InventoryItem], new: InventoryItem) -> list[InteractionRule]:
        """FR16: قواعد التداخل بين دواء جديد وأدوية المريض الحالية.

        كل دواء بُمثَّل بمجموعة مصطلحات (الاسم التجاري + generic_name + drug_class) لأن القواعد
        ممكن تُكتب بإسم المادة الفعالة أو بالفئة (مثلاً Warfarin مع NSAID).
        """
        def terms(i: InventoryItem) -> set[str]:
            return {t.strip().lower() for t in (i.drug_name, i.generic_name, i.drug_class) if t}

        new_terms = terms(new)
        old_terms = [terms(i) for i in existing if i.inventory_id != new.inventory_id]
        hits = []
        for rule in self.list(limit=10_000):
            a, b = rule.substance_a.strip().lower(), rule.substance_b.strip().lower()
            if any((a in o and b in new_terms) or (b in o and a in new_terms) for o in old_terms):
                hits.append(rule)
        return hits


class MessageRepository(BaseRepository[Message]):
    model = Message

    def conversation(self, user_a: int, user_b: int, *, limit: int = 100) -> list[Message]:
        """FR20: المحادثة بين مستخدمين، من الأقدم للأحدث."""
        stmt = (
            select(Message)
            .where(
                or_(
                    (Message.from_user_id == user_a) & (Message.to_user_id == user_b),
                    (Message.from_user_id == user_b) & (Message.to_user_id == user_a),
                )
            )
            .order_by(Message.sent_at.desc())
            .limit(limit)
        )
        return list(reversed(list(self.session.scalars(stmt))))

    def inbox(self, user_id: int, *, limit: int = 50) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.to_user_id == user_id)
            .order_by(Message.sent_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def unread_count(self, user_id: int) -> int:
        from sqlalchemy import func

        stmt = select(func.count()).select_from(Message).where(
            Message.to_user_id == user_id, Message.read_at.is_(None))
        return self.session.scalar(stmt) or 0

    def mark_read(self, user_id: int, from_user_id: int) -> int:
        stmt = (update(Message)
                .where(Message.to_user_id == user_id, Message.from_user_id == from_user_id,
                       Message.read_at.is_(None))
                .values(read_at=datetime.now(timezone.utc)))
        return cast("CursorResult[Any]", self.session.execute(stmt)).rowcount or 0


class NotificationRepository(BaseRepository[Notification]):
    model = Notification

    def list_for_user(self, user_id: int, *, limit: int = 50) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def mark_all_read(self, user_id: int) -> int:
        stmt = (update(Notification)
                .where(Notification.user_id == user_id, Notification.is_read.is_(False))
                .values(is_read=True))
        return cast("CursorResult[Any]", self.session.execute(stmt)).rowcount or 0

    def delete_for_user(self, user_id: int) -> int:
        result = self.session.execute(delete(Notification).where(Notification.user_id == user_id))
        return cast("CursorResult[Any]", result).rowcount or 0


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    def append(self, *, user_id: int | None, role: str | None, action: str,
               resource: str = "-") -> AuditLog:
        entry = AuditLog(user_id=user_id, role=role, action=action, resource=resource)
        self.session.add(entry)
        self.session.flush()
        return entry

    def verify_chain(self) -> int | None:
        """None = السلسلة سليمة، غير هيك أول audit_id مكسور."""
        return self.session.execute(text("SELECT verify_audit_chain()")).scalar()

    def list_recent(self, *, limit: int = 100) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.audit_id.desc()).limit(limit)
        return list(self.session.scalars(stmt))

    def list_for_user(self, user_id: int, *, limit: int = 100) -> list[AuditLog]:
        stmt = (select(AuditLog).where(AuditLog.user_id == user_id)
                .order_by(AuditLog.audit_id.desc()).limit(limit))
        return list(self.session.scalars(stmt))
