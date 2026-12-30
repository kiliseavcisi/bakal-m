'use strict';
const $ = (i) => document.getElementById(i); const R = {}; let filled = false, nav = 0;
for (const n of ['yerlestir', 'kaydet', 'klasor', 'bas', 'tarayici', 'ogret', 'yeniden', 'hatirla']) $(n).addEventListener('click', () => window.atk.yap(`atk:${n}`));
$('doldur').addEventListener('click', () => window.atk.yap('atk:doldur', $('donem').checked));
for (const b of document.querySelectorAll('[data-adim]')) b.addEventListener('click', () => window.atk.yap('atk:adim', b.dataset.adim));
for (const b of document.querySelectorAll('[data-kurus]')) b.addEventListener('click', () => window.atk.yap('atk:kurus', b.dataset.kurus));
window.atk.durum((s) => {
  if (!filled) { filled = true; $('firma').textContent = s.job.company; $('is').textContent = `Vergi no ${s.job.taxId}, ${s.job.title}, ${s.job.periodName}${s.job.correction ? ' (düzeltme)' : ''}`; $('donemYazi').textContent = `Sayfadaki dönemin ${s.job.periodName} olduğunu gördüm`;
    for (const l of s.job.lines) { const d = document.createElement('div'), a = document.createElement('dt'), b = document.createElement('dd'), v = document.createElement('span'), n = document.createElement('small'); a.textContent = l.label; v.textContent = l.value; b.append(v, n); d.append(a, b); $('rakam').append(d); R[l.label] = { d, b, n }; } }
  if (s.nav !== nav) { nav = s.nav; $('donem').checked = false; } // yeni sayfa: dönem yeniden görülmeli
  const calm = !s.teach && !s.askDec;
  $('adres').textContent = s.address ? `Açık site: ${s.address}` : ''; $('durum').textContent = s.state; $('durum').className = `msg ${s.tone}`;
  $('yerlestir').hidden = $('klasor').hidden = !s.hasFile; $('yerlestir').disabled = s.busy; $('yerlestir').textContent = s.placed ? 'Dosyayı yeniden yerleştir' : 'Dosyayı yerleştir'; $('hatirla').hidden = !s.canRemember;
  $('kdv').hidden = !s.vat || !calm; $('doldur').hidden = $('donemKutu').hidden = $('yeniden').hidden = !s.vat || !s.taught || !calm; $('doldur').disabled = $('ogret').disabled = s.busy; $('ogret').textContent = s.taught ? 'Eksik kutuları öğret' : 'Kutuları öğret'; $('ogret').className = s.taught ? 'sec' : 'ana';
  $('kaydet').hidden = !calm; $('ogretme').hidden = !s.teach; $('kurus').hidden = !s.askDec; if (s.teach) { $('sira').textContent = `Kutu ${s.teach.i} / ${s.teach.n}`; $('bitir').hidden = !s.teach.rest; }
  for (const [l, x] of Object.entries(R)) { const v = s.site[l]; x.b.className = v ? (v.ok ? 'tam' : 'var') : ''; x.n.textContent = v ? (v.ok ? 'sitede aynı' : `sitede ${v.text}`) : ''; const now = s.teach?.label === l; x.d.className = now ? 'simdi' : ''; if (now) x.d.scrollIntoView({ block: 'nearest' }); }
});
window.atk.yap('atk:hazir');
