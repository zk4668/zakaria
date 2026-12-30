"""شاشة جدول vitals"""
import db
from rules import audit, recalc_risk, session, vital_flag
from widgets import Field, TablePage
from screens.common import mine, patient_field


class VitalsPage(TablePage):
    table, title, key = "vitals", "Vital signs", "vital_id"
    view = ("patient", "doctor", "nurse", "pharmacist", "admin")
    add = ("doctor", "nurse")

    def query(self):
        where, params = mine("v")
        return (f"SELECT v.vital_id, p.full_name AS patient, v.blood_pressure, v.heart_rate, v.temp_c, v.spo2, v.flag, "
                f"v.recorded_at FROM vitals v JOIN patients p USING (patient_id) {where} ORDER BY v.recorded_at DESC", params)

    def fields(self, row):
        return [patient_field(), Field("blood_pressure", "Blood pressure (120/80)"), Field("heart_rate", "Heart rate", "int"),
                Field("temp_c", "Temperature C", "float"), Field("spo2", "SpO2 %", "int")]

    def save(self, data, row):
        data["flag"] = vital_flag(data["blood_pressure"], data["heart_rate"], data["temp_c"], data["spo2"])
        data["recorded_by"] = session["user_id"]
        audit("ADD_VITALS", f"vital:{db.insert('vitals', data, 'vital_id')}")
        recalc_risk(data["patient_id"])
