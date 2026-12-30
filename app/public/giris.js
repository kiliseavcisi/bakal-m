// Büro girişi (docs/GIRIS_VE_PROVA_V7.md §2A) ve müşteriye verilecek mesaj (§2C).
import { h, clear, call, session, msg, field, inp, btn, sel, toast, dialog, langSwitch, t as tt, only, can } from '/ui.js';
import { AD, message } from '/i18n.js';

const MAIL = 'sonEposta'; const FIRST = 'muhasebeci@demo.local';
/** Yalnız e-posta hatırlanır, parola asla. İlk hesabın adı yalnız programın kendi bilgisayarında önceden yazılır. */
export const lastEmail = { get: () => { try { return localStorage.getItem(MAIL) ?? (/^(127\.0\.0\.1|localhost)$/.test(location.hostname) ? FIRST : ''); } catch { return ''; } }, set: (v) => { try { localStorage.setItem(MAIL, v); } catch { /* sonraki girişte elle yazılır */ } } };

export function loginView(root, start, note = null) {
  clear(root); document.querySelectorAll('dialog').forEach((d) => d.close());
  const out = h('div'); if (note) out.append(msg('warn', note)); const caps = h('p', { class: 'small', role: 'status', hidden: true }, 'Caps Lock açık.');
  const email = inp({ type: 'email', value: lastEmail.get(), autocomplete: 'username', autocapitalize: 'none', spellcheck: 'false' }), pw = inp({ type: 'password', autocomplete: 'current-password' }), code = inp({ autocomplete: 'one-time-code', maxlength: 12, autocapitalize: 'characters', spellcheck: 'false' });
  const see = h('input', { type: 'checkbox', onchange: () => { pw.type = see.checked ? 'text' : 'password'; pw.focus(); } });
  for (const ev of ['keydown', 'keyup']) pw.addEventListener(ev, (e) => { if (e.getModifierState) caps.hidden = !e.getModifierState('CapsLock'); });
  const one = h('div', {}, field('E-posta', email), field('Parola', pw), caps, h('label', { class: 'opt' }, see, 'Parolayı göster')), two = h('div', { hidden: true }, h('p', {}, 'Telefonunuzdaki doğrulama uygulamasında görünen 6 haneli kodu yazın.'), field('Doğrulama kodu', code, '', h('span', { class: 'small' }, 'Telefonunuz yoksa kurtarma kodlarınızdan birini yazın.')));
  const step = (n) => { one.hidden = n === 2; two.hidden = n !== 2; back.hidden = n !== 2; code.value = ''; (n === 2 ? code : pw).focus(); };
  const b = btn('Giriş yap', async () => {
    if (two.hidden && !email.value.trim()) { email.focus(); throw new Error('E-postayı yazın.'); } if (two.hidden && !pw.value) { pw.focus(); throw new Error('Parolayı yazın.'); } if (!two.hidden && !code.value.trim()) { code.focus(); throw new Error('Kodu yazın.'); }
    let r; try { r = await call('POST', '/api/login', { email: email.value.trim(), password: pw.value, code: two.hidden ? '' : code.value }); }
    catch (e) { const c = e.detail?.code; if (c === 'MFA_REQUIRED') return step(2); if (c === 'BAD_CODE') { code.value = ''; code.focus(); } else if (c === 'BAD_CREDENTIALS') { step(1); pw.select(); } throw e; }
    pw.value = ''; session.set(r.token); lastEmail.set(email.value.trim().toLowerCase()); await start();
  }, '', out);
  const back = btn('Geri', async () => { clear(out); step(1); }, 'sec'); back.hidden = true; const desk = Boolean(window.masaustu);
  root.append(h('main', { class: 'login', id: 'icerik' }, h('h1', {}, h('img', { src: '/logo.svg', alt: AD, width: 150, height: 44 })), h('p', { class: 'mut' }, 'Büro girişi'), h('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); b.click(); } }, one, two, out, b, back, h('button', { type: 'submit', hidden: true })),
    h('details', { class: 'help' }, h('summary', {}, 'Giremiyor musunuz?'), h('ul', {},
      h('li', {}, 'İlk parola, program ilk açıldığında bir kez gösterilir.'),
      h('li', {}, desk ? 'Parolanızı unuttuysanız üstteki menüden Yardım, sonra "Parolamı unuttum" seçin. Kayıtlarınız silinmez.' : 'Parolanızı unuttuysanız programın kurulu olduğu bilgisayarda Yardım menüsünden "Parolamı unuttum" seçin. Kayıtlarınız silinmez.'),
      h('li', {}, 'Çalışan hesabının parolasını büro yöneticisi Kullanıcılar sayfasından yeniler.'),
      h('li', {}, 'Doğrulama kodu gelmiyorsa telefonun saatini otomatiğe alın. Telefon kayıpsa kurtarma kodu yazın; o da yoksa "Parolamı unuttum" iki adımlı girişi de kapatır.'),
      h('li', {}, 'Müşteriler buradan girmez. Telefon uygulamasını ya da adresin sonuna /m yazarak telefon sayfasını kullanırlar.'))),
    h('p', { class: 'small' }, 'Deneme sürümü, gerçek veri girmeyin.'), langSwitch(() => loginView(root, start, note))));
  (email.value ? pw : email).focus();
}

/** Yeni hesabın bilgileri: adres seçilir, mesaj üç dilde kopyalanır. Program mesajı kendisi göndermez. */
export async function customerCard(name, pw, done) {
  let a = { address: '', suggested: [] }; try { a = await call('GET', '/api/phone-address'); } catch { /* parola yine gösterilmeli */ }
  const list = [...new Set([a.address, ...a.suggested].filter(Boolean))]; const addr = list.length > 1 ? sel(list.map((x) => [x, x]), list[0]) : null; let lg = 'sq';
  const box = h('textarea', { rows: 7, readonly: true, class: 'mesaj', 'aria-label': 'Müşteriye gönderilecek mesaj' }); const fill = () => { box.value = message(lg, addr ? addr.value : list[0] ?? '', name, pw); };
  const pick = sel([['sq', 'Shqip'], ['tr', 'Türkçe'], ['en', 'English']], lg); pick.addEventListener('change', () => { lg = pick.value; fill(); }); addr?.addEventListener('change', fill); fill();
  const copy = async () => { box.focus(); box.select(); let ok = false; try { ok = document.execCommand('copy'); } catch { /* aşağıda söylenir */ } if (!ok) throw new Error('Kopyalanamadı. Mesaj seçili, Ctrl+C ile kopyalayın.'); toast('Kopyalandı.'); };
  dialog('Müşteriye verilecek bilgiler', (_c, out) => ({ body: h('div', {}, h('p', {}, 'Kullanıcı adı'), h('div', { class: 'code' }, name), h('p', {}, 'Parola'), h('div', { class: 'code' }, pw), msg('warn', 'Parola bir daha gösterilmez. Kaybolursa yenisini üretirsiniz.'),
    list.length ? null : msg('err', 'Telefon adresi yok. Bu sayfanın altındaki "Telefonların adresi" alanına yazın, sonra adresi müşteriye ayrıca verin.'),
    h('div', { class: 'g2' }, field('Mesajın dili', pick), addr ? field('Adres', addr) : null), field('Mesaj', box), h('div', { class: 'row' }, btn('Mesajı kopyala', copy, '', out)), h('p', { class: 'small' }, 'Yalnız müşterinin kendisine gönderin. Müşteri mesajın tamamını telefon uygulamasındaki adres alanına yapıştırabilir.')) })).addEventListener('close', done);
}
export async function phoneAddressBox() {
  const a = await call('GET', '/api/phone-address'); const i = inp({ value: a.address, maxlength: 200, placeholder: 'https://defteri.ornek.com', spellcheck: 'false' }); const out = h('div');
  return h('div', {}, h('h2', {}, 'Telefonların adresi'), h('p', { class: 'small' }, a.suggested.length ? `Boş bırakırsanız büro içi Wi-Fi adresi kullanılır: ${a.suggested.join(', ')}` : 'Müşterinin telefon uygulamasına yazacağı adres.'), only('office', h('div', { class: 'row' }, field('Büro dışından bağlanılıyorsa adres', i, 'w'), btn('Kaydet', async () => { const r = await call('POST', '/api/phone-address', { address: i.value }); i.value = r.address; toast(tt('Kaydedildi.')); }, 'sec', out))), a.address && !can('office') ? h('p', {}, a.address) : null, out);
}
