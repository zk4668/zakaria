"""شاشة جدول inventory"""
import db
from rules import audit
from widgets import Field, FormDialog, TablePage


class InventoryPage(TablePage):
    table, title, key = "inventory", "Inventory", "inventory_id"
    view = ("doctor", "pharmacist", "admin")
    add = edit = ("pharmacist", "admin")

    def query(self):
        return ("SELECT inventory_id, drug_name, generic_name, drug_class, stock, reorder_threshold, unit, "
                "stock <= reorder_threshold AS low_stock FROM inventory ORDER BY drug_name", ())

    def fields(self, row):
        r = row or {}
        out = [Field("drug_name", "Name and strength", required=True, default=r.get("drug_name")),
               Field("generic_name", "Generic name", default=r.get("generic_name")),
               Field("drug_class", "Class", default=r.get("drug_class")),
               Field("unit", "Unit", required=True, default=r.get("unit", "tablet")),
               Field("reorder_threshold", "Reorder at", "int", required=True, default=r.get("reorder_threshold", 10))]
        return out if row else out + [Field("stock", "Stock", "int", required=True, default=0)]

    def save(self, data, row):
        if row:
            db.update("inventory", "inventory_id", row["inventory_id"], data)
            audit("UPDATE_DRUG", f"inventory:{row['inventory_id']}")
        else:
            audit("ADD_DRUG", f"inventory:{db.insert('inventory', data, 'inventory_id')}")

    def actions(self):
        return [("Restock", self.restock)] if self.allowed(self.add) else []

    def restock(self, row):
        def save(data):
            if data["quantity"] <= 0:
                raise ValueError("Quantity must be more than 0")
            db.run("UPDATE inventory SET stock = stock + %s WHERE inventory_id = %s", (data["quantity"], row["inventory_id"]))
            audit("RESTOCK", f"inventory:{row['inventory_id']}")
        FormDialog(self, "Restock " + row["drug_name"], [Field("quantity", "Quantity received", "int", required=True)], save).exec()
