// Ekran: yalnız gösterir ve sorar; bütün kurallar src/is.mjs'te (docs/ABONELIK_YONETIMI_V10.md).
const kok = document.getElementById('app'); const bildirim = document.getElementById('bildirim');
class Uyari extends Error { constructor(m, kod) { super(m); this.kod = kod; } }
const cagir = async (ad, veri) => { const r = await window.yonetim.cagir(ad, veri); if (r.hata) { if (r.kod === 'KILITLI') giris(); throw new Uyari(r.hata, r.kod); } return r.veri; };
function h(etiket, ozellik, ...cocuk) {
  const e = document.createElement(etiket);
  for (const [k, v] of Object.entries(ozellik ?? {})) { if (v === false || v === null || v === undefined) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'value') e.value = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...cocuk.flat(3).filter((c) => c !== null && c !== undefined && c !== false)); return e;
}
let sayac = 0;
const alan = (ad, girdi, ipucu) => { girdi.id ||= `a${++sayac}`; return h('div', { class: 'f' }, h('label', { for: girdi.id }, ad), girdi, ipucu && h('div', { class: 'small' }, ipucu)); };
const metin = (o = {}) => h('input', { type: 'text', autocomplete: 'off', ...o }); const parola = (o = {}) => h('input', { type: 'password', autocomplete: 'off', ...o });
const sec = (deger, secenek) => h('select', { value: null }, secenek.map(([v, t]) => h('option', { value: v, selected: v === deger }, t)));
const AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
const gun = (d) => (d ? `${Number(d.slice(8))} ${AY[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}` : ''); const para = (c) => `${String(Math.floor(c / 100)).replace(/\B(?=(\d{3})+$)/g, '.')},${String(c % 100).padStart(2, '0')} €`;
const girdiPara = (c) => (c ? `${Math.floor(c / 100)},${String(c % 100).padStart(2, '0')}` : '');
const YOL = { havale: 'Havale', nakit: 'Nakit', diger: 'Diğer' }; const DIL = [['sq', 'Arnavutça'], ['tr', 'Türkçe'], ['en', 'İngilizce']];
const DURUM = { numara_yok: ['', 'Başlamadı'], deneme: ['warn', 'Denemede'], deneme_bitti: ['err', 'Deneme bitti'], aktif: ['ok', 'Aktif'], bitiyor: ['warn', 'Bitiyor'], baslayacak: ['', 'Başlayacak'], bitti: ['err', 'Bitti'] };
const rozet = (s) => h('span', { class: `pill ${DURUM[s][0]}` }, DURUM[s][1]);
const kalan = (b) => (b.left === null ? '' : b.state === 'baslayacak' ? `${b.left} gün sonra başlıyor` : b.left < 0 ? `${-b.left} gün önce bitti` : b.left === 0 ? 'Bugün son gün' : `${b.left} gün kaldı`);
let zaman; function bildir(t) { bildirim.textContent = t; bildirim.classList.add('acik'); clearTimeout(zaman); zaman = setTimeout(() => bildirim.classList.remove('acik'), 3500); }
/** Düğme işlem bitene kadar kapalıdır; hata düğmenin formunda yazar. */
function yap(btn, kutu, is) { return async (e) => { e?.preventDefault(); if (btn.disabled) return; btn.disabled = true; kutu.replaceChildren(); try { await is(); } catch (x) { kutu.replaceChildren(h('div', { class: 'msg err', role: 'alert' }, x instanceof Uyari ? x.message : 'Beklenmeyen hata')); } finally { btn.disabled = false; } }; }
function form(baslik, icerik, yazi, is) { const kutu = h('div'); const b = h('button', { class: 'ana', type: 'submit' }, yazi); const f = h('form', { novalidate: true }, baslik, icerik, kutu, b); f.addEventListener('submit', yap(b, kutu, is)); return f; }
const kopya = async (text, ne) => { await cagir('kopyala', { text }); bildir(`${ne} kopyalandı`); };
function pencere(baslik, icerik, yazi, is, tur = '') {
  const kutu = h('div'); const b = h('button', { type: 'submit', class: tur }, yazi); const d = h('dialog', { 'aria-label': baslik });
  const f = h('form', { novalidate: true }, h('h2', null, baslik), icerik, kutu, h('div', { class: 'foot' }, h('button', { type: 'button', class: 'sec', onclick: () => d.close() }, 'Vazgeç'), b)); f.addEventListener('submit', yap(b, kutu, async () => { if (await is() !== false) d.close(); }));
  d.append(f); d.addEventListener('close', () => d.remove()); document.body.append(d); d.showModal(); return d;
}
const pencereleriKapat = () => document.querySelectorAll('dialog').forEach((d) => d.close());

// ---- Giriş ve kurulum
const kapi = (...x) => { pencereleriKapat(); kok.replaceChildren(h('main', { class: 'giris' }, h('img', { src: '/logo/logo.svg', alt: 'Defteri' }), ...x)); kok.querySelector('input')?.focus(); };
async function giris() {
  const d = await window.yonetim.cagir('durum'); const s = d.veri; if (s.open) return liste(); if (!s.exists) return kurulum(s);
  const p = parola(); kapi(form(h('h1', null, 'Abonelik yönetimi'), alan('Parola', p), 'Aç', async () => { await cagir('ac', { password: p.value }); liste(); }), h('div', { class: 'alt' }, h('button', { class: 'link', onclick: unuttum }, 'Parolamı unuttum'), h('button', { class: 'link', onclick: yedekten }, 'Yedekten aç')));
}
function kurulum(s) {
  const a = parola(); const b = parola();
  kapi(form([h('h1', null, 'İlk kurulum'), h('p', { class: 'mut' }, 'Bu program yalnız senin için. Müşterilerine verme.'), s.copies && h('div', { class: 'msg err' }, 'Bu bilgisayarda eski bir kayıt kopyası var. Programı daha önce kullandıysan yeniden kurma, "Yedekten aç" de.')], [alan('Parola belirle', a, 'En az 12 karakter. Başka yerde kullanmadığın bir parola seç.'), alan('Parola, yeniden', b)], 'Kur', async () => { const r = await cagir('kur', { password: a.value, again: b.value }); kurtarmaGoster(r.recovery, liste); }),
    h('div', { class: 'alt' }, h('button', { class: 'link', onclick: yedekten }, 'Daha önce kullandım, yedekten aç')));
}
function kurtarmaGoster(kod, sonra) {
  const g = metin({ maxlength: 4 });
  kapi(form([h('h1', null, 'Kurtarma kodunu kâğıda yaz'), h('p', null, 'Parolanı unutursan programı yalnız bu kod açar. Bir daha gösterilmez. Fotoğrafını çekme, kimseye gönderme.'), h('div', { class: 'kod', id: 'kurtarma' }, kod)], alan('Yazdığın kodun son dört harfi', g), 'Yazdım, devam et', async () => { await cagir('kurtarmaSaklandi', { group: g.value }); sonra(); }));
}
function unuttum() {
  const c = metin(); const a = parola(); const b = parola();
  kapi(form([h('h1', null, 'Parolanı yenile')], [alan('Kurtarma kodu', c, 'Kurulumda kâğıda yazdığın kod'), alan('Yeni parola', a, 'En az 12 karakter'), alan('Yeni parola, yeniden', b)], 'Parolayı değiştir ve aç', async () => { await cagir('kurtar', { code: c.value, password: a.value, again: b.value }); liste(); }), h('div', { class: 'alt' }, h('button', { class: 'link', onclick: giris }, 'Geri')));
}
function yedekten() {
  const p = parola(); const tur = sec('pw', [['pw', 'Parola'], ['rc', 'Kurtarma kodu']]);
  kapi(form([h('h1', null, 'Yedekten aç'), h('p', { class: 'mut' }, 'Yedek klasöründeki en yeni "defteri-yonetim-…" dosyasını seç. Bu bilgisayardaki kayıt silinmez, kopyası saklanır.')], [alan('Ne ile açılsın', tur), alan('Yedeğin parolası ya da kurtarma kodu', p)], 'Dosyayı seç ve aç', async () => { const r = await cagir('yedektenAc', { secret: p.value, how: tur.value }); if (!r.vazgecti) liste(); }), h('div', { class: 'alt' }, h('button', { class: 'link', onclick: giris }, 'Geri')));
}

// ---- Kabuk
const sayfa = (hangi, ...x) => { const n = (ad, yazi, git) => h('button', { type: 'button', 'aria-current': hangi === ad && 'page', onclick: git }, yazi); kok.replaceChildren(h('header', { class: 'ust' }, h('img', { src: '/logo/logo.svg', alt: 'Defteri' }), h('span', null, 'Yönetim'), h('nav', null, n('liste', 'Bürolar', liste), n('ayar', 'Ayarlar', ayarlar), h('button', { type: 'button', onclick: async () => { await cagir('kilitle'); giris(); } }, 'Kilitle'))), h('main', { class: 'ic' }, ...x)); scrollTo(0, 0); };
const uyarilar = (w) => [w.recovery && h('div', { class: 'msg err' }, 'Kurtarma kodunun saklandığı doğrulanmadı. ', h('button', { class: 'link', onclick: yeniKurtarma }, 'Yeni kod al')), w.backupDir && h('div', { class: 'msg err' }, 'Yedek klasörü seçilmedi. Bilgisayar bozulursa yeni kod üretemezsin. ', h('button', { class: 'link', onclick: klasorSec }, 'Klasör seç')), w.backup && h('div', { class: 'msg err' }, `Son yedek alınamadı: ${w.backup} `, h('button', { class: 'link', onclick: async () => { try { await cagir('yedekle'); bildir('Yedek alındı'); } catch (x) { bildir(x.message); } liste(); } }, 'Yeniden dene'))];
async function klasorSec() { try { const r = await cagir('yedekKlasoru'); if (!r.vazgecti) { bildir('Yedek alındı'); liste(); } } catch (x) { bildir(x.message); } }
function yeniKurtarma() { const p = parola(); pencere('Yeni kurtarma kodu', [h('p', null, 'Eski kod bundan sonraki kayıtları açmaz.'), alan('Parolan', p)], 'Kodu göster', async () => { const r = await cagir('yeniKurtarma', { password: p.value }); kurtarmaGoster(r.recovery, liste); }); }

// ---- Bürolar
let suz = 'hepsi'; let ara = '';
const SUZ = { hepsi: ['Hepsi', () => true], yakin: ['Yaklaşan ve biten', (o) => ['bitiyor', 'bitti', 'deneme_bitti'].includes(o.state) || (o.state === 'deneme' && o.left <= 2)], deneme: ['Denemede', (o) => o.state === 'deneme'], borc: ['Ödeme bekleyen', (o) => o.owes > 0], arsiv: ['Arşiv', () => true] };
const ONCE = ['bitiyor', 'deneme', 'bitti', 'deneme_bitti', 'numara_yok', 'baslayacak', 'aktif'];
async function liste() {
  const d = await cagir('liste'); const canli = d.offices.filter((o) => !o.archived); const say = (...s) => canli.filter((o) => s.includes(o.state)).length; const govde = h('div');
  const ciz = () => {
    const a = ara.toLocaleLowerCase('tr'); const x = d.offices.filter((o) => o.archived === (suz === 'arsiv') && SUZ[suz][1](o) && `${o.name} ${o.no}`.toLocaleLowerCase('tr').includes(a)).sort((p, q) => ONCE.indexOf(p.state) - ONCE.indexOf(q.state) || (p.until ?? '').localeCompare(q.until ?? '') || p.name.localeCompare(q.name, 'tr'));
    govde.replaceChildren(x.length ? h('div', { class: 'tablewrap' }, h('table', null, h('thead', null, h('tr', null, ['Büro', 'Durum', 'Son gün', 'Kalan', 'Ödeme', ''].map((t) => h('th', null, t)))), h('tbody', null, x.map((o) => h('tr', null, h('td', null, h('button', { class: 'ad', onclick: () => buro(o.id) }, o.name), h('div', { class: 'small' }, o.no || 'Müşteri numarası yok')), h('td', null, rozet(o.state)), h('td', null, gun(o.until)), h('td', null, kalan(o)), h('td', null, o.owes ? h('span', { class: 'pill warn' }, 'Bekliyor') : ''), h('td', { class: 'act' }, h('button', { class: 'sec', onclick: () => (o.no ? kodVer(o.id) : buroFormu(o.id)) }, o.no ? 'Kod ver' : 'Numara yaz')))))))
      : h('div', { class: 'bos' }, d.offices.length ? 'Bu listede büro yok.' : ['Henüz büro yok. İlk müşterini ekleyerek başla.', h('br'), h('button', { onclick: () => buroFormu() }, 'Büro ekle')]));
  };
  const tab = h('div', { class: 'tabs' }); const tabCiz = () => tab.replaceChildren(...Object.entries(SUZ).map(([k, [t]]) => h('button', { type: 'button', 'aria-pressed': String(suz === k), onclick: () => { suz = k; tabCiz(); ciz(); } }, t)));
  tabCiz(); ciz(); const q = metin({ value: ara, placeholder: 'Ad ya da numara', 'aria-label': 'Büro ara', class: 'ara' }); q.addEventListener('input', () => { ara = q.value; ciz(); });
  sayfa('liste', uyarilar(d.warn), h('div', { class: 'head' }, h('div', null, h('h1', null, 'Bürolar'), h('p', { class: 'mut' }, `Bugün ${gun(d.today)}`)), h('div', { class: 'acts' }, d.offices.length > 0 && h('button', { class: 'sec', onclick: async () => { try { const r = await cagir('csv'); if (!r.vazgecti) bildir('Liste kaydedildi'); } catch (x) { bildir(x.message); } } }, 'Excel için kaydet'), h('button', { onclick: () => buroFormu() }, 'Büro ekle'))),
    h('div', { class: 'strip' }, [['Aktif', say('aktif', 'bitiyor')], ['30 günde biten', say('bitiyor')], ['Denemede', say('deneme')], ['Biten', say('bitti', 'deneme_bitti')], [`${d.today.slice(0, 4)} tahsilatı`, para(d.yearPaid)]].map(([t, v]) => h('div', null, h('span', null, t), h('b', null, String(v))))), h('div', { class: 'arac' }, tab, q), govde);
}
async function buroFormu(id) {
  const o = id ? await cagir('buro', { id }) : { lang: 'sq' }; const ad = metin({ value: o.name ?? '', maxlength: 120 }); const no = metin({ value: o.no ?? '', placeholder: 'DFT-XXXX-XXXX-XXXX' }); const yet = metin({ value: o.contact ?? '' }); const tel = metin({ value: o.phone ?? '' }); const dil = sec(o.lang, DIL); const den = h('input', { type: 'date', value: o.trialStart ?? '' }); const not = h('textarea', { rows: 2 }); not.value = o.note ?? '';
  pencere(id ? 'Büro bilgileri' : 'Büro ekle', h('div', { class: 'iki' }, h('div', { class: 'tam' }, alan('Büronun adı', ad)), h('div', { class: 'tam' }, alan('Müşteri numarası', no, 'Büronun programında, Ayarlar ve yedek sayfasında yazar. Sonra da ekleyebilirsin.')), alan('Yetkili', yet), alan('Telefon ya da e-posta', tel), alan('İleti dili', dil), alan('Denemenin başladığı gün', den, 'Büronun programa ilk girdiği gün. Yedi gün sürer.'), h('div', { class: 'tam' }, alan('Not', not))), 'Kaydet', async () => { const r = await cagir(id ? 'buroDuzelt' : 'buroEkle', { id, name: ad.value, no: no.value, contact: yet.value, phone: tel.value, lang: dil.value, trialStart: den.value, note: not.value }); bildir('Kaydedildi'); buro(id ?? r.id); }).classList.add('big');
}
async function buro(id, yeni) {
  const o = await cagir('buro', { id }); const ilk = o.periods.find((p) => p.id === yeni); const bilgi = (t, v) => h('div', null, h('dt', null, t), h('dd', null, v || 'Yazılmadı'));
  const kutu = h('div'); const dene = (f) => async () => { kutu.replaceChildren(); try { await f(); } catch (x) { kutu.replaceChildren(h('div', { class: 'msg err', role: 'alert' }, x.message)); } };
  const ilet = async (p) => kopya((await cagir('ileti', { id, periodId: p.id })).text, 'İleti');
  sayfa('', h('button', { class: 'link geri', onclick: liste }, 'Bürolar'), h('div', { class: 'head' }, h('div', null, h('h1', null, o.name), h('p', null, rozet(o.state), ' ', o.until && `${o.state === 'baslayacak' ? 'Başlangıç' : 'Son gün'} ${gun(o.state === 'baslayacak' ? o.from : o.until)}, ${kalan(o)}`)), h('div', { class: 'acts' }, o.until && o.state !== 'baslayacak' && h('button', { class: 'sec', onclick: dene(async () => kopya((await cagir('ileti', { id })).text, 'Hatırlatma')) }, 'Hatırlatmayı kopyala'), h('button', { onclick: () => (o.no ? kodVer(id) : buroFormu(id)) }, o.no ? 'Kod ver' : 'Numara yaz'))), kutu,
    ilk && h('div', { class: 'ozet', id: 'yenikod' }, h('b', null, `Kod hazır: ${gun(ilk.from)} - ${gun(ilk.until)}`), h('p', null, 'İletiyi kopyala, WhatsApp ya da e-postayla büroya gönder. Büro kodu programındaki Ayarlar ve yedek sayfasına yapıştırır.'), h('div', { class: 'kod uzun' }, ilk.code), h('div', { class: 'row' }, h('button', { onclick: dene(() => ilet(ilk)) }, 'İletiyi kopyala'), h('button', { class: 'sec', onclick: dene(() => kopya(ilk.code, 'Kod')) }, 'Yalnız kodu kopyala'))),
    h('dl', { class: 'bilgi' }, bilgi('Müşteri numarası', o.no), bilgi('Yetkili', o.contact), bilgi('Telefon ya da e-posta', o.phone), bilgi('Deneme', o.trialStart && `${gun(o.trialStart)} - ${gun(o.trialEnd)}`), bilgi('İleti dili', DIL.find(([k]) => k === o.lang)[1]), o.note && bilgi('Not', o.note)),
    h('div', { class: 'row' }, h('button', { class: 'sec', onclick: () => buroFormu(id) }, 'Bilgileri düzelt'), o.no && o.periods.length > 0 && h('button', { class: 'sec', onclick: () => numaraDegisti(o) }, 'Numara değişti'), h('button', { class: 'sec', onclick: dene(async () => { await cagir('arsiv', { id, on: !o.archived }); bildir(o.archived ? 'Listeye alındı' : 'Arşive alındı'); liste(); }) }, o.archived ? 'Arşivden çıkar' : 'Arşive al')),
    h('h2', null, 'Verilen kodlar'), o.periods.length ? h('div', { class: 'tablewrap' }, h('table', null, h('thead', null, h('tr', null, ['Dönem', 'Tür', 'Ödeme', ''].map((t) => h('th', null, t)))), h('tbody', null, [...o.periods].reverse().map((p) => h('tr', null, h('td', null, `${gun(p.from)} - ${gun(p.until)}`, h('div', { class: 'small' }, p.old ? `Eski numaraya verildi: ${p.no}` : `Verildi: ${gun(p.issued)}`)), h('td', null, p.kind === 'yil' ? 'Yıllık' : 'Ek deneme'), h('td', null, p.moved ? 'Eski numaradan taşındı' : p.kind === 'deneme' ? 'Ücretsiz' : p.paidOn ? [`${para(p.cents)}, ${gun(p.paidOn)}, ${YOL[p.method]}`, p.refundedOn && h('div', { class: 'small' }, `İade edildi: ${gun(p.refundedOn)}. Kod ${gun(p.until)} gününe kadar çalışır.`)] : h('span', { class: 'pill warn' }, 'Bekliyor')),
      h('td', { class: 'act' }, p.kind === 'yil' && !p.moved && !p.refundedOn && h('button', { class: p.paidOn ? 'link' : 'sec', onclick: () => odeme(o, p) }, p.paidOn ? 'Ödemeyi düzelt' : 'Ödendi'), p.paidOn && !p.refundedOn && h('button', { class: 'link', onclick: () => pencere('İade edildi', h('p', null, `Bu yalnız kaydına yazılır. Verdiğin kod ${gun(p.until)} gününe kadar çalışmaya devam eder.`), 'İade edildi yaz', async () => { await cagir('iade', { id, periodId: p.id }); buro(id); }, 'danger') }, 'İade'), !p.old && h('button', { class: 'link', onclick: dene(() => ilet(p)) }, 'İletiyi kopyala'))))))) : h('p', { class: 'mut' }, 'Henüz kod verilmedi.'));
}
const odemeAlani = (cents, day, way) => { const t = metin({ value: girdiPara(cents), inputmode: 'decimal', placeholder: '600,00' }); const g = h('input', { type: 'date', value: day }); const y = sec(way ?? 'havale', Object.entries(YOL)); return { el: h('div', { class: 'iki' }, alan('Tutar (€)', t), alan('Ödendiği gün', g), alan('Ödeme yolu', y)), oku: () => ({ amount: t.value, paidOn: g.value, method: y.value }) }; };
function odeme(o, p) { const a = odemeAlani(p.cents ?? o.price, p.paidOn ?? o.today, p.method); pencere('Ödeme', a.el, 'Kaydet', async () => { await cagir('odeme', { id: o.id, periodId: p.id, ...a.oku() }); bildir('Ödeme yazıldı'); buro(o.id); }); }
/** Şüpheli tarih onayı: is.mjs 'SAAT' verirse kutu görünür. */
const saatOnayi = () => { const k = h('input', { type: 'checkbox' }); const el = h('label', { class: 'opt', hidden: true }, k, 'Bilgisayarın tarihi doğru, kodu ver'); return { el, ok: () => k.checked, sar: async (f) => { try { return await f(); } catch (x) { if (x.kod === 'SAAT') el.hidden = false; throw x; } } }; };
function numaraDegisti(o) { const n = metin({ placeholder: 'DFT-XXXX-XXXX-XXXX' }); const s = saatOnayi(); pencere('Numara değişti', [h('p', null, 'Büro programı boş veriyle yeniden başlattıysa numarası değişir. Kalan süre için yeni numaraya ücretsiz kod üretilir.'), alan('Yeni müşteri numarası', n), s.el], 'Yeni kod üret', async () => { const r = await s.sar(() => cagir('numaraDegisti', { id: o.id, no: n.value, clockOk: s.ok() })); bildir(r.count ? 'Yeni kod üretildi' : 'Numara değişti, kalan süre yoktu'); const y = await cagir('buro', { id: o.id }); buro(o.id, r.count ? y.periods.at(-r.count).id : undefined); }); }
async function kodVer(id) {
  const o = await cagir('buro', { id }); const tur = sec('1', [['1', '1 yıl'], ['2', '2 yıl'], ['3', '3 yıl'], ['d', 'Ek deneme (ücretsiz)']]); const gunSay = metin({ value: '7', inputmode: 'numeric' }); const gunAlan = alan('Kaç gün', gunSay); const bas = h('input', { type: 'date' }); const oz = h('div', { class: 'ozet', 'aria-live': 'polite' }); const s = saatOnayi();
  const od = h('input', { type: 'radio', name: 'od', checked: true }); const sonra = h('input', { type: 'radio', name: 'od' }); const pa = odemeAlani(o.price, o.today); const odAlan = h('fieldset', null, h('legend', null, 'Ödeme'), h('label', { class: 'opt' }, od, 'Ödedi'), h('label', { class: 'opt' }, sonra, 'Sonra ödeyecek'), pa.el);
  const istek = () => ({ id, kind: tur.value === 'd' ? 'deneme' : 'yil', years: Number(tur.value) || 1, days: Number(gunSay.value), from: bas.value }); let sira = 0;
  const hesap = async () => { const n = ++sira; const d = tur.value === 'd'; gunAlan.hidden = !d; odAlan.hidden = d; pa.el.hidden = !od.checked; try { const p = await cagir('oner', istek()); if (n !== sira) return; if (!bas.value) bas.value = p.from; oz.replaceChildren(...[h('b', null, `${gun(p.from)} - ${gun(p.until)}`), h('div', { class: 'small' }, `Son gün dahil. Bugün ${gun(p.today)}.`), p.lostDays > 0 && h('div', { class: 'msg warn' }, `Büronun ${p.lostDays} ücretsiz deneme günü yanıyor. Önerilen başlangıç: ${gun(p.suggested)}`), p.gapDays > 0 && h('div', { class: 'msg warn' }, `Büro arada ${p.gapDays} gün yeni kayıt giremez.`)].filter(Boolean)); s.el.hidden = !p.clock; } catch (x) { if (n === sira) oz.replaceChildren(h('div', { class: 'msg err' }, x.message)); } };
  for (const e of [tur, gunSay, bas, od, sonra]) e.addEventListener('input', hesap); await hesap();
  pencere(`Kod ver: ${o.name}`, [h('div', { class: 'iki' }, alan('Süre', tur), gunAlan, alan('Başlangıç', bas)), oz, odAlan, s.el], 'Kodu üret', async () => { const i = istek(); const r = await s.sar(() => cagir('kodUret', { ...i, paid: i.kind === 'yil' && od.checked, ...pa.oku(), clockOk: s.ok() })); bildir('Kod üretildi ve kaydedildi'); buro(id, r.periodId); });
}

// ---- Ayarlar
async function ayarlar() {
  const a = await cagir('ayarlar'); const u = metin({ value: girdiPara(a.priceCents), placeholder: 'Belirlenmedi', inputmode: 'decimal' }); const uk = h('div'); const ub = h('button', { class: 'sec' }, 'Kaydet'); ub.addEventListener('click', yap(ub, uk, async () => { await cagir('ucret', { amount: u.value }); bildir('Kaydedildi'); }));
  const bolum = (t, ...x) => h('section', { class: 'ayar' }, h('h2', null, t), ...x);
  sayfa('ayar', h('h1', null, 'Ayarlar'), bolum('Yedek', a.backupDir ? h('p', null, `Her kayıtta buraya kopyalanır: ${a.backupDir}`) : h('div', { class: 'msg err' }, 'Yedek klasörü seçilmedi.'), a.backupError && h('div', { class: 'msg err' }, a.backupError), h('p', { class: 'small' }, 'USB bellek gibi bilgisayardan ayrı bir yer seç. Dosya şifrelidir, parolan ya da kurtarma kodun olmadan açılmaz.'), h('div', { class: 'row' }, h('button', { class: a.backupDir ? 'sec' : '', onclick: klasorSec }, a.backupDir ? 'Klasörü değiştir' : 'Klasör seç'), a.backupDir && h('button', { class: 'sec', onclick: async () => { try { await cagir('yedekle'); bildir('Yedek alındı'); } catch (x) { bildir(x.message); } ayarlar(); } }, 'Şimdi yedekle'))),
    bolum('Yıllık ücret', h('p', { class: 'small' }, 'Kod verirken hazır gelir ve hatırlatma iletisinde yazar. Boş bırakabilirsin.'), h('div', { class: 'row' }, h('div', { class: 'f s' }, alan('Ücret (€)', u)), ub), uk),
    bolum('Açık anahtar', h('p', null, 'Müşterilerine vereceğin program, kodlarını bununla tanır. Satışa çıkmadan önce kopyalayıp Claude\'a gönder. Gizli değildir.'), h('div', { class: 'kod uzun', id: 'acik' }, a.publicKey), h('div', { class: 'row' }, h('button', { class: 'sec', onclick: () => kopya(a.publicKey, 'Açık anahtar') }, 'Kopyala')), h('p', { class: 'small' }, 'Parolanı, kurtarma kodunu ve yedek dosyasını kimseye gönderme.')),
    bolum('Güvenlik', h('p', { class: 'small' }, 'Program 15 dakika kullanılmazsa kendini kilitler.'), h('div', { class: 'row' }, h('button', { class: 'sec', onclick: () => { const e = parola(); const y = parola(); const z = parola(); pencere('Parolayı değiştir', [alan('Şimdiki parola', e), alan('Yeni parola', y, 'En az 12 karakter'), alan('Yeni parola, yeniden', z), h('p', { class: 'small' }, 'Önceki günlerin yedekleri eski parolayla açılır.')], 'Değiştir', async () => { await cagir('parolaDegis', { old: e.value, password: y.value, again: z.value }); bildir('Parola değişti'); }); } }, 'Parolayı değiştir'), h('button', { class: 'sec', onclick: yeniKurtarma }, 'Yeni kurtarma kodu'))));
}
window.yonetim.kilitlendi(() => { giris(); bildir('Program kilitlendi'); });
giris();
