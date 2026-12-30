// Abonelik yönetiminin bütün kuralları (docs/ABONELIK_YONETIMI_V10.md §2). Ekran yalnız `CAGRI` listesindeki işlevleri çağırabilir.
import { createPrivateKey, generateKeyPairSync, randomBytes } from 'node:crypto';
import { addDays, coveredUntil, dayDiff, lastDayOf, licenceProblem, parseOfficeNo, publicKey, readLicence, signLicence } from './uretilen/abonelik.mjs';
import { isValidDate, todayLocalDate } from './uretilen/dates.mjs';
import { Hata } from './kasa.mjs';
import { dateText, licenceMessage, reminderMessage } from './ileti.mjs';

export const TRIAL_DAYS = 7; // app/src/core/abonelik-ayar.ts ile aynı olmalı; test denetler
const NEAR = 30; const JUMP = 90; const LANGS = ['sq', 'tr', 'en']; const WAYS = ['havale', 'nakit', 'diger'];
const no = (code, m) => { throw new Hata(code, m); };
const id = () => randomBytes(8).toString('hex');
const max = (...d) => d.filter(Boolean).sort().at(-1) ?? null;

/** "600", "600,5", "1.200,50", "1200.50" → cent. Belirsiz ya da hatalıysa null. */
export function parseMoney(s) {
  const t = String(s ?? '').trim().replace(/\s|€/g, ''); let m;
  if ((m = /^(\d{1,3}(?:\.\d{3})+|\d{1,7})(?:,(\d{1,2}))?$/.exec(t))) return Number(m[1].replace(/\./g, '')) * 100 + Number((m[2] ?? '').padEnd(2, '0'));
  if ((m = /^(\d{1,7})\.(\d{1,2})$/.exec(t))) return Number(m[1]) * 100 + Number(m[2].padEnd(2, '0'));
  return null;
}
const text = (v, name, len, must = false) => { const s = String(v ?? '').replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, '').trim(); if (must && !s) no('EKSIK', `${name} yazın`); if (s.length > len) no('UZUN', `${name} en çok ${len} harf olabilir`); return s; };
const checkPassword = (p) => { if (typeof p !== 'string' || p.length < 12) no('PAROLA', 'Parola en az 12 karakter olmalı'); if (p.length > 200) no('PAROLA', 'Parola çok uzun'); return p; };

/** Büronun bugünkü durumu. Yalnız şimdiki müşteri numarasına verilmiş dönemler sayılır. */
export function stateOf(o, today) {
  const own = o.periods.filter((p) => p.no === o.no); const paid = own.filter((p) => p.kind === 'yil');
  const trialEnd = o.trialStart ? addDays(o.trialStart, TRIAL_DAYS - 1) : null;
  const free = [...own.filter((p) => p.kind === 'deneme'), ...(o.trialStart ? [{ from: o.trialStart, until: trialEnd }] : [])];
  const out = (state, until) => ({ state, until, left: until ? dayDiff(today, until) : null });
  if (coveredUntil(paid, today)) { const u = coveredUntil([...paid, ...free], today); return out(dayDiff(today, u) <= NEAR ? 'bitiyor' : 'aktif', u); }
  if (coveredUntil(free, today)) { const u = coveredUntil([...paid, ...free], today); return out(paid.some((p) => p.from > today && p.until <= u) ? 'aktif' : 'deneme', u); }
  const next = own.filter((p) => p.from > today).map((p) => p.from).sort()[0]; if (next) return { state: 'baslayacak', until: max(...own.map((p) => p.until)), from: next, left: dayDiff(today, next) };
  if (paid.length) return out('bitti', max(...own.map((p) => p.until)));
  if (free.length) return out('deneme_bitti', max(...free.map((p) => p.until)));
  return out('numara_yok', null);
}
const owes = (p) => p.kind === 'yil' && !p.moved && !p.paidOn && !p.refundedOn;

export class Yonetim {
  constructor(kasa, { now = () => new Date() } = {}) { this.kasa = kasa; this.now = now; this.data = null; this.backupError = null; }
  today() { return todayLocalDate(this.now()); }
  #open() { if (!this.data) no('KILITLI', 'Program kilitli'); return this.data; }
  /** Değişiklik kopyada yapılır; dosyaya yazılamazsa bellektekiler eski hâliyle kalır. */
  #commit(fn) { const draft = structuredClone(this.#open()); const r = fn(draft); this.kasa.save(draft); this.data = draft; this.#backup(); return r; }
  #backup() { const dir = this.data.settings.backupDir; this.backupError = null; if (!dir) return; try { this.kasa.backup(dir, this.today()); } catch (e) { this.backupError = e.message; } }
  #office(d, oid) { return d.offices.find((o) => o.id === oid) ?? no('YOK', 'Büro bulunamadı'); }
  #period(d, oid, pid) { return this.#office(d, oid).periods.find((p) => p.id === pid) ?? no('YOK', 'Dönem bulunamadı'); }

  // ---- Açma, kapama
  durum() { return { open: !!this.data, exists: this.kasa.exists(), copies: this.kasa.hasCopies() }; }
  kur({ password, again }) {
    checkPassword(password); if (password !== again) no('PAROLA', 'İki parola aynı değil');
    const { publicKey: pub, privateKey } = generateKeyPairSync('ed25519');
    const data = { v: 1, createdAt: this.now().toISOString(), lastDay: this.today(), recoverySaved: false, key: { pub: pub.export({ format: 'jwk' }).x, priv: privateKey.export({ type: 'pkcs8', format: 'der' }).toString('base64') }, settings: { priceCents: null, backupDir: '' }, offices: [] };
    const recovery = this.kasa.create(password, data); this.data = data; this.lastGroup = recovery.slice(-4); return { recovery };
  }
  kurtarmaSaklandi({ group }) { this.#open(); if (!this.lastGroup || String(group ?? '').trim().toUpperCase() !== this.lastGroup) no('GRUP', 'Son dört harf uymuyor; yazdığınız koda yeniden bakın'); this.#commit((d) => { d.recoverySaved = true; }); this.lastGroup = null; return {}; }
  ac({ password }) { this.data = this.kasa.open(String(password ?? '')); return {}; }
  kurtar({ code, password, again }) { checkPassword(password); if (password !== again) no('PAROLA', 'İki parola aynı değil'); const data = this.kasa.open(String(code ?? ''), 'rc'); try { this.kasa.rewrap(data, { password }); } catch (e) { this.kasa.close(); throw e; } this.data = data; this.#backup(); return {}; }
  yedektenAc({ path, secret, how }) { if (!path) no('EKSIK', 'Yedek dosyasını seçin'); this.data = this.kasa.restore(path, String(secret ?? ''), how === 'rc' ? 'rc' : 'pw'); this.lastGroup = null; return {}; }
  kilitle() { this.data = null; this.lastGroup = null; this.kasa.close(); return {}; }
  parolaDegis({ old, password, again }) { this.#open(); if (!this.kasa.checkPassword(String(old ?? ''))) no('YANLIS', 'Şimdiki parola yanlış'); checkPassword(password); if (password !== again) no('PAROLA', 'İki parola aynı değil'); this.kasa.rewrap(this.data, { password }); this.#backup(); return {}; }
  yeniKurtarma({ password }) { this.#open(); if (!this.kasa.checkPassword(String(password ?? ''))) no('YANLIS', 'Parola yanlış'); const d = { ...structuredClone(this.data), recoverySaved: false }; const recovery = this.kasa.rewrap(d, { recovery: true }); this.data = d; this.lastGroup = recovery.slice(-4); this.#backup(); return { recovery }; }

  // ---- Görünüm: gizli anahtar hiçbir yanıtta yoktur
  liste() {
    const d = this.#open(); const today = this.today(); const year = today.slice(0, 4);
    const offices = d.offices.map((o) => ({ id: o.id, name: o.name, no: o.no, archived: o.archived, ...stateOf(o, today), owes: o.periods.filter(owes).length }));
    const paid = d.offices.flatMap((o) => o.periods).filter((p) => p.paidOn?.startsWith(year) && !p.refundedOn).reduce((s, p) => s + p.cents, 0);
    return { today, offices, yearPaid: paid, warn: { recovery: !d.recoverySaved, backupDir: !d.settings.backupDir, backup: this.backupError } };
  }
  buro({ id: oid }) { const o = this.#office(this.#open(), oid); const s = stateOf(o, this.today()); return { ...structuredClone(o), ...s, today: this.today(), trialEnd: o.trialStart ? addDays(o.trialStart, TRIAL_DAYS - 1) : null, price: this.data.settings.priceCents, periods: o.periods.map((p) => ({ ...p, owes: owes(p), old: p.no !== o.no })) }; }
  ayarlar() { const d = this.#open(); return { publicKey: d.key.pub, priceCents: d.settings.priceCents, backupDir: d.settings.backupDir, backupError: this.backupError, recoverySaved: d.recoverySaved, createdAt: d.createdAt.slice(0, 10) }; }

  // ---- Bürolar
  #fields(d, f, oid) {
    let office = ''; if (String(f.no ?? '').trim()) { office = parseOfficeNo(String(f.no)) ?? no('NUMARA', 'Müşteri numarası hatalı. Bürodan yeniden isteyin: Ayarlar ve yedek sayfasında yazar.'); const other = d.offices.find((o) => o.no === office && o.id !== oid); if (other) no('NUMARA', `Bu numara "${other.name}" bürosunda kayıtlı`); }
    const trialStart = String(f.trialStart ?? ''); if (trialStart) { if (!isValidDate(trialStart)) no('TARIH', 'Deneme başlangıcı geçersiz'); if (trialStart > this.today()) no('TARIH', 'Deneme başlangıcı ileri bir gün olamaz'); }
    return { name: text(f.name, 'Büronun adını', 120, true), no: office, contact: text(f.contact, 'Yetkili', 120), phone: text(f.phone, 'Telefon ya da e-posta', 120), note: text(f.note, 'Not', 1000), lang: LANGS.includes(f.lang) ? f.lang : 'sq', trialStart };
  }
  buroEkle(f) { return this.#commit((d) => { const o = { id: id(), ...this.#fields(d, f, ''), archived: false, createdAt: this.today(), periods: [] }; d.offices.push(o); return { id: o.id }; }); }
  buroDuzelt({ id: oid, ...f }) { return this.#commit((d) => { const o = this.#office(d, oid); const x = this.#fields(d, f, oid); if (x.no !== o.no && o.periods.some((p) => p.no === o.no)) no('NUMARA', 'Bu numaraya kod verilmiş. Numara değiştiyse "Numara değişti" düğmesini kullanın.'); Object.assign(o, x); return {}; }); }
  arsiv({ id: oid, on }) { return this.#commit((d) => { this.#office(d, oid).archived = !!on; return {}; }); }

  // ---- Dönem ve kod
  #clock() { const last = this.#open().lastDay; const today = this.today(); return today < last ? `Bilgisayarın tarihi (${dateText('tr', today)}), en son kullanılan günden (${dateText('tr', last)}) geride.` : dayDiff(last, today) > JUMP ? `Bilgisayarın tarihi (${dateText('tr', today)}), en son kullanılan günden ${dayDiff(last, today)} gün ileride.` : null; }
  oner({ id: oid, kind, years = 1, days = 7, from }) {
    const o = this.#office(this.#open(), oid); if (!o.no) no('NUMARA', 'Önce büronun müşteri numarasını yazın'); const today = this.today();
    const given = max(...o.periods.filter((p) => p.no === o.no).map((p) => p.until)); const trialEnd = o.trialStart ? addDays(o.trialStart, TRIAL_DAYS - 1) : null;
    const covered = max(given, trialEnd); const suggested = covered && covered >= today ? addDays(covered, 1) : today;
    const start = from || suggested; if (!isValidDate(start)) no('TARIH', 'Başlangıç tarihi geçersiz');
    if (given && start <= given && given >= today) no('CAKISMA', `${dateText('tr', given)} gününe kadar zaten kod verilmiş. Başlangıç en erken ${dateText('tr', addDays(given, 1))} olabilir.`);
    if (start < addDays(today, -60)) no('TARIH', 'Başlangıç 60 günden eski olamaz'); if (start > max(suggested, addDays(today, 60))) no('TARIH', 'Başlangıç çok ileride');
    let until; if (kind === 'yil') { const y = Number(years); if (![1, 2, 3].includes(y)) no('SURE', 'Süre 1, 2 ya da 3 yıl olabilir'); until = lastDayOf(start, y); } else if (kind === 'deneme') { const n = Number(days); if (!Number.isInteger(n) || n < 1 || n > 60) no('SURE', 'Ek deneme 1 ile 60 gün arasında olabilir'); until = addDays(start, n - 1); } else no('SURE', 'Süre seçin');
    if (until < today) no('TARIH', 'Son gün geçmişte kalıyor');
    const free = trialEnd && start <= trialEnd ? dayDiff(max(start, today), trialEnd) + 1 : 0; const after = covered && covered >= today ? covered : null; const gap = start > today ? dayDiff(after ?? addDays(today, -1), start) - 1 : 0;
    return { from: start, until, suggested, today, lostDays: Math.max(0, free), gapDays: Math.max(0, gap), clock: this.#clock() };
  }
  #payment(f) { const cents = parseMoney(f.amount); if (!cents) no('TUTAR', 'Tutarı 600 ya da 600,00 biçiminde yazın'); if (!isValidDate(String(f.paidOn))) no('TARIH', 'Ödeme tarihi geçersiz'); if (f.paidOn > this.today()) no('TARIH', 'Ödeme tarihi ileri bir gün olamaz'); return { cents, paidOn: f.paidOn, method: WAYS.includes(f.method) ? f.method : no('YOL', 'Ödeme yolunu seçin') }; }
  #sign(d, office, kind, from, until, extra) {
    const issued = this.today(); const l = { v: 1, id: id(), office, from, until, issued }; const p = licenceProblem(l); if (p) no('KOD', p);
    const code = signLicence(createPrivateKey({ key: Buffer.from(d.key.priv, 'base64'), type: 'pkcs8', format: 'der' }), l);
    if (readLicence([publicKey(d.key.pub)], code)?.id !== l.id) no('KOD', 'Üretilen kod doğrulanamadı; kod verilmedi');
    return { id: l.id, no: office, kind, from, until, issued, code, cents: null, paidOn: null, method: null, refundedOn: null, moved: false, ...extra };
  }
  #checkClock(ok) { const c = this.#clock(); if (c && ok !== true) no('SAAT', `${c} Tarih doğruysa onaylayın; değilse önce bilgisayarın saatini düzeltin.`); }
  kodUret(f) {
    const plan = this.oner(f); this.#checkClock(f.clockOk); const pay = f.kind === 'yil' && f.paid === true ? this.#payment(f) : {};
    return this.#commit((d) => { const o = this.#office(d, f.id); const p = this.#sign(d, o.no, f.kind, plan.from, plan.until, pay); o.periods.push(p); d.lastDay = this.today(); return { periodId: p.id }; });
  }
  odeme({ id: oid, periodId, ...f }) { return this.#commit((d) => { const p = this.#period(d, oid, periodId); if (p.kind !== 'yil' || p.moved) no('YOK', 'Bu dönem için ödeme yazılmaz'); Object.assign(p, this.#payment(f)); return {}; }); }
  iade({ id: oid, periodId }) { return this.#commit((d) => { const p = this.#period(d, oid, periodId); if (!p.paidOn) no('YOK', 'Ödenmemiş dönem iade edilmez'); p.refundedOn = this.today(); return {}; }); }
  numaraDegisti({ id: oid, no: next, clockOk }) {
    this.#checkClock(clockOk);
    return this.#commit((d) => { const o = this.#office(d, oid); const x = this.#fields(d, { ...o, no: next }, oid); if (!x.no) no('NUMARA', 'Yeni müşteri numarasını yazın'); if (x.no === o.no) no('NUMARA', 'Bu, zaten kayıtlı numara');
      const today = this.today(); const live = o.periods.filter((p) => p.no === o.no && p.until >= today).sort((a, b) => a.from.localeCompare(b.from)); for (const p of live) o.periods.push(this.#sign(d, x.no, p.kind, max(p.from, today), p.until, { moved: true })); o.no = x.no; d.lastDay = today; return { count: live.length }; });
  }
  ileti({ id: oid, periodId }) { const o = this.#office(this.#open(), oid); if (periodId) { const p = this.#period(this.data, oid, periodId); return { text: licenceMessage(o.lang, p), code: p.code }; } const s = stateOf(o, this.today()); if (!s.until) no('YOK', 'Bu büronun bitiş günü yok'); return { text: reminderMessage(o.lang, { ...s, no: o.no, priceCents: this.data.settings.priceCents }) }; }

  // ---- Ayarlar
  ucret({ amount }) { const s = String(amount ?? '').trim(); const cents = s ? parseMoney(s) : null; if (s && !cents) no('TUTAR', 'Ücreti 600 ya da 600,00 biçiminde yazın'); return this.#commit((d) => { d.settings.priceCents = cents; return {}; }); }
  yedekKlasoru({ dir }) { const real = this.kasa.checkBackupDir(dir); this.#open(); this.kasa.backup(real, this.today()); this.#commit((d) => { d.settings.backupDir = real; }); return { dir: real }; }
  yedekle() { this.#open(); if (!this.data.settings.backupDir) no('YEDEK', 'Önce yedek klasörünü seçin'); this.#backup(); if (this.backupError) no('YEDEK', this.backupError); return {}; }
  csv() {
    const d = this.#open(); const today = this.today(); const q = (v) => { let s = String(v ?? ''); if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`; return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; }; const eur = (c) => (c === null ? '' : `${Math.floor(c / 100)},${String(c % 100).padStart(2, '0')}`);
    const rows = [['Büro', 'Müşteri no', 'Yetkili', 'İletişim', 'Durum', 'Dönem', 'Başlangıç', 'Son gün', 'Tutar (€)', 'Ödeme tarihi', 'Ödeme yolu', 'İade tarihi']];
    for (const o of d.offices) { const s = stateOf(o, today); const head = [o.name, o.no, o.contact, o.phone, s.state]; if (!o.periods.length) rows.push([...head, '', '', s.until ?? '', '', '', '', '']); for (const p of o.periods) rows.push([...head, p.kind === 'yil' ? 'yıllık' : 'ek deneme', p.from, p.until, eur(p.cents), p.paidOn ?? '', p.method ?? '', p.refundedOn ?? '']); }
    return '\uFEFF' + rows.map((r) => r.map(q).join(';')).join('\r\n') + '\r\n';
  }
}
/** Ekranın çağırabildiği işlevler. Dosya yolu isteyenler (yedekKlasoru, yedektenAc, csv) main.cjs'te kutuyla seçilir. */
export const CAGRI = ['durum', 'kur', 'kurtarmaSaklandi', 'ac', 'kurtar', 'kilitle', 'parolaDegis', 'yeniKurtarma', 'liste', 'buro', 'ayarlar', 'buroEkle', 'buroDuzelt', 'arsiv', 'oner', 'kodUret', 'odeme', 'iade', 'numaraDegisti', 'ileti', 'ucret', 'yedekle'];
