// Demo sayfasını üretir. Kullanım: node sayfa.mjs GORSEL_KLASORU CIKTI_KLASORU  (belge: DEMO_VE_SUNUM.md). Eksik çeviri ya da görselde durur.
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { S, ADIM } from './sayfa-metin.mjs';
import { en, artik } from './metin-en.mjs';
import { SLAYT } from './sunum-metin.mjs';
const [gor, out] = process.argv.slice(2); if (!out) throw new Error('Kullanım: node sayfa.mjs GORSEL CIKTI'); mkdirSync(join(out, 'img'), { recursive: true });
copyFileSync('/mnt/project-files/defteri-logo/paket/svg/defteri-yatay-beyaz.svg', join(out, 'img', 'defteri-logo-beyaz.svg'));
const SUNUM = { tr:'https://claude.ai/artifact/DC5q8bSFVFDefPUhcSRUv1', sq:'https://claude.ai/artifact/Nhf1YcKofNjMeza2yd3mdT', en:'https://claude.ai/artifact/Hru2fADmVYkGrfLzbjRKVe' };
const esc = (t) => t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const boyut = (f) => { const b = readFileSync(f); const t = b.toString('latin1', 12, 16); if (t === 'VP8 ') return [b.readUInt16LE(26) & 16383, b.readUInt16LE(28) & 16383]; if (t === 'VP8X') return [b.readUIntLE(24,3)+1, b.readUIntLE(27,3)+1]; throw new Error('Tanınmayan görsel: ' + f); };
const parca = (k) => {
  const L = ['tr','sq','en'][k], G = k ? 'sq' : 'tr'; // İngilizce ekran gelene kadar Arnavutça görüntü
  const T = (h) => { const p = k === 2 && Array.isArray(h) ? [,, en(h[0])] : h; if (!Array.isArray(p) || !p[k]?.trim()) throw new Error('Eksik çeviri: ' + JSON.stringify(p)); if (/[—–]/.test(p[k])) throw new Error('Uzun tire: ' + p[k]); return esc(p[k]); };
  const I = (ad, alt) => { const n = (ad.endsWith('-L') ? ad.replace('-L', '-' + G) : ad + (k ? '-sq' : '')) + '.webp', f = join(gor, n); if (!existsSync(f)) throw new Error('Eksik görsel: ' + n); copyFileSync(f, join(out, 'img', n)); const [w,h] = boyut(f); return `<img src="img/${n}" width="${w}" height="${h}" alt="${alt.replace(/"/g,'&quot;')}" loading="lazy">`; };
  const slayt = (id) => { const s = SLAYT.find((x) => x.id === id); if (!s) throw new Error('Slayt yok: ' + id); return s; };
  const liste = (a, tag) => `<${tag}>${a.map((x) => `<li>${T(x)}</li>`).join('')}</${tag}>`;
  return `<div class="dil" lang="${L}" ${k ? 'hidden' : ''}>
<header><div class="in ust"><div><h1>${T(S.baslik)}</h1><p>${T(S.giris)}</p><p class="ince">${T(S.kime)}</p><a class="dugme" href="${SUNUM[L]}">${T(S.sunum)}</a></div>${I('01-telefon-fatura-L', T(slayt('telefon').baslik)).replace(' loading="lazy"','')}</div></header>
<main class="in">
<section><h2>${T(S.hazirlik)}</h2>${liste(S.hazir.map((x) => x[0]), 'ol')}<p class="uyari">${T(S.uyari)}</p></section>
${ADIM.map((a, i) => { const s = slayt(a.s), img = (k && a.imgSq) || a.img, tel = a.img[0].endsWith('-L'); return `<section class="adim" id="${L}-${a.s}"><h2><span>${i+1}</span>${T(s.baslik)}</h2><div class="iki"><div><h3>${T(S.yap)}</h3>${liste(a.yap,'ul')}</div><div class="soz"><h3>${T(S.soyle)}</h3><p>${T(s.not)}</p>${k ? `<p class="ince" lang="tr">Türkçesi: ${esc(s.not[2] ?? s.not[0])}</p>` : ''}</div></div><div class="${tel ? 'tel' : a.dik ? 'dik' : 'ekran'}" tabindex="0">${img.map((x) => I(x, T(s.baslik))).join('')}</div></section>`; }).join('\n')}
<section><h2>${T(S.sorulursa)}</h2><dl>${S.sorular.map(([a,b]) => `<dt>${T(a)}</dt><dd>${T(b)}</dd>`).join('')}</dl></section>
<section><h2>${T(S.ters)}</h2><dl>${S.tersler.map(([a,b]) => `<dt>${T(a)}</dt><dd>${T(b)}</dd>`).join('')}</dl></section>
</main></div>`; };
writeFileSync(join(out, 'index.html'), `<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><title>Defteri canlı gösterim planı</title>
<meta name="claude:search" content="Defteri muhasebe programının adım adım canlı gösterim planı, Türkçe ve Arnavutça (shqip). Her adımda ekran görüntüsü, programda ne yapılacağı ve ne söyleneceği var. Hazırlık listesi, sorulursa verilecek cevaplar ve aksaklık durumunda yapılacaklar da yazıyor. Demo script, sunum senaryosu, plani i demonstrimit.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;600&display=swap">
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#0f1613);--ink:light-dark(#17241d,#e8f0eb);--soft:light-dark(#4a5b52,#a9b9b0);--line:light-dark(#d3ddd6,#2c3a33);--g:light-dark(#0b5d3b,#7fd0a8);--pale:light-dark(#edf5f0,#18241e)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 'Instrument Sans',system-ui,sans-serif;overflow-x:clip}
.in{max-width:1120px;margin:0 auto;padding-inline:20px}
nav{background:#0b5d3b;padding-top:12px}nav .in{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}.diller{display:flex;gap:8px}.logo{margin-left:-6px}
button{font:inherit;font-size:16px;min-height:44px;padding:0 18px;border:1px solid #6fa58d;border-radius:8px;background:none;color:#fff;cursor:pointer}
button[aria-pressed=true]{background:#fff;color:#0b5d3b;font-weight:600}
:focus-visible{outline:3px solid #f0b545;outline-offset:2px}
header{background:#0b5d3b;color:#fff}
.ust{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:56px;align-items:end;padding-top:24px}
.ust>div{padding-bottom:48px;align-self:center}.ust img{width:250px;height:400px;object-fit:cover;object-position:top;border-radius:20px 20px 0 0;display:block}
h1{font-size:clamp(34px,6vw,52px);line-height:1.05;letter-spacing:-.02em;margin:0 0 20px;font-weight:600;text-wrap:balance}
header p{max-width:60ch;margin:0 0 14px}header .ince{color:#cfe5da}
.dugme{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;margin-top:10px;border-radius:8px;background:#fff;color:#0b5d3b;font-weight:600;text-decoration:none}
section{padding:44px 0;border-bottom:1px solid var(--line)}
h2{font-size:clamp(25px,4vw,34px);line-height:1.15;letter-spacing:-.015em;margin:0 0 20px;font-weight:600;text-wrap:balance}
h2 span{display:inline-grid;place-items:center;width:1.5em;height:1.5em;margin-right:.45em;border-radius:50%;background:#0b5d3b;color:#fff;font-size:.72em;vertical-align:.12em;letter-spacing:0}
h3{font-size:17px;margin:0 0 8px;color:var(--g);font-weight:600}
ol,ul{margin:0;padding-left:1.3em}li{margin-bottom:8px;max-width:75ch}
.iki{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:36px;margin-bottom:24px}
.soz p{margin:0;max-width:68ch}.ince{font-size:15px;color:var(--soft)}.soz .ince{margin-top:12px}
.uyari{background:light-dark(#fff0d6,#3a2a0c);color:light-dark(#6b4300,#ffdc9c);padding:14px 18px;border-radius:10px;margin:20px 0 0}
.ekran,.tel{overflow-x:auto}.ekran img,.dik img,.tel img{display:block;height:auto;border:1px solid var(--line);border-radius:10px;background:#fff}
.ekran img{width:100%;min-width:680px}.ekran img+img{margin-top:16px}#tr-atk .ekran img,#sq-atk .ekran img,#en-atk .ekran img{width:760px}
.dik img{width:min(100%,440px)}.tel{display:flex;gap:20px}.tel img{width:270px;flex:none;border-radius:18px}
dl{margin:0}dt{font-weight:600}dd{margin:2px 0 16px}
@media(max-width:700px){.ust{grid-template-columns:minmax(0,1fr);gap:0}.ust>div{padding-bottom:28px}.ust img{width:220px;height:240px;margin-inline:auto}.iki{grid-template-columns:minmax(0,1fr);gap:22px}section{padding:34px 0}}
</style></head><body>
<nav><div class="in"><img class="logo" src="img/defteri-logo-beyaz.svg" alt="Defteri" width="136" height="40"><div class="diller" role="group" aria-label="Dil / Gjuha / Language"><button id="b-tr" data-l="tr" aria-pressed="true" lang="tr">Türkçe</button><button id="b-sq" data-l="sq" aria-pressed="false" lang="sq">Shqip</button><button id="b-en" data-l="en" aria-pressed="false" lang="en">English</button></div></div></nav>
${parca(0)}
${parca(1)}
${parca(2)}
<script>{
const K='defteri-demo-dil';
const sec=(l,yaz)=>{document.documentElement.lang=l;document.querySelectorAll('.dil').forEach((d)=>{d.hidden=d.lang!==l});document.querySelectorAll('nav button').forEach((b)=>b.setAttribute('aria-pressed',String(b.dataset.l===l)));if(yaz)try{localStorage.setItem(K,l)}catch{}};
document.querySelectorAll('nav button').forEach((b)=>b.addEventListener('click',()=>sec(b.dataset.l,true)));
let l=null;try{l=localStorage.getItem(K)}catch{}if(l==='sq'||l==='en')sec(l,false);
}</script></body></html>
`);
console.log('TAMAM', ADIM.length, 'adım x 3');
