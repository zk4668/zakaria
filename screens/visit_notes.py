"""شاشة جدول visit_notes"""
from datetime import date

import db
from rules import audit, session
from widgets import Field, TablePage
from screens.common import mine, patient_field


class VisitNotesPage(TablePage):
    table, title, key = "visit_notes", "Visit notes", "note_id"
    view = ("patient", "doctor", "nurse", "admin")
    add = ("doctor",)

    def query(self):
        where, params = mine("n")
        return (f"SELECT n.note_id, n.visit_date, p.full_name AS patient, d.full_name AS doctor, n.note_text "
                f"FROM visit_notes n JOIN patients p USING (patient_id) JOIN users d ON d.user_id = n.doctor_id "
                f"{where} ORDER BY n.visit_date DESC", params)

    def fields(self, row):
        return [patient_field(), Field("note_text", "Note", "multiline", required=True)]

    def save(self, data, row):
        data.update(doctor_id=session["user_id"], visit_date=date.today())
        audit("ADD_VISIT_NOTE", f"note:{db.insert('visit_notes', data, 'note_id')}")
