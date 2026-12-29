# Başla (3 adım)

## 1) Muhasebeci — Windows masaüstü
1. `Muhasebe-win-x64.zip` dosyasını bir klasöre açın → **Muhasebe.exe**'ye çift tıklayın (kurulum yok).
2. "Windows bilgisayarınızı korudu" çıkarsa: **Daha fazla bilgi → Yine de çalıştır** (uygulama henüz imzalı değil).
3. İlk açılışta gösterilen **parolayı not edin** (bir daha gösterilmez). Giriş: `muhasebeci@demo.local`.
4. Panelde **Güvenlik ve yedek** bölümünü açın: **Kodu göster** ile yedek kurtarma kodunu kâğıda yazın, sonra **iki adımlı girişi** açın. Yedekler her gün `Belgeler\Muhasebe-Yedek` klasörüne şifreli alınır; bu klasörü ara sıra USB diske kopyalayın.
5. Fatura okuma (OCR) için bir kez: `winget install UB-Mannheim.TesseractOCR` (dil dosyaları pakette hazır; kurmazsanız elle girişle çalışır).
6. Güvenlik duvarı sorarsa **Özel ağlar**'a izin verin.

Parolayı unutursanız: menü → **Yardım → Parolamı unuttum**. Yeni bilgisayara geçerken: **Yardım → Yedekten geri yükle** (kurtarma kodu gerekir).

## 2) Müşteri hesabı aç
Panel → Müşteriler → firmayı seç → **Hesap oluştur** → kullanıcı adı yaz → çıkan **parolayı müşteriye verin** (bir kez gösterilir).
Telefonun bağlanacağı adres: menü → **Telefon → Telefon bağlantı adresi** (örn. `192.168.1.20:3000`).

## 3) Müşteri — telefon
**Android:** `muhasebe-fatura.apk` dosyasını telefona atıp açın, "bilinmeyen kaynaklardan yüklemeye" izin verin (64-bit telefon; Play Protect uyarabilir).
Alternatif (iPhone/deneme): telefonda **Expo Go** → `cd mobile && npm install && npx expo start` → QR okut (telefon ve bilgisayar aynı Wi-Fi).
**Uygulama kurmadan:** telefonun tarayıcısında `http://ADRES/m` (örn. `http://192.168.1.20:3000/m`) → kullanıcı adı + parola.
Uygulamada: sunucu adresi → kullanıcı adı + parola → **Fatura çek**. İnternet yoksa fotoğraf telefonda bekler, bağlantı gelince gider.

## Geliştirici: paketi yeniden üret
`cd desktop && npm install && node scripts/paketle.mjs` → `desktop/dist/Muhasebe-win-x64.zip` (+ `.sha256`). Ayrıntı: `docs/PAKETLEME_V1.md`.

## Doğrulanmayanlar (dürüst liste)
Windows'ta ve gerçek telefonda çalıştırma denenmedi (burada yalnız Linux; APK derlendi ve dosya olarak denetlendi, telefonda açılmadı). Windows paketi imzasız. Paketin klasör düzeni Linux Electron ile, boşluklu/Türkçe yolda doğrulandı (giriş, tohum veri, OCR çalıştı).
