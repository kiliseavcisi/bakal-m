import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, TextInput, View } from 'react-native';
import { formatInviteInput, isValidInviteFormat, normalizeInviteCode } from '../core/invite.ts';
import { api, changeServer, saveToken } from '../session.ts';
import { s } from './styles.ts';

export function CodeScreen({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    if (!api) { setErr('Sunucu ayarlı değil'); return; }
    if (!isValidInviteFormat(text)) { setErr('Kod 10 karakter olmalı (örn. ABCDE-FGHJK).'); return; }
    setBusy(true); setErr('');
    try {
      const r = await api.redeem(normalizeInviteCode(text), 'Telefon');
      await saveToken(r.token);
      onDone();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Giriş yapılamadı');
    } finally { setBusy(false); }
  }
  return (
    <View style={s.screen}>
      <Text style={s.h1}>Davet kodu</Text>
      <Text style={s.p}>Muhasebecinizin verdiği tek kullanımlık kodu girin.</Text>
      <TextInput style={[s.input, { letterSpacing: 2 }]} value={text} onChangeText={(t) => setText(formatInviteInput(t))} placeholder="ABCDE-FGHJK" autoCapitalize="characters" autoCorrect={false} maxLength={11} accessibilityLabel="Davet kodu" />
      {err ? <Text style={s.err}>{err}</Text> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">
        {busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>Giriş yap</Text>}
      </Pressable>
      <Pressable onPress={async () => { await changeServer(); onBack(); }} accessibilityRole="button"><Text style={s.link}>Sunucu adresini değiştir</Text></Pressable>
    </View>
  );
}
