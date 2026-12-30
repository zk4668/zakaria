"""قواعد المشروع: كلمة السر، الدخول، سجل التدقيق، التصنيف."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

import db

session: dict = {}   # المستخدم الحالي


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        expected = base64.b64decode(digest)
        dk = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(dk, expected)
    except ValueError:
        return False


def check_new_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")
    return hash_password(password)


def audit(action: str, resource: str, user: dict | None = None) -> None:
    user = user or session
    db.insert("audit_log", {"user_id": user["user_id"], "role": user["role"], "action": action,
                            "resource": resource, "prev_hash": "", "hash": ""})


def login(login_id: str, password: str) -> None:
    user = db.one("SELECT * FROM users WHERE login_id = %s", (login_id.strip(),))
    if not user:
        raise ValueError("Invalid login or password")
    now = datetime.now(timezone.utc)
    if user["locked_until"] and user["locked_until"] > now:
        raise ValueError("Account is locked. Try again in 15 minutes.")
    if not verify_password(password, user["password_hash"]):
        failed = user["failed_logins"] + 1
        lock = now + timedelta(minutes=15) if failed >= 5 else None
        db.update("users", "user_id", user["user_id"], {"failed_logins": 0 if lock else failed, "locked_until": lock})
        audit("LOGIN_FAILED", f"user:{user['user_id']}", user)
        raise ValueError("Invalid login or password")
    if user["status"] != "active":
        raise ValueError(f"Account is {user['status']}")
    db.update("users", "user_id", user["user_id"], {"failed_logins": 0, "locked_until": None})
    session.clear()
    session.update(user)
    session["patient_id"] = db.value("SELECT patient_id FROM patients WHERE user_id = %s", (user["user_id"],))
    audit("LOGIN", f"user:{user['user_id']}")


def notify(user_id, kind: str, text: str) -> None:
    if user_id:
        db.insert("notifications", {"user_id": user_id, "type": kind, "text": text[:255]})


def patient_user(patient_id):
    return db.value("SELECT user_id FROM patients WHERE patient_id = %s", (patient_id,))


def recalc_risk(patient_id) -> None:
    db.run("UPDATE patients SET risk_score = patient_risk_score(%s) WHERE patient_id = %s", (patient_id, patient_id))


def vital_flag(bp, hr, temp, spo2) -> str:
    sys_ = dia = None
    if bp:
        if not re.fullmatch(r"\d{2,3}/\d{2,3}", bp):
            raise ValueError("Blood pressure must look like 120/80")
        sys_, dia = map(int, bp.split("/"))

    def out(v, low, high):
        return v is not None and (v < low or v > high)

    if out(sys_, 80, 179) or out(dia, 0, 119) or out(hr, 41, 129) or out(spo2, 90, 100) or (temp is not None and (temp >= 39.5 or temp <= 35)):
        return "critical"
    if out(sys_, 90, 139) or out(dia, 60, 89) or out(hr, 50, 100) or out(spo2, 95, 100) or (temp is not None and (temp >= 38 or temp < 36)):
        return "abnormal"
    return "normal"


def lab_flag(number, ref_range) -> str:
    if number is None or not ref_range:
        return "normal"
    rng = ref_range.replace(" ", "")
    if m := re.fullmatch(r"<=?([0-9.]+)", rng):
        high = float(m[1])
        return "critical" if number > high * 2 else "high" if number > high else "normal"
    if m := re.fullmatch(r">=?([0-9.]+)", rng):
        low = float(m[1])
        return "critical" if number < low * 0.5 else "low" if number < low else "normal"
    if m := re.fullmatch(r"([0-9.]+)-([0-9.]+)", rng):
        low, high = float(m[1]), float(m[2])
        if number > high * 1.5 or number < low * 0.5:
            return "critical"
        return "high" if number > high else "low" if number < low else "normal"
    return "normal"
