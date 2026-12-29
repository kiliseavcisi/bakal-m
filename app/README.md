# Muhasebe Demo (Kosova) — çalışan demo

**Dil/teknoloji:** TypeScript (strict) · Node.js 22 (derleme yok, `.ts` doğrudan çalışır) · SQLite (`node:sqlite`) · Tesseract OCR (yerel) · saf HTML/CSS/JS arayüz (çerçeve yok). Testler: `node --test` (86 test).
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
- **Gereken tek şey Node.js 22.18+** (https://nodejs.org). OCR için Tesseract ayrıca gerekir; **yoksa program yine çalışır**, OCR "elle giriş"e düşer.
- **Windows'ta OCR:** `winget install UB-Mannheim.TesseractOCR` (kurulum sırasında Albanian ve Turkish dillerini işaretleyin), PDF için poppler isteğe bağlı. PATH ayarı **gerekmez**: program `C:\Program Files\Tesseract-OCR\tesseract.exe` yolunu kendisi bulur (başka yerdeyse `TESSERACT_BIN` ortam değişkeniyle verin). Sqi/tur dil dosyası eksikse kurulu dillerle çalışır ve uyarı yazar.
- Depo özelse `git clone` GitHub girişi ister.
- Hata alırsanız tam hata metnini paylaşın.

## Yerelde çalıştırma (ayrıntı)
Tek komutla kurulum ve doğrulama: `bash kur.sh` (Node sürümü, Tesseract eng/sqi/tur, pdftoppm, npm bağımlılıkları, testler).

```
cd app && npm install
DEMO_PASSWORD='bir-parola-12+' npm start      # http://127.0.0.1:3000
```
- Büro paneli: `/` (e-posta `muhasebeci@demo.local`, parola = DEMO_PASSWORD)
- Müşteri telefon ekranı: `/m` (panelde "Hesap oluştur" → telefon uygulamasında kullanıcı adı + parola)
- OCR için sistemde `tesseract` (eng, sqi, tur) ve PDF için `pdftoppm` gerekir; yoksa OCR "elle giriş"e düşer, geri kalan çalışır.
- Örnek dosyalar: `samples/musteriler.csv`, `samples/mizan.csv`, `samples/fatura-ornek.png`, `samples/fatura-ornek-bulanik.jpg`

## Sunum tohum verisi (`DEMO_SEED=1`)
İlk kurulumda (boş veritabanı) otomatik yüklenir; sonraki açılışlarda dokunmaz. Tamamı sahte: 3 firma (`musteriler.csv`), **Restoran Pëllumbi** için açılış mizanı, 1 onaylı fatura (belgesiyle, arşivde görünür), 2 **bekleyen** belge (canlı OCR + mükerrer engeli gösterimi için), 1 açık belge talebi. Sıfırlamak için `DATA_DIR`'i silin. Yerelde: `DEMO_SEED=1 DEMO_PASSWORD=... npm start`.

## Sunuma hazır akış (5 dk)
**Tohumla (firma otomatik: Restoran Pëllumbi):** Gelen belgeler'de 2 bekleyen belge var.
1. **Dardania Market faturası** (#2; `fatura-ornek-2.jpg`): İncele → **OCR çalıştır** → alanları belgeyle karşılaştır → KDV durumu "İndirilebilir" → Onayla.
2. **Pëllumbi Food faturasının bulanık fotoğrafı** (#3): İncele → OCR → Kontrol et → **"Mükerrer fatura" engeli** çıkar (aynı fatura zaten onaylı) → Reddet göster.
3. Defter & raporlar: mizan dengeli, bütünlük kontrolü, KDV defteri (dönem 2026-12). 4. Arşiv (ibraz): belgeyi aç → ZIP.
5. Telefon: Müşteriler → Hesap oluştur → `/m` → kullanıcı adı ve parola ile gir → yeni fotoğraf yükle (`fatura-ornek.png` zaten yüklü olduğundan "daha önce yüklenmiş" mesajını gösterir; başka bir fotoğraf deneyin).

**Sıfırdan (tohumsuz):**
1. `/` giriş → Müşteriler → `musteriler.csv` yükle → önizle → içe aktar.
2. "Hesap oluştur" → telefonda `/m` → kullanıcı adı ve parola → `fatura-ornek.png` yükle.
3. Gelen belgeler → İncele → **OCR çalıştır** → alanları kontrol et → KDV durumunu seç → Onayla.
4. Defter & raporlar → `mizan.csv` ile açılış mizanı → mizan/KDV defteri/bütünlük.
5. Arşiv (ibraz) → ara → orijinal belgeyi aç → İbraz paketi (ZIP).

## Barındırma (Netlify DEĞİL)
Netlify yalnız statik dosya/kısa ömürlü fonksiyon çalıştırır; bu uygulama **kalıcı disk (SQLite + belge dosyaları)**, **Tesseract** ve uzun ömürlü Node süreci ister → Netlify'da çalışmaz. Kapsayıcı (Docker) destekleyen bir barındırıcı kullanın:
- **Render:** "New → Blueprint" → bu depo → `render.yaml`; `DEMO_PASSWORD` değerini panelde girin. (Kalıcı disk ücretli plan; ücretsiz planda yeniden başlatmada veri silinir — kısa sunum için yeterli.)
- **Fly.io:** `fly.toml` içindeki komutlar. HTTPS otomatik (telefonda kamera için gerekli).
- Dışa açık yayında `TRUST_PROXY=1` (HTTPS vekili) zorunludur; `BACKUP_DIR` verilirse şifreli günlük yedek alınır. Geri yükleme: `KURTARMA_KODU=... node scripts/geri-yukle.mjs YEDEK HEDEF`.
- `NODE_ENV=production` iken `DEMO_PASSWORD` zorunludur (yoksa başlamaz); parola günlüğe yazılmaz.

## Uyarılar
Yalnız sahte veri girin. Kapsayıcı kök kullanıcıyla çalışır; tek büro kullanıcısı vardır. Ayrıntı: `../docs/V2_NOTLAR.md`.
