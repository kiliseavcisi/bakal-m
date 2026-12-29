// Mükellefin gelir gider özeti, bordro ve istekleri (docs/BORDRO_MUKELLEF_ATK_V3.md §2C).
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { ApiError, type Ask, type Payroll, type Summary } from '../core/api.ts';
import { loadSummary, saveSummary, slipHtml } from '../core/finance.ts';
import { ASK, ASK_STATUS, DUE, addMonth, eur, monthLabel, slipRows, thisMonth, when, type SlipLine } from '../core/i18n.ts';
import { printHtml, storage } from '../platform/native.ts';
import { api, openFile } from '../session.ts';
import { C } from '../theme.ts';
import { Msg, Pill, useT, type Tone } from './parts.tsx';
import { s } from './styles.ts';

type P = { tick: number; onExpired: () => void };
const text = (e: unknown): string => (e instanceof Error ? e.message : 'Sunucu hatası');
function Item({ a, b, sub, bold }: { a: string; b: string; sub?: string; bold?: boolean }) {
  return <View style={[s.item, bold && { borderTopWidth: 1, borderTopColor: C.line2 }]}><View style={{ flex: 1 }}><Text style={bold === false ? s.p : s.itemT}>{a}</Text>{sub ? <Text style={s.small}>{sub}</Text> : null}</View><Text style={s.amt}>{b}</Text></View>;
}
function Retry({ error, again }: { error: string; again: () => void }) { const { t } = useT(); return <View><Msg tone="err" text={t(error)} /><Pressable style={[s.ghost, { marginTop: 10 }]} onPress={again} accessibilityRole="button"><Text style={s.ghostT}>{t('Tekrar dene')}</Text></Pressable></View>; }

export function SummaryView({ tick, onExpired }: P) {
  const { t, lang } = useT();
  const [period, setPeriod] = useState(thisMonth());
  const [d, setD] = useState<Summary | null>(null);
  const [old, setOld] = useState(false);
  const [err, setErr] = useState('');
  const seq = useRef(0);
  const load = useCallback(async () => {
    const my = ++seq.current;
    try {
      const x = await (api as NonNullable<typeof api>).summary(period);
      if (my !== seq.current) return;
      setD(x); setOld(false); setErr(''); if (period === thisMonth()) await saveSummary(storage, x);
    } catch (e) {
      if (my !== seq.current) return;
      if (e instanceof ApiError && e.status === 401) return onExpired();
      // Yalnız bağlantı yoksa son özet gösterilir; yetki kapandıysa saklanan özet de silinir.
      if (e instanceof ApiError && e.status === 0) { const c = await loadSummary(storage, period); if (my !== seq.current) return; setD((v) => (v?.period === period ? v : c)); setOld(true); if (!c) setErr(text(e)); else setErr(''); return; }
      if (e instanceof ApiError && e.status === 403) await storage.removeItem('cache-summary-v1').catch(() => {});
      setD(null); setErr(text(e));
    }
  }, [period, onExpired]);
  useEffect(() => { void load(); }, [load, tick]);
  const v = d?.period === period ? d : null;
  const max = Math.max(1, ...(v?.months ?? []).flatMap((m) => [m.income, m.expense]));
  const last = period >= thisMonth();
  return (
    <View>
      <View style={s.month}>
        <Pressable style={s.monthB} onPress={() => setPeriod(addMonth(period, -1))} accessibilityRole="button" accessibilityLabel={t('Önceki ay')}><Text style={s.ghostT}>‹</Text></Pressable>
        <Text style={[s.itemT, { flex: 1, textAlign: 'center' }]}>{monthLabel(lang, period)}</Text>
        <Pressable style={[s.monthB, last && s.dis]} disabled={last} onPress={() => setPeriod(addMonth(period, 1))} accessibilityRole="button" accessibilityLabel={t('Sonraki ay')}><Text style={s.ghostT}>›</Text></Pressable>
      </View>
      {err ? <Retry error={err} again={() => void load()} /> : null}
      {old && v ? <Msg tone="warn" text={`${t('Bağlantı yok. Son görülen rakamlar gösteriliyor.')} ${when(lang, v.asOf)}`} /> : null}
      {!v && !err ? <ActivityIndicator style={{ marginTop: 40 }} /> : null}
      {v ? <>
        <Item a={t('Gelir')} b={eur(v.income)} /><Item a={t('Gider')} b={eur(v.expense)} />
        <View style={s.item}><Text style={[s.h2, { marginTop: 0 }]}>{t('Kalan')}</Text><Text style={{ fontSize: 24, fontWeight: '700', color: v.result < 0 ? C.err : C.ink }}>{eur(v.result)}</Text></View>
        <Text style={[s.small, { marginTop: 8 }]}>{t(v.final ? 'Ay kapandı, rakamlar kesin.' : 'Geçici rakamlar. Muhasebecin ayı kapatınca kesinleşir.')}{v.waiting ? ` ${t('Muhasebecinin henüz işlemediği belge sayısı')}: ${v.waiting}` : ''}</Text>
        <Text style={s.h2}>{t('Son 6 ay')}</Text>
        {v.months.map((m) => <View key={m.period} style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 7 }}>
          <Text style={[s.small, { width: 74 }]} numberOfLines={1}>{monthLabel(lang, m.period).split(' ')[0]}</Text>
          <View style={{ flex: 1 }}>{([[C.accent, m.income, 'Gelir'], ['#c98a1b', m.expense, 'Gider']] as const).map(([c, x, n]) => <View key={n} style={{ flexDirection: 'row', alignItems: 'center' }} accessible accessibilityLabel={`${t(n)} ${eur(x)}`}><View style={{ flex: 1 }}><View style={[s.bar, { backgroundColor: c, width: `${Math.max(0, Math.round((x / max) * 100))}%` }]} /></View><Text style={[s.small, { width: 104, textAlign: 'right' }]}>{eur(x)}</Text></View>)}</View>
        </View>)}
        <View style={{ flexDirection: 'row', gap: 18, marginTop: 6 }}>{([[C.accent, 'Gelir'], ['#c98a1b', 'Gider']] as const).map(([c, n]) => <View key={n} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 10, height: 10, borderRadius: 2, backgroundColor: c }} /><Text style={s.small}>{t(n)}</Text></View>)}</View>
        {v.due.length ? <Text style={s.h2}>{t('Yaklaşan ödemeler')}</Text> : null}
        {v.due.map((x) => <Item key={x.kind} a={t(DUE[x.kind] ?? x.kind)} b={x.amount === null ? '' : eur(x.amount)} sub={`${t('Son gün')} ${when(lang, x.date)}`} />)}
        <Text style={s.h2}>{t('Durum')}</Text>
        {v.vat ? <Item a={t(v.vat.payable >= 0 ? 'Ödenecek KDV' : 'Alacak KDV')} b={eur(Math.abs(v.vat.payable))} /> : null}
        <Item a={t('Alacaklarım')} b={eur(v.receivable)} /><Item a={t('Borçlarım')} b={eur(v.payable)} />{v.wages === null ? null : <Item a={t('Personel maliyeti')} b={eur(v.wages)} />}
        {v.expenses.length ? <Text style={s.h2}>{t('En büyük giderler')}</Text> : null}
        {v.expenses.map((x) => <Item key={x.code} a={t(x.name)} b={eur(x.amount)} />)}
        <Text style={[s.small, { marginTop: 12 }]}>{t('Güncellendi')}: {when(lang, v.asOf)}</Text>
      </> : null}
    </View>
  );
}

export function PayrollView({ tick, company, onExpired }: P & { company: string }) {
  const { t, lang } = useT();
  const [list, setList] = useState<Array<{ period: string }> | null>(null);
  const [want, setWant] = useState('');
  const [x, setX] = useState<Payroll | null>(null);
  const [slip, setSlip] = useState<SlipLine | null>(null);
  const [err, setErr] = useState('');
  const seq = useRef(0);
  const load = useCallback(async () => {
    const my = ++seq.current;
    try {
      const a = api as NonNullable<typeof api>; const l = await a.payrolls(); const p = l.some((q) => q.period === want) ? want : l[0]?.period; const v = p ? await a.payroll(p) : null;
      if (my !== seq.current) return; setList(l); setX(v); setErr(''); setSlip((o) => (o ? (v?.lines.find((q) => q.id === o.id) ?? null) : null));
    } catch (e) { if (my !== seq.current) return; if (e instanceof ApiError && e.status === 401) return onExpired(); setX(null); setList(null); setSlip(null); setErr(text(e)); }
  }, [want, onExpired]);
  useEffect(() => { void load(); }, [load, tick]);
  if (err) return <View><Retry error={err} again={() => void load()} /><Text style={[s.small, { marginTop: 10 }]}>{t('Bordro telefonda saklanmaz; açmak için bağlantı gerekir.')}</Text></View>;
  if (!list) return <ActivityIndicator style={{ marginTop: 40 }} />;
  if (!x) return <Text style={s.small}>{t('Henüz bordro yok.')}</Text>;
  if (slip) {
    const rows = slipRows(slip); const name = `${slip.firstName} ${slip.lastName}`;
    return <View>
      <Pressable onPress={() => setSlip(null)} accessibilityRole="button"><Text style={s.link}>‹ {t('Geri')}</Text></Pressable>
      <Text style={s.h1}>{name}</Text><Text style={s.small}>{t('Bordro kâğıdı')}, {monthLabel(lang, x.period)}, {slip.personalNo}</Text>
      {rows.map(([a, b, k]) => <Item key={a} a={t(a)} b={eur(b)} bold={k === 't'} />)}
      <Pressable style={[s.btn, { marginTop: 18 }]} onPress={() => { void printHtml(slipHtml(company, monthLabel(lang, x.period), name, slip.personalNo, rows.map(([a, b, k]) => [t(a), eur(b), k === 't']), t('Bordro kâğıdı'))).catch(() => { /* yazdırma penceresi kapatıldı */ }); }} accessibilityRole="button"><Text style={s.btnT}>{t('Yazdır veya PDF')}</Text></Pressable>
    </View>;
  }
  return <View>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 10 }}>{list.map((p) => <Pressable key={p.period} style={[s.chip, p.period === x.period && s.chipOn]} onPress={() => setWant(p.period)} accessibilityRole="button" accessibilityState={{ selected: p.period === x.period }}><Text style={s.ghostT}>{monthLabel(lang, p.period)}</Text></Pressable>)}</ScrollView>
    <Item a={t('Brüt ücret')} b={eur(x.gross)} /><Item a={t('Ödenecek net ücret')} b={eur(x.net)} /><Item a={t('Ücret vergisi ve emeklilik')} b={eur(x.tax + x.employeePension + x.employerPension)} />
    <Text style={s.h2}>{x.lines.length} {t('çalışan')}</Text>
    {x.lines.map((l) => <Pressable key={l.id} onPress={() => setSlip(l)} accessibilityRole="button"><Item a={`${l.firstName} ${l.lastName}`} b={`${eur(l.net)} ›`} sub={t('Bordro kâğıdı')} /></Pressable>)}
  </View>;
}

export function AskView({ tick, onExpired }: P) {
  const { t, lang } = useT();
  const [list, setList] = useState<Ask[] | null>(null);
  const [kind, setKind] = useState('payslip');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<[Tone, string] | null>(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    try { setList(await (api as NonNullable<typeof api>).asks()); setErr(''); }
    catch (e) { if (e instanceof ApiError && e.status === 401) return onExpired(); setErr(text(e)); }
  }, [onExpired]);
  useEffect(() => { void load(); }, [load, tick]);
  const send = async () => {
    if (busy) return; setBusy(true); setMsg(null);
    try { await (api as NonNullable<typeof api>).ask(kind, note.trim()); setNote(''); setMsg(['ok', 'İsteğin muhasebecine ulaştı.']); await load(); }
    catch (e) { if (e instanceof ApiError && e.status === 401) return onExpired(); setMsg(['err', text(e)]); }
    finally { setBusy(false); }
  };
  const open = async (f: Ask['files'][number]) => { try { await openFile(f.id, f.name, f.mime); } catch { setMsg(['err', 'Dosya açılamadı']); } };
  return <View>
    <Text style={[s.h2, { marginTop: 0, marginBottom: 10 }]}>{t('Muhasebecinden iste')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', rowGap: 8 }}>{Object.entries(ASK).map(([k, n]) => <Pressable key={k} style={[s.chip, kind === k && s.chipOn]} onPress={() => setKind(k)} accessibilityRole="radio" accessibilityState={{ selected: kind === k }}><Text style={s.ghostT}>{t(n)}</Text></Pressable>)}</View>
    <Text style={[s.label, { marginTop: 14 }]}>{t('Not (ör. hangi ay, kimin için)')}</Text>
    <TextInput style={s.input} value={note} onChangeText={setNote} maxLength={500} accessibilityLabel={t('Not (ör. hangi ay, kimin için)')} />
    <Pressable style={[s.btn, { marginTop: 12 }, busy && s.dis]} onPress={send} disabled={busy} accessibilityRole="button"><Text style={s.btnT}>{t('Gönder')}</Text></Pressable>
    {msg ? <Msg tone={msg[0]} text={t(msg[1])} /> : null}
    {err ? <Retry error={err} again={() => void load()} /> : null}
    <Text style={s.h2}>{t('İstekler')}</Text>
    {list && list.length === 0 ? <Text style={s.small}>{t('Henüz istek yok.')}</Text> : null}
    {(list ?? []).map((a) => { const [tone, label] = ASK_STATUS[a.status] ?? (['warn', a.status] as [Tone, string]); return <View key={a.id} style={s.item}>
      <View style={{ flex: 1 }}><Text style={s.itemT}>{t(ASK[a.kind] ?? a.kind)}</Text><Text style={s.small}>{[when(lang, a.createdAt), a.note].filter(Boolean).join(' · ')}</Text>{a.reply ? <Text style={s.p}>{a.reply}</Text> : null}
        {a.files.map((f) => <Pressable key={f.id} onPress={() => void open(f)} accessibilityRole="button"><Text style={s.link}>{t('Dosyayı aç')}: {f.name}</Text></Pressable>)}</View>
      <Pill tone={tone} text={t(label)} /></View>; })}
  </View>;
}
