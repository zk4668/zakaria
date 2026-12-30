"""شاشة جدول interaction_rules"""
import db
from rules import audit
from widgets import Field, TablePage
from screens.common import pick


class InteractionRulesPage(TablePage):
    table, title, key = "interaction_rules", "Drug interactions", "rule_id"
    view = ("doctor", "pharmacist", "admin")
    add = remove = ("pharmacist", "admin")

    def query(self):
        return ("SELECT rule_id, substance_a, substance_b, severity, note FROM interaction_rules ORDER BY rule_id", ())

    def fields(self, row):
        return [Field("substance_a", "Substance or class A", required=True), Field("substance_b", "Substance or class B", required=True),
                Field("severity", "Severity", choices=pick("minor", "moderate", "major", "contraindicated")), Field("note", "Note")]

    def save(self, data, row):
        audit("ADD_RULE", f"rule:{db.insert('interaction_rules', data, 'rule_id')}")
