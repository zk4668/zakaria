"""Hakeem / UDMSS - ملف التشغيل:  python main.py"""
from __future__ import annotations

import importlib.util
import os
import socket
import subprocess
import sys
import threading
import webbrowser

# تثبيت المكتبات الناقصة أول مرة
REQUIRED = {"fastapi": "fastapi", "uvicorn": "uvicorn", "sqlalchemy": "SQLAlchemy>=2.0.44",
            "psycopg": "psycopg[binary]>=3.2.10", "jwt": "PyJWT", "multipart": "python-multipart"}
_missing = [pkg for mod, pkg in REQUIRED.items() if importlib.util.find_spec(mod) is None]
if _missing:
    print("Installing missing packages:", ", ".join(_missing))
    subprocess.check_call([sys.executable, "-m", "pip", "install", *_missing])


def main() -> None:
    from app.config import ENV_FILE, ensure_server

    ensure_server()  # لازم قبل تحميل باقي الملفات

    import uvicorn

    from app import web  # noqa: F401
    from app.core import app
    from app.routes import (appointments, auth, clinic_extra, inventory, messages,  # noqa: F401
                            patients, prescriptions, reports, users)
    from app import errors  # noqa: F401
    from app.setup_db import init_database

    init_database()
    lan = "--lan" in sys.argv  # يسمح للتلفون على نفس الشبكة يتصل
    host, port = "0.0.0.0" if lan else os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8000"))
    with socket.socket() as s:
        if s.connect_ex((host, port)) == 0:
            sys.exit(f"Port {port} is busy (is the project already running?). Set PORT=8001 in {ENV_FILE}.")
    url = f"http://127.0.0.1:{port}"
    print(f"\n  UDMSS is running:  {url}\n  API docs:          {url}/docs\n  Stop with Ctrl+C\n")
    if lan:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            try:
                udp.connect(("10.255.255.255", 1))
                print(f"  Phone app server:  http://{udp.getsockname()[0]}:{port}\n")
            except OSError:
                print("  No network found for the phone app.\n")
    if not os.getenv("NO_BROWSER"):
        threading.Timer(1.5, webbrowser.open, (url,)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
