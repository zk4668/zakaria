"""الاتصال المباشر بـ PostgreSQL (بدون API)."""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
_con = None


def settings() -> dict:
    values = {"DB_HOST": "localhost", "DB_PORT": "5432", "DB_USER": "postgres", "DB_PASSWORD": "", "DB_NAME": "hakeem"}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() in values:
                values[key.strip()] = value.strip()
    values.update({k: os.environ[k] for k in values if os.environ.get(k)})
    return values


def _open(cfg: dict, dbname: str):
    return psycopg.connect(host=cfg["DB_HOST"], port=cfg["DB_PORT"], user=cfg["DB_USER"], password=cfg["DB_PASSWORD"],
                           dbname=dbname, autocommit=True, connect_timeout=5, row_factory=dict_row,
                           client_encoding="utf8")


def connect(password: str | None = None) -> None:
    """يتصل، وينشئ القاعدة والجداول أول مرة، ويحفظ كلمة السر بملف .env"""
    global _con
    cfg = settings()
    if password is not None:
        cfg["DB_PASSWORD"] = password
    name = cfg["DB_NAME"]
    with _open(cfg, "postgres") as server:
        if not server.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            server.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(name)))
    _con = _open(cfg, name)
    _init()
    if password is not None:
        ENV_FILE.write_text("".join(f"{k}={v}\n" for k, v in cfg.items()), encoding="utf-8")


def _init() -> None:
    from rules import hash_password
    if not value("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"):
        _con.execute((ROOT / "database" / "schema.sql").read_bytes())
    elif not value("SELECT to_regclass('public.audit_chain_head')"):
        raise RuntimeError("This database holds a different project. Change DB_NAME in .env")
    first_time = not value("SELECT to_regclass('public.lab_requests')")
    with _con.transaction():
        _con.execute((ROOT / "database" / "extension.sql").read_bytes())
        if first_time:
            for login, name, role, pw in [("lab1", "فني المختبر", "lab", "Lab@Hakeem26"),
                                          ("reg1", "موظف التسجيل", "registration", "Reg@Hakeem26")]:
                run("INSERT INTO users (login_id, password_hash, full_name, role) VALUES (%s,%s,%s,%s) "
                    "ON CONFLICT (login_id) DO NOTHING", (login, hash_password(pw), name, role))


def transaction():
    return _con.transaction()


def run(query: str, params=()):
    return _con.execute(query, params)


def rows(query: str, params=()) -> list:
    return run(query, params).fetchall()


def one(query: str, params=()):
    return run(query, params).fetchone()


def value(query: str, params=()):
    row = one(query, params)
    return next(iter(row.values())) if row else None


def insert(table: str, data: dict, returning: str | None = None):
    q = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table), sql.SQL(",").join(map(sql.Identifier, data)),
        sql.SQL(",").join(sql.Placeholder() * len(data)))
    if returning:
        q += sql.SQL(" RETURNING {}").format(sql.Identifier(returning))
    cur = _con.execute(q, list(data.values()))
    return cur.fetchone()[returning] if returning else None


def update(table: str, key: str, key_value, data: dict) -> None:
    q = sql.SQL("UPDATE {} SET {} WHERE {} = %s").format(
        sql.Identifier(table), sql.SQL(",").join(sql.SQL("{} = %s").format(sql.Identifier(k)) for k in data),
        sql.Identifier(key))
    _con.execute(q, list(data.values()) + [key_value])


def delete(table: str, key: str, key_value) -> None:
    _con.execute(sql.SQL("DELETE FROM {} WHERE {} = %s").format(sql.Identifier(table), sql.Identifier(key)), (key_value,))
