// Abonelik şeridi ve Ayarlar bölümü (docs/ABONELIK_V7.md §2H). Denetim sunucudadır; burası yalnız gösterir.
import { h, call, reload, msg, field, btn, toast, day, euro } from '/ui.js';

let sub = null;
/** Okunamazsa son bilinen durum kalır; kapı yine sunucudadır. */
export async function refreshSub() { try { sub = await call('GET', '/api/subscription'); } catch { /* şerit güncellenmez */ } }
const TEXT = {
  ended: (s) => (s.startsOn ? `Aboneliğiniz ${day(s.startsOn)} günü başlıyor.` : `Aboneliğiniz ${day(s.until)} günü bitti.`),
  none: () => 'Bu programda etkin abonelik yok.',
  unknown: () => 'Abonelik durumu okunamadı.',
};
const LOCKED = 'Kayıtlarınızı görebilir ve indirebilirsiniz, yeni kayıt giremezsiniz.';
const left = (s) => (s.daysLeft === 0 ? 'Aboneliğinizin son günü bugün.' : `Aboneliğiniz ${day(s.until)} günü bitiyor, ${s.daysLeft} gün kaldı.`);
export function subBanner() {
  if (!sub || sub.state === 'off' || (sub.state === 'active' && sub.daysLeft > 30)) return null;
  const link = h('a', { href: '#/ayarlar' }, 'Aboneliği yenile');
  return sub.state === 'active' ? msg('warn', left(sub), ' ', link) : msg('err', TEXT[sub.state](sub), ' ', LOCKED, ' ', link);
}
export async function subSection() {
  await refreshSub(); const s = sub; if (!s) return h('div', {}, h('h2', {}, 'Abonelik'), msg('err', 'Abonelik durumu okunamadı.'));
  if (s.state === 'off') return h('div', {}, h('h2', {}, 'Abonelik'), h('p', { class: 'small' }, 'Deneme sürümü: abonelik denetimi kapalı.'));
  const out = h('div'), code = h('textarea', { rows: 4, autocomplete: 'off', spellcheck: 'false', maxlength: 4000 });
  return h('div', {}, h('h2', {}, 'Abonelik'), s.state === 'active' ? msg(s.daysLeft > 30 ? 'ok' : 'warn', left(s)) : msg('err', TEXT[s.state](s), ' ', LOCKED),
    s.officeNo ? [h('p', { class: 'small' }, 'Müşteri numaranız. Yenilerken bunu bildirin:'), h('div', { class: 'code sm' }, s.officeNo)] : null,
    s.priceCents === null ? null : h('p', {}, 'Yıllık ücret: ', euro(s.priceCents)), s.contact ? h('p', {}, 'Yenilemek için: ', s.contact) : null,
    field('Abonelik kodu', code, 'full'), h('div', { class: 'row' }, btn('Kodu kaydet', async () => { if (!code.value.trim()) throw new Error('Abonelik kodunu yapıştırın'); sub = await call('POST', '/api/subscription', { code: code.value }); toast('Abonelik kodu kaydedildi.'); reload(); }, '', out)), out);
}
