import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { api, setBase, setToken } from './api';
import { Btn, C, Card, Choice, Input, s } from './ui';

const SIGNUP = [['first_name', 'First name'], ['last_name', 'Last name'], ['date_of_birth', 'Date of birth (YYYY-MM-DD)'],
  ['national_number', 'National number'], ['phone', 'Phone'], ['login_id', 'Username'], ['password', 'Password (8+)']];

export default function Login({ onLogin }) {
  const [server, setServer] = useState('http://127.0.0.1:8000');
  const [form, setForm] = useState({ sex: 'male' });
  const [signup, setSignup] = useState(false);
  const [message, setMessage] = useState('');
  const set = key => value => setForm(f => ({ ...f, [key]: value }));

  useEffect(() => { AsyncStorage.getItem('server').then(v => v && setServer(v)).catch(() => {}); }, []);

  const connect = () => {
    setBase(server);
    setToken(null);
    AsyncStorage.setItem('server', server).catch(() => {});
    setMessage('');
  };
  const login = async () => {
    connect();
    try {
      const d = await api('/auth/login', 'POST', { login_id: (form.login_id || '').trim(), password: form.password || '' });
      setToken(d.access_token);
      onLogin(await api('/auth/me'));
    } catch (e) { setMessage(e.message); }
  };
  const create = async () => {
    connect();
    try {
      await api('/auth/signup', 'POST', form);
      setSignup(false);
      setMessage('Account created. You can log in now.');
    } catch (e) { setMessage(e.message); }
  };

  return (
    <ScrollView contentContainerStyle={{ padding: 20, maxWidth: 440, width: '100%', alignSelf: 'center' }} keyboardShouldPersistTaps="handled">
      <View style={{ alignItems: 'center', marginVertical: 16 }}>
        <Image source={require('../assets/logo.png')} style={{ width: 110, height: 110 }} resizeMode="contain" />
        <Text style={{ fontSize: 24, fontWeight: '700', color: C.ink }}>Hakeem</Text>
      </View>
      <Card title={signup ? 'Create patient account' : 'Log in'}>
        {signup ? <>
          {SIGNUP.map(([k, l]) => <Input key={k} placeholder={l} accessibilityLabel={l} value={form[k] || ''} onChangeText={set(k)} secureTextEntry={k === 'password'} />)}
          <Choice options={[['male', 'Male'], ['female', 'Female']]} value={form.sex} onChange={set('sex')} />
        </> : <>
          <Input placeholder="Username" accessibilityLabel="Username" value={form.login_id || ''} onChangeText={set('login_id')} />
          <Input placeholder="Password" accessibilityLabel="Password" secureTextEntry value={form.password || ''} onChangeText={set('password')} onSubmitEditing={login} />
        </>}
        {message ? <Text style={s.error}>{message}</Text> : null}
        <View style={s.row}>
          <Btn label={signup ? 'Sign up' : 'Log in'} onPress={signup ? create : login} />
          <Btn label={signup ? 'Back to login' : 'New patient'} kind="ghost" onPress={() => { setSignup(!signup); setMessage(''); }} />
        </View>
      </Card>
      <Card title="Server address">
        <Input value={server} onChangeText={setServer} accessibilityLabel="Server address" autoCorrect={false} />
        <Text style={s.mute}>On a phone, type the address of the computer that runs the server, for example http://192.168.1.10:8000</Text>
      </Card>
    </ScrollView>
  );
}
