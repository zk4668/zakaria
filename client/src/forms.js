import { api } from './api';

const opts = (rows, value, label) => rows.map(r => [r[value], typeof label === 'function' ? label(r) : r[label]]);
const PRIORITY = [['routine', 'Routine'], ['urgent', 'Urgent']];

// every helper receives ctx = { me, form, is }
export async function bookForm({ form, is }, patientId) {
  const [docs, patients] = await Promise.all([api('/doctors'), is('patient') || patientId ? [] : api('/patients?limit=200')]);
  if (!docs.length) throw new Error('No doctors found');
  const fields = [];
  if (!is('patient') && !patientId) fields.push({ n: 'patient_id', l: 'Patient', num: true, o: opts(patients, 'patient_id', 'full_name') });
  fields.push({ n: 'doctor_id', l: 'Doctor', num: true, o: opts(docs, 'user_id', d => d.full_name + ' - ' + d.specialty) },
    { n: 'appt_date', l: 'Date (closed Fri & Sat)', t: 'date', req: true },
    { n: 'appt_time', l: 'Free time (choose a date first)', req: true, o: [] },
    { n: 'reason', l: 'Reason' });
  form('Book appointment', fields, d => api('/appointments', 'POST', patientId ? { ...d, patient_id: patientId } : d), 'Appointment booked',
    async (name, values) => {
      if ((name !== 'appt_date' && name !== 'doctor_id') || !/^\d{4}-\d{2}-\d{2}$/.test(values.appt_date)) return null;
      const r = await api(`/doctors/${values.doctor_id}/slots?day=${values.appt_date}`);
      return { appt_time: r.free_slots.map(t => [t, t]) };
    });
}

export async function rxForm({ form }, patientId) {
  const inv = await api('/inventory');
  form('New prescription', [
    { n: 'inventory_id', l: 'Medication', num: true, o: opts(inv, 'inventory_id', i => `${i.drug_name} (stock ${i.stock})`) },
    { n: 'dosage', l: 'Dosage instructions', req: true }, { n: 'quantity', l: 'Quantity', t: 'number', v: 30, req: true },
    { n: 'days_valid', l: 'Valid for (days)', t: 'number', v: 180 }, { n: 'is_chronic', l: 'Chronic medication', o: [['false', 'No'], ['true', 'Yes']] },
    { n: 'override_reason', l: 'Override reason (only if a safety warning appears)', t: 'textarea' }],
    async d => {
      try {
        await api('/prescriptions', 'POST', { ...d, patient_id: patientId, is_chronic: d.is_chronic === 'true' });
      } catch (e) {
        const sc = e.detail && e.detail.screening;
        if (!sc) throw e;
        throw new Error(['SAFETY WARNING', ...sc.allergy_conflicts.map(a => 'Allergy: ' + a),
          ...sc.interactions.map(i => `${i.severity}: ${i.substance_a} + ${i.substance_b}`), 'To continue, write an override reason.'].join('\n'));
      }
    }, 'Prescription created');
}

export const vitalsForm = ({ form }, id) => form('Record vital signs', [
  { n: 'blood_pressure', l: 'Blood pressure (120/80)' }, { n: 'heart_rate', l: 'Heart rate', t: 'number' },
  { n: 'temp_c', l: 'Temperature °C', t: 'number' }, { n: 'spo2', l: 'SpO₂ %', t: 'number' }], d => api(`/patients/${id}/vitals`, 'POST', d));

export const labForm = ({ form }, id, req) => form('Enter lab result', [
  { n: 'lab_type', l: 'Test', v: req ? req.test_type : '', req: true }, { n: 'value', l: 'Result (as printed)', req: true },
  { n: 'value_num', l: 'Numeric value (used for the flag)', t: 'number' }, { n: 'ref_range', l: 'Reference range (<130 or 13.5-17.5)' },
  { n: 'flag', l: 'Flag', o: [['', 'Automatic'], ['normal', 'Normal'], ['low', 'Low'], ['high', 'High'], ['critical', 'Critical']] }],
  d => api(`/patients/${id}/labs${req ? '?request_id=' + req.request_id : ''}`, 'POST', d));

export const textForm = ({ form }, title, path, key) =>
  form(title, [{ n: key, l: 'Text', t: 'textarea', req: true }], d => api(path, 'POST', d));

export const labRequestForm = ({ form }, id) => form('Request lab test',
  [{ n: 'test_type', l: 'Test', req: true }, { n: 'priority', l: 'Priority', o: PRIORITY }],
  d => api(`/patients/${id}/lab-requests`, 'POST', d));

export async function referForm({ form }, id) {
  const specs = [...new Set((await api('/doctors')).map(d => d.specialty))];
  form('Refer to specialist', [{ n: 'specialty', l: 'Specialty', o: specs.map(x => [x, x]) },
    { n: 'priority', l: 'Priority', o: PRIORITY }, { n: 'reason', l: 'Reason', t: 'textarea', req: true }],
    d => api(`/patients/${id}/referrals`, 'POST', d));
}

export const patientFields = (p = {}) => [
  { n: 'full_name', l: 'Full name', req: true, v: p.full_name || '' }, { n: 'phone', l: 'Phone (+9627...)', v: p.phone || '' },
  { n: 'insurance_provider', l: 'Insurance provider', v: p.insurance_provider || '' }, { n: 'policy_no', l: 'Policy number', v: p.policy_no || '' },
  { n: 'insurance_status', l: 'Insurance status', v: p.insurance_status || 'none', o: [['none', 'None'], ['active', 'Active'], ['expired', 'Expired']] }];

export async function registerForm({ form }) {
  const docs = await api('/doctors');
  form('Register new patient', [
    { n: 'national_number', l: 'National number (10 digits)', req: true }, { n: 'date_of_birth', l: 'Date of birth', t: 'date', req: true },
    { n: 'sex', l: 'Sex', o: [['male', 'Male'], ['female', 'Female']] },
    { n: 'primary_doctor_id', l: 'Primary doctor', num: true, o: [['', 'None'], ...opts(docs, 'user_id', 'full_name')] },
    ...patientFields(), { n: 'login_id', l: 'Portal username (optional)' }, { n: 'password', l: 'Portal password (8+ characters)', t: 'password' }],
    d => api('/patients', 'POST', d), 'Patient registered');
}
