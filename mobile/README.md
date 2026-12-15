# Muhasebe Fatura — mobil uygulama (müşteri/restoran)

Telefon uygulaması: sunucu adresi → tek kullanımlık davet kodu → fatura fotoğrafı çek/seç → kalıcı yükleme kuyruğu (internet yoksa bekler, otomatik yeniden dener) → muhasebecinin istekleri ve belge durumları. **Hesap yapmaz.**

## Çalıştırma (geliştirme)
1. Bilgisayarda masaüstü uygulamasını açın (`desktop/`), menüden **Telefon → Telefon bağlantı adresi** (örn. `192.168.1.20:3000`).
2. Masaüstü panelinde müşteri için **Davet kodu üret**.
3. `cd mobile && npm install && npx expo start` → telefonda **Expo Go** ile QR okutun (aynı Wi-Fi).
4. Uygulamada adresi, sonra kodu girin.

## Test
`npm test` (çekirdek mantık: adres, kod, geri çekilme, API, kuyruk), `npm run typecheck`.

## Doğrulananlar / doğrulanmayanlar
- Doğrulandı: çekirdek birim testleri, tip denetimi, Metro paketleme (Android).
- **Doğrulanmadı:** gerçek telefon/emülatör, kamera izni akışı, Expo Go ile LAN bağlantısı. İlk gerçek denemede bildirin.
- HTTP (şifresiz) yerel ağ için açıktır; mağaza sürümünde HTTPS gerekir (bkz. docs/V2_NOTLAR.md).
