"""شاشة جدول audit_log"""
from PySide6.QtWidgets import QMessageBox, QPushButton

import db
from widgets import TablePage


class AuditLogPage(TablePage):
    table, title, key = "audit_log", "Audit log", "audit_id"
    view = ("admin",)

    def __init__(self):
        super().__init__()
        button = QPushButton("Verify integrity")
        button.clicked.connect(self.verify)
        self.layout().addWidget(button)

    def query(self):
        return ("SELECT a.audit_id, a.logged_at, u.full_name AS user_name, a.role, a.action, a.resource FROM audit_log a "
                "LEFT JOIN users u USING (user_id) ORDER BY a.audit_id DESC LIMIT 500", ())

    def verify(self):
        broken = db.value("SELECT verify_audit_chain()")
        QMessageBox.information(self, "Hakeem", "The log is intact." if broken is None else f"Log was tampered at entry {broken}")
