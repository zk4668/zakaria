"""الوصفات والصرف."""
from __future__ import annotations

from datetime import date, timedelta
from fastapi import Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Annotated

from app.constants import InteractionSeverity, Role, STAFF
from app.core import Db, app
from app.deps import CurrentUser, audit, must_get, notify, patient_for, recalc_risk, require, ser
from app.models import InventoryItem, Patient, Prescription, User
from app.repositories import AllergyRepository, InteractionRuleRepository, InventoryRepository, PrescriptionRepository
from app.schemas import RenewBody, RxCheck, RxCreate


# ============================================================== Prescriptions
def screen_prescription(db: Session, patient_id: int, item: InventoryItem) -> dict:
    """FR16: فحص الحساسية والتداخلات والتكرار لدواء جديد."""
    terms = {t.strip().lower() for t in (item.drug_name, item.generic_name, item.drug_class) if t}
    allergy_hits = [s for s in AllergyRepository(db).substances_for_patient(patient_id)
                    if s.strip().lower() in terms]
    existing = PrescriptionRepository(db).active_inventory_items(patient_id)
    rules = InteractionRuleRepository(db).find_between(existing, item)
    interactions = [ser(r) for r in rules]
    blocking = bool(allergy_hits) or any(r.severity in InteractionSeverity.BLOCKING for r in rules)
    return {"allergy_conflicts": allergy_hits, "interactions": interactions,
            "duplicate_therapy": any(i.inventory_id == item.inventory_id for i in existing),
            "requires_override": blocking}


@app.post("/prescriptions/check", tags=["prescriptions"])
def check_prescription(body: RxCheck, user: Annotated[User, Depends(require(Role.DOCTOR, Role.PHARMACIST))], db: Db):
    item = db.get(InventoryItem, body.inventory_id)
    if not item:
        raise HTTPException(404, "Drug not found in inventory")
    patient_for(db, user, body.patient_id)
    return screen_prescription(db, body.patient_id, item)


@app.get("/patients/{patient_id}/prescriptions", tags=["prescriptions"])
def get_prescriptions(patient_id: int, user: CurrentUser, db: Db, only_active: bool = False):
    patient_for(db, user, patient_id)
    return [ser(r) for r in PrescriptionRepository(db).list_for_patient(patient_id, only_active=only_active)]


@app.post("/prescriptions", tags=["prescriptions"], status_code=201)
def create_prescription(body: RxCreate, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    patient_for(db, user, body.patient_id)
    item = db.get(InventoryItem, body.inventory_id)
    if not item:
        raise HTTPException(404, "Drug not found in inventory")
    screening = screen_prescription(db, body.patient_id, item)
    if screening["requires_override"] and not (body.override_reason and body.override_reason.strip()):
        raise HTTPException(409, detail={"message": "Allergy or major interaction found: override_reason is required",
                                         "screening": screening})
    today = date.today()
    rx = PrescriptionRepository(db).create(
        patient_id=body.patient_id, doctor_id=user.user_id, inventory_id=item.inventory_id,
        medication=item.drug_name, dosage=body.dosage, quantity=body.quantity, issued_on=today,
        expires_on=today + timedelta(days=body.days_valid), is_chronic=body.is_chronic,
        refill_days=body.refill_days, pharmacy=body.pharmacy,
        override_reason=body.override_reason if screening["requires_override"] else None)
    p = must_get(db, Patient, body.patient_id)
    notify(db, p.user_id, "prescription", f"New prescription: {item.drug_name}")
    recalc_risk(db, body.patient_id)
    audit(db, user, "CREATE_RX" + ("_OVERRIDE" if screening["requires_override"] else ""), f"rx:{rx.rx_id}")
    db.commit()
    return {**ser(rx), "screening": screening}


def _get_rx(db: Session, rx_id: int, lock: bool = False) -> Prescription:
    rx = db.get(Prescription, rx_id, with_for_update=lock)
    if not rx:
        raise HTTPException(404, "Prescription not found")
    return rx


@app.post("/prescriptions/{rx_id}/dispense", tags=["prescriptions"], summary="صرف الدواء (يخصم من المخزون)")
def dispense(rx_id: int, user: Annotated[User, Depends(require(Role.PHARMACIST))], db: Db):
    rx = _get_rx(db, rx_id, lock=True)
    today = date.today()
    if rx.status != "active" or rx.expires_on < today:
        raise HTTPException(409, "Prescription is not active or has expired")
    if rx.next_renewal and rx.next_renewal > today + timedelta(days=7):
        raise HTTPException(409, f"Not due for refill until {rx.next_renewal}")
    item = must_get(db, InventoryItem, rx.inventory_id, lock=True)
    try:
        InventoryRepository(db).adjust_stock(item, -rx.quantity)
    except ValueError as e:
        raise HTTPException(409, str(e))
    rx.last_dispensed_on, rx.dispensed_by = today, user.user_id
    if rx.is_chronic:
        rx.next_renewal = today + timedelta(days=rx.refill_days)
    else:
        rx.status = "dispensed"
    if item.stock <= item.reorder_threshold:
        for u in db.scalars(select(User).where(User.role.in_((Role.PHARMACIST, Role.ADMIN)), User.status == "active")):
            notify(db, u.user_id, "inventory", f"Low stock: {item.drug_name} ({item.stock} {item.unit})")
    p = must_get(db, Patient, rx.patient_id)
    notify(db, p.user_id, "prescription", f"{rx.medication} has been dispensed")
    recalc_risk(db, rx.patient_id)
    audit(db, user, "DISPENSE_RX", f"rx:{rx_id}")
    db.commit()
    return {**ser(rx), "stock_after": item.stock}


@app.post("/prescriptions/{rx_id}/renew", tags=["prescriptions"], summary="تجديد وصفة مزمنة (FR18)")
def renew(rx_id: int, body: RenewBody, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    rx = _get_rx(db, rx_id, lock=True)
    if not rx.is_chronic or rx.status == "cancelled":
        raise HTTPException(409, "Only chronic, non-cancelled prescriptions can be renewed")
    rx.expires_on = max(rx.expires_on, date.today()) + timedelta(days=body.days)
    rx.status = "active"
    p = must_get(db, Patient, rx.patient_id)
    notify(db, p.user_id, "refill", f"{rx.medication} was renewed until {rx.expires_on}")
    recalc_risk(db, rx.patient_id)
    audit(db, user, "RENEW_RX", f"rx:{rx_id}")
    db.commit()
    return ser(rx)


@app.post("/prescriptions/{rx_id}/cancel", tags=["prescriptions"])
def cancel_rx(rx_id: int, user: Annotated[User, Depends(require(Role.DOCTOR))], db: Db):
    rx = _get_rx(db, rx_id)
    if rx.status != "active":
        raise HTTPException(409, "Only active prescriptions can be cancelled")
    rx.status = "cancelled"
    recalc_risk(db, rx.patient_id)
    audit(db, user, "CANCEL_RX", f"rx:{rx_id}")
    db.commit()
    return ser(rx)


@app.get("/prescriptions/due-for-renewal", tags=["prescriptions"], summary="وصفات مزمنة تحتاج تجديد (FR17)")
def due_renewals(user: Annotated[User, Depends(require(*STAFF))], db: Db, days: int = Query(7, ge=0, le=90)):
    return [ser(r) for r in PrescriptionRepository(db).chronic_due_for_renewal(date.today() + timedelta(days=days))]
