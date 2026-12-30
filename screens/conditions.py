"""شاشة جدول conditions"""
import db
from rules import audit, recalc_risk
from widgets import Field, TablePage
from screens.common import mine, patient_field


class ConditionsPage(TablePage):
    table, title, key = "conditions", "Conditions", "condition_id"
    view = ("patient", "doctor", "nurse", "pharmacist", "admin")
    add = remove = ("doctor",)

    def query(self):
        where, params = mine("c")
        return (f"SELECT c.condition_id, c.patient_id, p.full_name AS patient, c.name FROM conditions c "
                f"JOIN patients p USING (patient_id) {where} ORDER BY p.full_name", params)

    def fields(self, row):
        return [patient_field(), Field("name", "Condition", required=True)]

    def save(self, data, row):
        audit("ADD_CONDITION", f"condition:{db.insert('conditions', data, 'condition_id')}")
        recalc_risk(data["patient_id"])

    def delete_row(self, row):
        super().delete_row(row)
        recalc_risk(row["patient_id"])
