import { AD } from '../core/i18n.ts';
import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, ScrollView, TextInput, View } from 'react-native';
import { formatPasswordInput, isValidPasswordFormat, isValidUsername, normalizePassword } from '../core/invite.ts';
import { api, changeServer, saveToken } from '../session.ts';
import { LangSwitch, Msg, useT } from './parts.tsx';
import { s } from './styles.ts';

export function CodeScreen({ given, ended, onDone, onBack }: { given: { username: string; password: string } | null; ended: boolean; onDone: () => void; onBack: () => void }) {
  const { t } = useT();
  const [user, setUser] = useState(given?.username ?? '');
  const [pw, setPw] = useState(given ? formatPasswordInput(given.password) : '');
  const [help, setHelp] = useState(false);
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
    <ScrollView contentContainerStyle={[s.screen, { flex: 0, flexGrow: 1, paddingBottom: 40 }]} keyboardShouldPersistTaps="handled">
      <View style={s.top}><Text style={s.small}>{AD}</Text><LangSwitch /></View>
      <Text style={s.h1}>{t('Giriş')}</Text>
      {ended ? <Msg tone="warn" text={t('Oturumunuz kapandı, yeniden giriş yapın.')} /> : null}
      <Text style={s.p}>{t('Kullanıcı adı ve parolayı muhasebeciniz verir.')}</Text>
      <View><Text style={s.label}>{t('Kullanıcı adı')}</Text><TextInput style={s.input} value={user} onChangeText={setUser} autoComplete="username" autoCapitalize="none" autoCorrect={false} accessibilityLabel={t('Kullanıcı adı')} /></View>
      <View><Text style={s.label}>{t('Parola')}</Text><TextInput style={[s.input, { letterSpacing: 2 }]} value={pw} onChangeText={(x) => setPw(formatPasswordInput(x))} placeholder="ABCD-EFGH-JKMN" autoComplete="off" autoCapitalize="characters" autoCorrect={false} maxLength={14} accessibilityLabel={t('Parola')} /></View>
      {err ? <Msg tone="err" text={t(err)} /> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">{busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>{t('Giriş yap')}</Text>}</Pressable>
      <Pressable onPress={() => setHelp(!help)} accessibilityRole="button" accessibilityState={{ expanded: help }}><Text style={s.link}>{t('Giremiyor musunuz?')}</Text></Pressable>
      {help ? <Text style={s.p}>{t('Parolanızı unuttuysanız muhasebecinizden yeni parola isteyin. Gönderdikleriniz silinmez.')}</Text> : null}
      <Pressable onPress={async () => { await changeServer(); onBack(); }} accessibilityRole="button"><Text style={s.link}>{t('Adresi değiştir')}</Text></Pressable>
    </ScrollView>
  );
}
