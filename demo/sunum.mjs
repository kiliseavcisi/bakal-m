// İki sunumu üretir. Kullanım: node sunum.mjs CIKTI_KLASORU  (belge: DEMO_VE_SUNUM.md). Eksik çeviri ya da görselde hata verip durur.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { en } from './metin-en.mjs';
import { SLAYT } from './sunum-metin.mjs';
const out = process.argv[2]; if (!out) throw new Error('Kullanım: node sunum.mjs CIKTI');
const OLCU = { telefon:[366,792], durum:[366,792], bordrotel:[366,792], istek:[366,792], bugun:[1664,612], okuma:[1664,565], mukerrer:[1664,532], z:[1664,592], banka:[1664,592], bordro:[1664,432], kdv:[1664,563], ozetserit:[1664,135], ozetadim:[1664,410], onay:[669,760], atkyan:[568,760] };
const LOGO = { tr:['c1439ec7d40f9d39c193eb01f417a7c6','5ad740bf32696adf30797983117cae10'], sq:['dea56f6269a06d4d6f103cbf29ca64f8','eb636c9ef2514fd7dfab2943c9de6613'], en:['e7fa489a9a53149909a4986221463e73','928b293e03691fef0148b98c908d6f3b'] }; // [yeşil, beyaz], kaynak: defteri-logo/paket/svg/defteri-yatay-*
const BLOB = {
 en:{ telefon:'25e5da77879de6f605dcbf60e9f7e3d9', durum:'4271c07affc99682c6f031479bd40d24', bordrotel:'e95856f88638ef29382fb48f3b79ac85', istek:'17db8055ba82b54acc72b75f6b8a1519', bugun:'12cd7ab90a5c7d7cc105eb1d9ba5ce6d', okuma:'4d84bff3e6bacf4c97c51b1ad4ffc3b1', mukerrer:'b3ec5aee712851f2ec178b5a4aaaced4', z:'3c5c27bf95bbe7ebbbbc07dfb99a79f4', banka:'49ad1007c85c3c916dab46ef71ad62e4', bordro:'5053c276c7d993b7d02073edc202dce1', kdv:'8c4aac89d1eff06793f6f2564f8d9ef9', ozetserit:'88b4f314b50887bc796f97a2fdc47e96', ozetadim:'9c2a017fe11624b5373c4d55ac32458d', onay:'996a66d29d584897756f4d11b21619d8', atkyan:'a481ed8a70ce2dd54c651bab78c9c05b' }, // şimdilik Arnavutça ekranlar
 sq:{ atkyan:'7f50c111970206ac47eaa6a82e33476c', ozetserit:'7c13f4771a69fb5a15999e40eb5ebb34', ozetadim:'d94a9fff425b3cd739b613f5441a3dbd', telefon:'389e1845ebb6f9e22a31f6135d538c61', durum:'0cbbab0ae19b46e0eae87302c568178a', bordrotel:'3ffdb09a45bdc28e00acc27511f5d46b', istek:'c8cd288091e86c37ad14349d96331dbf', bugun:'daa530a0bbf3e03ac0bc9f31eecb0eed', okuma:'ac825a9c4ede3381c9d78720ac953023', mukerrer:'9c08ebf898010cc988caf0d6ca52c104', z:'a9145a29e0e8b1d7988e5fc7ee64adef', banka:'10e7048ef9a5d4ccad76d1a8497bb101', bordro:'976132192811cd07452cae7ec125a6e4', kdv:'44547f8fa09a3685f5111aeba4b9f328', onay:'b24a77686183e216f22b99d2809da7d8' },
 tr:{ atkyan:'e36d296b1b2e0b3d475a615465a005bf', ozetserit:'7336a534f705c1776039731baf0532a5', ozetadim:'44eb159f24d92b0d8ce6d849c97ec0cf', telefon:'1f7ec53e001c3d24216820694a09dd99', durum:'c974919fd180977e28f8359601ac85e9', bordrotel:'6f36cb023563cf972d586a6a0a69c1a5', istek:'b3019b5a67a09fee883f999b7c7c742c', bugun:'e9717d02a9aa84745a52488678925f3d', okuma:'80a9e75042010ed7600ac6247637bec1', mukerrer:'fb4c8302d0606e0232fe2a9910cadcc6', z:'2219d62d1f4baef5302cd3015b3e1365', banka:'027cf404780c3c434192423da2e8957c', bordro:'6d2badc1aeaa27f270d220a6e1b2e0fd', kdv:'564025b52d71a6475dfecef97ad8fa8d', onay:'31da132956316ca3bf2d5478648df352' } };
const OLCU_SQ = { ozetserit:[1664,167], okuma:[1664,575], bordro:[1664,458], onay:[650,760] };
const CSS = `.s{width:1920px;height:1080px;box-sizing:border-box;position:relative;padding:128px 128px 160px;background:#FAFCFA;color:#17241D;font-family:'Instrument Sans',sans-serif;display:flex;flex-direction:column;overflow:hidden}
.koyu{background:#0B5D3B;color:#FFFFFF}
.s h1,.s h2,.s h3,.s p,.s ul,.s ol{margin:0;padding:0}
.s h2{font-size:60px;line-height:1.1;font-weight:600;letter-spacing:-0.02em;text-wrap:balance}
.s .alt{font-size:32px;line-height:1.4;color:#4A5B52;margin-top:16px}
.s .ekran{display:block;object-fit:contain;border:1px solid #D3DDD6;border-radius:14px;background:#FFFFFF;box-sizing:border-box}
.s .tel{display:block;object-fit:contain;border:1px solid #D3DDD6;border-radius:28px;background:#FFFFFF;box-sizing:border-box}
.s.genis .ekran{margin-top:36px}
.s.genis .ekran+.ekran{margin-top:20px}
.s .ayak{position:absolute;left:128px;right:128px;bottom:64px;height:32px;display:flex;justify-content:space-between;font-size:24px;line-height:32px;color:#5C6D64}
.s.koyu .ayak{color:#CFE5DA}
.s.kapak{flex-direction:row;align-items:center;justify-content:space-between}
.s .kapakyazi{width:1080px}
.s .kapaklogo{display:block;width:830px;height:244px;margin-left:-34px}
.s .ayaklogo{width:136px;height:40px;margin:-4px 0 0 -6px}
.s.kapak .alt{font-size:44px;line-height:1.3;color:#E4F2EB;margin-top:40px}
.s .uc{display:flex;gap:64px;margin-top:180px}
.s .uc div{flex:1;border-top:4px solid #0B5D3B;padding-top:32px}
.s .uc h3{font-size:48px;line-height:1.2;font-weight:600}
.s .uc p{font-size:38px;line-height:1.4;color:#4A5B52;margin-top:20px}
.s .akis{display:flex;gap:0;margin-top:180px;list-style:none}
.s .akis li{flex:1;padding-right:40px}
.s .no{display:flex;align-items:center;height:72px;margin-bottom:36px}
.s .no b{width:72px;height:72px;border-radius:36px;background:#0B5D3B;color:#FFFFFF;font-size:34px;line-height:72px;text-align:center;font-weight:600;flex:none}
.s .no i{height:4px;background:#A9CDBC;flex:1;margin-right:-40px}
.s .akis h3{font-size:38px;line-height:1.2;font-weight:600}
.s .akis p{font-size:34px;line-height:1.4;color:#4A5B52;margin-top:16px}
.s.yan{flex-direction:row;justify-content:space-between;align-items:flex-start}
.s .yanyazi{width:920px}
.s .madde{list-style:none;margin-top:64px}
.s .madde li{font-size:40px;line-height:1.4;padding:28px 0;border-top:1px solid #CBD8D0}
.s.dar .yanyazi{width:1000px}
.s.dar .madde{margin-top:44px}
.s.dar .madde li{font-size:34px;line-height:1.35;padding:22px 0}
.s.uctel{flex-direction:row;justify-content:space-between;align-items:flex-start}
.s .telyazi{width:440px}
.s .telyazi h2{font-size:52px}
.s .telyazi .madde li{font-size:30px;padding:24px 0}
.s .liste{margin-top:120px}
.s .liste div{display:flex;gap:48px;padding:40px 0;border-top:1px solid #CBD8D0}
.s .liste h3{width:360px;flex:none;font-size:44px;line-height:1.3;font-weight:600;color:#0B5D3B}
.s .liste p{font-size:40px;line-height:1.4}
.s .iki{display:flex;gap:80px;margin-top:72px}
.s .iki div{flex:1}
.s .iki h3{font-size:42px;line-height:1.2;font-weight:600;padding-bottom:24px}
.s .iki .var{color:#0B5D3B}
.s .iki ul{list-style:none}
.s .iki li{font-size:38px;line-height:1.35;padding:28px 0;border-top:1px solid #CBD8D0}
.s .sonra{list-style:none;margin-top:88px}
.s .sonra li{display:flex;gap:40px;font-size:46px;line-height:1.35;padding:32px 0;border-top:1px solid #4E8A70}
.s .sonra b{width:48px;flex:none;font-weight:600;color:#BFE0D0}
.s.son h2{font-size:72px;max-width:1400px}
`;
const esc = (t) => t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
for (const [k, dil] of ['tr','sq','en'].entries()) {
  const T = (h) => { const p = k === 2 && Array.isArray(h) ? [,, en(h[0])] : h; if (!Array.isArray(p) || !p[k]?.trim()) throw new Error('Eksik çeviri: ' + JSON.stringify(p)); if (/[—–]/.test(p[k])) throw new Error('Uzun tire: ' + p[k]); if (/uydurma|sahte|henüz|denenmedi|deneme sayfası|gerçek değil|trilluar|ende nuk është|nuk është provuar|faqe prove|fictional|made.up|not yet|untested|not real/i.test(p[k])) throw new Error('Soğutan ifade: ' + p[k]); return esc(p[k]); };
  const I = (ad, sinif, alt) => { const o = (k && OLCU_SQ[ad]) || OLCU[ad], b = BLOB[dil][ad]; if (!o || !b) throw new Error('Eksik görsel: ' + ad); return `<img class="${sinif}" src="/_blob/${b}" alt="${alt.replace(/"/g,'&quot;')}" width="${o[0]}" height="${o[1]}">`; };
  const d = join(out, dil, 'project'); mkdirSync(join(d, 'slides'), { recursive: true });
  SLAYT.forEach((s, n) => {
    const h = T(s.baslik), img = (ad, c) => I(ad, c, h), M = (m) => `<ul class="madde">${m.map((x) => `<li>${T(x)}</li>`).join('')}</ul>`;
    const G = {
      kapak: () => `<div class="kapakyazi"><img class="kapaklogo" src="/_blob/${LOGO[dil][1]}" alt="${h}" width="830" height="244"><p class="alt">${T(s.alt)}</p></div>${img(s.img,'tel')}`,
      uc: () => `<h2>${h}</h2><div class="uc">${s.uc.map(([a,b]) => `<div><h3>${T(a)}</h3><p>${T(b)}</p></div>`).join('')}</div>`,
      akis: () => `<h2>${h}</h2><ol class="akis">${s.adim.map(([a,b],i) => `<li><div class="no"><b>${i+1}</b>${i<3?'<i></i>':''}</div><h3>${T(a)}</h3><p>${T(b)}</p></li>`).join('')}</ol>`,
      yan: () => `<div class="yanyazi"><h2>${h}</h2>${M(s.madde)}</div>${img(s.img, ['onay','atkyan'].includes(s.img)?'ekran':'tel')}`,
      genis: () => `<h2>${h}</h2><p class="alt">${T(s.alt)}</p>${[s.img].flat().map((x) => img(x,'ekran')).join('')}`,
      uctel: () => `<div class="telyazi"><h2>${h}</h2>${M(s.madde)}</div>${s.img.map((x) => img(x,'tel')).join('')}`,
      liste: () => `<h2>${h}</h2><div class="liste">${s.satir.map(([a,b]) => `<div><h3>${T(a)}</h3><p>${T(b)}</p></div>`).join('')}</div>`,
      iki: () => `<h2>${h}</h2><div class="iki">${[['var',s.sol],['var',s.sag]].map(([c,[a,l]]) => `<div><h3 class="${c}">${T(a)}</h3><ul>${l.map((x) => `<li>${T(x)}</li>`).join('')}</ul></div>`).join('')}</div>`,
      son: () => `<h2>${h}</h2><ol class="sonra">${s.adim.map((x,i) => `<li><b>${i+1}</b><span>${T(x)}</span></li>`).join('')}</ol>` }[s.tur]();
        const kap = { kapak:'kapak koyu', son:'son koyu', yan:s.dar?'yan dar':'yan', uctel:'uctel', genis:'genis' }[s.tur] ?? '';
    const not = T(s.not) + (dil !== 'tr' ? '\n\nTürkçesi: ' + esc(s.not[2] ?? s.not[0]) : '');
    writeFileSync(join(d, 'slides', s.id + '.html'), `<section id="${s.id}" lang="${dil}" class="s ${kap}">\n${G}\n<div class="ayak"><span>${s.tur==='kapak' ? '' : `<img class="ayaklogo" src="/_blob/${LOGO[dil][kap.includes('koyu') ? 1 : 0]}" alt="Defteri" width="136" height="40">`}</span><span>${s.tur==='kapak' ? '' : n+1}</span></div>\n<aside>${not}</aside>\n</section>\n`);
  });
  writeFileSync(join(d, 'deck.css'), CSS);
  writeFileSync(join(d, 'deck.json'), JSON.stringify({ v:5, createdOnFiles:{ v:1, at:'2026-12-30T01:00:14Z' }, lists:'css', format:{ v:1, shared:['project/deck.css'] }, title:['Defteri sunumu (Türkçe)','Defteri prezantim (shqip)','Defteri presentation (English)'][k], order:SLAYT.map((s) => s.id), cover:'cover', sections:{ s1:{ description:['Defteri tanıtımı','Prezantimi i Defterit','Introducing Defteri'][k], start:'cover' } }, faces:{ 'instrument-sans':{ family:'Instrument Sans', href:'https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap' } }, designSystems:[] }, null, 1));
}
console.log('TAMAM', SLAYT.length, 'slayt x 3');
