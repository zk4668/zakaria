"""شاشة جدول allergies"""
import db
from rules import audit
from widgets import Field, TablePage
from screens.common import mine, patient_field


class AllergiesPage(TablePage):
    table, title, key = "allergies", "Allergies", "allergy_id"
    view = ("patient", "doctor", "nurse", "pharmacist", "admin")
    add = ("doctor", "nurse", "pharmacist")
    remove = ("doctor",)

    def query(self):
        where, params = mine("a")
        return (f"SELECT a.allergy_id, p.full_name AS patient, a.substance FROM allergies a "
                f"JOIN patients p USING (patient_id) {where} ORDER BY p.full_name", params)

    def fields(self, row):
        return [patient_field(), Field("substance", "Substance", required=True)]

    def save(self, data, row):
        audit("ADD_ALLERGY", f"allergy:{db.insert('allergies', data, 'allergy_id')}")
