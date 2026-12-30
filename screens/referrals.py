"""شاشة جدول referrals"""
import db
from rules import audit, session
from widgets import Field, TablePage, options
from screens.common import patient_field, pick


class ReferralsPage(TablePage):
    table, title, key = "referrals", "Referrals", "referral_id"
    view = ("doctor", "admin")
    add = ("doctor",)

    def query(self):
        return ("SELECT r.referral_id, r.created_at, p.full_name AS patient, d.full_name AS from_doctor, r.specialty, "
                "r.reason, r.priority FROM referrals r JOIN patients p USING (patient_id) "
                "JOIN users d ON d.user_id = r.doctor_id ORDER BY r.referral_id DESC", ())

    def fields(self, row):
        specialties = options("SELECT DISTINCT specialty, specialty AS label FROM users WHERE role = 'doctor' ORDER BY 1")
        return [patient_field(), Field("specialty", "Specialty", choices=specialties, required=True),
                Field("priority", "Priority", choices=pick("routine", "urgent")), Field("reason", "Reason", "multiline", required=True)]

    def save(self, data, row):
        data["doctor_id"] = session["user_id"]
        audit("REFERRAL", f"referral:{db.insert('referrals', data, 'referral_id')}")
