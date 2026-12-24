"""صفحات الواجهة."""
from __future__ import annotations

from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response

from app.core import app


WEB_DIR = Path(__file__).resolve().parents[1] / "web"
UI_FILES = {"login.css": "text/css", "login.js": "application/javascript",
            "app.css": "text/css", "app.js": "application/javascript", "logo.png": "image/png"}


def _page(name: str) -> str:
    return (WEB_DIR / name).read_text(encoding="utf-8")


@app.get("/", include_in_schema=False)
def login_page():
    return HTMLResponse(_page("login.html"))


@app.get("/app", include_in_schema=False)
def app_page():
    return HTMLResponse(_page("app.html"))


@app.get("/ui/{name}", include_in_schema=False)
def ui_file(name: str):
    if name not in UI_FILES:
        raise HTTPException(404, "Not found")
    return Response((WEB_DIR / name).read_bytes(), media_type=UI_FILES[name])
