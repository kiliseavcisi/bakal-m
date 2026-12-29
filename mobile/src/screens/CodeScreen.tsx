import { AD } from '../core/i18n.ts';
import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, TextInput, View } from 'react-native';
import { formatPasswordInput, isValidPasswordFormat, isValidUsername, normalizePassword } from '../core/invite.ts';
import { api, changeServer, saveToken } from '../session.ts';
import { LangSwitch, Msg, useT } from './parts.tsx';
import { s } from './styles.ts';

export function CodeScreen({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
  const { t } = useT();
  const [user, setUser] = useState('');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    if (!api) { onBack(); return; }
    if (!isValidUsername(user)) { setErr('Kullanıcı adını muhasebecinizin verdiği gibi yazın.'); return; }
    if (!isValidPasswordFormat(pw)) { setErr('Parola 12 karakter olmalı (ör. ABCD-EFGH-JKMN).'); return; }
    setBusy(true); setErr('');
    try {
      const r = await api.login(user.trim().toLowerCase(), normalizePassword(pw), 'Telefon');
      await saveToken(r.token);
      setPw('');
      onDone();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Sunucudan beklenmeyen yanıt');
    } finally { setBusy(false); }
  }
  return (
    <View style={s.screen}>
      <View style={s.top}><Text style={s.small}>{AD}</Text><LangSwitch /></View>
      <Text style={s.h1}>{t('Giriş')}</Text>
      <Text style={s.p}>{t('Kullanıcı adı ve parolayı muhasebeciniz verir.')}</Text>
      <View><Text style={s.label}>{t('Kullanıcı adı')}</Text><TextInput style={s.input} value={user} onChangeText={setUser} autoCapitalize="none" autoCorrect={false} accessibilityLabel={t('Kullanıcı adı')} /></View>
      <View><Text style={s.label}>{t('Parola')}</Text><TextInput style={[s.input, { letterSpacing: 2 }]} value={pw} onChangeText={(x) => setPw(formatPasswordInput(x))} placeholder="ABCD-EFGH-JKMN" autoCapitalize="characters" autoCorrect={false} maxLength={14} accessibilityLabel={t('Parola')} /></View>
      {err ? <Msg tone="err" text={t(err)} /> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">{busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>{t('Giriş yap')}</Text>}</Pressable>
      <Pressable onPress={async () => { await changeServer(); onBack(); }} accessibilityRole="button"><Text style={s.link}>{t('Adresi değiştir')}</Text></Pressable>
    </View>
  );
}
