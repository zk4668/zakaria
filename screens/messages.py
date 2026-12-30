"""شاشة جدول messages"""
import db
from rules import notify, session
from widgets import Field, TablePage, options
from screens.common import EVERYONE


class MessagesPage(TablePage):
    table, title, key = "messages", "Messages", "message_id"
    view = add = EVERYONE

    def query(self):
        me = session["user_id"]
        return ("SELECT m.message_id, m.from_user_id, m.to_user_id, f.full_name AS sender, t.full_name AS receiver, m.body, "
                "m.sent_at, m.read_at FROM messages m JOIN users f ON f.user_id = m.from_user_id "
                "JOIN users t ON t.user_id = m.to_user_id WHERE %s IN (m.from_user_id, m.to_user_id) ORDER BY m.sent_at DESC", (me,))

    def fields(self, row):
        # المريض يراسل الأطباء والممرضين فقط
        roles = ["doctor", "nurse"] if session["role"] == "patient" else [
            "patient", "doctor", "nurse", "pharmacist", "admin", "lab", "registration"]
        people = options("SELECT user_id, full_name || ' (' || role || ')' FROM users WHERE role = ANY(%s) "
                         "AND user_id <> %s AND status = 'active' ORDER BY full_name", (roles, session["user_id"]))
        return [Field("to_user_id", "To", choices=people, required=True, default=row["from_user_id"] if row else None),
                Field("body", "Message", "multiline", required=True)]

    def save(self, data, row):
        data["from_user_id"] = session["user_id"]
        db.insert("messages", data)
        notify(data["to_user_id"], "message", f"New message from {session['full_name']}")

    def reload(self):
        super().reload()
        db.run("UPDATE messages SET read_at = now() WHERE to_user_id = %s AND read_at IS NULL", (session["user_id"],))
