# Muhasebe Demo (Kosova) — çalışan demo

**Dil/teknoloji:** TypeScript (strict) · Node.js 22 (derleme yok, `.ts` doğrudan çalışır) · SQLite (`node:sqlite`) · Tesseract OCR (yerel) · saf HTML/CSS/JS arayüz (çerçeve yok). Testler: `node --test` (62 test).
**Konum:** bu klasör (`app/`). Belgeler: `../docs/`.

## Yerelde çalıştırma
```
cd app && npm install
DEMO_PASSWORD='bir-parola-12+' npm start      # http://127.0.0.1:3000
```
- Büro paneli: `/` (e-posta `muhasebeci@demo.local`, parola = DEMO_PASSWORD)
- Müşteri telefon ekranı: `/m` (panelde "Davet kodu üret" → telefonda kodu girin)
- OCR için sistemde `tesseract` (eng, sqi, tur) ve PDF için `pdftoppm` gerekir; yoksa OCR "elle giriş"e düşer, geri kalan çalışır.
- Örnek dosyalar: `samples/musteriler.csv`, `samples/mizan.csv`, `samples/fatura-ornek.png`, `samples/fatura-ornek-bulanik.jpg`

## Sunuma hazır akış (5 dk)
1. `/` giriş → Müşteriler → `musteriler.csv` yükle → önizle → içe aktar.
2. "Davet kodu üret" → telefonda `/m` → kodu gir → `fatura-ornek.png` yükle.
3. Gelen belgeler → İncele → **OCR çalıştır** → alanları kontrol et → KDV durumunu seç → Onayla.
4. Defter & raporlar → `mizan.csv` ile açılış mizanı → mizan/KDV defteri/bütünlük.
5. Arşiv (ibraz) → ara → orijinal belgeyi aç → İbraz paketi (ZIP).

## Barındırma (Netlify DEĞİL)
Netlify yalnız statik dosya/kısa ömürlü fonksiyon çalıştırır; bu uygulama **kalıcı disk (SQLite + belge dosyaları)**, **Tesseract** ve uzun ömürlü Node süreci ister → Netlify'da çalışmaz. Kapsayıcı (Docker) destekleyen bir barındırıcı kullanın:
- **Render:** "New → Blueprint" → bu depo → `render.yaml`; `DEMO_PASSWORD` değerini panelde girin. (Kalıcı disk ücretli plan; ücretsiz planda yeniden başlatmada veri silinir — kısa sunum için yeterli.)
- **Fly.io:** `fly.toml` içindeki komutlar. HTTPS otomatik (telefonda kamera için gerekli).
- `NODE_ENV=production` iken `DEMO_PASSWORD` zorunludur (yoksa başlamaz); parola günlüğe yazılmaz.

## Uyarılar
Yalnız sahte veri girin. Demo kök kullanıcıyla çalışır, MFA yok, tek büro kullanıcısı; davet kodu hız sınırı proxy arkasında tüm istemcileri tek IP sayar (V2). Ayrıntı: `../docs/V2_NOTLAR.md`.
