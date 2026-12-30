// Abonelik şeridi ve Ayarlar bölümü (docs/ABONELIK_V7.md §2H). Denetim sunucudadır; burası yalnız gösterir.
import { h, call, reload, msg, field, btn, toast, day, euro, only } from '/ui.js';

let sub = null;
/** Okunamazsa son bilinen durum kalır; kapı yine sunucudadır. */
export async function refreshSub() { try { sub = await call('GET', '/api/subscription'); } catch { /* şerit güncellenmez */ } }
const TEXT = {
  ended: (s) => (s.startsOn ? `Aboneliğiniz ${day(s.startsOn)} günü başlıyor.` : `Aboneliğiniz ${day(s.until)} günü bitti.`),
  trial_ended: (s) => `Ücretsiz denemeniz ${day(s.until)} günü bitti.`,
  unknown: () => 'Abonelik durumu okunamadı.',
};
const LOCKED = 'Kayıtlarınızı görebilir ve indirebilirsiniz, yeni kayıt giremezsiniz.';
const trial = (s) => s.state.startsWith('trial'); const open = (s) => s.state === 'active' || s.state === 'trial';
const left = (s) => (trial(s) ? (s.daysLeft === 0 ? 'Ücretsiz denemenizin son günü bugün.' : `Ücretsiz denemeniz ${day(s.until)} günü bitiyor, ${s.daysLeft} gün kaldı.`) + (s.startsOn ? ` Aboneliğiniz ${day(s.startsOn)} günü başlıyor.` : '') : s.daysLeft === 0 ? 'Aboneliğinizin son günü bugün.' : `Aboneliğiniz ${day(s.until)} günü bitiyor, ${s.daysLeft} gün kaldı.`);
export function subBanner() {
  if (!sub || sub.state === 'off' || (sub.state === 'active' && sub.daysLeft > 30)) return null;
  const link = only('office', h('a', { href: '#/ayarlar' }, trial(sub) ? 'Abonelik al' : 'Aboneliği yenile'));
  return open(sub) ? msg('warn', left(sub), ' ', link) : msg('err', TEXT[sub.state](sub), ' ', LOCKED, ' ', link);
}
export async function subSection() {
  await refreshSub(); const s = sub; if (!s) return h('div', {}, h('h2', {}, 'Abonelik'), msg('err', 'Abonelik durumu okunamadı.'));
  if (s.state === 'off') return h('div', {}, h('h2', {}, 'Abonelik'), h('p', { class: 'small' }, 'Deneme sürümü: abonelik denetimi kapalı.'));
  const out = h('div'), code = h('textarea', { rows: 4, autocomplete: 'off', spellcheck: 'false', maxlength: 4000 });
  return h('div', {}, h('h2', {}, 'Abonelik'), open(s) ? msg(s.daysLeft > 30 ? 'ok' : 'warn', left(s)) : msg('err', TEXT[s.state](s), ' ', LOCKED),
    s.officeNo ? [h('p', { class: 'small' }, trial(s) ? 'Müşteri numaranız. Abonelik alırken bunu bildirin:' : 'Müşteri numaranız. Yenilerken bunu bildirin:'), h('div', { class: 'code sm' }, s.officeNo)] : null,
    s.priceCents === null ? null : h('p', {}, 'Yıllık ücret: ', euro(s.priceCents)), s.contact ? h('p', {}, trial(s) ? 'Abonelik için: ' : 'Yenilemek için: ', s.contact) : null,
    only('office', field('Abonelik kodu', code, 'full')), only('office', h('div', { class: 'row' }, btn('Kodu kaydet', async () => { if (!code.value.trim()) throw new Error('Abonelik kodunu yapıştırın'); sub = await call('POST', '/api/subscription', { code: code.value }); toast('Abonelik kodu kaydedildi.'); reload(); }, '', out))), out);
}
