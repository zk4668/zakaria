"""الإعدادات و .env والاتصال بـ PostgreSQL."""
from __future__ import annotations

import getpass
import os
import psycopg
import secrets
import sys
from pathlib import Path


# ملف .env بمجلد المشروع الرئيسي
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _load_env() -> None:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


_load_env()


DB = {"host": os.getenv("DB_HOST", "localhost"), "port": os.getenv("DB_PORT", "5432"),
      "user": os.getenv("DB_USER", "postgres"), "password": os.getenv("DB_PASSWORD")}


DB_NAME = os.getenv("DB_NAME", "hakeem")


def _connect(dbname: str):
    return psycopg.connect(dbname=dbname, autocommit=True, connect_timeout=5, **DB)


def ensure_server() -> None:
    """يتأكد من الاتصال بـ PostgreSQL، ويحفظ الإعدادات بعد أول اتصال ناجح."""
    asked = False
    for _ in range(3):
        if DB["password"] is None:
            DB["password"] = getpass.getpass(
                f"PostgreSQL password for user '{DB['user']}' (nothing shows while typing): ")
            asked = True
        try:
            _connect("postgres").close()
            break
        except psycopg.OperationalError as exc:
            if "password" not in str(exc).lower():
                sys.exit(f"Cannot reach PostgreSQL on {DB['host']}:{DB['port']}. Is it installed and running?\n{exc}")
            print("Wrong password, try again.")
            DB["password"] = None
    else:
        sys.exit(f"Login to PostgreSQL failed. Delete {ENV_FILE} if it holds an old password.")
    if asked or not os.getenv("HAKEEM_SECRET"):
        os.environ.setdefault("HAKEEM_SECRET", secrets.token_urlsafe(48))
        keys = {"DB_HOST": DB["host"], "DB_PORT": DB["port"], "DB_USER": DB["user"],
                "DB_PASSWORD": DB["password"], "DB_NAME": DB_NAME, "HAKEEM_SECRET": os.environ["HAKEEM_SECRET"]}
        ENV_FILE.write_text("".join(f"{k}={v}\n" for k, v in keys.items()), encoding="utf-8")
