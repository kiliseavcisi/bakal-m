# Muhasebe Demo (Kosova) — çalışan demo

**Dil/teknoloji:** TypeScript (strict) · Node.js 22 (derleme yok, `.ts` doğrudan çalışır) · SQLite (`node:sqlite`) · yerel yapay zekâ okuma motoru (PP-OCRv6, `../docs/OKUMA_MOTORU_V1.md`) · pdf.js · saf HTML/CSS/JS arayüz (çerçeve yok). Testler: `node --test` (`npm test`).
**Konum:** bu klasör (`app/`). Belgeler: `../docs/`.

## En kısa yol (Windows / macOS / Linux)
```
git clone https://github.com/kiliseavcisi/bakal-m
cd bakal-m
git checkout claude/hopeful-maxwell-cut78t
cd app
npm install
npm run demo
```
Tarayıcıda `http://127.0.0.1:3000/` — giriş `muhasebeci@demo.local`, parola ekranda yazar (varsayılan `demo-parola-2026`). Sunum verisi otomatik yüklenir.
- **Gereken tek şey Node.js 22.18+** (https://nodejs.org). Okuma modelleri için bir kez `npm run model` (31 MB; `npm run demo` ve `kur.sh` kendisi yapar). Model yoksa program yine çalışır, elle giriş yapılır.
- Okuma doğruluğunu ölçmek: `node olcum/uret.mjs K && python olcum/boz.py K && node olcum/olc.ts K yeni` (yapay örnekler).
- Depo özelse `git clone` GitHub girişi ister.
- Hata alırsanız tam hata metnini paylaşın.

## Yerelde çalıştırma (ayrıntı)
Tek komutla kurulum ve doğrulama: `bash kur.sh` (Node sürümü, npm bağımlılıkları, okuma modelleri, testler).

```
cd app && npm install
DEMO_PASSWORD='bir-parola-12+' npm start      # http://127.0.0.1:3000
```
- Büro paneli: `/` (e-posta `muhasebeci@demo.local`, parola = DEMO_PASSWORD)
- Müşteri telefon ekranı: `/m` (panelde "Hesap oluştur" → telefon uygulamasında kullanıcı adı + parola)
- Örnek dosyalar: `samples/musteriler.csv`, `samples/mizan.csv`, `samples/fatura-ornek.png`, `samples/fatura-ornek-bulanik.jpg`

## Sunum tohum verisi (`DEMO_SEED=1`)
İlk kurulumda (boş veritabanı) otomatik yüklenir; sonraki açılışlarda dokunmaz. Tamamı sahte: 3 firma (`musteriler.csv`), **Restoran Pëllumbi** için açılış mizanı, 1 onaylı fatura (belgesiyle, arşivde görünür), 2 **bekleyen** belge (canlı OCR + mükerrer engeli gösterimi için), 1 açık belge talebi. Sıfırlamak için `DATA_DIR`'i silin. Yerelde: `DEMO_SEED=1 DEMO_PASSWORD=... npm start`.

## Sunuma hazır akış (5 dk)
Tohum verisiyle **Bugün** ekranında 2 bekleyen belge vardır.
1. **İncelemeye başla** → Dardania Market faturası kendiliğinden okunur → "KDV indirilir" → **Onayla ve deftere işle**.
2. Sıradaki belge (bulanık fotoğraf) açılır → **"Mükerrer fatura"** uyarısı çıkar → **Geri gönder**.
3. **Alış ve satış**: günlük satışlar, KDV kararı, iptal; **KDV beyanı**: kapanış adımları ve kutular; **Raporlar**: kâr/zarar, bilanço.
4. **Arşiv** → faturayı aç → ibraz paketi (ZIP).
5. **Müşteri telefonu** → hesap aç → telefonda `/m`.

## Barındırma (Netlify DEĞİL)
Netlify yalnız statik dosya/kısa ömürlü fonksiyon çalıştırır; bu uygulama **kalıcı disk (SQLite + belge dosyaları)**, okuma motoru ve uzun ömürlü Node süreci ister → Netlify'da çalışmaz. Kapsayıcı (Docker) destekleyen bir barındırıcı kullanın:
- **Render:** "New → Blueprint" → bu depo → `render.yaml`; `DEMO_PASSWORD` değerini panelde girin. (Kalıcı disk ücretli plan; ücretsiz planda yeniden başlatmada veri silinir — kısa sunum için yeterli.)
- **Fly.io:** `fly.toml` içindeki komutlar. HTTPS otomatik (telefonda kamera için gerekli).
- Dışa açık yayında `TRUST_PROXY=1` (HTTPS vekili) zorunludur; `BACKUP_DIR` verilirse şifreli günlük yedek alınır. Geri yükleme: `KURTARMA_KODU=... node scripts/geri-yukle.mjs YEDEK HEDEF`.
- `NODE_ENV=production` iken `DEMO_PASSWORD` zorunludur (yoksa başlamaz); parola günlüğe yazılmaz.

## Uyarılar
Yalnız sahte veri girin. Kapsayıcı kök kullanıcıyla çalışır; tek büro kullanıcısı vardır. Ayrıntı: `../docs/V2_NOTLAR.md`.
