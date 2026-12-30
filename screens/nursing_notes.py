"""شاشة جدول nursing_notes"""
import db
from rules import audit, session
from widgets import Field, TablePage
from screens.common import patient_field


class NursingNotesPage(TablePage):
    table, title, key = "nursing_notes", "Nursing notes", "note_id"
    view = ("doctor", "nurse", "admin")
    add = ("nurse",)

    def query(self):
        return ("SELECT n.note_id, n.created_at, p.full_name AS patient, u.full_name AS nurse, n.note_text "
                "FROM nursing_notes n JOIN patients p USING (patient_id) JOIN users u ON u.user_id = n.nurse_id "
                "ORDER BY n.created_at DESC", ())

    def fields(self, row):
        return [patient_field(), Field("note_text", "Note", "multiline", required=True)]

    def save(self, data, row):
        data["nurse_id"] = session["user_id"]
        audit("ADD_NURSING_NOTE", f"nursing_note:{db.insert('nursing_notes', data, 'note_id')}")
