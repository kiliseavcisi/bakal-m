'use strict';
const $ = (i) => document.getElementById(i); const R = {}; let filled = false, nav = 0, dil = 'tr'; const t = (s) => DIL.ceviri(dil, s); // eslint: DIL → dil-kopya.js
/** Sayfadaki sabit yazılar bir kez çevrilir; kutu adları (R'nin anahtarı) ve rakamlar değişmez. */
function translatePage() { document.documentElement.lang = dil; document.title = t(document.title); const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) if (n.parentElement.tagName !== 'SCRIPT') n.data = t(n.data); }
for (const n of ['yerlestir', 'kaydet', 'klasor', 'bas', 'tarayici', 'ogret', 'yeniden', 'hatirla']) $(n).addEventListener('click', () => window.atk.yap(`atk:${n}`));
$('doldur').addEventListener('click', () => window.atk.yap('atk:doldur', $('donem').checked));
for (const b of document.querySelectorAll('[data-adim]')) b.addEventListener('click', () => window.atk.yap('atk:adim', b.dataset.adim));
for (const b of document.querySelectorAll('[data-kurus]')) b.addEventListener('click', () => window.atk.yap('atk:kurus', b.dataset.kurus));
window.atk.durum((s) => {
  if (!filled) { filled = true; dil = s.job.lang; if (s.prova) document.title = 'ATK provası'; translatePage(); $('firma').textContent = s.job.company; $('is').textContent = t(`Vergi no ${s.job.taxId}, ${s.job.title}, ${s.job.periodName}${s.job.correction ? ' (düzeltme)' : ''}`); $('donemYazi').textContent = t(`Sayfadaki dönemin ${s.job.periodName} olduğunu gördüm`);
    for (const l of s.job.lines) { const d = document.createElement('div'), a = document.createElement('dt'), b = document.createElement('dd'), v = document.createElement('span'), n = document.createElement('small'); a.textContent = t(l.label); v.textContent = l.value; b.append(v, n); d.append(a, b); $('rakam').append(d); R[l.label] = { d, b, n }; } }
  if (s.nav !== nav) { nav = s.nav; $('donem').checked = false; } // yeni sayfa: dönem yeniden görülmeli
  const calm = !s.teach && !s.askDec;
  $('adres').textContent = s.address ? t(`Açık site: ${s.address}`) : ''; $('durum').textContent = t(s.state); $('durum').className = `msg ${s.tone}`;
  $('yerlestir').hidden = $('klasor').hidden = !s.hasFile; $('yerlestir').disabled = s.busy; $('yerlestir').textContent = t(s.placed ? 'Dosyayı yeniden yerleştir' : 'Dosyayı yerleştir'); $('hatirla').hidden = !s.canRemember;
  $('kdv').hidden = !s.vat || !calm; $('doldur').hidden = $('donemKutu').hidden = $('yeniden').hidden = !s.vat || !s.taught || !calm; $('doldur').disabled = $('ogret').disabled = s.busy; $('ogret').textContent = t(s.taught ? 'Eksik kutuları öğret' : 'Kutuları öğret'); $('ogret').className = s.taught ? 'sec' : 'ana';
  $('prova').hidden = !s.prova; $('tarayici').hidden = s.prova; if (s.prova) $('bas').textContent = t('Prova giriş sayfası');
  $('kaydet').hidden = !calm || s.prova; $('ogretme').hidden = !s.teach; $('kurus').hidden = !s.askDec; if (s.teach) { $('sira').textContent = t(`Kutu ${s.teach.i} / ${s.teach.n}`); $('bitir').hidden = !s.teach.rest; }
  for (const [l, x] of Object.entries(R)) { const v = s.site[l]; x.b.className = v ? (v.ok ? 'tam' : 'var') : ''; x.n.textContent = v ? t(v.ok ? 'sitede aynı' : `sitede ${v.text}`) : ''; const now = s.teach?.label === l; x.d.className = now ? 'simdi' : ''; if (now) x.d.scrollIntoView({ block: 'nearest' }); }
});
window.atk.yap('atk:hazir');
