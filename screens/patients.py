"""شاشة جدول patients"""
import db
from rules import audit, check_new_password, session
from widgets import Field, TablePage, options
from screens.common import EVERYONE, mine, pick


class PatientsPage(TablePage):
    table, title, key = "patients", "Patients", "patient_id"
    view = EVERYONE
    add = ("registration", "admin", "nurse", "doctor")
    edit = ("registration", "admin", "doctor")

    def query(self):
        where, params = mine("p")
        private = "" if session["role"] in ("lab", "registration") else "p.risk_score, p.care_plan, "
        return (f"SELECT p.patient_id, p.full_name, p.national_number, p.date_of_birth, p.sex, p.phone, {private}"
                "d.full_name AS doctor, p.insurance_status, p.insurance_provider, p.policy_no "
                f"FROM patients p LEFT JOIN users d ON d.user_id = p.primary_doctor_id {where} ORDER BY p.patient_id", params)

    def fields(self, row):
        r = db.one("SELECT * FROM patients WHERE patient_id = %s", (row["patient_id"],)) if row else {}
        out = [] if row else [Field("national_number", "National number (10 digits)", required=True),
                              Field("date_of_birth", "Date of birth", "date", required=True),
                              Field("sex", "Sex", choices=pick("male", "female"))]
        doctors = [(None, "None")] + options("SELECT user_id, full_name FROM users WHERE role = 'doctor' ORDER BY full_name")
        out += [Field("full_name", "Full name", required=True, default=r.get("full_name")),
                Field("phone", "Phone (+9627...)", default=r.get("phone")),
                Field("primary_doctor_id", "Primary doctor", choices=doctors, default=r.get("primary_doctor_id")),
                Field("insurance_status", "Insurance status", choices=pick("none", "active", "expired"), default=r.get("insurance_status")),
                Field("insurance_provider", "Insurance provider", default=r.get("insurance_provider")),
                Field("policy_no", "Policy number", default=r.get("policy_no"))]
        if session["role"] == "doctor":
            out.append(Field("care_plan", "Care plan", "multiline", default=r.get("care_plan")))
        if not row:
            out += [Field("login_id", "Portal username (optional)"), Field("password", "Portal password", "password")]
        return out

    def save(self, data, row):
        if row:
            db.update("patients", "patient_id", row["patient_id"], data)
            audit("UPDATE_PATIENT", f"patient:{row['patient_id']}")
            return
        login, password = data.pop("login_id"), data.pop("password")
        if login:
            data["user_id"] = db.insert("users", {"login_id": login, "password_hash": check_new_password(password or ""),
                                                  "full_name": data["full_name"], "role": "patient"}, "user_id")
        audit("CREATE_PATIENT", f"patient:{db.insert('patients', data, 'patient_id')}")
