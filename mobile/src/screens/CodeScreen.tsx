import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, TextInput, View } from 'react-native';
import { formatPasswordInput, isValidPasswordFormat, isValidUsername, normalizePassword } from '../core/invite.ts';
import { api, changeServer, saveToken } from '../session.ts';
import { s } from './styles.ts';

export function CodeScreen({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
  const [user, setUser] = useState('');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    if (!api) { setErr('Sunucu ayarlı değil'); return; }
    if (!isValidUsername(user)) { setErr('Kullanıcı adını muhasebecinizin verdiği gibi girin.'); return; }
    if (!isValidPasswordFormat(pw)) { setErr('Parola 12 karakter olmalı (örn. ABCD-EFGH-JKMN).'); return; }
    setBusy(true); setErr('');
    try {
      const r = await api.login(user.trim().toLowerCase(), normalizePassword(pw), 'Telefon');
      await saveToken(r.token);
      setPw('');
      onDone();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Giriş yapılamadı');
    } finally { setBusy(false); }
  }
  return (
    <View style={s.screen}>
      <Text style={s.h1}>Giriş</Text>
      <Text style={s.p}>Muhasebecinizin verdiği kullanıcı adı ve parolayı girin.</Text>
      <TextInput style={s.input} value={user} onChangeText={setUser} placeholder="kullanıcı adı" autoCapitalize="none" autoCorrect={false} accessibilityLabel="Kullanıcı adı" />
      <TextInput style={[s.input, { letterSpacing: 2 }]} value={pw} onChangeText={(t) => setPw(formatPasswordInput(t))} placeholder="ABCD-EFGH-JKMN" autoCapitalize="characters" autoCorrect={false} maxLength={14} accessibilityLabel="Parola" />
      {err ? <Text style={s.err}>{err}</Text> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">
        {busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>Giriş yap</Text>}
      </Pressable>
      <Pressable onPress={async () => { await changeServer(); onBack(); }} accessibilityRole="button"><Text style={s.link}>Sunucu adresini değiştir</Text></Pressable>
    </View>
  );
}
