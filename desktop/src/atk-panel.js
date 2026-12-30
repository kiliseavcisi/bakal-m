'use strict';
const $ = (i) => document.getElementById(i); let filled = false;
for (const n of ['yerlestir', 'kaydet', 'klasor', 'bas', 'tarayici']) $(n).addEventListener('click', () => window.atk.yap(`atk:${n}`));
window.atk.durum((s) => {
  if (!filled) { filled = true; $('firma').textContent = s.job.company; $('is').textContent = `Vergi no ${s.job.taxId}, ${s.job.title}, ${s.job.periodName}${s.job.correction ? ' (düzeltme)' : ''}`;
    for (const l of s.job.lines) { const d = document.createElement('div'), a = document.createElement('dt'), b = document.createElement('dd'); a.textContent = l.label; b.textContent = l.value; d.append(a, b); $('rakam').append(d); } }
  $('adres').textContent = s.address ? `Açık site: ${s.address}` : ''; $('durum').textContent = s.state; $('durum').className = `msg ${s.tone}`;
  $('yerlestir').hidden = $('klasor').hidden = !s.hasFile; $('yerlestir').disabled = s.busy; $('yerlestir').textContent = s.placed ? 'Dosyayı yeniden yerleştir' : 'Dosyayı yerleştir';
});
window.atk.yap('atk:hazir');
