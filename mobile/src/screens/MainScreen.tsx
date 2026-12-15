import * as ImagePicker from 'expo-image-picker';
import NetInfo from '@react-native-community/netinfo';
import { useCallback, useEffect, useState } from 'react';
import { Alert, AppState, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { DocItem, RequestItem } from '../core/api.ts';
import { ApiError } from '../core/api.ts';
import type { QueueItem } from '../core/queue.ts';
import { api, changeServer, queue, signOut } from '../session.ts';
import { C } from '../theme.ts';
import { s } from './styles.ts';

const CACHE = 'cache-lists-v1';
const STATE_TR: Record<string, string> = { pending: 'Sırada', uploading: 'Gönderiliyor…', done: 'Gönderildi', failed: 'Hata' };

export function MainScreen({ onLoggedOut }: { onLoggedOut: () => void }) {
  const [company, setCompany] = useState('');
  const [items, setItems] = useState<QueueItem[]>(queue.list());
  const [reqs, setReqs] = useState<RequestItem[]>([]);
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [offline, setOffline] = useState(false);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    if (!api) return;
    try {
      const [me, r, d] = await Promise.all([api.me(), api.requests(), api.documents()]);
      setCompany(me.companyName); setReqs(r); setDocs(d); setOffline(false);
      await AsyncStorage.setItem(CACHE, JSON.stringify({ company: me.companyName, r, d })).catch(() => {});
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) { await signOut(); onLoggedOut(); return; }
      setOffline(true);
      const raw = await AsyncStorage.getItem(CACHE).catch(() => null);
      if (raw) { try { const c = JSON.parse(raw); setCompany(c.company ?? ''); setReqs(c.r ?? []); setDocs(c.d ?? []); } catch { /* bozuk önbellek yok sayılır */ } }
    }
  }, [onLoggedOut]);

  // Kuyruk: değişiklikleri dinle, süresi gelince tekrar dene, ağ/uygulama öne gelince hemen dene.
  useEffect(() => {
    const off = queue.onChange(() => { setItems(queue.list()); if (queue.isPausedForAuth()) { void signOut().then(onLoggedOut); } });
    let timer: ReturnType<typeof setTimeout> | undefined;
    const kick = () => { void queue.drain().then(() => { const d = queue.nextDelay(); if (d !== null) { clearTimeout(timer); timer = setTimeout(kick, Math.max(d, 1000)); } else void refresh(); }); };
    kick();
    const net = NetInfo.addEventListener((st) => { if (st.isConnected) kick(); });
    const app = AppState.addEventListener('change', (st) => { if (st === 'active') { kick(); void refresh(); } });
    void refresh();
    return () => { off(); net(); app.remove(); clearTimeout(timer); };
  }, [refresh, onLoggedOut]);

  async function capture(source: 'camera' | 'gallery', requestId: number | null) {
    if (busy) return;
    setBusy(true); setMsg('');
    try {
      const perm = source === 'camera' ? await ImagePicker.requestCameraPermissionsAsync() : await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!perm.granted) { setMsg(source === 'camera' ? 'Kamera izni verilmedi. Telefon ayarlarından izin verin.' : 'Galeri izni verilmedi.'); return; }
      const opts: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 0.85, allowsMultipleSelection: false };
      const res = source === 'camera' ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
      if (res.canceled || !res.assets[0]) return;
      const a = res.assets[0];
      await queue.add(a.uri, a.mimeType, a.fileSize, requestId);
      setMsg('Fotoğraf sıraya alındı. İnternet varsa hemen gönderilir.');
      void queue.drain();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : 'Fotoğraf alınamadı');
    } finally { setBusy(false); }
  }

  const open = reqs.filter((r) => r.status !== 'closed');
  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={{ padding: 16, paddingTop: 56, gap: 12 }} refreshControl={<RefreshControl refreshing={false} onRefresh={refresh} />}>
      <Text style={s.h1}>{company || 'Muhasebe'}</Text>
      {offline ? <Text style={[s.small, { color: C.amber }]}>Çevrimdışı — son kaydedilen liste gösteriliyor. Fotoğraflar sırada bekler.</Text> : null}
      <View style={s.row}>
        <Pressable style={[s.btn, { flex: 1 }, busy && s.dis]} onPress={() => capture('camera', null)} disabled={busy} accessibilityRole="button"><Text style={s.btnT}>Fatura çek</Text></Pressable>
        <Pressable style={[s.btnGhost, { flex: 1 }, busy && s.dis]} onPress={() => capture('gallery', null)} disabled={busy} accessibilityRole="button"><Text style={s.btnGT}>Galeriden seç</Text></Pressable>
      </View>
      {msg ? <Text style={s.p}>{msg}</Text> : null}

      <Text style={s.h2}>Yükleme sırası</Text>
      {items.length === 0 ? <Text style={s.small}>Henüz fotoğraf yok.</Text> : items.slice().reverse().map((it) => (
        <View key={it.id} style={s.card}>
          <Text style={s.p}>{new Date(it.createdAt).toLocaleString('tr-TR')} — {STATE_TR[it.state] ?? it.state}{it.duplicate ? ' (daha önce gönderilmişti)' : ''}</Text>
          {it.error ? <Text style={s.err}>{it.error}</Text> : null}
          <View style={s.row}>
            {it.state === 'failed' ? <Pressable onPress={() => queue.retry(it.id)}><Text style={s.link}>Tekrar dene</Text></Pressable> : null}
            {it.state !== 'uploading' ? <Pressable onPress={() => Alert.alert('Kuyruktan çıkar', it.state === 'done' ? 'Bu kayıt listeden kaldırılır (sunucudaki belge silinmez).' : 'Gönderilmemiş fotoğraf telefondan silinir. Emin misiniz?', [{ text: 'Vazgeç' }, { text: 'Çıkar', style: 'destructive', onPress: () => void queue.remove(it.id) }])}><Text style={s.link}>Çıkar</Text></Pressable> : null}
          </View>
        </View>
      ))}
      {items.some((x) => x.state === 'done') ? <Pressable onPress={() => queue.clearDone()}><Text style={s.link}>Gönderilenleri listeden temizle</Text></Pressable> : null}

      <Text style={s.h2}>Muhasebecinizin istekleri</Text>
      {open.length === 0 ? <Text style={s.small}>Açık istek yok.</Text> : open.map((r) => (
        <View key={r.id} style={s.card}>
          <Text style={[s.p, { fontWeight: '700' }]}>{r.title}</Text>
          {r.detail ? <Text style={s.p}>{r.detail}</Text> : null}
          {r.dueDate ? <Text style={s.small}>Son tarih: {r.dueDate}</Text> : null}
          <View style={s.row}>
            <Pressable onPress={() => capture('camera', r.id)}><Text style={s.link}>Bunun için çek</Text></Pressable>
            <Pressable onPress={() => capture('gallery', r.id)}><Text style={s.link}>Galeriden</Text></Pressable>
          </View>
        </View>
      ))}

      <Text style={s.h2}>Gönderdiğiniz belgeler</Text>
      {docs.length === 0 ? <Text style={s.small}>Henüz belge yok.</Text> : docs.slice(0, 30).map((d) => (
        <View key={d.id} style={s.card}>
          <Text style={s.p}>#{d.id} — {d.status}</Text>
          {d.detail ? <Text style={s.err}>{d.detail}</Text> : null}
          <Text style={s.small}>{d.createdAt}</Text>
        </View>
      ))}

      <View style={[s.row, { marginTop: 16 }]}>
        <Pressable onPress={() => Alert.alert('Çıkış', queue.pendingCount() > 0 ? 'Gönderilmemiş fotoğraflar var; kuyrukta kalır, tekrar girince gönderilir.' : 'Çıkış yapılsın mı?', [{ text: 'Vazgeç' }, { text: 'Çıkış', onPress: async () => { await signOut(); onLoggedOut(); } }])}><Text style={s.link}>Çıkış yap</Text></Pressable>
        <Pressable onPress={async () => { await changeServer(); onLoggedOut(); }}><Text style={s.link}>Sunucuyu değiştir</Text></Pressable>
      </View>
    </ScrollView>
  );
}
