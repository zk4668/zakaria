# -*- coding: utf-8 -*-
"""Hakeem desktop (Windows). Run:  py -3 main.py"""
import os
import subprocess
import sys

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is required. Run:  py -3 main.py")


def install_missing():
    import importlib.util
    needed = {"PySide6": "PySide6", "psycopg": "psycopg[binary]"}
    missing = [pkg for mod, pkg in needed.items() if importlib.util.find_spec(mod) is None]
    if missing:
        print("Installing:", ", ".join(missing))
        subprocess.check_call([sys.executable, "-m", "pip", "install"] + missing)


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    install_missing()
    from app_window import run
    run()
