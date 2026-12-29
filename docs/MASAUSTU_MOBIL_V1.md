# Masaüstü ve Mobil Uygulama — V1 Spesifikasyonu (15 Aralık 2026)

Düzeltme: asıl istek **iki ayrı uygulama**: (1) **Masaüstü** — muhasebeci tüm işi yapar; (2) **Mobil** — müşteri tek kullanımlık kodla girer, **fatura yükler**, muhasebecinin taleplerini görür, hesap yapmaz. Önceki "web sayfası" demosu bunların yerine geçmez; sunucu (API) aynen kalır, iki uygulama ona bağlanır.

## 1. Mimari
`[Mobil: Expo/React Native]  ──HTTP──▶  [Sunucu (Node, SQLite, OCR)]  ◀──yerel──  [Masaüstü: Electron kabuğu]`
- **Masaüstü (`desktop/`)**: Electron. Kendi Node'unu (ELECTRON_RUN_AS_NODE) kullanarak sunucuyu alt süreç olarak başlatır, ofis arayüzünü uygulama penceresinde açar; ayrıca telefonların bağlanacağı **LAN adresini** gösterir. Veri: kullanıcı veri klasörü. Ayrı Node kurulumu gerekmez.
- **Mobil (`mobile/`)**: Expo (TypeScript). Sunucu adresi bir kez girilir → davet kodu → kamera/galeri ile fatura → **kalıcı yükleme kuyruğu** (çevrimdışı/ağ kopması) → talepler ve belge durumları.
- Sunucu: değişmez kurallar (I1–I16) aynı. Ek: `GET /api/health` (kimliksiz, yalnız `{ok:true}`) — "adres doğru mu?" kontrolü.

## 2. Algoritmalar (girdi → çıktı → başarısızlık)
### 2A. Masaüstü açılışı
1. Tek örnek kilidi → varsa mevcut pencereyi öne getir. *Başarısız:* ikinci örnek kapanır.
2. Veri klasörü (`userData/data`) oluştur/yazılabilir mi dene → *Başarısız:* hata penceresi + çık (kayıt yarım bırakılmaz).
3. Boş port bul (127.0.0.1'de dinleme denemesi → kapat). *Başarısız:* hata penceresi.
   Önceki açılışın portu boşsa o kullanılır.
4. İlk açılışta rastgele parola üret (CSPRNG, 14 karakter), **bir kez** pencerede göster; sunucuya `DEMO_PASSWORD` olarak ver. Parola dosyaya yazılmaz.
5. Alt süreç: `ELECTRON_RUN_AS_NODE=1 electron src/server.ts` (HOST=0.0.0.0 telefon için, PORT, DATA_DIR). Günlük dosyası `userData/server.log`.
6. Hazır olana dek `GET /api/health` yokla (≤30 sn, 250 ms aralık). *Başarısız/zaman aşımı:* hata penceresi + günlük yolu, süreç öldürülür, çık.
7. Pencere: `http://127.0.0.1:PORT/` — `nodeIntegration` kapalı, `contextIsolation` açık, `sandbox` açık, başka kökene gezinme ve yeni pencere engelli, harici bağlantı varsayılan tarayıcıda.
8. Alt süreç beklenmedik ölürse: bir kez yeniden başlat; yine ölürse hata penceresi.
9. Çıkış: alt sürece SIGTERM, 5 sn sonra SIGKILL; veritabanı WAL ile tutarlı kalır.
10. Menü "Telefon bağlantısı": LAN IPv4 adresleri (`http://IP:PORT`) + "telefon aynı Wi-Fi'de olmalı" + güvenlik duvarı ipucu.
### 2B. Mobil: ilk kurulum ve giriş
1. Sunucu adresi girilir → `normalizeServerUrl` (şema yoksa `http://`, sondaki `/` kırp, yalnız http/https, boşluk/yol/sorgu reddi) → `GET /health` (8 sn). *Başarısız:* "Sunucuya ulaşılamadı: adres, Wi-Fi, güvenlik duvarı" — kaydedilmez.
2. Davet kodu (10 hane, Crockford, tire/boşluk/küçük harf toleranslı) → istemci biçim kontrolü → `POST /api/device/redeem`. *Başarısız:* sunucu mesajı (geçersiz/kullanılmış/süresi dolmuş/çok deneme) gösterilir; kod saklanmaz.
3. Dönen cihaz jetonu **SecureStore**'a (Keychain/Keystore) yazılır; kod ekranı kapanır. 401 dönerse jeton silinir, kod ekranına dönülür.
### 2C. Mobil: fatura yükleme (kuyruk)
1. Kamera/galeri → dosya (jpeg/png; ≤10 MB; HEIC/boyut aşımı → kullanıcıya açık mesaj, kuyruğa girmez).
2. Dosya uygulama kalıcı klasörüne **kopyalanır**, kuyruğa `pending` kaydı yazılır (AsyncStorage) → kullanıcı hemen "kuyruğa alındı" görür.
3. Yükleyici (tek seferde 1 iş): `POST /api/m/documents` (ham gövde, jeton). Sonuç: 201 → `done` (+ `duplicate` ise "zaten yüklenmişti"); ağ hatası/5xx/429/zaman aşımı → `pending` kalır, **üssel geri çekilme** (5 sn → 5 dk tavan) ve ağ geri gelince/uygulama öne gelince yeniden dene; 4xx (400/413/415) → `failed` (otomatik tekrar yok, kullanıcı görür/siler); 401 → oturum bitti, kuyruk **korunur**, giriş sonrası devam.
4. Güvenli tekrar: sunucu SHA-256 ile aynı dosyayı tekrar kaydetmez → tekrar gönderim zararsız (idempotent).
5. `done` kayıtlar yerel kopyasıyla birlikte temizlenir; `failed` kayıtlar kullanıcı silene dek durur.
### 2D. Mobil: talepler ve durumlar
`GET /api/m/requests`, `GET /api/m/documents` → listele (çekerek yenile). Ağ yoksa son başarılı liste "çevrimdışı — son güncelleme …" ile gösterilir. Hesaplama/onay ekranı **yoktur**.

## 3. Hata kataloğu (V1) → önlem → test
| Grup | Hata | Önlem | Test |
|---|---|---|---|
| Ağ | Telefon sunucuya erişemez (Wi-Fi/güvenlik duvarı/yanlış IP) | `/health` ön kontrol, anlaşılır mesaj, masaüstünde LAN adres menüsü | adres normalleştirme + health hata testi |
| Ağ | Yükleme sırasında bağlantı kopar | Kalıcı kuyruk, üssel geri çekilme, idempotent yeniden gönderim | kuyruk testi (ağ hatası → pending → başarı) |
| Ağ | Zaman aşımı/askıda istek | `AbortController` 30 sn (yükleme) / 8 sn (diğer) | zaman aşımı testi |
| Limit | Davet kodu kaba kuvvet / 429 | Sunucu limiti; istemci mesajı + bekleme; 429'da kuyruk bekler | 429 testi |
| Veri | Büyük/yanlış biçim (HEIC, >10 MB) | İstemci ön kontrol + sunucu sihirli bayt kontrolü | doğrulama testi |
| Veri | Aynı fotoğraf iki kez | Sunucu SHA-256; istemci `duplicate` göstergesi | duplicate yanıt testi |
| Saat | Telefon saati yanlış | Tarih/zaman yalnız sunucuda üretilir; istemci saati yalnız "son güncelleme" etiketi | — (tasarımla) |
| Ayar | Sunucu adresi yanlış yazıldı | normalize + health; ayarlardan değiştirme | normalize testi (tablo) |
| Sır | Jeton cihazda düz metin | SecureStore; günlüğe jeton/kod yazılmaz | kod incelemesi + günlük testi |
| Yeniden başlatma | Uygulama yükleme ortasında kapanır | Kuyruk diskte; `uploading` → açılışta `pending`'e döner | kuyruk geri yükleme testi |
| Eşzamanlılık | İki yükleyici aynı işi gönderir | Tek yükleyici kilidi (in-flight bayrağı) | eşzamanlılık testi |
| Sayısal | — (mobilde hesap yok) | Kapsam dışı: hesaplama yalnız masaüstü/sunucu | — |
| Test-canlı | Geliştirme sunucusu ↔ canlı karışır | Ayarlarda adres her zaman görünür; ortam adı sunucudan | elle |
| Kullanıcı | Süresi dolmuş/yanlış kod | Net mesaj, yeni kod isteme yönlendirmesi | redeem hata testi |
| Masaüstü | Sunucu açılmaz | Hazırlık yoklaması, günlük yolu, hata penceresi, süreç temizliği | sağlık-yoklama mantığı testi (saf fonksiyon) |
| Masaüstü | Port/dosya izni | Boş port seçimi, veri klasörü yazma denemesi | birim testi |
| Masaüstü | Pencerede dış içerik/XSS | contextIsolation, sandbox, gezinme/pencere engeli, CSP (sunucu) | elle + kod |
| Masaüstü | Çift örnek aynı veriyi açar | Tek örnek kilidi | elle |
| Masaüstü | LAN'da sunucu herkese açık | Parola zorunlu; yalnız davet kodlu cihaz API'si; LAN'dan yalnız telefon yolları açık, büro yolu yalnız bu bilgisayardan (`LAN_PHONE_ONLY`) | guvenlik.test |

## 4. Kapsam dışı (V2 notlarına)
Mağaza yayını (App Store/Play), push bildirim, mobilde belge kırpma/kalite uyarısı, masaüstü otomatik güncelleme/imzalama/yükleyici (electron-builder), mobilde sq/sr dili, biyometrik kilit.

---

## 2E. Müşteri girişi: kullanıcı adı + parola (davet kodunun yerine) — karar 2026-12-15

Gerekçe: tek kullanımlık kod telefon değişince/çıkış yapınca işe yaramaz, muhasebeciye her seferinde iş çıkarır. Muhasebeci müşteriye **kullanıcı adı + parola** verir; telefon bunlarla girer. (Davet kodu API'si geriye uyum için sunucuda kalır, uygulamalarda kullanılmaz.)

**E1 Hesap oluştur (masaüstü).** Girdi: firma, kullanıcı adı. Kontrol: 3–30 karakter, `a-z 0-9 . _ -`, küçük harfe çevrilir, tüm sistemde benzersiz, firma etkin. Parola sunucuda CSPRNG ile 12 karakter (karışmayan alfabe: O/0, I/L/1 yok), scrypt ile saklanır; **düz parola yalnız bu yanıtta bir kez** gösterilir, loga/audit'e yazılmaz. Hata: 400/409, hiçbir kayıt yazılmaz.
**E2 Giriş (telefon).** `POST /api/device/login {username,password,label}`. Deneme sınırı: IP başına ve kullanıcı adı başına 5 hata/15 dk, genel 50 hata/saat → 429 (kilit). Bilinmeyen kullanıcıda da aynı maliyetli hash hesaplanır. Başarı → cihaz oturumu (30 gün), audit `DEVICE_BOUND`. Başarısızlıkta tek genel mesaj: "Kullanıcı adı veya parola hatalı" (hangisinin yanlış olduğu, hesabın pasif olduğu söylenmez).
**E3 Parola sıfırla.** Yeni parola üretilir (bir kez gösterilir), o hesabın tüm cihaz oturumları iptal edilir, audit `CUSTOMER_PASSWORD_RESET`.
**E4 Pasifleştir/etkinleştir.** `disabled_at`; oturumlar iptal. Hesap **silinmez** (saklama kararı).
**Telefon:** kullanıcı adı + parola formu; parola girişi büyük/küçük, tire, boşluk, O/0 I/L/1 karışıklığına toleranslı (sunucu da aynı normalleştirmeyi yapar). Giriş parolası cihazda saklanmaz, yalnız oturum anahtarı SecureStore'da.

| Hata | Önlem | Test |
|---|---|---|
| Parola tahmini / kaba kuvvet | IP + kullanıcı + genel sınır, 429 | 6. denemede kilit |
| Kullanıcı varlığı sızması | tek genel mesaj, sahte hash | bilinmeyen = yanlış parola mesajı |
| Aynı kullanıcı adı | UNIQUE + 409 | ikinci oluşturma reddedilir |
| Parola loga/DB'ye düz yazılması | yalnız hash; audit'te yok | DB ve audit taranır |
| Pasif hesap/silinmiş firma girişi | genel hata | giriş reddedilir |
| Sıfırlamadan sonra eski telefon | oturumlar iptal | eski jeton 401 |
| Yetkisiz hesap yönetimi | yalnız büro kullanıcısı | cihaz jetonu 403 |
| Karışan karakter (O/0) | alfabe + normalleştirme | O→0 girişi çalışır |
| Yanlış firmaya hesap | firma kimliği yoldan, oturum firmaya bağlı | cihaz yalnız kendi firmasını görür (mevcut test) |
| Telefon kaybı | muhasebeci "oturumları kapat"/sıfırla | eski oturum 401 |
