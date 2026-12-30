"""شاشة جدول appointments"""
from datetime import date, datetime, time, timedelta

import db
from rules import audit, notify, patient_user, session
from widgets import Field, TablePage, confirm
from screens.common import doctor_field, mine, patient_field


def free_slots(values) -> list:
    """الأوقات الفاضية: 9:00 - 17:00 كل نص ساعة، والجمعة والسبت عطلة."""
    try:
        day = date.fromisoformat(values["appt_date"])
    except ValueError:
        return []
    if day < date.today() or day.weekday() in (4, 5):
        return []
    taken = {r["appt_time"] for r in db.rows(
        "SELECT appt_time FROM appointments WHERE doctor_id = %s AND appt_date = %s AND status IN ('scheduled','completed')",
        (values["doctor_id"], day))}
    slot, out = datetime.combine(day, time(9)), []
    while slot.time() < time(17):
        if slot.time() not in taken and slot > datetime.now():
            out.append((slot.time(), slot.strftime("%H:%M")))
        slot += timedelta(minutes=30)
    return out


class AppointmentsPage(TablePage):
    table, title, key = "appointments", "Appointments", "appointment_id"
    view = add = ("patient", "doctor", "nurse", "registration", "admin")

    def query(self):
        where, params = mine("a")
        if session["role"] == "doctor":
            where, params = "WHERE a.doctor_id = %s", (session["user_id"],)
        return (f"SELECT a.appointment_id, a.patient_id, a.appt_date, a.appt_time, p.full_name AS patient, "
                f"d.full_name AS doctor, a.reason, a.status FROM appointments a JOIN patients p USING (patient_id) "
                f"JOIN users d ON d.user_id = a.doctor_id {where} ORDER BY a.appt_date DESC, a.appt_time", params)

    def fields(self, row):
        who = [] if session["role"] == "patient" else [patient_field()]
        return who + [doctor_field(), Field("appt_date", "Date (closed Fri & Sat)", "date", required=True),
                      Field("appt_time", "Free time", choices=free_slots, required=True), Field("reason", "Reason")]

    def save(self, data, row):
        data.setdefault("patient_id", session["patient_id"])
        data["specialty"] = db.value("SELECT specialty FROM users WHERE user_id = %s", (data["doctor_id"],))
        audit("BOOK_APPOINTMENT", f"appointment:{db.insert('appointments', data, 'appointment_id')}")
        notify(patient_user(data["patient_id"]), "appointment", f"Appointment on {data['appt_date']} at {data['appt_time']:%H:%M}")

    def actions(self):
        out = []
        if self.allowed(self.add):
            out.append(("Cancel appointment", lambda r: self.set_status(r, "cancelled")))
        if self.allowed(("doctor", "nurse")):
            out += [("Completed", lambda r: self.set_status(r, "completed")), ("No show", lambda r: self.set_status(r, "no_show"))]
        return out

    def set_status(self, row, status):
        if row["status"] != "scheduled":
            raise ValueError("Only scheduled appointments can be changed")
        if status == "cancelled" and not confirm(self, "Cancel this appointment?"):
            return
        with db.transaction():
            db.update("appointments", "appointment_id", row["appointment_id"], {"status": status})
            audit(f"APPOINTMENT_{status.upper()}", f"appointment:{row['appointment_id']}")
