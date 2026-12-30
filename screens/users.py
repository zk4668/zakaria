"""شاشة جدول users"""
import db
from rules import audit, check_new_password, session
from widgets import Field, FormDialog, TablePage
from screens.common import pick

ROLES = ("doctor", "nurse", "pharmacist", "lab", "registration", "admin")


class UsersPage(TablePage):
    table, title, key = "users", "Users", "user_id"
    view = add = edit = ("admin",)

    def query(self):
        return ("SELECT user_id, login_id, full_name, role, specialty, status, locked_until FROM users ORDER BY user_id", ())

    def fields(self, row):
        r = row or {}
        out = [Field("full_name", "Full name", required=True, default=r.get("full_name"))]
        if row:
            out.append(Field("status", "Status", choices=pick("active", "inactive", "suspended"), default=r["status"]))
        else:
            out += [Field("login_id", "Login", required=True), Field("password", "Password (8+)", "password", required=True),
                    Field("role", "Role", choices=pick(*ROLES)), Field("specialty", "Specialty (doctors only)")]
        return out

    def save(self, data, row):
        if row:
            if row["user_id"] == session["user_id"] and data["status"] != "active":
                raise ValueError("You cannot suspend your own account")
            db.update("users", "user_id", row["user_id"], {**data, "failed_logins": 0, "locked_until": None})
            audit("UPDATE_USER", f"user:{row['user_id']}")
            return
        data["password_hash"] = check_new_password(data.pop("password"))
        if data["role"] != "doctor":
            data["specialty"] = None
        audit("CREATE_USER", f"user:{db.insert('users', data, 'user_id')}")

    def actions(self):
        return [("Reset password", self.reset)]

    def reset(self, row):
        def save(data):
            db.update("users", "user_id", row["user_id"],
                      {"password_hash": check_new_password(data["password"]), "failed_logins": 0, "locked_until": None})
            audit("RESET_PASSWORD", f"user:{row['user_id']}")
        FormDialog(self, "Reset password", [Field("password", "New password (8+)", "password", required=True)], save).exec()
