// film.html dosyasını sesli MP4'e çevirir. Ek paket gerekmez: Node 22+, Chrome ya da Edge, ffmpeg.
// node kaydet.mjs film.html [cikti.mp4] [--kareler] [--anlar 2.4,4.5,7.2] [--kucuk] [--fps 60] [--olcu 1080x1920]
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const arg = process.argv.slice(2);
const al = (ad, v) => { const i = arg.indexOf(ad); return i < 0 ? v : arg.splice(i, 2)[1]; };
const bayrak = (ad) => { const i = arg.indexOf(ad); return i >= 0 && !!arg.splice(i, 1); };
const FPS = Number(al('--fps', 60));
const [W, H] = al('--olcu', '1080x1920').split('x').map(Number);
const ANLAR = al('--anlar', '').split(',').filter(Boolean).map(Number);
if (ANLAR.some(Number.isNaN)) { console.error('--anlar virgülle ayrılmış saniye ister: --anlar 2.4,4.5,7.2'); process.exit(1); }
const KUCUK = bayrak('--kucuk'); // 10 MB altı, paylaşmak için
const KARELER = bayrak('--kareler') || ANLAR.length > 0;
const film = path.resolve(arg[0] ?? 'film.html');
const cikti = path.resolve(arg[1] ?? path.join(path.dirname(film), KARELER ? 'kareler.jpg' : 'film.mp4'));
const dur = (m) => { console.error(m); process.exit(1); };

if (typeof WebSocket === 'undefined') dur('Node 22 ya da üzeri gerekiyor. Sürümün: ' + process.version);
if (!fs.existsSync(film)) dur('Dosya yok: ' + film);
if (spawnSync('ffmpeg', ['-version']).error) dur('ffmpeg bulunamadı. Windows: winget install ffmpeg · Mac: brew install ffmpeg');
const ev = process.env;
const chrome = [ev.CHROME_YOLU,
  ...[ev.ProgramFiles, ev['ProgramFiles(x86)'], ev.LOCALAPPDATA].filter(Boolean).flatMap((k) => [k + '/Google/Chrome/Application/chrome.exe', k + '/Microsoft/Edge/Application/msedge.exe']),
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find((p) => p && fs.existsSync(p));
if (!chrome) dur('Chrome ya da Edge bulunamadı. Yolunu CHROME_YOLU değişkeniyle verebilirsin.');

const gecici = fs.mkdtempSync(path.join(os.tmpdir(), 'yonetmen-'));
const tarayici = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + gecici, '--no-first-run', '--hide-scrollbars',
  '--force-device-scale-factor=1', '--allow-file-access-from-files', 'about:blank'], { stdio: 'ignore' });
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));
const temizle = async () => { tarayici.kill(); await bekle(500); try { fs.rmSync(gecici, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {} };

try {
  const portDosya = path.join(gecici, 'DevToolsActivePort');
  for (let i = 0; i < 100 && !fs.existsSync(portDosya); i++) await bekle(100);
  await bekle(200);
  const port = fs.readFileSync(portDosya, 'utf8').split('\n')[0];
  const sayfa = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((s) => s.type === 'page');
  const ws = new WebSocket(sayfa.webSocketDebuggerUrl);
  await new Promise((r, x) => { ws.onopen = r; ws.onerror = x; });
  let no = 0; const bekleyen = new Map(), hatalar = [];
  ws.onmessage = (m) => { const d = JSON.parse(m.data);
    if (d.method === 'Runtime.exceptionThrown') hatalar.push(d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text);
    if (d.id) { const [r, x] = bekleyen.get(d.id); bekleyen.delete(d.id); d.error ? x(new Error(d.error.message)) : r(d.result); } };
  const cdp = (method, params = {}) => new Promise((r, x) => { bekleyen.set(++no, [r, x]); ws.send(JSON.stringify({ id: no, method, params })); });
  const js = async (kod) => { const s = await cdp('Runtime.evaluate', { expression: kod, awaitPromise: true, returnByValue: true });
    if (s.exceptionDetails) throw new Error(s.exceptionDetails.exception?.description ?? s.exceptionDetails.text); return s.result.value; };

  await cdp('Runtime.enable'); await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await cdp('Page.navigate', { url: pathToFileURL(film).href + '?kayit' });
  for (let i = 0; i < 100; i++) { await bekle(100); if (hatalar.length || await js('typeof window.seek === "function"')) break; }
  if (hatalar.length) throw new Error('film.html hata verdi:\n' + hatalar.join('\n'));
  if (!(await js('typeof window.seek === "function"'))) throw new Error('film.html içinde Yonetmen.baslat çağrılmamış.');
  await js('document.fonts.ready.then(() => 1)');
  const sure = await js('window.DURATION');
  const cek = async (t) => { await js(`Promise.resolve(window.seek(${t})).then(() => 1)`);
    return Buffer.from((await cdp('Page.captureScreenshot', { format: 'jpeg', quality: 96 })).data, 'base64'); };

  let ff, son;
  const ffmpeg = (a) => { ff = spawn('ffmpeg', ['-loglevel', 'error', '-y', ...a], { stdio: ['pipe', 'inherit', 'inherit'] });
    son = new Promise((r, x) => ff.on('exit', (k) => (k ? x(new Error('ffmpeg hata kodu ' + k)) : r()))); son.catch(() => {}); ff.stdin.on('error', () => {}); };
  const ver = async (b) => { if (!ff.stdin.write(b)) await Promise.race([new Promise((r) => ff.stdin.once('drain', r)), son]); };
  if (KARELER) {
    const an = ANLAR.length ? ANLAR : Array.from({ length: 12 }, (_, i) => (sure * (i + 0.5)) / 12);
    const sutun = Math.min(6, an.length), satir = Math.ceil(an.length / sutun);
    // her karenin köşesine saniyesini yazar (yalnızca kare sayfasında)
    await js(`(() => { const d = document.createElement('div'); d.id = 'yonetmen-sn'; d.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#000;color:#fff;font:700 ${Math.round(W / 18)}px Arial;padding:8px 20px'; document.body.append(d); })()`);
    ffmpeg(['-f', 'image2pipe', '-c:v', 'mjpeg', '-i', '-', '-vf', `scale=${W > H ? 480 : 300}:-1,tile=${sutun}x${satir}:padding=6`, '-frames:v', '1', '-update', '1', cikti]);
    for (const t of an) { await js(`document.getElementById('yonetmen-sn').textContent = '${t.toFixed(2)} sn'`); await ver(await cek(t)); }
  } else {
    const ses = path.join(gecici, 'ses.wav');
    fs.writeFileSync(ses, Buffer.from(await js('window.sesWav()'), 'base64'));
    ffmpeg(['-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-i', ses, '-c:v', 'libx264', ...(KUCUK ? ['-b:v', Math.floor(70000 / sure) + 'k', '-maxrate', Math.floor(84000 / sure) + 'k', '-bufsize', Math.floor(84000 / sure) + 'k'] : ['-crf', '17']), '-preset', 'medium',
      '-vf', 'scale=in_range=full:out_range=tv', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', cikti]);
    const n = Math.round(sure * FPS);
    for (let i = 0; i < n; i++) { await ver(await cek(i / FPS)); if (i % FPS === 0) console.log(`${i / FPS} / ${sure} sn`); }
  }
  ff.stdin.end(); await son;
  if (hatalar.length) console.error('Uyarı, sayfa hataları:\n' + hatalar.join('\n'));
  console.log('Hazır: ' + cikti);
} catch (e) { console.error('Olmadı: ' + e.message); process.exitCode = 1; }
await temizle();
