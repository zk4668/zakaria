"""شاشة جدول prescriptions"""
from datetime import date, timedelta

import db
from rules import audit, notify, patient_user, recalc_risk, session
from widgets import Field, TablePage, confirm, options
from screens.common import mine, patient_field


def screen_drug(patient_id, inventory_id) -> list:
    """تحذيرات الحساسية والتداخلات الخطيرة."""
    drug = db.one("SELECT * FROM inventory WHERE inventory_id = %s", (inventory_id,))
    terms = {t.strip().lower() for t in (drug["drug_name"], drug["generic_name"], drug["drug_class"]) if t}
    found = [f"Allergy: {r['substance']}" for r in db.rows("SELECT substance FROM allergies WHERE patient_id = %s", (patient_id,))
             if r["substance"].strip().lower() in terms]
    others = set()
    for r in db.rows("SELECT i.drug_name, i.generic_name, i.drug_class FROM prescriptions p JOIN inventory i USING (inventory_id) "
                     "WHERE p.patient_id = %s AND p.status = 'active'", (patient_id,)):
        others |= {t.strip().lower() for t in r.values() if t}
    for rule in db.rows("SELECT * FROM interaction_rules WHERE severity IN ('major','contraindicated')"):
        a, b = rule["substance_a"].strip().lower(), rule["substance_b"].strip().lower()
        if (a in terms and b in others) or (b in terms and a in others):
            found.append(f"{rule['severity']}: {rule['substance_a']} + {rule['substance_b']}")
    return found


class PrescriptionsPage(TablePage):
    table, title, key = "prescriptions", "Prescriptions", "rx_id"
    view = ("patient", "doctor", "nurse", "pharmacist", "admin")
    add = ("doctor",)

    def query(self):
        where, params = mine("r")
        return (f"SELECT r.rx_id, r.patient_id, p.full_name AS patient, r.medication, r.dosage, r.quantity, r.status, "
                f"r.expires_on, r.is_chronic, r.next_renewal, d.full_name AS doctor FROM prescriptions r "
                f"JOIN patients p USING (patient_id) JOIN users d ON d.user_id = r.doctor_id {where} ORDER BY r.rx_id DESC", params)

    def fields(self, row):
        drugs = options("SELECT inventory_id, drug_name || ' (stock ' || stock || ')' FROM inventory ORDER BY drug_name")
        return [patient_field(), Field("inventory_id", "Medication", choices=drugs, required=True),
                Field("dosage", "Dosage instructions", required=True), Field("quantity", "Quantity", "int", required=True, default=30),
                Field("days_valid", "Valid for (days)", "int", required=True, default=180),
                Field("is_chronic", "Chronic", choices=[(False, "No"), (True, "Yes")]),
                Field("override_reason", "Override reason (only after a warning)", "multiline")]

    def save(self, data, row):
        warnings = screen_drug(data["patient_id"], data["inventory_id"])
        if warnings and not data["override_reason"]:
            raise ValueError("SAFETY WARNING\n" + "\n".join(warnings) + "\n\nTo continue, write an override reason.")
        if not warnings:
            data["override_reason"] = None
        data["expires_on"] = date.today() + timedelta(days=data.pop("days_valid"))
        data["doctor_id"] = session["user_id"]
        data["medication"] = db.value("SELECT drug_name FROM inventory WHERE inventory_id = %s", (data["inventory_id"],))
        rx = db.insert("prescriptions", data, "rx_id")
        audit("CREATE_RX" + ("_OVERRIDE" if warnings else ""), f"rx:{rx}")
        notify(patient_user(data["patient_id"]), "prescription", f"New prescription: {data['medication']}")
        recalc_risk(data["patient_id"])

    def actions(self):
        if self.allowed(("pharmacist",)):
            return [("Dispense", self.dispense)]
        if self.allowed(("doctor",)):
            return [("Cancel prescription", self.cancel), ("Renew 180 days", self.renew)]
        return []

    def dispense(self, row):
        if not confirm(self, f"Dispense {row['medication']} to {row['patient']}?"):
            return
        today = date.today()
        with db.transaction():
            rx = db.one("SELECT * FROM prescriptions WHERE rx_id = %s FOR UPDATE", (row["rx_id"],))
            if rx["status"] != "active" or rx["expires_on"] < today:
                raise ValueError("Prescription is not active or has expired")
            if rx["next_renewal"] and rx["next_renewal"] > today + timedelta(days=7):
                raise ValueError(f"Not due for refill until {rx['next_renewal']}")
            drug = db.one("SELECT * FROM inventory WHERE inventory_id = %s FOR UPDATE", (rx["inventory_id"],))
            if drug["stock"] < rx["quantity"]:
                raise ValueError("Not enough stock")
            db.update("inventory", "inventory_id", rx["inventory_id"], {"stock": drug["stock"] - rx["quantity"]})
            change = {"last_dispensed_on": today, "dispensed_by": session["user_id"]}
            if rx["is_chronic"]:
                change["next_renewal"] = today + timedelta(days=rx["refill_days"])
            else:
                change["status"] = "dispensed"
            db.update("prescriptions", "rx_id", rx["rx_id"], change)
            audit("DISPENSE", f"rx:{rx['rx_id']}")

    def cancel(self, row):
        if row["status"] != "active":
            raise ValueError("Prescription is not active")
        if confirm(self, "Cancel this prescription?"):
            with db.transaction():
                db.update("prescriptions", "rx_id", row["rx_id"], {"status": "cancelled"})
                audit("CANCEL_RX", f"rx:{row['rx_id']}")
                recalc_risk(row["patient_id"])

    def renew(self, row):
        if row["status"] != "active" or not row["is_chronic"]:
            raise ValueError("Only active chronic prescriptions can be renewed")
        with db.transaction():
            db.update("prescriptions", "rx_id", row["rx_id"], {"expires_on": date.today() + timedelta(days=180)})
            audit("RENEW_RX", f"rx:{row['rx_id']}")
