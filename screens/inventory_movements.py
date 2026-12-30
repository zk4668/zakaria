"""شاشة جدول inventory_movements (بتنكتب تلقائياً من trigger)"""
from widgets import TablePage


class InventoryMovementsPage(TablePage):
    table, title, key = "inventory_movements", "Stock history", "movement_id"
    view = ("pharmacist", "admin")

    def query(self):
        return ("SELECT m.movement_id, i.drug_name, m.delta AS change, m.stock_after, m.moved_at "
                "FROM inventory_movements m JOIN inventory i USING (inventory_id) ORDER BY m.movement_id DESC", ())
