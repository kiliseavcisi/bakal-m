"""Basit web panel: ek bagimlilik yok (http.server). http://127.0.0.1:8777"""
from __future__ import annotations
import json, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from config import settings, ENV_PATH
from live.scanner import get_engine

PAGE = """<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KutuBot Panel</title><style>
body{font-family:Segoe UI,system-ui,sans-serif;background:#0f1115;color:#e7e9ee;margin:0;padding:18px}
h1{font-size:20px;margin:0 0 12px}.bar{display:flex;gap:10px;align-items:center;margin-bottom:14px;flex-wrap:wrap}
button{background:#6B3FE7;color:#fff;border:0;padding:9px 16px;border-radius:8px;cursor:pointer;font-weight:600}
button.sec{background:#2a2f3a}table{width:100%;border-collapse:collapse;margin-bottom:22px;font-size:14px}
th,td{padding:8px;border-bottom:1px solid #222733;text-align:left}th{color:#9aa3b2;font-weight:600}
.k{color:#4ade80}.z{color:#f87171}.card{background:#161a22;border:1px solid #222733;border-radius:12px;padding:14px;margin-bottom:16px}
textarea{width:100%;height:280px;background:#0b0d12;color:#cbd5e1;border:1px solid #222733;border-radius:8px;padding:10px;font-family:Consolas,monospace}
</style><h1>KutuBot v2 — Panel</h1>
<div class="bar"><button onclick="api('start')">▶ Baslat</button>
<button class="sec" onclick="api('stop')">■ Durdur</button><span id="st"></span></div>
<div class="card"><b>Acik Islemler</b><table id="op"></table></div>
<div class="card"><b>Bekleyen Emirler</b><table id="pe"></table></div>
<div class="card"><b>Kapali Islemler</b><table id="cl"></table></div>
<div class="card"><b>Genel Istatistik</b><table id="stt"></table></div>
<div class="card"><b>Ayarlar (.env)</b><textarea id="env"></textarea>
<button onclick="saveEnv()">Kaydet</button></div>
<script>
const f=(o,c)=>'<tr>'+c.map(x=>'<td>'+(o[x[1]]??'-')+'</td>').join('')+'</tr>';
async function api(a){await fetch('/api/'+a,{method:'POST'});load();}
function tbl(id,cols,rows){document.getElementById(id).innerHTML='<tr>'+cols.map(c=>'<th>'+c[0]+'</th>').join('')+'</tr>'+rows.map(r=>f(r,cols)).join('');}
async function load(){const d=await(await fetch('/api/state')).json();
document.getElementById('st').textContent='Durum: '+d.status+' · Bakiye: '+d.balance.toFixed(0)+' · Veri: '+d.mode;
tbl('op',[['Coin','symbol'],['Yon','direction'],['Kutu','box_tf'],['Giris','entry'],['Stop','stop'],['Miktar','qty']],d.open);
tbl('pe',[['Coin','symbol'],['Yon','direction'],['Kutu','box_tf'],['Giris','entry'],['Stop','stop']],d.pending);
tbl('cl',[['Coin','symbol'],['Yon','direction'],['Sonuc R','r_result'],['Neden','exit_reason']],d.closed);
tbl('stt',Object.keys(d.stats).map(k=>[k,k]),[d.stats]);}
async function saveEnv(){await fetch('/api/env',{method:'POST',body:document.getElementById('env').value});alert('Kaydedildi. Botu yeniden baslatin.');}
async function initEnv(){document.getElementById('env').value=await(await fetch('/api/env')).text();}
load();initEnv();setInterval(load,5000);
</script></html>"""


class H(BaseHTTPRequestHandler):
    eng = None

    def _send(self, body, ctype="application/json", code=200):
        b = body.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):
        e = H.eng
        if self.path == "/":
            return self._send(PAGE, "text/html")
        if self.path == "/api/env":
            try:
                return self._send(ENV_PATH.read_text(encoding="utf-8"), "text/plain")
            except Exception:
                return self._send("", "text/plain")
        if self.path == "/api/state":
            return self._send(json.dumps({
                "status": e.status, "balance": e.balance, "mode": e.api.mode,
                "last_error": e.last_error,
                "open": e.store.open_trades(), "pending": e.store.pending(),
                "closed": e.store.closed_trades(50),
                "stats": e.stats_dict().get("genel", {})}, ensure_ascii=False, default=str))
        self._send("{}")

    def do_POST(self):
        e = H.eng
        if self.path == "/api/start":
            e.start(); return self._send('{"ok":true}')
        if self.path == "/api/stop":
            e.stop(); return self._send('{"ok":true}')
        if self.path == "/api/env":
            n = int(self.headers.get("Content-Length", 0))
            ENV_PATH.write_text(self.rfile.read(n).decode("utf-8"), encoding="utf-8")
            return self._send('{"ok":true}')
        self._send('{"ok":false}')


def main(port=8777, open_browser=True):
    H.eng = get_engine(settings)
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Web panel: http://127.0.0.1:{port}")
    if open_browser:
        import webbrowser
        threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    srv.serve_forever()
