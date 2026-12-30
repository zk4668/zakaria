"""شاشة جدول lab_results"""
from widgets import TablePage
from screens.common import mine


class LabResultsPage(TablePage):
    table, title, key = "lab_results", "Lab results", "lab_id"
    view = ("patient", "doctor", "nurse", "lab", "admin")

    def query(self):
        where, params = mine("l")
        return (f"SELECT l.lab_id, p.full_name AS patient, l.lab_type, l.value, l.ref_range, l.flag, l.result_date "
                f"FROM lab_results l JOIN patients p USING (patient_id) {where} ORDER BY l.lab_id DESC", params)
