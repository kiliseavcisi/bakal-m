"""Telefon uygulamasının sanal Android'de denemesi (docs/GERCEK_CIHAZ_DENEMESI_V9.md §2). Kullanım: dene.py <apk> <ekran klasörü>"""
import json, os, re, subprocess, sys, tempfile, time, urllib.request, xml.etree.ElementTree as ET

APK, OUT = sys.argv[1], sys.argv[2]
PKG, PORT, PW = 'com.example.muhasebefatura', 3911, 'deneme-parola-2026'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
os.makedirs(OUT, exist_ok=True)


def adb(*a, check=True):
    return subprocess.run(['adb', *a], check=check, capture_output=True, timeout=180).stdout


def api(method, path, body=None, token=None):
    r = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json', **({'Authorization': f'Bearer {token}'} if token else {})})
    return json.load(urllib.request.urlopen(r, timeout=30))


def nodes():
    for _ in range(5):
        adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml', check=False)
        try:
            return list(ET.fromstring(adb('exec-out', 'cat', '/sdcard/ui.xml')).iter('node'))
        except ET.ParseError:
            time.sleep(1)
    raise SystemExit('ekran okunamadı')


def label(n):
    return n.get('text') or n.get('content-desc') or ''


def find(text, secs=40, cls=None):
    end = time.time() + secs
    while True:
        ns = nodes()
        for n in ns:
            if label(n) == text and (cls is None or n.get('class', '').endswith(cls)):
                return n
        if time.time() > end:
            shot('hata')
            raise SystemExit(f'BULUNAMADI: {text}\nEkranda: {[label(n) for n in ns if label(n)]}')
        time.sleep(1)


def tap(n):
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', n.get('bounds')))
    adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
    time.sleep(1.2)


def write(i, text):
    boxes = [n for n in nodes() if n.get('class', '').endswith('EditText')]
    tap(boxes[i])
    adb('shell', 'input', 'text', text)
    adb('shell', 'input', 'keyevent', '111')  # klavyeyi kapat
    time.sleep(1)


def shot(name):
    with open(f'{OUT}/{name}.png', 'wb') as f:
        f.write(adb('exec-out', 'screencap', '-p'))


def ok(s):
    print('TAMAM', s, flush=True)


def width():
    return int(re.search(rb'(\d+)x\d+', adb('shell', 'wm', 'size')).group(1))


def launch():
    adb('shell', 'monkey', '-p', PKG, '-c', 'android.intent.category.LAUNCHER', '1')


data = tempfile.mkdtemp()
srv = subprocess.Popen(['node', 'src/server.ts'], cwd=f'{ROOT}/app', env={**os.environ, 'DATA_DIR': data, 'PORT': str(PORT), 'DEMO_SEED': '1', 'DEMO_PASSWORD': PW}, stdout=open(f'{OUT}/sunucu.log', 'w'), stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try:
            api('GET', '/api/health'); break
        except OSError:
            time.sleep(1)
    tk = api('POST', '/api/login', {'email': 'muhasebeci@demo.local', 'password': PW})['token']
    co = next(c['id'] for c in api('GET', '/api/companies', token=tk)['companies'] if 'llumbi' in c['name'])
    acc = api('POST', f'/api/companies/{co}/customer-logins', {'username': 'deneme.telefon', 'name': 'Deneme'}, tk)
    api('POST', f"/api/customer-logins/{acc['id']}/finance", {'on': True}, tk)
    adb('install', '-r', APK)
    adb('shell', 'pm', 'grant', PKG, 'android.permission.POST_NOTIFICATIONS', check=False)
    launch()
    tap(find('English', 90)); find("Your accountant's address", 20)
    shot('1-adres'); ok('açılış')
    write(0, f'10.0.2.2:{PORT}'); tap(find('Connect'))
    find('Username'); shot('2-giris')
    write(0, acc['username']); write(1, re.sub(r'[^A-Za-z0-9]', '', acc['password'])); shot('3-giris-dolu')
    tap([n for n in nodes() if label(n) == 'Sign in'][-1])  # ilki başlık, sonuncusu düğme
    find('Photograph invoice', 40); shot('4-ana'); ok('giriş')
    w = width()
    for lang, word in [('Türkçe', 'Fatura çek'), ('Shqip', 'Fotografo faturën'), ('English', 'Photograph invoice')]:
        n = find(lang); x2 = int(re.findall(r'\d+', n.get('bounds'))[2]); assert x2 <= w, f'{lang} ekran dışında'
        tap(n); find(word, 15); shot(f'5-{lang}')
    ok('üç dil')
    for tab, word in [('Overview', 'Income'), ('Payroll', 'Gross pay'), ('Requests', None)]:
        tap(find(tab)); word and find(word, 20); time.sleep(1); shot(f'6-{tab}')
    ok('sekmeler')
    adb('shell', 'am', 'force-stop', PKG); launch(); find('Photograph invoice', 60); ok('yeniden açılışta oturum ve dil duruyor')
    adb('shell', 'cmd', 'connectivity', 'airplane-mode', 'enable'); time.sleep(4)
    find('No internet. Your photos wait on the phone and are sent once you are back online.', 40); shot('7-internetsiz'); assert adb('shell', 'pidof', PKG).strip(), 'uygulama kapandı'; ok('internetsiz açık kaldı')
    adb('shell', 'cmd', 'connectivity', 'airplane-mode', 'disable')
    print('ANDROID DENEMESİ: geçti')
finally:
    with open(f'{OUT}/telefon.log', 'wb') as f:
        f.write(adb('logcat', '-d', '-t', '2000', check=False))
    srv.kill()
