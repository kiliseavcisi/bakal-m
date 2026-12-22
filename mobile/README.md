# Muhasebe Fatura — mobil uygulama (müşteri/restoran)

Telefon uygulaması: sunucu adresi → kullanıcı adı + parola (muhasebeci verir) → fatura fotoğrafı çek/seç → kalıcı yükleme kuyruğu (internet yoksa bekler, otomatik yeniden dener) → muhasebecinin istekleri ve belge durumları. **Hesap yapmaz.**

## Çalıştırma (geliştirme)
1. Bilgisayarda masaüstü uygulamasını açın (`desktop/`), menüden **Telefon → Telefon bağlantı adresi** (örn. `192.168.1.20:3000`).
2. Masaüstü panelinde müşteri için **Hesap oluştur**.
3. `cd mobile && npm install && npx expo start` → telefonda **Expo Go** ile QR okutun (aynı Wi-Fi).
4. Uygulamada adresi, sonra kullanıcı adı ve parolayı girin.

## Test
`npm test` (çekirdek mantık: adres, kod, geri çekilme, API, kuyruk), `npm run typecheck`.

## Doğrulananlar / doğrulanmayanlar
- Doğrulandı: çekirdek birim testleri, tip denetimi, Metro paketleme (Android).
- **Doğrulanmadı:** gerçek telefon/emülatör, kamera izni akışı, Expo Go ile LAN bağlantısı. İlk gerçek denemede bildirin.
- HTTP (şifresiz) yerel ağ için açıktır; mağaza sürümünde HTTPS gerekir (bkz. docs/V2_NOTLAR.md).

## Telefona kurulabilir APK
Yerel derleme adımları: `docs/PAKETLEME_V1.md` §5. Alternatif bulut derlemesi (Expo hesabı gerekir):
`npm i -g eas-cli`, `eas login`, `cd mobile`, `eas build -p android --profile preview` → bitince indirme bağlantısı verir; APK'yı telefona atıp kurun.
Not: sunucu HTTP (şifresiz) çalıştığı için `app.json` yerel ağda HTTP'ye izin verir; mağaza yayını için HTTPS gerekir (docs/V2_NOTLAR.md).
