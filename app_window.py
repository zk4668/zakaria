"""نافذة الاتصال، الدخول، والقائمة الرئيسية."""
from __future__ import annotations

import sys
from pathlib import Path

import psycopg
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

import db
import rules
from screens.allergies import AllergiesPage
from screens.appointments import AppointmentsPage
from screens.audit_log import AuditLogPage
from screens.conditions import ConditionsPage
from screens.dashboard import DashboardPage
from screens.interaction_rules import InteractionRulesPage
from screens.inventory import InventoryPage
from screens.inventory_movements import InventoryMovementsPage
from screens.lab_requests import LabRequestsPage
from screens.lab_results import LabResultsPage
from screens.messages import MessagesPage
from screens.notifications import NotificationsPage
from screens.nursing_notes import NursingNotesPage
from screens.patients import PatientsPage
from screens.prescriptions import PrescriptionsPage
from screens.referrals import ReferralsPage
from screens.users import UsersPage
from screens.visit_notes import VisitNotesPage
from screens.vitals import VitalsPage
from widgets import Field, FormDialog, show_error

LOGO = str(Path(__file__).resolve().parent / "assets" / "logo.png")

PAGES = [DashboardPage, UsersPage, PatientsPage, AppointmentsPage, AllergiesPage, ConditionsPage, VitalsPage, VisitNotesPage,
         NursingNotesPage, LabRequestsPage, LabResultsPage, PrescriptionsPage, InventoryPage, InventoryMovementsPage,
         InteractionRulesPage, ReferralsPage, MessagesPage, NotificationsPage, AuditLogPage]

STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 13px; }
QMainWindow, QDialog { background: #f2f5f9; }
QLabel#heading { font-size: 20px; font-weight: bold; color: #16233a; }
QPushButton { background: #1565c0; color: white; border: 0; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #0d4f9e; }
QLineEdit, QComboBox, QPlainTextEdit { background: white; border: 1px solid #cfd7e3; border-radius: 6px; padding: 5px; }
QListWidget { background: white; border: 0; }
QListWidget::item { padding: 9px 12px; }
QListWidget::item:selected { background: #1565c0; color: white; }
QFrame#card { background: white; border: 1px solid #e3e8f0; border-radius: 12px; }
QPushButton#link { background: transparent; color: #1565c0; text-align: left; padding: 0; }
QPushButton#link:hover { background: transparent; text-decoration: underline; }
QWidget#login { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0d3b66, stop:1 #00a3b4); }
"""


def logo(size: int) -> QLabel:
    label = QLabel()
    label.setPixmap(QPixmap(LOGO).scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    label.setAlignment(Qt.AlignCenter)
    return label


class Login(QWidget):
    def __init__(self, done):
        super().__init__()
        self.done = done
        self.setObjectName("login")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(380)
        outer.addWidget(card, alignment=Qt.AlignCenter)
        box = QVBoxLayout(card)
        box.setContentsMargins(32, 28, 32, 32)
        box.setSpacing(12)
        box.addWidget(logo(140))
        title = QLabel("Hakeem")
        title.setObjectName("heading")
        title.setAlignment(Qt.AlignCenter)
        box.addWidget(title)
        self.user, self.password = QLineEdit(), QLineEdit()
        self.user.setPlaceholderText("Username")
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self.submit)
        button = QPushButton("Log in")
        button.clicked.connect(self.submit)
        for w in (self.user, self.password, button):
            w.setMinimumHeight(38)
            box.addWidget(w)

    def submit(self):
        try:
            rules.login(self.user.text(), self.password.text())
        except (ValueError, psycopg.Error) as e:
            show_error(self, e)
            return
        self.done()


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hakeem")
        self.resize(1200, 720)
        self.show_login()

    def show_login(self):
        rules.session.clear()
        self.setCentralWidget(Login(self.show_home))

    def show_home(self):
        user = rules.session
        root = QWidget()
        layout = QHBoxLayout(root)
        side = QVBoxLayout()
        layout.addLayout(side)
        name = QLabel(f"{user['full_name']}\n{user['role']}")
        side.addWidget(logo(90))
        name.setAlignment(Qt.AlignCenter)
        side.addWidget(name)
        self.menu, self.stack = QListWidget(), QStackedWidget()
        self.menu.setFixedWidth(200)
        side.addWidget(self.menu)
        for label, fn in (("Change password", self.change_password), ("Log out", self.show_login)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, f=fn: f())
            side.addWidget(b)
        layout.addWidget(self.stack, 1)
        self.pages = [cls() for cls in PAGES if user["role"] in cls.view]
        for page in self.pages:
            self.menu.addItem(page.title)
            self.stack.addWidget(page)
        self.menu.currentRowChanged.connect(self.open_page)
        self.pages[0].open_table = self.open_table
        self.menu.setCurrentRow(0)
        self.setCentralWidget(root)

    def open_table(self, table):
        for i, page in enumerate(self.pages):
            if getattr(page, "table", "") == table:
                self.menu.setCurrentRow(i)

    def open_page(self, index):
        """كل ما تفتح شاشة بتقرأ من جدولها من جديد."""
        self.stack.setCurrentIndex(index)
        try:
            self.pages[index].reload()
        except psycopg.Error as e:
            show_error(self, e)

    def change_password(self):
        def save(data):
            if not rules.verify_password(data["old"], rules.session["password_hash"]):
                raise ValueError("Current password is wrong")
            new_hash = rules.check_new_password(data["new"])
            db.update("users", "user_id", rules.session["user_id"], {"password_hash": new_hash})
            rules.session["password_hash"] = new_hash
            rules.audit("CHANGE_PASSWORD", f"user:{rules.session['user_id']}")
        FormDialog(self, "Change password", [Field("old", "Current password", "password", required=True),
                                             Field("new", "New password (8+)", "password", required=True)], save).exec()


def connect_database() -> bool:
    password = None
    while True:
        try:
            db.connect(password)
            return True
        except (psycopg.Error, RuntimeError) as e:
            if password is not None or "password" not in str(e).lower():
                show_error(None, f"Cannot connect to PostgreSQL.\n\n{e}")
            password, ok = QInputDialog.getText(None, "Hakeem", "PostgreSQL password (user postgres):", QLineEdit.Password)
            if not ok:
                return False


def run() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(LOGO))
    if not connect_database():
        return
    window = Window()
    window.show()
    sys.exit(app.exec())
