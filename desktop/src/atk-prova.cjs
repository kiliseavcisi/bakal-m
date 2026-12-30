'use strict';
// Gönderim provası (docs/GIRIS_VE_PROVA_V7.md §2D): bu bilgisayarda çalışan sahte sayfa. ATK sitesine benzemez ve ona hiçbir şey göndermez.
// Gelen dosya, parola ve rakam okunmaz, saklanmaz; istek gövdesi atılır.
const http = require('node:http'); const crypto = require('node:crypto');
const HEADER = 'x-defteri-prova'; const MAX = 12 * 1024 * 1024;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const FILES = { payroll: ['/pagat', 'Deklarimi i Pagave dhe Pensioneve'], purchases: ['/blerjet', 'Libri i Blerjes'], sales: ['/shitjet', 'Libri i Shitjes'], wht: ['/burimi', 'Tatimi në burim'] };
const FORMS = { quarter: ['/tremujori', 'Deklarata tremujore'], rent: ['/qiraja', 'Të ardhurat nga qiraja'], annual: ['/vjetore', 'Deklarata vjetore'] };
const CSS = 'body{font:16px/1.5 system-ui,sans-serif;margin:0;color:#17211c}header{background:#7d4a00;color:#fff;padding:12px 28px;font-weight:600}main{padding:20px 28px;max-width:900px}nav a{margin-right:18px}label{display:block;margin:12px 0}input,select,button{font:inherit;padding:7px 10px}td{padding:5px 14px 5px 0}';
const page = (b, menu = true) => `<!doctype html><html lang="sq"><meta charset="utf-8"><title>PROVA</title><style>${CSS}</style><header>PROVA. Bu sayfa ATK sitesi değildir, hiçbir şey gönderilmez. / Kjo nuk është faqja e ATK-së, nuk dërgohet asgjë. / This is not the ATK site, nothing is sent.</header><main>${menu ? `<nav>${[...Object.values(FILES), ...Object.values(FORMS)].map(([u, n]) => `<a href="${u}">${n}</a>`).join('')}<a href="/tvsh">Deklarata e TVSH-së</a></nav>` : ''}${b}</main></html>`;

/** Sahte sayfalar yalnız onaylı işin vergi numarasını, dönemini ve kutu adlarını kullanır. */
function pages(job) {
  const y = Number(job.period.slice(0, 4)), q = job.period[5] === 'Q' ? Number(job.period[6]) : 0, m = q ? q * 3 : Number(job.period.slice(5, 7)) || 12;
  const per = [-1, 0].map((k) => new Date(Date.UTC(y, m - 1 + k, 1))).map((d) => `${String(d.getUTCMonth() + 1).padStart(2, '0')}/${d.getUTCFullYear()}`);
  const perOf = (k) => (k === 'annual' ? [y - 1, y] : q === 1 ? [`TM4 ${y - 1}`, `TM1 ${y}`] : [`TM${(q || 4) - 1} ${y}`, `TM${q || 4} ${y}`]);
  const who = `<p>Tatimpaguesi ${esc(job.taxId)}</p>`; const pick = (l) => `<label>Periudha <select name="periudha"><option>Zgjidh</option>${l.map((x) => `<option>${x}</option>`).join('')}</select></label>`; const sel = pick(per);
  const out = { '/': page('<h1>Kyçu</h1><p>Herhangi bir ad ve parola yazın, denetlenmez. / Shkruani çfarëdo emri dhe fjalëkalimi.</p><form method="post" action="/kycu"><label>Përdoruesi <input name="u" autocomplete="off"></label><label>Fjalëkalimi <input type="password" name="p" autocomplete="off"></label><button>Kyçu</button></form>', false), '/menu': page(`<h1>Deklarimet</h1>${who}`) };
  for (const [u, n] of Object.values(FILES)) out[u] = page(`${who}<form method="post" action="/dergo" enctype="multipart/form-data"><h1>${n}</h1>${sel}<label>Skedari <input type="file" name="skedari"></label><button>Dërgo</button></form>`);
  const boxes = job.lines.filter((l) => l.box); out['/tvsh'] = page(`${who}<form method="post" action="/dergo"><h1>Deklarata e TVSH-së</h1>${sel}<table>${boxes.map((l, i) => `<tr><td>${esc(/\[[0-9A-Za-z]+\]/.exec(l.label)?.[0] ?? '')}</td><td><input type="text" id="kutia${i}" value="0,00" autocomplete="off"></td></tr>`).join('')}</table><button id="dergo">Dërgo</button></form>`);
  for (const [k, [u, n]] of Object.entries(FORMS)) out[u] = page(`${who}<form method="post" action="/dergo"><h1>${n}</h1>${pick(perOf(k))}<table>${(job.kind === k ? boxes : []).map((l, i) => `<tr><td>${esc(l.label)}</td><td><input type="text" id="kutia${i}" value="0,00" autocomplete="off"></td></tr>`).join('')}</table><button id="dergo">Dërgo</button></form>`);
  return out;
}
/** Yalnız provanın kendi penceresi (gizli başlıkla) sayfayı açabilir. */
async function start(job) {
  const key = crypto.randomBytes(24).toString('hex'); const P = pages(job);
  const srv = http.createServer((q, r) => {
    r.setHeader('Content-Type', 'text/html; charset=utf-8'); r.setHeader('Cache-Control', 'no-store'); r.setHeader('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'");
    if (q.headers[HEADER] !== key) { r.statusCode = 403; return r.end(); } const url = q.url.split('?')[0];
    if (q.method === 'POST') { let n = 0; q.on('data', (d) => { n += d.length; if (n > MAX) q.destroy(); }); q.on('end', () => { if (url === '/kycu') { r.statusCode = 303; r.setHeader('Location', '/menu'); return r.end(); } r.end(page('<h1>Deklarimi përfundoi me sukses.</h1><p>PROVA. Gerçek sitede burada UNIREF numarası yazar. / Në faqen e vërtetë këtu shfaqet numri UNIREF.</p>')); }); return; }
    if (!P[url]) r.statusCode = 404; r.end(P[url] ?? page(''));
  });
  await new Promise((ok, no) => { srv.once('error', no); srv.listen(0, '127.0.0.1', ok); });
  return { origin: `http://127.0.0.1:${srv.address().port}`, header: HEADER, key, close: () => { srv.closeAllConnections(); srv.close(); } };
}
module.exports = { start, pages, HEADER };
