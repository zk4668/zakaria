"""شاشة جدول lab_requests"""
import db
from rules import audit, lab_flag, notify, patient_user, recalc_risk, session
from widgets import Field, FormDialog, TablePage
from screens.common import patient_field, pick


class LabRequestsPage(TablePage):
    table, title, key = "lab_requests", "Lab requests", "request_id"
    view = ("doctor", "nurse", "lab", "admin")
    add = ("doctor",)

    def query(self):
        return ("SELECT r.request_id, r.patient_id, r.doctor_id, p.full_name AS patient, r.test_type, d.full_name AS doctor, "
                "r.priority, r.status, r.created_at FROM lab_requests r JOIN patients p USING (patient_id) "
                "JOIN users d ON d.user_id = r.doctor_id ORDER BY r.request_id DESC", ())

    def fields(self, row):
        return [patient_field(), Field("test_type", "Test", required=True), Field("priority", "Priority", choices=pick("routine", "urgent"))]

    def save(self, data, row):
        data["doctor_id"] = session["user_id"]
        audit("REQUEST_LAB", f"lab_request:{db.insert('lab_requests', data, 'request_id')}")

    def actions(self):
        if self.allowed(("lab",)):
            return [("Sample collected", lambda r: self.set_status(r, "collected")), ("Enter result", self.result)]
        if self.allowed(("doctor",)):
            return [("Cancel request", lambda r: self.set_status(r, "cancelled"))]
        return []

    def set_status(self, row, status):
        if row["status"] in ("completed", "cancelled"):
            raise ValueError("This request is already closed")
        with db.transaction():
            db.update("lab_requests", "request_id", row["request_id"], {"status": status})
            audit(f"LAB_{status.upper()}", f"lab_request:{row['request_id']}")

    def result(self, row):
        if row["status"] in ("completed", "cancelled"):
            raise ValueError("This request is already closed")

        def save(data):
            data.update(patient_id=row["patient_id"], ordered_by=row["doctor_id"], lab_type=row["test_type"],
                        flag=lab_flag(data["value_num"], data["ref_range"]))
            lab = db.insert("lab_results", data, "lab_id")
            db.update("lab_requests", "request_id", row["request_id"], {"status": "completed", "lab_id": lab})
            recalc_risk(row["patient_id"])
            notify(row["doctor_id"], "lab", f"Result ready: {row['test_type']} - {row['patient']}")
            notify(patient_user(row["patient_id"]), "lab", f"Your {row['test_type']} result is ready")
            audit("ADD_LAB_RESULT", f"lab:{lab}")

        FormDialog(self, "Lab result: " + row["test_type"], [
            Field("value", "Result (as printed)", required=True), Field("value_num", "Numeric value", "float"),
            Field("ref_range", "Reference range (<130 or 13.5-17.5)")], save).exec()
