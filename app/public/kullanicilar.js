// Büro kullanıcıları (docs/KULLANICILAR_V8.md §2C-L). Denetim sunucudadır; burası gösterir ve sorar.
import { h, clear, call, state, reload, msg, pill, field, inp, sel, table, td, btn, toast, dialog, when, head, session, langSwitch, plain, empty } from '/ui.js';
import { AD } from '/i18n.js';

const ROLES = { assistant: ['Veri girişi', 'Belge, alış, satış, ödeme ve banka kaydı girer. İptal edemez, ay kilitleyemez; bordroyu ve vergi dairesi dosyalarını göremez.'], accountant: ['Muhasebeci', 'Bütün muhasebe işlerini yapar: iptal, ay kilidi, bordro, vergi dairesi, müşteri hesapları.'], viewer: ['Yalnız görme', 'Defteri, belgeleri ve raporları görür, hiçbir şey değiştiremez. Bordroyu göremez.'], owner: ['Yönetici', 'Her şeyi yapar. Kullanıcıları, yedeği ve aboneliği de yönetir; bütün firmaları görür.'] };
const pass = (ac = 'current-password') => inp({ type: 'password', autocomplete: ac });

/** Geçici parola yalnız bir kez gösterilir. */
function card(email, pw, title) {
  const box = h('textarea', { rows: 2, readonly: true, class: 'mesaj', 'aria-label': 'Giriş bilgileri' }); box.value = `${email}\n${pw}`;
  const copy = async () => { box.focus(); box.select(); let ok = false; try { ok = document.execCommand('copy'); } catch { /* aşağıda söylenir */ } if (!ok) throw new Error('Kopyalanamadı. Yazı seçili, Ctrl+C ile kopyalayın.'); toast('Kopyalandı.'); };
  dialog(title, (_c, out) => ({ body: h('div', {}, h('p', {}, 'Bu bilgileri çalışanınıza verin. İlk girişte kendi parolasını belirler.'), box, msg('warn', 'Geçici parola bir daha gösterilmez. Kaybolursa yenisini üretirsiniz.'), h('div', { class: 'row' }, btn('Kopyala', copy, '', out))) })).addEventListener('close', reload);
}
function userDialog(u) {
  dialog(u ? 'Kullanıcının yetkisi' : 'Kullanıcı ekle', (close) => {
    const name = inp({ maxlength: 80, value: u?.name ?? '' }), email = inp({ type: 'email', maxlength: 200, autocapitalize: 'none', spellcheck: 'false' }), pw = pass();
    const role = sel(Object.entries(ROLES).map(([k, [t]]) => [k, t]), u?.role ?? 'assistant'); const why = h('p', { class: 'small', role: 'status' }), warn = msg('warn', 'Yönetici yedeği, aboneliği ve bütün kullanıcıları yönetir. Yalnız güvendiğiniz kişiye verin.');
    const all = h('input', { type: 'radio', name: 'kapsam', checked: u ? u.all : true }), some = h('input', { type: 'radio', name: 'kapsam', checked: u ? !u.all : false });
    const boxes = state.companies.map((c) => h('input', { type: 'checkbox', value: c.id, checked: u ? u.companyIds.includes(c.id) : false }));
    const list = h('div', { class: 'firmasec' }, boxes.map((b, i) => h('label', { class: 'opt' }, b, plain(state.companies[i].name)))), scope = h('fieldset', { class: 'kapsam' }, h('legend', {}, 'Hangi firmalar?'), h('label', { class: 'opt' }, all, 'Bütün firmalar, sonradan eklenenler dahil'), h('label', { class: 'opt' }, some, 'Yalnız seçtiklerim'), list);
    const draw = () => { clear(why); why.append(h('span', {}, ROLES[role.value][1])); warn.hidden = role.value !== 'owner'; scope.hidden = role.value === 'owner'; list.hidden = !some.checked; };
    for (const e of [role, all, some]) e.addEventListener('change', draw); draw();
    return { noEnter: true, ok: u ? 'Kaydet' : 'Ekle', body: h('div', {}, h('div', { class: 'g2' }, field('Ad soyad', name), u ? field('E-posta', inp({ value: u.email, disabled: true })) : field('E-posta', email), field('Yetki', role, 'full')), why, warn, scope, field('Sizin parolanız', pw)),
      onOk: async () => {
        const b = { password: pw.value, name: name.value, role: role.value, all: role.value === 'owner' || all.checked, companyIds: role.value !== 'owner' && some.checked ? boxes.filter((x) => x.checked).map((x) => Number(x.value)) : [] };
        if (!b.name.trim()) { name.focus(); throw new Error('Ad soyad yazın.'); } if (!u && !email.value.trim()) { email.focus(); throw new Error('E-postayı yazın.'); } if (!b.all && !b.companyIds.length) throw new Error('En az bir firma seçin'); if (!pw.value) { pw.focus(); throw new Error('Kendi parolanızı yazın.'); }
        if (u) { await call('POST', `/api/users/${u.id}`, { ...b, rev: u.rev }); close(); toast('Kaydedildi.'); reload(); } else { const r = await call('POST', '/api/users', { ...b, email: email.value }); close(); card(r.email, r.password, 'Kullanıcı eklendi'); }
      } };
  }, 'big');
}
/** Parola isteyen onay kutusu. */
const ask = (title, text, ok, run, danger = false) => dialog(title, (close) => { const p = pass(); return { body: h('div', {}, h('p', {}, text), field('Sizin parolanız', p)), ok, danger, onOk: async () => { if (!p.value) { p.focus(); throw new Error('Kendi parolanızı yazın.'); } await run(p.value, close); } }; });
const reset = (u) => ask('Yeni geçici parola verilsin mi?', `${u.email} hesabının eski parolası geçmez, açık oturumları kapanır ve iki adımlı girişi kapanır.`, 'Yeni parola ver', async (password, close) => { const r = await call('POST', `/api/users/${u.id}/reset`, { password }); close(); card(r.email, r.password, 'Yeni geçici parola'); });
const enable = (u) => ask('Hesap yeniden açılsın mı?', `${u.email} eski yetkisi ve parolasıyla yeniden girebilir.`, 'Hesabı aç', async (password, close) => { await call('POST', `/api/users/${u.id}/disable`, { disabled: false, password }); close(); reload(); });
const disable = (u) => dialog('Hesap kapatılsın mı?', (close) => ({ body: h('p', {}, `${u.email} hemen çıkarılır ve bir daha giremez. Girdiği kayıtlar ve adı defterde kalır.`), ok: 'Hesabı kapat', danger: true, onOk: async () => { await call('POST', `/api/users/${u.id}/disable`, { disabled: true }); close(); toast('Hesap kapatıldı.'); reload(); } }));

export async function usersView(body) {
  const { users, lan } = await call('GET', '/api/users'); const names = new Map(state.companies.map((c) => [c.id, c.name]));
  const where = (u) => (u.all ? 'Bütün firmalar' : u.companyIds.length === 1 ? plain(names.get(u.companyIds[0]) ?? '') : `${u.companyIds.length} firma`);
  body.append(head('Kullanıcılar', 'Her çalışan kendi hesabıyla girer ve yalnız yetkili olduğu işi yapar.', btn('Kullanıcı ekle', async () => userDialog(null))),
    table(['Ad', 'Yetki', 'Firmalar', 'Son giriş', 'Durum', ''], users.map((u) => h('tr', { class: u.disabled ? 'kapali' : '' }, h('td', {}, h('b', {}, plain(u.name)), h('div', { class: 'small' }, plain(u.email))), td(ROLES[u.role]?.[0] ?? 'Yetkisiz'), td(where(u), 'mut'), td(u.lastLogin ? when(u.lastLogin) : 'Hiç girmedi', 'mut'),
      h('td', {}, u.disabled ? pill('', 'Kapalı') : u.mustChange ? pill('warn', 'İlk giriş bekleniyor') : pill('ok', 'Açık'), u.mfa ? h('div', { class: 'small' }, 'İki adım açık') : null),
      h('td', { class: 'act' }, u.you ? h('span', { class: 'mut' }, 'Siz') : u.disabled ? btn('Hesabı aç', async () => enable(u), 'link') : [btn('Yetkiyi değiştir', async () => userDialog(u), 'sec'), btn('Yeni parola', async () => reset(u), 'link'), btn('Kapat', async () => disable(u), 'link')])))),
    users.length === 1 ? empty('Tek kullanıcı sizsiniz', 'Çalışanlarınıza ayrı hesap açın; parolanızı paylaşmayın.') : '',
    h('h2', {}, 'Yetkiler'), h('ul', { class: 'yetkiler' }, Object.values(ROLES).map(([t, d]) => h('li', {}, h('b', {}, t), ' ', h('span', { class: 'mut' }, d)))));
  if (!lan) return; const out = h('div');
  body.append(h('h2', {}, 'Bürodaki diğer bilgisayarlar'), h('p', {}, lan.on ? 'Açık. Aynı ağdaki bilgisayarlar paneli tarayıcıdan açabilir.' : 'Kapalı. Panel yalnız bu bilgisayardan açılır.'),
    h('div', {}, lan.on ? [h('p', { class: 'small' }, 'Diğer bilgisayarın tarayıcısına şu adresi yazın:'), lan.addresses.length ? h('div', { class: 'code sm' }, lan.addresses.join('  ')) : msg('warn', 'Bu bilgisayar şu an bir ağa bağlı görünmüyor.'), h('p', { class: 'small' }, 'Bu bilgisayar ve program açık kalmalı. Açılmazsa güvenlik duvarında programa izin verin.'), msg('warn', 'Büro içi bağlantı şifrelenmez. Yalnız büronun kendi ağında kullanın, misafir Wi-Fi ağında kullanmayın.')] : null),
    h('div', { class: 'row' }, lan.on ? btn('Kapat', async () => { await call('POST', '/api/lan-panel', { on: false }); toast('Kapatıldı.'); reload(); }, 'sec', out) : btn('Aç', async () => ask('Diğer bilgisayarlar girebilsin mi?', 'Aynı ağdaki herkes giriş sayfasını görür, yalnız hesabı olan girer. Büro içi bağlantı şifrelenmez; misafirlerin de bağlandığı bir ağda açmayın.', 'Aç', async (password, close) => { await call('POST', '/api/lan-panel', { on: true, password }); close(); toast('Açıldı.'); reload(); }), 'sec')), out,
    h('p', { class: 'small' }, 'Kullanıcılar ve yedek yine yalnız bu bilgisayardan yönetilir.'));
}

/** Geçici parolayla ilk giriş: yeni parola belirlenmeden başka sayfa açılmaz. */
export function firstPassword(root, start, leave) {
  clear(root); document.querySelectorAll('dialog').forEach((d) => d.close()); const p1 = pass(), p2 = pass('new-password'), p3 = pass('new-password'), out = h('div');
  const b = btn('Parolayı kaydet', async () => { if (p2.value !== p3.value) throw new Error('Yeni parolalar aynı değil'); await call('POST', '/api/security/password', { current: p1.value, next: p2.value }); await start(); }, '', out);
  root.append(h('main', { class: 'login', id: 'icerik' }, h('h1', {}, h('img', { src: '/logo.svg', alt: AD, width: 150, height: 44 })), h('p', {}, 'Hoş geldiniz. Devam etmek için kendi parolanızı belirleyin.'), h('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); b.click(); } }, field('Size verilen geçici parola', p1), field('Yeni parola (en az 12 karakter)', p2), field('Yeni parola, tekrar', p3), out, b, btn('Çıkış', async () => { try { await call('POST', '/api/logout'); } catch { /* yerel oturum yine kapanır */ } session.set(null); leave(); }, 'sec'), h('button', { type: 'submit', hidden: true })), langSwitch(() => firstPassword(root, start, leave))));
  p1.focus();
}
