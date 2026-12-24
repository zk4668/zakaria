import { useState } from 'react';
import { Text, View } from 'react-native';
import { api } from './api';
import * as F from './forms';
import { Badge, Btn, C, Card, Input, List, Stats, day, s, stamp } from './ui';

// Each page: load(ctx) fetches the data and returns a function that draws it.

const names = async ({ is }) => {
  const [d, p] = await Promise.all([api('/doctors'), is('patient') ? [] : api('/patients?limit=200')]);
  return { d: Object.fromEntries(d.map(x => [x.user_id, x.full_name])), p: Object.fromEntries(p.map(x => [x.patient_id, x.full_name])) };
};

const apptList = (ctx, rows, nm) => (
  <List rows={rows} cols={[['Date', 'appt_date'], ['Time', r => r.appt_time.slice(0, 5)],
    ['Patient', r => r.patient || nm.p[r.patient_id] || '-'], ['Doctor', r => r.doctor || nm.d[r.doctor_id] || '-'],
    ['Reason', 'reason'], ['Status', r => <Badge v={r.status || 'scheduled'} />]]}
    actions={r => {
      if ((r.status && r.status !== 'scheduled') || ctx.is('pharmacist', 'lab')) return [];
      const set = status => ctx.act(`/appointments/${r.appointment_id}/status`, 'PATCH', { status });
      const out = [<Btn label="Cancel" kind="danger" onPress={() => ctx.confirm('Cancel this appointment?', () => set('cancelled'))} />];
      if (ctx.is('doctor', 'nurse')) out.unshift(<Btn label="Completed" kind="ghost" onPress={() => set('completed')} />,
        <Btn label="No show" kind="ghost" onPress={() => set('no_show')} />);
      return out;
    }} />
);

const labCols = [['Test', 'lab_type'], ['Result', 'value'], ['Reference', 'ref_range'], ['Flag', r => <Badge v={r.flag} />], ['Date', 'result_date']];
const vitalCols = [['When', r => stamp(r.recorded_at)], ['BP', 'blood_pressure'], ['HR', 'heart_rate'], ['Temp', 'temp_c'], ['SpO₂', 'spo2'], ['Flag', r => <Badge v={r.flag} />]];
const myRxCols = [['Medication', 'medication'], ['Dosage', 'dosage'], ['Status', r => <Badge v={r.status} />], ['Valid until', 'expires_on'], ['Next refill', r => day(r.next_renewal)]];
const rxCols = [['Patient', 'patient'], ['Medication', 'medication'], ['Dosage', 'dosage'], ['Qty', 'quantity'], ['Doctor', 'doctor'], ['Expires', 'expires_on'], ['Next refill', r => day(r.next_renewal)]];

const cancelRx = (ctx, id) => (
  <Btn label="Cancel" kind="danger" onPress={() => ctx.confirm('Cancel prescription?', () => ctx.act(`/prescriptions/${id}/cancel`, 'POST'))} />
);

async function recordView(ctx, id) {
  const { is, go, form, confirm, act } = ctx;
  const back = <Btn key="back" label="← Back" kind="ghost" onPress={() => go('patients')} />;
  if (is('registration', 'lab')) {
    const p = await api('/patients/' + id);
    const labs = is('lab') ? await api(`/patients/${id}/labs`) : null;
    return () => (
      <>
        <Card title={p.full_name} actions={<>
          {back}
          {is('registration') ? <>
            <Btn label="Edit" onPress={() => form('Edit patient', F.patientFields(p), d => api('/patients/' + id, 'PATCH', d))} />
            <Btn label="Book appointment" onPress={() => F.bookForm(ctx, id)} />
          </> : null}
        </>}>
          <List rows={[p]} cols={[['National no.', 'national_number'], ['Born', 'date_of_birth'], ['Sex', 'sex'], ['Phone', 'phone'], ['Insurance', 'insurance_status']]} />
        </Card>
        {labs ? <Card title="Lab results"><List cols={labCols} rows={labs} /></Card> : null}
      </>
    );
  }
  const [r, info, nursing] = await Promise.all([api(`/patients/${id}/record`), api('/patients/' + id),
    is('doctor', 'nurse', 'admin') ? api(`/patients/${id}/nursing-notes`) : []]);
  const p = r.patient, sm = info.summary;
  const named = (title, items, key, idKey, path, addPath, canAdd, canDelete) => (
    <Card title={title} actions={canAdd ? <Btn label="Add" onPress={() => form('Add ' + title.toLowerCase(),
      [{ n: 'name', l: 'Name', req: true }], d => api(addPath, 'POST', d))} /> : null}>
      <List rows={items} cols={[['Name', key]]} actions={canDelete
        ? x => [<Btn label="Remove" kind="danger" onPress={() => confirm('Remove?', () => act(path + x[idKey], 'DELETE'))} />] : null} />
    </Card>
  );
  return () => (
    <>
      <Card title={p.full_name} actions={<>
        {back}
        {is('doctor', 'nurse') ? <Btn label="Vitals" onPress={() => F.vitalsForm(ctx, id)} /> : null}
        {is('nurse') ? <Btn label="Nursing note" onPress={() => F.textForm(ctx, 'Nursing note', `/patients/${id}/nursing-notes`, 'note_text')} /> : null}
        {is('doctor') ? <>
          <Btn label="Visit note" onPress={() => F.textForm(ctx, 'Visit note', `/patients/${id}/notes`, 'note_text')} />
          <Btn label="Prescribe" onPress={() => F.rxForm(ctx, id)} />
          <Btn label="Request lab" onPress={() => F.labRequestForm(ctx, id)} />
          <Btn label="Lab result" onPress={() => F.labForm(ctx, id)} />
          <Btn label="Refer" onPress={() => F.referForm(ctx, id)} />
        </> : null}
      </>}>
        <Stats list={[['Age', sm.age], ['Sex', p.sex], ['Risk score', p.risk_score + ' / 100'], ['Risk level', sm.risk_level]]} />
        <Text style={s.value}>National no. {p.national_number} · Primary doctor: {sm.primary_doctor || '-'}</Text>
        {p.care_plan ? <Text style={s.value}>Care plan: {p.care_plan}</Text> : null}
      </Card>
      {named('Allergies', r.allergies, 'substance', 'allergy_id', '/allergies/', `/patients/${id}/allergies`, is('doctor', 'nurse', 'pharmacist'), is('doctor'))}
      {named('Conditions', r.conditions, 'name', 'condition_id', '/conditions/', `/patients/${id}/conditions`, is('doctor'), is('doctor'))}
      <Card title="Vital signs"><List cols={vitalCols} rows={r.vitals} /></Card>
      <Card title="Lab results"><List cols={labCols} rows={r.lab_results} /></Card>
      <Card title="Prescriptions">
        <List cols={myRxCols} rows={r.prescriptions} actions={is('doctor') ? x => (x.status === 'active' ? [cancelRx(ctx, x.rx_id)] : []) : null} />
      </Card>
      {!is('pharmacist') ? <>
        <Card title="Doctor visit notes"><List cols={[['Date', 'visit_date'], ['Note', 'note_text']]} rows={r.visit_notes} /></Card>
        <Card title="Nursing notes"><List cols={[['When', x => stamp(x.created_at)], ['Nurse', 'nurse'], ['Note', 'note_text']]} rows={nursing} /></Card>
      </> : null}
    </>
  );
}

function PatientSearch({ ctx, rows }) {
  const [query, setQuery] = useState('');
  const q = query.toLowerCase();
  const found = rows.filter(r => !q || (r.full_name + r.national_number + r.patient_id).toLowerCase().includes(q));
  return (
    <Card title="Patient records" actions={ctx.is('registration', 'admin', 'nurse', 'doctor')
      ? <Btn label="Register patient" onPress={() => F.registerForm(ctx)} /> : null}>
      <Input placeholder="Search name, national number or ID" value={query} onChangeText={setQuery} />
      <List rows={found} cols={[['ID', 'patient_id'], ['Name', 'full_name'], ['National no.', 'national_number'], ['Phone', 'phone']]}
        actions={r => [<Btn label="Open" kind="ghost" onPress={() => ctx.go('patients', r.patient_id)} />]} />
    </Card>
  );
}

function Messages({ ctx, dir, inbox }) {
  const [chat, setChat] = useState(null);
  const nm = Object.fromEntries(dir.map(u => [u.user_id, u.full_name]));
  const open = async id => setChat({ id, messages: await api('/messages/with/' + id) });
  const send = (title, fields, extra) => ctx.form(title, fields, async d => {
    await api('/messages', 'POST', { ...d, ...extra });
    setChat(null);
  }, 'Sent');
  const body = { n: 'body', l: 'Text', t: 'textarea', req: true };
  return (
    <>
      <Card title={`Inbox (${inbox.unread} unread)`} actions={<Btn label="New message" onPress={() => send('New message',
        [{ n: 'to_user_id', l: 'To', num: true, o: dir.map(u => [u.user_id, `${u.full_name} (${u.role})`]) }, body])} />}>
        <List rows={inbox.messages} cols={[['From', r => nm[r.from_user_id] || 'User ' + r.from_user_id], ['Message', 'body'], ['When', r => stamp(r.sent_at)]]}
          actions={r => [<Btn label="Open" kind="ghost" onPress={() => open(r.from_user_id)} />]} />
      </Card>
      {chat ? (
        <Card title={nm[chat.id] || 'Conversation'} actions={<Btn label="Reply" onPress={() => send('Message', [body], { to_user_id: chat.id })} />}>
          {chat.messages.map((m, i) => {
            const mine = m.from_user_id === ctx.me.user_id;
            return (
              <View key={i} style={{ alignSelf: mine ? 'flex-end' : 'flex-start', backgroundColor: mine ? '#e3f0fd' : C.bg, borderRadius: 10, padding: 8, marginVertical: 3, maxWidth: '85%' }}>
                <Text style={s.value}>{m.body}</Text>
                <Text style={[s.mute, { fontSize: 11 }]}>{stamp(m.sent_at)}</Text>
              </View>
            );
          })}
        </Card>
      ) : null}
    </>
  );
}

export const PAGES = {
  dashboard: ['Dashboard', async ctx => {
    const { is, me, go } = ctx;
    if (is('patient')) {
      const [appts, rx, n, nm] = await Promise.all([api('/appointments'), api(`/patients/${me.patient_id}/prescriptions?only_active=true`), api('/notifications?unread_only=true'), names(ctx)]);
      const next = appts.filter(a => a.status === 'scheduled').reverse();
      return () => (
        <>
          <Stats list={[['Upcoming appointments', next.length], ['Active medications', rx.length], ['Unread notifications', n.length]]} />
          <Card title="Upcoming appointments" actions={<Btn label="Book appointment" onPress={() => F.bookForm(ctx)} />}>{apptList(ctx, next, nm)}</Card>
          <Card title="My medications"><List cols={myRxCols} rows={rx} /></Card>
        </>
      );
    }
    const [up, n, high, low, requests] = await Promise.all([
      api('/reports/upcoming-appointments'), api('/notifications?unread_only=true'),
      is('doctor', 'nurse', 'admin') ? api('/patients/high-risk?min_score=30') : null,
      is('pharmacist', 'admin') ? api('/inventory/low-stock') : null,
      is('lab') ? api('/lab-requests') : null]);
    const list = [['Upcoming appointments', up.length], ['Unread notifications', n.length]];
    if (high) list.push(['Medium / high risk patients', high.length]);
    if (low) list.push(['Low stock items', low.length]);
    if (requests) list.push(['Open test requests', requests.filter(x => !/completed|cancelled/.test(x.status)).length]);
    return () => (
      <>
        <Stats list={list} />
        {high ? <Card title="Patients to watch (risk 30+)"><List rows={high} cols={[['Patient', 'full_name'], ['Risk', r => <Badge v={r.risk_score} />]]}
          actions={r => [<Btn label="Open" kind="ghost" onPress={() => go('patients', r.patient_id)} />]} /></Card> : null}
        {low ? <Card title="Low stock"><List rows={low} cols={[['Drug', 'drug_name'], ['Stock', 'stock'], ['Minimum', 'reorder_threshold']]} /></Card> : null}
        <Card title="Upcoming appointments">{apptList(ctx, up, { p: {}, d: {} })}</Card>
      </>
    );
  }],
  patients: ['Patients', async ctx => {
    if (ctx.patient) return recordView(ctx, ctx.patient);
    const rows = await api('/patients?limit=200');
    return () => <PatientSearch ctx={ctx} rows={rows} />;
  }],
  appointments: ['Appointments', async ctx => {
    const [rows, nm] = await Promise.all([api('/appointments' + (ctx.is('patient') ? '' : '?limit=300')), names(ctx)]);
    return () => (
      <Card title={ctx.is('doctor') ? 'My appointments' : 'Appointments'}
        actions={ctx.is('pharmacist', 'lab') ? null : <Btn label="Book appointment" onPress={() => F.bookForm(ctx)} />}>
        {apptList(ctx, rows, nm)}
      </Card>
    );
  }],
  record: ['My Record', async ({ me }) => {
    const r = await api(`/patients/${me.patient_id}/record`);
    return () => (
      <>
        <Card title="Allergies"><List cols={[['Substance', 'substance']]} rows={r.allergies} /></Card>
        <Card title="Conditions"><List cols={[['Condition', 'name']]} rows={r.conditions} /></Card>
        <Card title="Visit history"><List cols={[['Date', 'visit_date'], ["Doctor's note", 'note_text']]} rows={r.visit_notes} /></Card>
        <Card title="Vital signs"><List cols={vitalCols} rows={r.vitals} /></Card>
      </>
    );
  }],
  labs: ['Lab Results', async ({ me }) => {
    const rows = await api(`/patients/${me.patient_id}/labs`);
    return () => <Card title="My lab results"><List cols={labCols} rows={rows} /></Card>;
  }],
  meds: ['Medications', async ({ me }) => {
    const rows = await api(`/patients/${me.patient_id}/prescriptions`);
    return () => <Card title="My medications"><List cols={myRxCols} rows={rows} /></Card>;
  }],
  requests: ['Test Requests', async ctx => {
    const rows = await api('/lab-requests');
    return () => (
      <Card title="Laboratory requests">
        <List rows={rows} cols={[['#', 'request_id'], ['Patient', 'patient'], ['Test', 'test_type'], ['Doctor', 'doctor'],
          ['Priority', r => <Badge v={r.priority} />], ['Status', r => <Badge v={r.status} />]]}
          actions={r => {
            if (/completed|cancelled/.test(r.status)) return [];
            const set = status => ctx.act(`/lab-requests/${r.request_id}`, 'PATCH', { status });
            if (ctx.is('lab')) return [r.status === 'requested' ? <Btn label="Sample collected" kind="ghost" onPress={() => set('collected')} /> : null,
              <Btn label="Enter result" onPress={() => F.labForm(ctx, r.patient_id, r)} />];
            return ctx.is('doctor') ? [<Btn label="Cancel" kind="danger" onPress={() => set('cancelled')} />] : [];
          }} />
      </Card>
    );
  }],
  prescriptions: ['Prescriptions', async ctx => {
    const [rows, due] = await Promise.all([api('/reports/active-prescriptions'), api('/prescriptions/due-for-renewal?days=14')]);
    return () => (
      <>
        <Card title="Active prescriptions">
          <List cols={rxCols} rows={rows} actions={r => {
            if (ctx.is('pharmacist')) return [<Btn label="Dispense" onPress={() => ctx.confirm(`Dispense ${r.medication} to ${r.patient}?`,
              () => ctx.act(`/prescriptions/${r.rx_id}/dispense`, 'POST', null, 'Dispensed'))} />];
            if (ctx.is('doctor')) return [r.is_chronic ? <Btn label="Renew" kind="ghost" onPress={() => ctx.act(`/prescriptions/${r.rx_id}/renew`, 'POST', { days: 180 }, 'Renewed')} /> : null,
              cancelRx(ctx, r.rx_id)];
            return [];
          }} />
        </Card>
        <Card title="Chronic refills due in 14 days"><List cols={[['Rx', 'rx_id'], ['Medication', 'medication'], ['Refill date', 'next_renewal']]} rows={due} /></Card>
      </>
    );
  }],
  inventory: ['Inventory', async ctx => {
    const { is, form, open } = ctx;
    const rows = await api('/inventory');
    const restock = r => form('Restock ' + r.drug_name, [{ n: 'quantity', l: 'Quantity received', t: 'number', req: true }], d => api(`/inventory/${r.inventory_id}/restock`, 'POST', d));
    const history = async r => {
      const m = await api(`/inventory/${r.inventory_id}/movements`);
      open({ title: r.drug_name, content: <List cols={[['When', x => stamp(x.moved_at)], ['Change', 'delta'], ['Stock', 'stock_after']]} rows={m} /> });
    };
    const add = () => form('Add drug', [{ n: 'drug_name', l: 'Name and strength', req: true }, { n: 'generic_name', l: 'Generic name' }, { n: 'drug_class', l: 'Class' },
      { n: 'unit', l: 'Unit', v: 'tablet', req: true }, { n: 'stock', l: 'Stock', t: 'number', v: 0 }, { n: 'reorder_threshold', l: 'Reorder at', t: 'number', v: 10 }],
      d => api('/inventory', 'POST', d));
    return () => (
      <Card title="Medication inventory" actions={is('pharmacist', 'admin') ? <Btn label="Add drug" onPress={add} /> : null}>
        <List rows={rows} cols={[['Drug', 'drug_name'], ['Class', 'drug_class'], ['Stock', r => (r.stock <= r.reorder_threshold ? <Badge v={'low: ' + r.stock} /> : r.stock)], ['Minimum', 'reorder_threshold'], ['Unit', 'unit']]}
          actions={is('pharmacist', 'admin') ? r => [<Btn label="Restock" onPress={() => restock(r)} />, <Btn label="History" kind="ghost" onPress={() => history(r)} />] : null} />
      </Card>
    );
  }],
  referrals: ['Referrals', async () => {
    const rows = await api('/referrals');
    return () => <Card title="Referrals"><List rows={rows} cols={[['Date', r => day(r.created_at)], ['Patient', 'patient'], ['From', 'doctor'], ['Specialty', 'specialty'], ['Reason', 'reason'], ['Priority', r => <Badge v={r.priority} />]]} /></Card>;
  }],
  users: ['Users', async ctx => {
    const { me, form, act } = ctx;
    const rows = await api('/users?limit=500');
    const roles = ['doctor', 'nurse', 'pharmacist', 'lab', 'registration', 'admin'];
    const add = () => form('Add account', [{ n: 'full_name', l: 'Full name', req: true }, { n: 'login_id', l: 'Login', req: true }, { n: 'password', l: 'Password (8+)', t: 'password', req: true },
      { n: 'role', l: 'Role', o: roles.map(x => [x, x]) }, { n: 'specialty', l: 'Specialty (doctors only)' }], d => api('/users', 'POST', d));
    const reset = r => form('New password for ' + r.login_id, [{ n: 'new_password', l: 'New password (8+)', t: 'password', req: true }], d => api(`/users/${r.user_id}/reset-password`, 'POST', d));
    return () => (
      <Card title="User accounts" actions={<Btn label="Add account" onPress={add} />}>
        <List rows={rows} cols={[['ID', 'user_id'], ['Login', 'login_id'], ['Name', 'full_name'], ['Role', 'role'], ['Specialty', 'specialty'], ['Status', r => <Badge v={r.status} />]]}
          actions={r => [
            r.user_id === me.user_id ? null : <Btn label={r.status === 'active' ? 'Suspend' : 'Activate'} kind={r.status === 'active' ? 'danger' : undefined}
              onPress={() => act('/users/' + r.user_id, 'PATCH', { status: r.status === 'active' ? 'suspended' : 'active' })} />,
            <Btn label="Unlock" kind="ghost" onPress={() => act('/users/' + r.user_id, 'PATCH', { unlock: true })} />,
            <Btn label="Reset password" kind="ghost" onPress={() => reset(r)} />,
          ]} />
      </Card>
    );
  }],
  audit: ['Audit Log', async () => {
    const [v, log] = await Promise.all([api('/audit/verify'), api('/audit?limit=200')]);
    return () => (
      <>
        <Card title="Integrity"><Badge v={v.intact ? 'Hash chain intact: yes' : 'CRITICAL: chain broken at entry ' + v.first_broken_audit_id} /></Card>
        <Card title="Latest activity"><List rows={log} cols={[['#', 'audit_id'], ['When', r => stamp(r.logged_at)], ['User', 'user_id'], ['Role', 'role'], ['Action', 'action'], ['Resource', 'resource']]} /></Card>
      </>
    );
  }],
  messages: ['Messages', async ctx => {
    const [dir, inbox] = await Promise.all([api('/directory'), api('/messages/inbox')]);
    return () => <Messages ctx={ctx} dir={dir} inbox={inbox} />;
  }],
  notifications: ['Notifications', async ctx => {
    const rows = await api('/notifications');
    return () => (
      <Card title="Notifications" actions={<Btn label="Mark all read" kind="ghost" onPress={() => ctx.act('/notifications/read-all', 'POST')} />}>
        <List rows={rows} cols={[['When', r => stamp(r.created_at)], ['Type', 'type'], ['Text', 'text'], ['Read', r => <Badge v={r.is_read ? 'yes' : 'requested'} />]]} />
      </Card>
    );
  }],
};

export const MENU = {
  patient: ['dashboard', 'appointments', 'record', 'labs', 'meds', 'messages', 'notifications'],
  doctor: ['dashboard', 'patients', 'appointments', 'requests', 'prescriptions', 'referrals', 'messages', 'notifications'],
  nurse: ['dashboard', 'patients', 'appointments', 'requests', 'messages', 'notifications'],
  pharmacist: ['dashboard', 'patients', 'prescriptions', 'inventory', 'messages', 'notifications'],
  lab: ['dashboard', 'requests', 'patients', 'messages', 'notifications'],
  registration: ['dashboard', 'patients', 'appointments', 'messages', 'notifications'],
  admin: ['dashboard', 'users', 'patients', 'appointments', 'inventory', 'referrals', 'audit', 'messages', 'notifications'],
};
