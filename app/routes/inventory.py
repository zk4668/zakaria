"""مخزون الأدوية."""
from __future__ import annotations

from fastapi import Depends, HTTPException
from sqlalchemy import func, select
from typing import Annotated

from app.constants import Role, STAFF
from app.core import Db, app
from app.deps import audit, require, rows, ser
from app.models import InventoryItem, User
from app.repositories import InventoryRepository
from app.schemas import InventoryCreate, RestockBody


# ============================================================== Inventory
@app.get("/inventory", tags=["inventory"])
def list_inventory(user: Annotated[User, Depends(require(*STAFF))], db: Db, q: str | None = None):
    stmt = select(InventoryItem).order_by(InventoryItem.drug_name)
    if q:
        stmt = stmt.where(func.lower(InventoryItem.drug_name).like(f"%{q.lower()}%"))
    return [ser(i) for i in db.scalars(stmt)]


@app.get("/inventory/low-stock", tags=["inventory"])
def low_stock(user: Annotated[User, Depends(require(Role.PHARMACIST, Role.ADMIN))], db: Db):
    return rows(db, "SELECT * FROM v_low_stock")


@app.post("/inventory", tags=["inventory"], status_code=201)
def add_inventory(body: InventoryCreate, user: Annotated[User, Depends(require(Role.PHARMACIST, Role.ADMIN))], db: Db):
    item = InventoryRepository(db).create(**body.model_dump())
    audit(db, user, "ADD_INVENTORY", f"inventory:{item.inventory_id}")
    db.commit()
    return ser(item)


@app.post("/inventory/{inventory_id}/restock", tags=["inventory"])
def restock(inventory_id: int, body: RestockBody,
            user: Annotated[User, Depends(require(Role.PHARMACIST, Role.ADMIN))], db: Db):
    item = db.get(InventoryItem, inventory_id, with_for_update=True)
    if not item:
        raise HTTPException(404, "Drug not found")
    InventoryRepository(db).adjust_stock(item, body.quantity)
    audit(db, user, "RESTOCK", f"inventory:{inventory_id}")
    db.commit()
    return ser(item)


@app.get("/inventory/{inventory_id}/movements", tags=["inventory"])
def movements(inventory_id: int, user: Annotated[User, Depends(require(Role.PHARMACIST, Role.ADMIN))], db: Db):
    return [ser(m) for m in InventoryRepository(db).movements(inventory_id)]
