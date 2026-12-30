"""عناصر مشتركة: شاشة جدول ونافذة إدخال."""
from __future__ import annotations

from datetime import date, datetime

import psycopg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import db
from rules import session


def show_error(parent, error) -> None:
    text = str(error)
    if isinstance(error, psycopg.Error) and error.diag.message_primary:
        text = error.diag.message_primary
    if isinstance(error, psycopg.errors.UniqueViolation):
        text = "This already exists (for appointments: the time is already booked)."
    QMessageBox.warning(parent, "Hakeem", text)


def confirm(parent, text: str) -> bool:
    return QMessageBox.question(parent, "Hakeem", text) == QMessageBox.Yes


class Field:
    def __init__(self, name, label, kind="text", choices=None, required=False, default=None):
        self.name, self.label, self.kind = name, label, kind
        self.choices, self.required, self.default = choices, required, default


def options(query: str, params=()) -> list:
    """قائمة اختيار من جدول: العمود الأول القيمة والثاني الاسم."""
    return [tuple(r.values())[:2] for r in db.rows(query, params)]


class FormDialog(QDialog):
    def __init__(self, parent, title, fields, save):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(440)
        self.fields, self.save = fields, save
        layout = QFormLayout(self)
        self.inputs = {}
        for f in fields:
            if f.choices is not None:
                w = QComboBox()
            elif f.kind == "multiline":
                w = QPlainTextEdit(str(f.default or ""))
                w.setFixedHeight(90)
            else:
                w = QLineEdit("" if f.default is None else str(f.default))
                if f.kind == "password":
                    w.setEchoMode(QLineEdit.Password)
                if f.kind == "date":
                    w.setPlaceholderText("YYYY-MM-DD")
            w.setAccessibleName(f.name)
            self.inputs[f.name] = w
            layout.addRow(f.label + (" *" if f.required else ""), w)
        for f in fields:
            if f.choices is not None and not callable(f.choices):
                self._fill(f, f.choices)
        for f in fields:
            w = self.inputs[f.name]
            if isinstance(w, QComboBox) and not callable(f.choices):
                w.currentIndexChanged.connect(self._refresh)
            elif isinstance(w, QLineEdit) and f.kind == "date":
                w.textChanged.connect(self._refresh)
        self._refresh()
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _fill(self, field, items):
        w = self.inputs[field.name]
        w.blockSignals(True)
        w.clear()
        for val, label in items:
            w.addItem(str(label), val)
        index = w.findData(field.default)
        if index >= 0:
            w.setCurrentIndex(index)
        w.blockSignals(False)

    def _raw(self, name):
        w = self.inputs[name]
        if isinstance(w, QComboBox):
            return w.currentData()
        return (w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()).strip()

    def _refresh(self, *_):
        """القوائم اللي بتعتمد على حقل تاني (مثل الأوقات الفاضية)."""
        for f in self.fields:
            if callable(f.choices):
                self._fill(f, f.choices({x.name: self._raw(x.name) for x in self.fields if not callable(x.choices)}))

    def values(self) -> dict:
        out = {}
        for f in self.fields:
            v = self._raw(f.name)
            if v is None or v == "":
                if f.required:
                    raise ValueError(f"{f.label} is required")
                out[f.name] = None
                continue
            try:
                if f.kind == "int":
                    v = int(v)
                elif f.kind == "float":
                    v = float(v)
                elif f.kind == "date":
                    v = date.fromisoformat(v)
            except ValueError:
                raise ValueError(f"{f.label}: wrong value") from None
            out[f.name] = v
        return out

    def submit(self):
        try:
            data = self.values()
            with db.transaction():
                self.save(data)
            self.accept()
        except (ValueError, psycopg.Error) as e:
            show_error(self, e)


def show(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, datetime):
        return v.astimezone().strftime("%Y-%m-%d %H:%M")
    return str(v)


class TablePage(QWidget):
    """كل شاشة = جدول من قاعدة البيانات. الشاشة الفرعية بتحدد الخصائص التالية."""
    table = ""          # اسم الجدول
    title = ""
    key = ""            # المفتاح الأساسي
    view: tuple = ()    # مين بشوفها
    add: tuple = ()     # مين بضيف
    edit: tuple = ()
    remove: tuple = ()

    def query(self) -> tuple:
        raise NotImplementedError

    def fields(self, row) -> list:
        return []

    def save(self, data: dict, row) -> None:
        raise NotImplementedError

    def actions(self) -> list:
        """[(label, function(row))] أزرار خاصة بالشاشة."""
        return []

    def allowed(self, roles) -> bool:
        return session.get("role") in roles

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel(f"{self.title}  <span style='color:#6b7890;font-size:12px'>table: {self.table}</span>")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search...")
        self.search.textChanged.connect(self.filter)
        bar.addWidget(self.search, 1)
        buttons = [("Refresh", self.reload)]
        if self.allowed(self.add):
            buttons.append(("Add", lambda: self.open_form(None)))
        if self.allowed(self.edit):
            buttons.append(("Edit", lambda: self.with_row(self.open_form)))
        if self.allowed(self.remove):
            buttons.append(("Delete", lambda: self.with_row(self.delete_row)))
        buttons += [(label, (lambda f=fn: self.with_row(f))) for label, fn in self.actions()]
        for label, fn in buttons:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, f=fn: self.guard(f))
            bar.addWidget(b)
        layout.addLayout(bar)
        self.grid = QTableWidget()
        self.grid.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SingleSelection)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grid.setAlternatingRowColors(True)
        self.grid.verticalHeader().setVisible(False)
        layout.addWidget(self.grid)
        self.data: list = []

    def guard(self, fn):
        try:
            fn()
        except (ValueError, psycopg.Error) as e:
            show_error(self, e)
        self.reload()

    def reload(self):
        q, params = self.query()
        cur = db.run(q, params)
        names = [c.name for c in cur.description]
        self.data = cur.fetchall()
        self.grid.setColumnCount(len(names))
        self.grid.setHorizontalHeaderLabels([n.replace("_", " ").title() for n in names])
        self.grid.setRowCount(len(self.data))
        for r, row in enumerate(self.data):
            for c, name in enumerate(names):
                item = QTableWidgetItem(show(row[name]))
                item.setTextAlignment(Qt.AlignCenter)
                self.grid.setItem(r, c, item)
        header = self.grid.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setStretchLastSection(True)
        self.filter(self.search.text())

    def filter(self, text):
        for r, row in enumerate(self.data):
            self.grid.setRowHidden(r, text.lower() not in " ".join(show(v) for v in row.values()).lower())

    def selected(self):
        picked = self.grid.selectionModel().selectedRows()
        return self.data[picked[0].row()] if picked else None

    def with_row(self, fn):
        row = self.selected()
        if not row:
            raise ValueError("Select a row first")
        fn(row)

    def open_form(self, row):
        title = ("Edit " if row else "Add ") + self.title
        FormDialog(self, title, self.fields(row), lambda data: self.save(data, row)).exec()

    def delete_row(self, row):
        if confirm(self, "Delete this row?"):
            from rules import audit
            with db.transaction():
                db.delete(self.table, self.key, row[self.key])
                audit("DELETE", f"{self.table}:{row[self.key]}")
