import { AD } from '../core/i18n.ts';
import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, TextInput, View } from 'react-native';
import { normalizeServerUrl } from '../core/url.ts';
import { makeApi, saveServer } from '../session.ts';
import { LangSwitch, Msg, useT } from './parts.tsx';
import { s } from './styles.ts';

export function SetupScreen({ onDone }: { onDone: () => void }) {
  const { t } = useT();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  async function go() {
    const url = normalizeServerUrl(text);
    if (!url) { setErr('Adres geçersiz. Örnek: 192.168.1.20:3000'); return; }
    setBusy(true); setErr('');
    const ok = await makeApi(url).health();
    if (!ok) { setBusy(false); setErr('Programa ulaşılamadı. Telefon ve bilgisayar aynı Wi-Fi\'de mi, adres doğru mu?'); return; }
    await saveServer(url);
    setBusy(false); onDone();
  }
  return (
    <View style={s.screen}>
      <View style={s.top}><Text style={s.small}>{AD}</Text><LangSwitch /></View>
      <Text style={s.h1}>{t('Muhasebecinin adresi')}</Text>
      <Text style={s.p}>{t('Bilgisayardaki programda "Telefon bağlantı adresi" menüsünde yazan adresi girin.')}</Text>
      <TextInput style={s.input} value={text} onChangeText={setText} placeholder="192.168.1.20:3000" autoCapitalize="none" autoCorrect={false} keyboardType="url" accessibilityLabel={t('Muhasebecinin adresi')} />
      {err ? <Msg tone="err" text={t(err)} /> : null}
      <Pressable style={[s.btn, busy && s.dis]} onPress={go} disabled={busy} accessibilityRole="button">{busy ? <ActivityIndicator color="#fff" /> : <Text style={s.btnT}>{t('Bağlan')}</Text>}</Pressable>
      <Text style={s.small}>{t('Yalnız muhasebecinizin verdiği adresi kullanın.')}</Text>
    </View>
  );
}
