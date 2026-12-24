import { createContext, useContext, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

export const C = { bg: '#f2f5f9', card: '#fff', ink: '#16233a', mute: '#6b7890', line: '#e3e8f0',
  primary: '#1565c0', bad: '#c62828', warn: '#b26a00', ok: '#2e7d32' };

export const Ui = createContext(null);
export const useUi = () => useContext(Ui);

export const day = s => (s ? String(s).slice(0, 10) : '-');
export const stamp = s => (s ? new Date(s).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '-');

export function Btn({ label, onPress, kind, disabled }) {
  const { toast } = useUi();
  const ghost = kind === 'ghost';
  return (
    <Pressable accessibilityRole="button" disabled={disabled}
      onPress={() => Promise.resolve(onPress()).catch(e => toast(e.message, true))}
      style={({ pressed }) => [s.btn, kind === 'danger' && { backgroundColor: C.bad }, ghost && s.ghost,
        (pressed || disabled) && { opacity: 0.6 }]}>
      <Text style={[s.btnText, ghost && { color: C.primary }]}>{label}</Text>
    </Pressable>
  );
}

export function Badge({ v }) {
  const t = String(v ?? '-');
  const color = /critical|urgent|suspended|cancelled|high/i.test(t) ? C.bad
    : /abnormal|low|no_show|requested|inactive/i.test(t) ? C.warn
    : /normal|active|completed|yes/i.test(t) ? C.ok : C.mute;
  return <Text style={[s.badge, { color, borderColor: color }]}>{t}</Text>;
}

export function Card({ title, actions, children }) {
  return (
    <View style={s.card}>
      <Text style={s.h2}>{title}</Text>
      {actions ? <View style={s.row}>{actions}</View> : null}
      {children}
    </View>
  );
}

// cols: [label, key | (row) => text or element]
export function List({ cols, rows, actions }) {
  if (!rows.length) return <Text style={s.mute}>Nothing to show.</Text>;
  return rows.map((r, i) => {
    const buttons = actions ? actions(r).filter(Boolean) : [];
    return (
      <View key={i} style={s.item}>
        {cols.map(([label, k]) => {
          const v = typeof k === 'function' ? k(r) : r[k] ?? '-';
          return (
            <View key={label} style={s.line}>
              <Text style={s.label}>{label}</Text>
              <View style={{ flex: 1 }}>
                {typeof v === 'object' ? v : <Text style={s.value}>{String(v)}</Text>}
              </View>
            </View>
          );
        })}
        {buttons.length ? <View style={s.row}>{buttons.map((b, j) => <View key={j}>{b}</View>)}</View> : null}
      </View>
    );
  });
}

export const Stats = ({ list }) => (
  <View style={s.row}>
    {list.map(([k, v]) => (
      <View key={k} style={s.stat}><Text style={s.statValue}>{String(v)}</Text><Text style={s.mute}>{k}</Text></View>
    ))}
  </View>
);

export function Input(props) {
  return <TextInput placeholderTextColor={C.mute} autoCapitalize="none" {...props}
    style={[s.input, props.multiline && { minHeight: 80, textAlignVertical: 'top' }, props.style]} />;
}

export function Choice({ options, value, onChange }) {
  return (
    <View style={s.row}>
      {options.map(([v, l]) => {
        const on = String(v) === String(value);
        return (
          <Pressable key={String(v)} accessibilityRole="button" onPress={() => onChange(String(v))} style={[s.chip, on && s.chipOn]}>
            <Text style={{ color: on ? '#fff' : C.ink }}>{l}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

// field: { n: name, l: label, t: type, o: [[value, label]] or (values) => options, req, v: default, num }
function Form({ spec, close }) {
  const first = f => {
    if (f.v !== undefined) return String(f.v);
    return Array.isArray(f.o) && f.o.length ? String(f.o[0][0]) : '';
  };
  const [values, setValues] = useState(() => Object.fromEntries(spec.fields.map(f => [f.n, first(f)])));
  const [extra, setExtra] = useState({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const set = async (name, v) => {
    const next = { ...values, [name]: v };
    setValues(next);
    if (!spec.onChange) return;
    try {
      const options = await spec.onChange(name, next);
      if (options) {
        setExtra(e => ({ ...e, ...options }));
        setValues(cur => ({ ...cur, ...Object.fromEntries(Object.entries(options).map(([k, o]) => [k, o.length ? String(o[0][0]) : ''])) }));
      }
    } catch (e) { setError(e.message); }
  };
  const save = async () => {
    setError('');
    const data = {};
    for (const f of spec.fields) {
      const v = String(values[f.n]).trim();
      if (f.req && !v) { setError(f.l + ' is required'); return; }
      if (v !== '') data[f.n] = f.t === 'number' || f.num ? Number(v) : v;
    }
    setBusy(true);
    try { await spec.submit(data); close(); spec.done(); }
    catch (e) { setError(e.message); setBusy(false); }
  };
  return (
    <>
      {spec.fields.map(f => (
        <View key={f.n}>
          <Text style={s.formLabel}>{f.l}{f.req ? ' *' : ''}</Text>
          {f.o || extra[f.n]
            ? <Choice options={extra[f.n] || f.o} value={values[f.n]} onChange={v => set(f.n, v)} />
            : <Input value={values[f.n]} onChangeText={v => set(f.n, v)} multiline={f.t === 'textarea'}
                secureTextEntry={f.t === 'password'} keyboardType={f.t === 'number' ? 'decimal-pad' : 'default'}
                placeholder={f.t === 'date' ? 'YYYY-MM-DD' : ''} accessibilityLabel={f.l} />}
        </View>
      ))}
      {error ? <Text style={s.error}>{error}</Text> : null}
      <View style={s.row}>
        <Btn label="Save" onPress={save} disabled={busy} />
        <Btn label="Close" kind="ghost" onPress={close} />
      </View>
    </>
  );
}

export function Dialog({ dialog, close }) {
  if (!dialog) return null;
  return (
    <Modal transparent animationType="fade" onRequestClose={close}>
      <View style={s.backdrop}>
        <View style={s.sheet}>
          <ScrollView keyboardShouldPersistTaps="handled">
            <Text style={s.h2}>{dialog.title}</Text>
            {dialog.form ? <Form spec={dialog.form} close={close} /> : null}
            {dialog.confirm ? (
              <View style={s.row}>
                <Btn label="Yes" kind="danger" onPress={() => { close(); return dialog.confirm(); }} />
                <Btn label="No" kind="ghost" onPress={close} />
              </View>
            ) : null}
            {dialog.content ? <>{dialog.content}<View style={s.row}><Btn label="Close" kind="ghost" onPress={close} /></View></> : null}
          </ScrollView>
        </View>
      </View>
    </Modal>
  );
}

export const s = StyleSheet.create({
  card: { backgroundColor: C.card, borderRadius: 12, padding: 14, marginBottom: 12, borderWidth: 1, borderColor: C.line },
  h2: { fontSize: 17, fontWeight: '700', color: C.ink, marginBottom: 8 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 6 },
  item: { borderTopWidth: 1, borderColor: C.line, paddingVertical: 8 },
  line: { flexDirection: 'row', gap: 8, paddingVertical: 2 },
  label: { width: 110, color: C.mute, fontSize: 13 },
  value: { color: C.ink },
  mute: { color: C.mute },
  btn: { backgroundColor: C.primary, borderRadius: 8, paddingVertical: 9, paddingHorizontal: 14, alignItems: 'center' },
  ghost: { backgroundColor: 'transparent', borderWidth: 1, borderColor: C.primary },
  btnText: { color: '#fff', fontWeight: '600' },
  badge: { alignSelf: 'flex-start', borderWidth: 1, borderRadius: 10, paddingHorizontal: 8, fontSize: 12 },
  stat: { backgroundColor: C.card, borderWidth: 1, borderColor: C.line, borderRadius: 12, padding: 12, minWidth: 130, flexGrow: 1 },
  statValue: { fontSize: 22, fontWeight: '700', color: C.primary },
  input: { borderWidth: 1, borderColor: C.line, borderRadius: 8, padding: 10, color: C.ink, backgroundColor: '#fff', marginVertical: 4 },
  formLabel: { color: C.mute, marginTop: 8 },
  chip: { borderWidth: 1, borderColor: C.line, borderRadius: 16, paddingVertical: 6, paddingHorizontal: 12 },
  chipOn: { backgroundColor: C.primary, borderColor: C.primary },
  error: { color: C.bad, marginTop: 8 },
  backdrop: { flex: 1, backgroundColor: '#0008', justifyContent: 'center', padding: 16 },
  sheet: { backgroundColor: '#fff', borderRadius: 14, padding: 16, maxHeight: '90%', width: '100%', maxWidth: 560, alignSelf: 'center' },
});
