"use strict";
const token = sessionStorage.getItem("token");
if (!token) location.replace("/");

async function api(path, method = "GET", body) {
  const r = await fetch(path, { method, headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401) { sessionStorage.clear(); location.replace("/"); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(errorText(data.detail)); e.detail = data.detail; throw e; }
  return data;
}
function errorText(d) {
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map(x => x.loc.slice(1).join(".") + ": " + x.msg).join("\n");
  return (d && d.message) || "Request failed";
}

// every value goes through text nodes, so stored data can never run as HTML
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el[k] = v; else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false).map(x => x instanceof Node ? x : String(x)));
  return el;
}
const $ = id => document.getElementById(id);
function toast(text, bad) {
  const t = $("toast"); t.textContent = text; t.className = bad ? "bad" : ""; t.style.display = "block";
  clearTimeout(t.timer); t.timer = setTimeout(() => t.style.display = "none", 3500);
}
const badge = v => h("span", { class: "badge " + (/critical|urgent|suspended|cancelled|high/i.test(v) ? "bad" : /abnormal|low|no_show|requested|inactive/i.test(v) ? "warn" : /normal|active|completed|yes/i.test(v) ? "ok" : "") }, v ?? "-");
const btn = (label, onclick, kind = "") => h("button", { class: "btn " + kind, type: "button", onclick: () => Promise.resolve(onclick()).catch(e => toast(e.message, true)) }, label);
const day = s => s ? String(s).slice(0, 10) : "-";
const stamp = s => s ? new Date(s).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "-";

function card(title, body, ...tools) {
  return h("section", { class: "card" }, h("h2", {}, title, h("span", { class: "actions" }, tools)), h("div", { class: "body" }, body));
}
function table(cols, rows, actions) {
  if (!rows.length) return h("p", { class: "empty" }, "Nothing to show.");
  return h("table", {},
    h("thead", {}, h("tr", {}, cols.map(c => h("th", {}, c[0])), actions ? h("th", {}, "") : null)),
    h("tbody", {}, rows.map(r => h("tr", {},
      cols.map(c => h("td", { dir: "auto" }, typeof c[1] === "function" ? c[1](r) : (r[c[1]] ?? "-"))),
      actions ? h("td", {}, h("div", { class: "actions" }, actions(r))) : null))));
}
const stats = list => h("div", { class: "stats" }, list.map(([k, v]) => h("div", { class: "stat" }, h("span", {}, k), h("b", {}, v))));

// field: {n:name, l:label, t:type, o:[[value,label]], req, v:default}
function form(title, fields, submit, okText = "Saved") {
  const inputs = {}, err = h("p", { class: "err" });
  const body = fields.map(f => {
    let el;
    if (f.o) el = h("select", {}, f.o.map(([v, l]) => h("option", { value: v }, l)));
    else if (f.t === "textarea") el = h("textarea", { rows: 3, dir: "auto" });
    else el = h("input", { type: f.t || "text", step: f.t === "number" ? "any" : null, dir: "auto" });
    if (f.v !== undefined) el.value = f.v;
    if (f.req) el.required = true;
    inputs[f.n] = el;
    return h("div", {}, h("label", {}, f.l, f.req ? " *" : ""), el);
  });
  const dlg = h("dialog");
  const f = h("form", { onsubmit: async ev => {
    ev.preventDefault(); err.textContent = "";
    const data = {};
    for (const fd of fields) {
      const v = inputs[fd.n].value.trim();
      if (v !== "") data[fd.n] = fd.t === "number" || fd.num ? Number(v) : v;
    }
    save.disabled = true;
    try { await submit(data); dlg.close(); toast(okText); render(); }
    catch (e) { err.textContent = e.message; }
    save.disabled = false;
  } });
  const save = h("button", { class: "btn" }, "Save");
  f.append(h("h3", {}, title), ...body, err, h("div", { class: "row" }, btn("Close", () => dlg.close(), "ghost"), save));
  dlg.append(f); dlg.onclose = () => dlg.remove(); document.body.append(dlg); dlg.showModal();
  return inputs;
}
const act = async (path, method, body, ok = "Done") => { await api(path, method, body); toast(ok); render(); };

let me, page, openPatient = null, query = "";
const is = (...r) => r.includes(me.role);

/* ---------------- shared forms ---------------- */
async function bookForm(patientId) {
  const [docs, patients] = await Promise.all([api("/doctors"), is("patient") || patientId ? [] : api("/patients?limit=200")]);
  const fields = [];
  if (!is("patient") && !patientId) fields.push({ n: "patient_id", l: "Patient", num: true, o: patients.map(p => [p.patient_id, p.full_name]) });
  fields.push({ n: "doctor_id", l: "Doctor", num: true, o: docs.map(d => [d.user_id, d.full_name + " - " + d.specialty]) },
    { n: "appt_date", l: "Date (closed Fri & Sat)", t: "date", req: true },
    { n: "appt_time", l: "Free time", req: true, o: [["", "Choose a date first"]] },
    { n: "reason", l: "Reason" });
  const inputs = form("Book appointment", fields, d => api("/appointments", "POST", patientId ? { ...d, patient_id: patientId } : d), "Appointment booked");
  const load = async () => {
    if (!inputs.appt_date.value) return;
    const s = await api(`/doctors/${inputs.doctor_id.value}/slots?day=${inputs.appt_date.value}`);
    inputs.appt_time.replaceChildren(...(s.free_slots.length ? s.free_slots.map(t => h("option", { value: t }, t)) : [h("option", { value: "" }, "No free times")]));
  };
  inputs.appt_date.onchange = inputs.doctor_id.onchange = load;
}

async function rxForm(patientId) {
  const inv = await api("/inventory");
  form("New prescription", [
    { n: "inventory_id", l: "Medication", num: true, o: inv.map(i => [i.inventory_id, i.drug_name + " (stock " + i.stock + ")"]) },
    { n: "dosage", l: "Dosage instructions", req: true }, { n: "quantity", l: "Quantity", t: "number", v: 30, req: true },
    { n: "days_valid", l: "Valid for (days)", t: "number", v: 180 }, { n: "is_chronic", l: "Chronic medication", o: [["false", "No"], ["true", "Yes"]] },
    { n: "override_reason", l: "Override reason (only if a safety warning appears)", t: "textarea" }],
    async d => {
      try { await api("/prescriptions", "POST", { ...d, patient_id: patientId, is_chronic: d.is_chronic === "true" }); }
      catch (e) {
        const s = e.detail && e.detail.screening;
        if (!s) throw e;
        throw new Error(["SAFETY WARNING", ...s.allergy_conflicts.map(a => "Allergy: " + a),
          ...s.interactions.map(i => `${i.severity}: ${i.substance_a} + ${i.substance_b}`), "To continue, write an override reason."].join("\n"));
      }
    }, "Prescription created");
}
const vitalsForm = id => form("Record vital signs", [
  { n: "blood_pressure", l: "Blood pressure (120/80)" }, { n: "heart_rate", l: "Heart rate", t: "number" },
  { n: "temp_c", l: "Temperature °C", t: "number" }, { n: "spo2", l: "SpO₂ %", t: "number" }], d => api(`/patients/${id}/vitals`, "POST", d));
const labForm = (id, req) => form("Enter lab result", [
  { n: "lab_type", l: "Test", v: req ? req.test_type : "", req: true }, { n: "value", l: "Result (as printed)", req: true },
  { n: "value_num", l: "Numeric value (used for the flag)", t: "number" }, { n: "ref_range", l: "Reference range (<130 or 13.5-17.5)" },
  { n: "flag", l: "Flag", o: [["", "Automatic"], ["normal", "Normal"], ["low", "Low"], ["high", "High"], ["critical", "Critical"]] }],
  d => api(`/patients/${id}/labs${req ? "?request_id=" + req.request_id : ""}`, "POST", d));
const textForm = (title, path, key) => form(title, [{ n: key, l: "Text", t: "textarea", req: true }], d => api(path, "POST", d));
const referForm = async id => {
  const specs = [...new Set((await api("/doctors")).map(d => d.specialty))];
  form("Refer to specialist", [{ n: "specialty", l: "Specialty", o: specs.map(s => [s, s]) },
    { n: "priority", l: "Priority", o: [["routine", "Routine"], ["urgent", "Urgent"]] }, { n: "reason", l: "Reason", t: "textarea", req: true }],
    d => api(`/patients/${id}/referrals`, "POST", d));
};
const patientFields = (p = {}) => [
  { n: "full_name", l: "Full name", req: true, v: p.full_name || "" }, { n: "phone", l: "Phone (+9627...)", v: p.phone || "" },
  { n: "insurance_provider", l: "Insurance provider", v: p.insurance_provider || "" }, { n: "policy_no", l: "Policy number", v: p.policy_no || "" },
  { n: "insurance_status", l: "Insurance status", v: p.insurance_status || "none", o: [["none", "None"], ["active", "Active"], ["expired", "Expired"]] }];
async function registerForm() {
  const docs = await api("/doctors");
  form("Register new patient", [
    { n: "national_number", l: "National number (10 digits)", req: true }, { n: "date_of_birth", l: "Date of birth", t: "date", req: true },
    { n: "sex", l: "Sex", o: [["male", "Male"], ["female", "Female"]] },
    { n: "primary_doctor_id", l: "Primary doctor", num: true, o: [["", "None"], ...docs.map(d => [d.user_id, d.full_name])] },
    ...patientFields(), { n: "login_id", l: "Portal username (optional)" }, { n: "password", l: "Portal password (8+ characters)", t: "password" }],
    d => api("/patients", "POST", d), "Patient registered");
}

/* ---------------- pages ---------------- */
const apptTable = (rows, names) => table([["Date", "appt_date"], ["Time", r => r.appt_time.slice(0, 5)],
  ["Patient", r => r.patient || names.p[r.patient_id] || "-"], ["Doctor", r => r.doctor || names.d[r.doctor_id] || "-"],
  ["Reason", "reason"], ["Status", r => badge(r.status || "scheduled")]], rows, r => {
  if ((r.status && r.status !== "scheduled") || is("pharmacist", "lab")) return [];
  const set = s => act(`/appointments/${r.appointment_id}/status`, "PATCH", { status: s });
  const out = [btn("Cancel", () => confirm("Cancel this appointment?") && set("cancelled"), "danger")];
  if (is("doctor", "nurse")) out.unshift(btn("Completed", () => set("completed"), "ghost"), btn("No show", () => set("no_show"), "ghost"));
  return out;
});
async function names() {
  const [d, p] = await Promise.all([api("/doctors"), is("patient") ? [] : api("/patients?limit=200")]);
  return { d: Object.fromEntries(d.map(x => [x.user_id, x.full_name])), p: Object.fromEntries(p.map(x => [x.patient_id, x.full_name])) };
}
const rxTable = (rows, actions) => table([["Patient", "patient"], ["Medication", "medication"], ["Dosage", "dosage"], ["Qty", "quantity"],
  ["Doctor", "doctor"], ["Expires", "expires_on"], ["Next refill", r => day(r.next_renewal)]], rows, actions);
const labCols = [["Test", "lab_type"], ["Result", "value"], ["Reference", "ref_range"], ["Flag", r => badge(r.flag)], ["Date", "result_date"]];
const vitalCols = [["When", r => stamp(r.recorded_at)], ["BP", "blood_pressure"], ["HR", "heart_rate"], ["Temp", "temp_c"], ["SpO₂", "spo2"], ["Flag", r => badge(r.flag)]];
const myRxCols = [["Medication", "medication"], ["Dosage", "dosage"], ["Status", r => badge(r.status)], ["Valid until", "expires_on"], ["Next refill", r => day(r.next_renewal)]];

async function recordView(id) {
  const back = btn("← Back", () => { openPatient = null; render(); }, "ghost");
  if (is("registration", "lab")) {
    const p = await api("/patients/" + id);
    const out = [card(p.full_name, table([["National number", "national_number"], ["Born", "date_of_birth"], ["Sex", "sex"], ["Phone", "phone"], ["Insurance", "insurance_status"]], [p]),
      back, is("registration") ? [btn("Edit", () => form("Edit patient", patientFields(p), d => api("/patients/" + id, "PATCH", d))), btn("Book appointment", () => bookForm(id))] : [])];
    if (is("lab")) out.push(card("Lab results", table(labCols, await api(`/patients/${id}/labs`))));
    return out;
  }
  const [r, info, nursing] = await Promise.all([api(`/patients/${id}/record`), api("/patients/" + id),
    is("doctor", "nurse", "admin") ? api(`/patients/${id}/nursing-notes`) : []]);
  const p = r.patient, out = [];
  const tools = [back];
  if (is("doctor", "nurse")) tools.push(btn("Vitals", () => vitalsForm(id)));
  if (is("nurse")) tools.push(btn("Nursing note", () => textForm("Nursing note", `/patients/${id}/nursing-notes`, "note_text")));
  if (is("doctor")) tools.push(btn("Visit note", () => textForm("Visit note", `/patients/${id}/notes`, "note_text")),
    btn("Prescribe", () => rxForm(id)), btn("Request lab", () => form("Request lab test", [{ n: "test_type", l: "Test", req: true },
      { n: "priority", l: "Priority", o: [["routine", "Routine"], ["urgent", "Urgent"]] }], d => api(`/patients/${id}/lab-requests`, "POST", d))),
    btn("Lab result", () => labForm(id)), btn("Refer", () => referForm(id)));
  const s = info.summary;
  out.push(card(p.full_name, [stats([["Age", s.age], ["Sex", p.sex], ["Risk score", p.risk_score + " / 100"], ["Risk level", s.risk_level]]),
    h("p", { dir: "auto", style: "margin-top:14px" }, "National no. " + p.national_number + " · Primary doctor: " + (s.primary_doctor || "-")),
    p.care_plan ? h("p", { dir: "auto" }, "Care plan: " + p.care_plan) : null], tools));
  const named = (items, key, path, addPath, title, canAdd, canDelete) => card(title,
    table([["Name", key]], items, canDelete ? x => [btn("Remove", () => confirm("Remove?") && act(path + x[path === "/allergies/" ? "allergy_id" : "condition_id"], "DELETE"), "danger")] : null),
    canAdd ? btn("Add", () => form("Add " + title.toLowerCase(), [{ n: "name", l: "Name", req: true }], d => api(addPath, "POST", d))) : null);
  out.push(named(r.allergies, "substance", "/allergies/", `/patients/${id}/allergies`, "Allergies", is("doctor", "nurse", "pharmacist"), is("doctor")));
  out.push(named(r.conditions, "name", "/conditions/", `/patients/${id}/conditions`, "Conditions", is("doctor"), is("doctor")));
  out.push(card("Vital signs", table(vitalCols, r.vitals)), card("Lab results", table(labCols, r.lab_results)),
    card("Prescriptions", table(myRxCols, r.prescriptions, is("doctor") ? x => x.status === "active" ? [btn("Cancel", () => confirm("Cancel prescription?") && act(`/prescriptions/${x.rx_id}/cancel`, "POST"), "danger")] : [] : null)));
  if (!is("pharmacist")) out.push(card("Doctor visit notes", table([["Date", "visit_date"], ["Note", "note_text"]], r.visit_notes)),
    card("Nursing notes", table([["When", x => stamp(x.created_at)], ["Nurse", "nurse"], ["Note", "note_text"]], nursing)));
  return out;
}

const PAGES = {
  dashboard: ["Dashboard", "fa-gauge", async () => {
    if (is("patient")) {
      const [appts, rx, n, nm] = await Promise.all([api("/appointments"), api(`/patients/${me.patient_id}/prescriptions?only_active=true`), api("/notifications?unread_only=true"), names()]);
      const next = appts.filter(a => a.status === "scheduled").reverse();
      return [stats([["Upcoming appointments", next.length], ["Active medications", rx.length], ["Unread notifications", n.length]]),
        card("Upcoming appointments", apptTable(next, nm), btn("Book appointment", () => bookForm())), card("My medications", table(myRxCols, rx))];
    }
    const up = await api("/reports/upcoming-appointments"), n = await api("/notifications?unread_only=true");
    const list = [["Upcoming appointments", up.length], ["Unread notifications", n.length]], out = [];
    if (is("doctor", "nurse", "admin")) {
      const high = await api("/patients/high-risk?min_score=30");
      list.push(["Medium / high risk patients", high.length]);
      out.push(card("Patients to watch (risk 30+)", table([["Patient", "full_name"], ["Risk", r => badge(r.risk_score)]], high, r => [btn("Open", () => go("patients", r.patient_id), "ghost")])));
    }
    if (is("pharmacist", "admin")) { const low = await api("/inventory/low-stock"); list.push(["Low stock items", low.length]); out.push(card("Low stock", table([["Drug", "drug_name"], ["Stock", "stock"], ["Minimum", "reorder_threshold"]], low))); }
    if (is("lab")) { const q = (await api("/lab-requests")).filter(x => !/completed|cancelled/.test(x.status)); list.push(["Open test requests", q.length]); }
    out.push(card("Upcoming appointments", apptTable(up, { p: {}, d: {} })));
    return [stats(list), ...out];
  }],
  patients: ["Patients", "fa-hospital-user", async () => {
    if (openPatient) return recordView(openPatient);
    const rows = await api("/patients?limit=200");
    const box = h("div"), draw = () => {
      const q = query.toLowerCase();
      box.replaceChildren(table([["ID", "patient_id"], ["Name", "full_name"], ["National number", "national_number"], ["Phone", "phone"]],
        rows.filter(r => !q || (r.full_name + r.national_number + r.patient_id).toLowerCase().includes(q)),
        r => [btn("Open", () => go("patients", r.patient_id), "ghost")]));
    };
    draw();
    return [card("Patient records", [h("input", { class: "search", placeholder: "Search name, national number or ID", value: query, oninput: e => { query = e.target.value; draw(); } }), box],
      is("registration", "admin", "nurse", "doctor") ? btn("Register patient", registerForm) : null)];
  }],
  appointments: ["Appointments", "fa-calendar-check", async () => {
    let rows = await api("/appointments" + (is("patient") ? "" : "?limit=300"));
    return [card(is("doctor") ? "My appointments" : "Appointments", apptTable(rows, await names()), is("pharmacist", "lab") ? null : btn("Book appointment", () => bookForm()))];
  }],
  record: ["My Record", "fa-notes-medical", async () => {
    const r = await api(`/patients/${me.patient_id}/record`);
    return [card("Allergies", table([["Substance", "substance"]], r.allergies)), card("Conditions", table([["Condition", "name"]], r.conditions)),
      card("Visit history", table([["Date", "visit_date"], ["Doctor's note", "note_text"]], r.visit_notes)), card("Vital signs", table(vitalCols, r.vitals))];
  }],
  labs: ["Lab Results", "fa-flask", async () => [card("My lab results", table(labCols, await api(`/patients/${me.patient_id}/labs`)))]],
  meds: ["Medications", "fa-pills", async () => [card("My medications", table(myRxCols, await api(`/patients/${me.patient_id}/prescriptions`)))]],
  requests: ["Test Requests", "fa-vial", async () => [card("Laboratory requests", table(
    [["#", "request_id"], ["Patient", "patient"], ["Test", "test_type"], ["Doctor", "doctor"], ["Priority", r => badge(r.priority)], ["Status", r => badge(r.status)]],
    await api("/lab-requests"), r => {
      if (/completed|cancelled/.test(r.status)) return [];
      const set = s => act(`/lab-requests/${r.request_id}`, "PATCH", { status: s });
      if (is("lab")) return [r.status === "requested" ? btn("Sample collected", () => set("collected"), "ghost") : null, btn("Enter result", () => labForm(r.patient_id, r))];
      return is("doctor") ? [btn("Cancel", () => set("cancelled"), "danger")] : [];
    }))]],
  prescriptions: ["Prescriptions", "fa-prescription", async () => {
    const [rows, due] = await Promise.all([api("/reports/active-prescriptions"), api("/prescriptions/due-for-renewal?days=14")]);
    return [card("Active prescriptions", rxTable(rows, r => {
        if (is("pharmacist")) return [btn("Dispense", () => confirm(`Dispense ${r.medication} to ${r.patient}?`) && act(`/prescriptions/${r.rx_id}/dispense`, "POST", null, "Dispensed"))];
        if (is("doctor")) return [r.is_chronic ? btn("Renew", () => act(`/prescriptions/${r.rx_id}/renew`, "POST", { days: 180 }, "Renewed"), "ghost") : null,
          btn("Cancel", () => confirm("Cancel prescription?") && act(`/prescriptions/${r.rx_id}/cancel`, "POST"), "danger")];
        return [];
      })),
      card("Chronic refills due in 14 days", table([["Rx", "rx_id"], ["Medication", "medication"], ["Refill date", "next_renewal"]], due))];
  }],
  inventory: ["Inventory", "fa-boxes-stacked", async () => [card("Medication inventory", table(
    [["Drug", "drug_name"], ["Class", "drug_class"], ["Stock", r => r.stock <= r.reorder_threshold ? badge("low: " + r.stock) : r.stock], ["Minimum", "reorder_threshold"], ["Unit", "unit"]],
    await api("/inventory"), is("pharmacist", "admin") ? r => [
      btn("Restock", () => form("Restock " + r.drug_name, [{ n: "quantity", l: "Quantity received", t: "number", req: true }], d => api(`/inventory/${r.inventory_id}/restock`, "POST", d))),
      btn("History", async () => { const m = await api(`/inventory/${r.inventory_id}/movements`); const dlg = h("dialog", {}, h("h3", {}, r.drug_name), table([["When", x => stamp(x.moved_at)], ["Change", "delta"], ["Stock", "stock_after"]], m)); dlg.append(h("div", { class: "row" }, btn("Close", () => dlg.remove(), "ghost"))); document.body.append(dlg); dlg.showModal(); }, "ghost")] : null),
    is("pharmacist", "admin") ? btn("Add drug", () => form("Add drug", [{ n: "drug_name", l: "Name and strength", req: true }, { n: "generic_name", l: "Generic name" }, { n: "drug_class", l: "Class" },
      { n: "unit", l: "Unit", v: "tablet", req: true }, { n: "stock", l: "Stock", t: "number", v: 0 }, { n: "reorder_threshold", l: "Reorder at", t: "number", v: 10 }], d => api("/inventory", "POST", d))) : null)]],
  referrals: ["Referrals", "fa-share-from-square", async () => [card("Referrals", table(
    [["Date", r => day(r.created_at)], ["Patient", "patient"], ["From", "doctor"], ["Specialty", "specialty"], ["Reason", "reason"], ["Priority", r => badge(r.priority)]], await api("/referrals")))]],
  users: ["Users", "fa-users-gear", async () => {
    const roles = ["patient", "doctor", "nurse", "pharmacist", "lab", "registration", "admin"];
    return [card("User accounts", table([["ID", "user_id"], ["Login", "login_id"], ["Name", "full_name"], ["Role", "role"], ["Specialty", "specialty"], ["Status", r => badge(r.status)]],
      await api("/users?limit=500"), r => [
        r.user_id === me.user_id ? null : btn(r.status === "active" ? "Suspend" : "Activate", () => act("/users/" + r.user_id, "PATCH", { status: r.status === "active" ? "suspended" : "active" }), r.status === "active" ? "danger" : ""),
        btn("Unlock", () => act("/users/" + r.user_id, "PATCH", { unlock: true }), "ghost"),
        btn("Reset password", () => form("New password for " + r.login_id, [{ n: "new_password", l: "New password (8+)", t: "password", req: true }], d => api(`/users/${r.user_id}/reset-password`, "POST", d)), "ghost")]),
      btn("Add account", () => form("Add account", [{ n: "full_name", l: "Full name", req: true }, { n: "login_id", l: "Login", req: true }, { n: "password", l: "Password (8+)", t: "password", req: true },
        { n: "role", l: "Role", o: roles.filter(x => x !== "patient").map(x => [x, x]) }, { n: "specialty", l: "Specialty (doctors only)" }], d => api("/users", "POST", d))))];
  }],
  audit: ["Audit Log", "fa-shield-halved", async () => {
    const [v, log] = await Promise.all([api("/audit/verify"), api("/audit?limit=200")]);
    return [card("Integrity", badge(v.intact ? "Hash chain intact: yes" : "CRITICAL: chain broken at entry " + v.first_broken_audit_id)),
      card("Latest activity", table([["#", "audit_id"], ["When", r => stamp(r.logged_at)], ["User", "user_id"], ["Role", "role"], ["Action", "action"], ["Resource", "resource"]], log))];
  }],
  messages: ["Messages", "fa-envelope", async () => {
    const [dir, inbox] = await Promise.all([api("/directory"), api("/messages/inbox")]);
    const nm = Object.fromEntries(dir.map(u => [u.user_id, u.full_name]));
    const chat = h("div");
    const open = async id => {
      const msgs = await api("/messages/with/" + id);
      chat.replaceChildren(card(nm[id] || "Conversation", [msgs.map(m => h("div", { class: "msg" + (m.from_user_id === me.user_id ? " mine" : ""), dir: "auto" }, m.body, h("br"), h("small", {}, stamp(m.sent_at))))],
        btn("Reply", () => form("Message", [{ n: "body", l: "Text", t: "textarea", req: true }], d => api("/messages", "POST", { ...d, to_user_id: id }), "Sent"))));
    };
    return [card("Inbox (" + inbox.unread + " unread)", table([["From", r => nm[r.from_user_id] || "User " + r.from_user_id], ["Message", "body"], ["When", r => stamp(r.sent_at)]],
      inbox.messages, r => [btn("Open", () => open(r.from_user_id), "ghost")]),
      btn("New message", () => form("New message", [{ n: "to_user_id", l: "To", num: true, o: dir.map(u => [u.user_id, u.full_name + " (" + u.role + ")"]) }, { n: "body", l: "Text", t: "textarea", req: true }], d => api("/messages", "POST", d), "Sent"))), chat];
  }],
  notifications: ["Notifications", "fa-bell", async () => [card("Notifications", table([["When", r => stamp(r.created_at)], ["Type", "type"], ["Text", "text"], ["Read", r => badge(r.is_read ? "yes" : "requested")]],
    await api("/notifications")), btn("Mark all read", () => act("/notifications/read-all", "POST"), "ghost"))]],
};
const MENU = {
  patient: ["dashboard", "appointments", "record", "labs", "meds", "messages", "notifications"],
  doctor: ["dashboard", "patients", "appointments", "requests", "prescriptions", "referrals", "messages", "notifications"],
  nurse: ["dashboard", "patients", "appointments", "requests", "messages", "notifications"],
  pharmacist: ["dashboard", "patients", "prescriptions", "inventory", "messages", "notifications"],
  lab: ["dashboard", "requests", "patients", "messages", "notifications"],
  registration: ["dashboard", "patients", "appointments", "messages", "notifications"],
  admin: ["dashboard", "users", "patients", "appointments", "inventory", "referrals", "audit", "messages", "notifications"],
};
function go(p, patient = null) { page = p; openPatient = patient; return render(); }
let seq = 0;
async function render() {
  const n = ++seq;
  $("title").textContent = PAGES[page][0];
  $("nav").replaceChildren(...MENU[me.role].map(k => h("button", { type: "button", class: k === page ? "active" : "", onclick: () => go(k) }, h("i", { class: "fa-solid " + PAGES[k][1] }), PAGES[k][0])));
  try { const content = await PAGES[page][2](); if (n === seq) $("view").replaceChildren(...content); }
  catch (e) { if (n === seq) $("view").replaceChildren(card("Error", h("p", { class: "err" }, e.message))); }
}
(async () => {
  me = await api("/auth/me");
  $("who").textContent = me.full_name;
  $("role").textContent = me.specialty || me.role;
  $("logout").onclick = () => { sessionStorage.clear(); location.replace("/"); };
  $("pwd").onclick = () => form("Change password", [{ n: "old_password", l: "Current password", t: "password", req: true }, { n: "new_password", l: "New password (8+)", t: "password", req: true }], d => api("/auth/change-password", "POST", d), "Password changed");
  go("dashboard");
})();
