"""اللوحة الرئيسية: أرقام مقروءة مباشرة من الجداول"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import db
from rules import session
from screens.common import EVERYONE

# (العنوان، الجدول، شرط العد، مين بشوف البطاقة، اللون)
CARDS = [
    ("Patients", "patients", "", ("doctor", "nurse", "pharmacist", "lab", "registration", "admin"), "#1565c0"),
    ("Scheduled appointments", "appointments", "status = 'scheduled' AND appt_date >= CURRENT_DATE",
     ("patient", "doctor", "nurse", "registration", "admin"), "#00897b"),
    ("Active prescriptions", "prescriptions", "status = 'active'", ("patient", "doctor", "nurse", "pharmacist", "admin"), "#6a1b9a"),
    ("Open lab requests", "lab_requests", "status IN ('requested','collected')", ("doctor", "nurse", "lab", "admin"), "#ef6c00"),
    ("Low stock drugs", "inventory", "stock <= reorder_threshold", ("pharmacist", "admin"), "#c62828"),
    ("Lab results", "lab_results", "", ("patient", "lab"), "#ef6c00"),
    ("Unread notifications", "notifications", "NOT is_read", EVERYONE, "#455a64"),
    ("Users", "users", "", ("admin",), "#2e7d32"),
]


def count(table: str, condition: str) -> int:
    where, params = [condition] if condition else [], []
    if table == "notifications":
        where.append("user_id = %s")
        params.append(session["user_id"])
    elif session["role"] == "patient":
        where.append("patient_id = %s")
        params.append(session["patient_id"])
    elif session["role"] == "doctor" and table == "appointments":
        where.append("doctor_id = %s")
        params.append(session["user_id"])
    clause = " WHERE " + " AND ".join(where) if where else ""
    return db.value(f"SELECT count(*) FROM {table}{clause}", params)


class DashboardPage(QWidget):
    title = "Dashboard"
    view = EVERYONE

    def __init__(self):
        super().__init__()
        self.open_table = lambda table: None   # بتتعبى من النافذة الرئيسية
        layout = QVBoxLayout(self)
        self.hello = QLabel()
        self.hello.setObjectName("heading")
        layout.addWidget(self.hello)
        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        layout.addLayout(self.grid)
        layout.addStretch()

    def reload(self):
        self.hello.setText(f"Welcome, {session['full_name']}")
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        cards = [c for c in CARDS if session["role"] in c[3]]
        for i, (title, table, condition, _, color) in enumerate(cards):
            card = QFrame()
            card.setObjectName("card")
            card.setStyleSheet(f"QFrame#card {{ border-top: 5px solid {color}; }}")
            box = QVBoxLayout(card)
            number = QLabel(str(count(table, condition)))
            number.setStyleSheet(f"font-size: 34px; font-weight: bold; color: {color};")
            name = QLabel(title)
            open_button = QPushButton("Open")
            open_button.setObjectName("link")
            open_button.setCursor(Qt.PointingHandCursor)
            open_button.clicked.connect(lambda _=False, t=table: self.open_table(t))
            for w in (number, name, open_button):
                box.addWidget(w)
            self.grid.addWidget(card, i // 3, i % 3)
