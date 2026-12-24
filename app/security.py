"""كلمات السر والتوكن."""
from __future__ import annotations

import base64
import hashlib
import hmac
import jwt
import os
import secrets
import warnings
from datetime import datetime, timedelta, timezone

from app.models import User


# ============================================================== إعدادات
SECRET: str = os.getenv("HAKEEM_SECRET") or ""


if not SECRET:
    SECRET = secrets.token_urlsafe(48)
    warnings.warn("HAKEEM_SECRET غير مضبوط: تم توليد مفتاح مؤقت (التوكنات تنتهي عند إعادة التشغيل).")


TOKEN_HOURS = int(os.getenv("HAKEEM_TOKEN_HOURS", "8"))


MAX_FAILED_LOGINS = 5


LOCK_MINUTES = 15


# ============================================================== كلمات السر (نفس صيغة الـ seed)
def hash_password(password: str) -> str:
    n, r, p = 16384, 8, 1
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(hash_b64)
        dk = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64),
                            n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


_DUMMY_HASH = hash_password("dummy-password")   # لتساوي زمن الرد عند مستخدم غير موجود


def make_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": str(user.user_id), "role": user.role, "exp": exp}, SECRET, algorithm="HS256")
