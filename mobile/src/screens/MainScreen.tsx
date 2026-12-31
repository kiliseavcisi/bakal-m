import * as ImagePicker from 'expo-image-picker';
import NetInfo from '@react-native-community/netinfo';
import { useCallback, useEffect, useState } from 'react';
import { Alert, AppState, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { DocItem, RequestItem } from '../core/api.ts';
import { ApiError } from '../core/api.ts';
import type { QueueItem } from '../core/queue.ts';
import { api, changeServer, news, queue, signOut, watchNews } from '../session.ts';
import { askNotify, notifyState } from '../platform/notify.ts';
import { AD, DOC_STATUS, when } from '../core/i18n.ts';
import { C } from '../theme.ts';
import { LangSwitch, Msg, Pill, useT, type Tone } from './parts.tsx';
import { s } from './styles.ts';
import { AskView, PayrollView, SummaryView } from './FinanceViews.tsx';

type Tab = 'send' | 'summary' | 'payroll' | 'asks';
const TABS: Array<[Tab, string]> = [['send', 'Fatura'], ['summary', 'Durum'], ['payroll', 'Bordro'], ['asks', 'İstekler']];

const CACHE = 'cache-lists-v1';
const STATE: Record<string, [Tone, string]> = { pending: ['warn', 'Sırada'], uploading: ['warn', 'Gönderiliyor'], done: ['ok', 'Gönderildi'], failed: ['err', 'Gönderilemedi'] };

export function MainScreen({ onLoggedOut }: { onLoggedOut: (ended?: boolean) => void }) {
  const { t, lang } = useT();
  const [company, setCompany] = useState('');
  const [items, setItems] = useState<QueueItem[]>(queue.list());
  const [reqs, setReqs] = useState<RequestItem[]>([]);
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [offline, setOffline] = useState(false);
  const [msg, setMsg] = useState<[Tone, string] | null>(null);
  const [busy, setBusy] = useState(false);
  const [fin, setFin] = useState(false);
  const [closed, setClosed] = useState(false); // büro yeni belge alamıyor
  const [tab, setTab] = useState<Tab>('send');
  const [bell, setBell] = useState<'ask' | 'on' | 'off'>('on');
  const [tick, setTick] = useState(0); // artınca açık bölüm yeniden okunur

  const refresh = useCallback(async () => {
    if (!api) return;
    try {
      const [me, r, d] = await Promise.all([api.me(), api.requests(), api.documents()]);
      setClosed(me.readOnly === true); setFin(me.finance === true); if (me.finance !== true) setTab('send');
      setCompany(me.companyName); setReqs(r); setDocs(d); setOffline(false);
      await AsyncStorage.setItem(CACHE, JSON.stringify({ company: me.companyName, fin: me.finance === true, r, d })).catch(() => {});
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) { await signOut(); onLoggedOut(true); return; }
      setOffline(true);
      const raw = await AsyncStorage.getItem(CACHE).catch(() => null);
      if (raw) { try { const c = JSON.parse(raw); setCompany(c.company ?? ''); setFin(c.fin === true); setReqs(c.r ?? []); setDocs(c.d ?? []); } catch { /* bozuk önbellek yok sayılır */ } }
    }
  }, [onLoggedOut]);

  // Kuyruk: değişiklikleri dinle, süresi gelince tekrar dene, ağ/uygulama öne gelince hemen dene.
  useEffect(() => {
    const off = queue.onChange(() => { setItems(queue.list()); if (queue.isPausedForAuth()) { void signOut().then(() => onLoggedOut(true)); } });
    let timer: ReturnType<typeof setTimeout> | undefined;
    const kick = () => { void queue.drain().then(() => { const d = queue.nextDelay(); if (d !== null) { clearTimeout(timer); timer = setTimeout(kick, Math.max(d, 1000)); } else void refresh(); }); };
    kick();
    const net = NetInfo.addEventListener((st) => { if (st.isConnected) kick(); });
    const app = AppState.addEventListener('change', (st) => { if (st === 'active') { void news(true); void notifyState().then(setBell); kick(); void refresh(); setTick((x) => x + 1); } });
    const every = setInterval(() => { if (AppState.currentState === 'active') { void news(); void refresh(); setTick((x) => x + 1); } }, 60_000);
    void refresh(); void notifyState().then(setBell); void watchNews(); void news(true);
    return () => { off(); net(); app.remove(); clearTimeout(timer); clearInterval(every); };
  }, [refresh, onLoggedOut]);

  async function capture(source: 'camera' | 'gallery', requestId: number | null, kind?: 'z') {
    if (busy) return;
    setBusy(true); setMsg(null);
    try {
      const perm = source === 'camera' ? await ImagePicker.requestCameraPermissionsAsync() : await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) { setMsg(['err', source === 'camera' ? 'Kamera izni verilmedi. Telefon ayarlarından izin verin.' : 'Galeri izni verilmedi.']); return; }
      const opts: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 0.85, allowsMultipleSelection: false };
      const res = source === 'camera' ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
      if (res.canceled || !res.assets[0]) return;
      const a = res.assets[0];
      await queue.add(a.uri, a.mimeType, a.fileSize, requestId, kind);
      setMsg(['ok', 'Fotoğraf sıraya alındı. İnternet varsa hemen gönderilir.']);
      void queue.drain();
    } catch (e) {
      setMsg(['err', e instanceof Error ? e.message : 'Fotoğraf alınamadı']);
    } finally { setBusy(false); }
  }

  const expired = useCallback(() => { void signOut().then(() => onLoggedOut(true)); }, [onLoggedOut]);
  const open = reqs.filter((r) => r.status !== 'closed');
  // Gönderilmiş olanlar aşağıdaki listede zaten görünür; burada yalnız bekleyen ve hatalılar kalır.
  const waiting = items.filter((it) => it.state !== 'done').slice().reverse();
  const removeItem = (it: QueueItem) => Alert.alert(t('Listeden kaldırılsın mı?'), t('Gönderilmemiş fotoğraf telefondan silinir.'), [{ text: t('Vazgeç') }, { text: t('Kaldır'), style: 'destructive', onPress: () => void queue.remove(it.id) }]);
  const out = () => Alert.alert(t('Çıkış yapılsın mı?'), queue.pendingCount() > 0 ? t('Gönderilmemiş fotoğraflar telefonda kalır, tekrar girince gönderilir.') : undefined, [{ text: t('Vazgeç') }, { text: t('Çıkış yap'), onPress: async () => { await signOut(); onLoggedOut(); } }]);
  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={{ paddingHorizontal: 20, paddingTop: 56, paddingBottom: 48 }} refreshControl={<RefreshControl refreshing={false} onRefresh={() => { void refresh(); setTick((x) => x + 1); }} />} keyboardShouldPersistTaps="handled">
      <View style={s.top}><Text style={[s.small, { flex: 1 }]} numberOfLines={1}>{company || AD}</Text><LangSwitch /></View>
      {fin ? <View style={s.tabs} accessibilityRole="tablist">{TABS.map(([k, n]) => <Pressable key={k} style={[s.tab, tab === k && s.tabOn]} onPress={() => setTab(k)} accessibilityRole="tab" accessibilityState={{ selected: tab === k }}><Text style={[s.tabT, tab === k && { color: C.ink }]} numberOfLines={1}>{t(n)}</Text></Pressable>)}</View> : null}
      {tab === 'summary' ? <SummaryView tick={tick} onExpired={expired} /> : null}
      {tab === 'payroll' ? <PayrollView tick={tick} company={company} onExpired={expired} /> : null}
      {tab === 'asks' ? <AskView tick={tick} onExpired={expired} /> : null}
      {tab === 'send' ? <>
      <Text style={s.h1}>{t('Faturanı çek, gerisi bizde')}</Text>
      <Pressable style={({ pressed }) => [s.big, (busy || pressed) && s.dis]} onPress={() => capture('camera', null)} disabled={busy} accessibilityRole="button"><Text style={s.bigT}>{t('Fatura çek')}</Text></Pressable>
      <Pressable style={({ pressed }) => [s.ghost, { marginTop: 10 }, (busy || pressed) && s.dis]} onPress={() => capture('camera', null, 'z')} disabled={busy} accessibilityRole="button"><Text style={s.ghostT}>{t('Z raporu çek (kasa gün sonu)')}</Text></Pressable>
      <Pressable style={({ pressed }) => [s.ghost, { marginTop: 10 }, (busy || pressed) && s.dis]} onPress={() => capture('gallery', null)} disabled={busy} accessibilityRole="button"><Text style={s.ghostT}>{t('Galeriden seç')}</Text></Pressable>
      <Text style={[s.small, { marginTop: 10 }]}>{t('Faturayı düz yere koyun, dört kenarı da görünsün.')}</Text>
      {msg ? <Msg tone={msg[0]} text={t(msg[1])} /> : null}
      {closed ? <Msg tone="warn" text={`${t('Muhasebecin şu an yeni belge ve istek alamıyor. Eski kayıtların duruyor.')} ${t('Fotoğrafların telefonda bekler, muhasebecin hazır olunca gider.')}`} /> : null}
      {offline ? <Msg tone="warn" text={t('İnternet yok. Çektiğin fotoğraflar telefonda bekler, bağlantı gelince gider.')} /> : null}

      {waiting.length ? <Text style={s.h2}>{t('Gönderilmeyi bekleyenler')}</Text> : null}
      {waiting.map((it) => { const [tone, label] = STATE[it.state] ?? ['warn', it.state]; return (
        <View key={it.id} style={s.item}>
          <View style={{ flex: 1 }}>
            <Text style={s.itemT}>{it.kind === 'z' ? `${t('Z raporu')}, ` : ''}{when(lang, new Date(it.createdAt).toISOString())}</Text>
            {it.error ? <Text style={[s.small, { color: C.err }]}>{t(it.error)}</Text> : null}
            <View style={{ flexDirection: 'row', gap: 20 }}>
              {it.state === 'failed' ? <Pressable onPress={() => queue.retry(it.id)} accessibilityRole="button"><Text style={s.link}>{t('Tekrar dene')}</Text></Pressable> : null}
              {it.state !== 'uploading' ? <Pressable onPress={() => removeItem(it)} accessibilityRole="button"><Text style={s.link}>{t('Kaldır')}</Text></Pressable> : null}
            </View>
          </View>
          <Pill tone={tone} text={t(label)} />
        </View>); })}

      {open.length ? <Text style={s.h2}>{t('Muhasebecin istiyor')}</Text> : null}
      {open.map((r) => (
        <View key={r.id} style={s.item}>
          <View style={{ flex: 1 }}>
            <Text style={s.itemT}>{r.title}</Text>
            <Text style={s.small}>{[r.detail, r.dueDate ? `${t('Son gün')} ${when(lang, r.dueDate)}` : ''].filter(Boolean).join(' · ')}</Text>
          </View>
          {r.status === 'open' ? <Pressable style={s.ghost} onPress={() => capture('camera', r.id)} disabled={busy} accessibilityRole="button"><Text style={s.ghostT}>{t('Yükle')}</Text></Pressable> : <Pill tone="ok" text={t('Geldi')} />}
        </View>
      ))}

      <Text style={s.h2}>{t('Gönderdiklerin')}</Text>
      {docs.length === 0 ? <Text style={s.small}>{t('Henüz fatura göndermedin.')}</Text> : docs.slice(0, 30).map((d) => { const [tone, label] = DOC_STATUS[d.status] ?? (['warn', d.status] as [Tone, string]); return (
        <View key={d.id} style={s.item}>
          <View style={{ flex: 1 }}>
            <Text style={s.itemT}>{d.supplier || (d.z ? t('Z raporu') : `${t('Belge')} ${d.id}`)}</Text>
            <Text style={s.small}>{[when(lang, d.createdAt), d.total ? `${d.total} €` : '', d.detail].filter(Boolean).join(' · ')}</Text>
          </View>
          <Pill tone={tone} text={t(label)} />
        </View>); })}

      </> : null}
      {bell === 'ask' ? <View style={{ marginTop: 28 }}><Text style={s.small}>{t('Yeni bir haber olunca telefonuna bildirim gelsin.')}</Text><Pressable style={({ pressed }) => [s.ghost, { marginTop: 8 }, pressed && s.dis]} onPress={() => { void askNotify(t('Haberler')).catch(() => false).then(async (ok) => { setBell(ok ? 'on' : await notifyState()); if (ok) { await news(true); await watchNews(); } }); }} accessibilityRole="button"><Text style={s.ghostT}>{t('Bildirimleri aç')}</Text></Pressable></View> : null}
      {bell === 'off' ? <Text style={[s.small, { marginTop: 28 }]}>{t('Bildirimler kapalı kaldı. Telefon ayarlarından açabilirsiniz.')}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 26, marginTop: 24 }}>
        <Pressable onPress={out} accessibilityRole="button"><Text style={s.link}>{t('Çıkış yap')}</Text></Pressable>
        <Pressable onPress={async () => { await changeServer(); onLoggedOut(); }} accessibilityRole="button"><Text style={s.link}>{t('Adresi değiştir')}</Text></Pressable>
      </View>
    </ScrollView>
  );
}
