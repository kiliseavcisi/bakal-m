import { AD, parseMessage } from '../core/i18n.ts';
import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, ScrollView, TextInput, View } from 'react-native';
import { normalizeServerUrl } from '../core/url.ts';
import { makeApi, saveServer } from '../session.ts';
import { LangSwitch, Msg, useT } from './parts.tsx';
import { s } from './styles.ts';

export function SetupScreen({ onDone }: { onDone: (given: { username: string; password: string } | null) => void }) {
  const { t } = useT();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    const m = parseMessage(text); // muhasebecinin mesajının tamamı yapıştırılabilir
    const url = normalizeServerUrl(m ? m.address : text);
    if (!url) { setErr('Adres geçersiz. Örnek: 192.168.1.20:3000'); return; }
    setBusy(true); setErr('');
    const ok = await makeApi(url).health();
    if (!ok) { setBusy(false); setErr('Programa ulaşılamadı. Telefon ve bilgisayar aynı Wi-Fi\'de mi, adres doğru mu?'); return; }
    await saveServer(url);
    setBusy(false); setText(''); onDone(m);
  }
  return (
    <ScrollView contentContainerStyle={[s.screen, { flex: 0, flexGrow: 1, paddingBottom: 40 }]} keyboardShouldPersistTaps="handled">
      <View style={s.top}><Text style={s.small}>{AD}</Text><LangSwitch /></View>
      <Text style={s.h1}>{t('Muhasebecinin adresi')}</Text>
      <Text style={s.p}>{t('Muhasebecinizin gönderdiği adresi yazın ya da mesajın tamamını buraya yapıştırın.')}</Text>
      <TextInput style={[s.input, { minHeight: 84 }]} value={text} onChangeText={setText} placeholder="192.168.1.20:3000" autoCapitalize="none" autoCorrect={false} multiline textAlignVertical="top" accessibilityLabel={t('Muhasebecinin adresi')} />
      {err ? <Msg tone="err" text={t(err)} /> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">{busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>{t('Bağlan')}</Text>}</Pressable>
      <Text style={s.small}>{t('Yalnız muhasebecinizin verdiği adresi kullanın.')}</Text>
    </ScrollView>
  );
}
