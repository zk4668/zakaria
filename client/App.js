import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { StatusBar } from 'expo-status-bar';
import { api, onSessionExpired, setToken } from './src/api';
import Login from './src/login';
import { MENU, PAGES } from './src/pages';
import { Btn, C, Card, Dialog, Ui, s } from './src/ui';

function Home({ me, logout, open, toast }) {
  const wide = useWindowDimensions().width >= 800;
  const [at, setAt] = useState({ page: 'dashboard', patient: null, n: 0 });
  const [view, setView] = useState(null);
  const seq = useRef(0);

  const go = useCallback((page, patient = null) => setAt(a => ({ page, patient, n: a.n + 1 })), []);
  const reload = useCallback(() => setAt(a => ({ ...a, n: a.n + 1 })), []);

  const form = (title, fields, submit, done = 'Saved', onChange) =>
    open({ title, form: { fields, submit, onChange, done: () => { toast(done); reload(); } } });
  const confirm = (title, yes) => open({ title, confirm: () => Promise.resolve(yes()).catch(e => toast(e.message, true)) });
  const act = async (path, method, body, done = 'Done') => { await api(path, method, body); toast(done); reload(); };

  useEffect(() => {
    const n = ++seq.current;
    const ctx = { me, is: (...r) => r.includes(me.role), go, open, form, confirm, act, patient: at.patient };
    PAGES[at.page][1](ctx)
      .then(draw => n === seq.current && setView({ key: `${at.page}:${at.patient}`, draw }))
      .catch(e => n === seq.current && setView({ key: 'error', draw: () => <Card title="Error"><Text style={s.error}>{e.message}</Text></Card> }));
  }, [at]); // eslint-disable-line react-hooks/exhaustive-deps

  const menu = MENU[me.role].map(k => (
    <Pressable key={k} accessibilityRole="tab" onPress={() => go(k)}
      style={{ paddingVertical: 10, paddingHorizontal: 14, borderRadius: 8, backgroundColor: k === at.page ? C.primary : 'transparent' }}>
      <Text style={{ color: k === at.page ? '#fff' : C.ink, fontWeight: '600' }}>{PAGES[k][0]}</Text>
    </Pressable>
  ));

  return (
    <View style={{ flex: 1 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: 12, backgroundColor: '#fff', borderBottomWidth: 1, borderColor: C.line }}>
        <View style={{ flex: 1 }}>
          <Text style={{ fontWeight: '700', color: C.ink }}>{me.full_name}</Text>
          <Text style={s.mute}>{me.specialty || me.role}</Text>
        </View>
        <Btn label="Password" kind="ghost" onPress={() => form('Change password', [{ n: 'old_password', l: 'Current password', t: 'password', req: true },
          { n: 'new_password', l: 'New password (8+)', t: 'password', req: true }], d => api('/auth/change-password', 'POST', d), 'Password changed')} />
        <Btn label="Log out" kind="ghost" onPress={logout} />
      </View>
      {wide ? null : (
        <View style={{ backgroundColor: '#fff' }}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ padding: 6, gap: 4 }}>{menu}</ScrollView>
        </View>
      )}
      <View style={{ flex: 1, flexDirection: 'row' }}>
        {wide ? <View style={{ width: 200, padding: 8, backgroundColor: '#fff', borderRightWidth: 1, borderColor: C.line }}>{menu}</View> : null}
        <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: 14, maxWidth: 1000, width: '100%' }} keyboardShouldPersistTaps="handled">
          {view ? <View key={view.key}>{view.draw()}</View> : <ActivityIndicator color={C.primary} />}
        </ScrollView>
      </View>
    </View>
  );
}

export default function App() {
  const [me, setMe] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [note, setNote] = useState(null);
  const timer = useRef(null);

  const toast = useCallback((text, bad) => {
    setNote({ text, bad });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setNote(null), 3500);
  }, []);
  const logout = useCallback(() => { setToken(null); setDialog(null); setMe(null); }, []);
  useEffect(() => onSessionExpired(logout), [logout]);

  return (
    <SafeAreaProvider>
      <SafeAreaView style={{ flex: 1, backgroundColor: C.bg }}>
        <StatusBar style="dark" />
        <Ui.Provider value={{ toast }}>
          {me ? <Home me={me} logout={logout} open={setDialog} toast={toast} /> : <Login onLogin={setMe} />}
          <Dialog dialog={dialog} close={() => setDialog(null)} />
          {note ? (
            <View style={{ position: 'absolute', left: 16, right: 16, bottom: 24, backgroundColor: note.bad ? C.bad : C.ok, padding: 12, borderRadius: 10 }}>
              <Text style={{ color: '#fff' }}>{note.text}</Text>
            </View>
          ) : null}
        </Ui.Provider>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
