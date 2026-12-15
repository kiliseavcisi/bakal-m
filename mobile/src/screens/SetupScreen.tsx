import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, TextInput, View } from 'react-native';
import { normalizeServerUrl } from '../core/url.ts';
import { makeApi, saveServer } from '../session.ts';
import { C } from '../theme.ts';
import { s } from './styles.ts';

export function SetupScreen({ onDone }: { onDone: () => void }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    const url = normalizeServerUrl(text);
    if (!url) { setErr('Adres geçersiz. Örnek: 192.168.1.20:3000'); return; }
    setBusy(true); setErr('');
    const ok = await makeApi(url).health();
    if (!ok) { setBusy(false); setErr('Muhasebe sunucusuna ulaşılamadı. Telefon ve bilgisayar aynı Wi-Fi\'de mi? Adres doğru mu?'); return; }
    await saveServer(url);
    setBusy(false); onDone();
  }
  return (
    <View style={s.screen}>
      <Text style={s.h1}>Sunucu adresi</Text>
      <Text style={s.p}>Muhasebecinizin bilgisayarındaki programda “Telefon bağlantı adresi” menüsünde yazan adresi girin.</Text>
      <TextInput style={s.input} value={text} onChangeText={setText} placeholder="192.168.1.20:3000" autoCapitalize="none" autoCorrect={false} keyboardType="url" accessibilityLabel="Sunucu adresi" />
      {err ? <Text style={s.err}>{err}</Text> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">
        {busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>Bağlan</Text>}
      </Pressable>
      <Text style={[s.p, { color: C.muted }]}>Yalnızca muhasebecinizin verdiği adresi kullanın.</Text>
    </View>
  );
}
