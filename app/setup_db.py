"""إنشاء قاعدة البيانات أول مرة."""
from __future__ import annotations

import sys
from pathlib import Path
from psycopg import sql as pgsql

from app.config import DB_NAME, ENV_FILE, _connect
from app.security import hash_password


SQL_DIR = Path(__file__).resolve().parents[1] / "database"


def _scalar(con, query: str):
    row = con.execute(query).fetchone()
    return row[0] if row else None


def init_database() -> None:
    with _connect("postgres") as con:
        if not con.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,)).fetchone():
            con.execute(pgsql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(pgsql.Identifier(DB_NAME)))
            print(f"Database '{DB_NAME}' created.")
    with _connect(DB_NAME) as con:
        con.execute("SET client_encoding TO 'UTF8'")
        tables = _scalar(con, "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
        if not tables:
            con.execute((SQL_DIR / "schema.sql").read_bytes())
            print("Schema and sample data loaded.")
        elif not _scalar(con, "SELECT to_regclass('public.audit_chain_head')"):
            sys.exit(f"Database '{DB_NAME}' holds a different project. Set DB_NAME in {ENV_FILE} to a new name.")
        first_time = not _scalar(con, "SELECT to_regclass('public.lab_requests')")
        with con.transaction():
            con.execute((SQL_DIR / "extension.sql").read_bytes())
            if first_time:
                for login, name, role, password in [("lab1", "فني المختبر", "lab", "Lab@Hakeem26"),
                                                    ("reg1", "موظف التسجيل", "registration", "Reg@Hakeem26")]:
                    con.execute("INSERT INTO users (login_id, password_hash, full_name, role) "
                                "VALUES (%s, %s, %s, %s) ON CONFLICT (login_id) DO NOTHING",
                                (login, hash_password(password), name, role))
