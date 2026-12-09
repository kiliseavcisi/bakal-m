# Tuana's sunucusu: kurulum

Bu sunucu üç iş yapar:

1. Müşterinin telefonuna **WhatsApp ya da Viber ile 6 haneli doğrulama kodu** gönderir.
2. Doğrulanmış siparişi **sunucuda saklar**. Sipariş sitede verilir; WhatsApp mesajı olarak alınmaz.
3. Panelde durum değişince müşteriye **WhatsApp ya da Viber mesajı** gönderir (sipariş alındı, onaylandı, hazırlanıyor, yolda, teslim edildi, iptal).

Ayrıca paneldeki katalog, fiyat, kupon ve stok değişikliklerini herkese yayınlar, müşteri önerilerini toplar.

Bağlanana kadar site **test modunda** çalışır: kod ekranda gösterilir, mesaj gitmez, sipariş yalnızca müşterinin tarayıcısında kalır. Panel → Sunucu ve yedek sayfası bunu açıkça yazar.

---

## Gerekenler

| Ne | Neden | Ücret |
|---|---|---|
| Supabase hesabı | veritabanı ve sunucu fonksiyonu | başlangıç planı ücretsiz |
| Meta Business hesabı + WhatsApp Business Platform (Cloud API) | WhatsApp kodu ve durum mesajları | Meta mesaj başına ücretlendirir (doğrulama ve bilgilendirme mesajları ayrı fiyatlanır) |
| Infobip hesabı (ya da başka bir Viber iş ortağı) | Viber kodu ve durum mesajları | ortağın tarifesi |

WhatsApp ve Viber'dan yalnızca biri de yeterlidir. Açık olmayan kanal sitede "şu an çalışmıyor, diğerini dene" uyarısı verir.

> **Not:** Mağazanın WhatsApp Business **uygulamasında** kullandığı numara, Cloud API'ye aynı anda bağlanamaz. Cloud API için ayrı bir numara alın ya da numarayı API'ye taşıyın.

---

## 1. Supabase projesi

1. supabase.com → **New project**. Bölge olarak Avrupa'yı seçin (Frankfurt).
2. **SQL Editor** → `kose/sunucu/supabase/schema.sql` dosyasının içeriğini yapıştırıp çalıştırın. Tablolar ve güvenlik (RLS) kurulur. Tablolara tarayıcıdan doğrudan erişilemez; her şey fonksiyon üzerinden geçer.
3. Bilgisayarınıza Supabase CLI kurun ve projeye bağlayın:

```bash
npm i -g supabase
supabase login
cd kose/sunucu
supabase link --project-ref PROJE-KODU
```

4. Fonksiyonu yükleyin (giriş anahtarı istemeden çağrılabilsin diye `--no-verify-jwt`):

```bash
supabase functions deploy api --no-verify-jwt
```

Fonksiyon adresi: `https://PROJE-KODU.supabase.co/functions/v1/api`

## 2. Gizli değerler (secrets)

Bu değerler **yalnızca Supabase'de** durur. Site koduna, `config.js`'ye ya da Git'e asla yazılmaz.

```bash
supabase secrets set \
  ADMIN_KEY="uzun-rastgele-bir-anahtar" \
  OTP_SALT="baska-uzun-rastgele-bir-deger" \
  ALLOWED_ORIGINS="https://tuanas.com,https://www.tuanas.com"
```

| Ad | Açıklama |
|---|---|
| `ADMIN_KEY` | Panelin sunucuya bağlanma anahtarı. En az 32 karakter. Panel → Sunucu ve yedek → "Yönetim anahtarı" alanına girilir. |
| `OTP_SALT` | Kodların özetini almak için gizli değer. |
| `ALLOWED_ORIGINS` | Sitenin adres(ler)i, virgülle. Başka sitelerin sunucuyu kullanmasını engeller. |
| `WA_TOKEN` | Meta'dan alınan kalıcı erişim anahtarı (System User token). |
| `WA_PHONE_ID` | WhatsApp numarasının "Phone number ID" değeri. |
| `WA_TPL_OTP` | Kod şablonunun adı. Varsayılan `otp_code`. |
| `WA_TPL_STATUS` | Durum şablonunun adı. Varsayılan `order_update`. |
| `WA_API_VERSION` | Graph API sürümü. Varsayılan `v21.0`. |
| `INFOBIP_BASE` | Infobip hesabınıza özel adres (örn. `xxxxx.api.infobip.com`). |
| `INFOBIP_KEY` | Infobip API anahtarı. |
| `VIBER_SENDER` | Infobip'te onaylanan Viber gönderici adı. |

Rastgele anahtar üretmek için: `openssl rand -hex 32`

## 3. WhatsApp şablonları (Meta)

WhatsApp Manager → **Message templates** → her biri **4 dilde** (Arnavutça `sq`, İngilizce `en`, Türkçe `tr`, Sırpça `sr`) oluşturun. Sunucu, müşterinin sitede seçtiği dilde gönderir.

**a) `otp_code`**: kategori **Authentication**
- Tür: "Copy code" düğmeli tek kullanımlık şifre.
- Meta metni kendisi hazırlar ("… doğrulama kodunuz"). Güvenlik uyarısı ve "10 dakika geçerli" seçeneklerini açın.

**b) `order_update`**: kategori **Utility**, 3 değişken
- Örnek gövde (Türkçe):
  `Merhaba {{1}}, {{2}} numaralı siparişin: {{3}} Tuana's`
- Örnek değerler: `{{1}}` = Arta, `{{2}}` = KS-261209-AB3, `{{3}}` = "Siparişin onaylandı, hazırlıyoruz."
- Diğer dillerde aynı yapı:
  - sq: `Përshëndetje {{1}}, porosia jote {{2}}: {{3}} Tuana's`
  - en: `Hi {{1}}, your order {{2}}: {{3}} Tuana's`
  - sr: `Zdravo {{1}}, tvoja porudžbina {{2}}: {{3}} Tuana's`

Şablonlar onaylanana kadar (genelde birkaç dakika ile bir gün) WhatsApp gönderimi hata verir; panelin "Gönderilen mesajlar" listesinde görünür.

Sonra anahtarları girin:

```bash
supabase secrets set WA_TOKEN="..." WA_PHONE_ID="..."
```

## 4. Viber (Infobip)

1. Infobip'te Viber Business Messages için gönderici (sender) başvurusu yapın. Rakuten Viber onayı birkaç gün sürebilir.
2. Onaylanınca:

```bash
supabase secrets set INFOBIP_BASE="xxxxx.api.infobip.com" INFOBIP_KEY="..." VIBER_SENDER="Tuanas"
```

Viber mesajları düz metindir; metinler fonksiyondaki `T` sözlüğünde 4 dilde hazırdır.

## 5. Siteyi bağlama

`kose/prototip/config.js` dosyasında yalnızca adres yazılır (gizli bilgi değildir):

```js
window.TUANAS = { api: "https://PROJE-KODU.supabase.co/functions/v1/api" };
```

Dosyayı yükleyin. Sonra:

1. Panel → **Sunucu ve yedek** → "Yönetim anahtarı" alanına `ADMIN_KEY` değerini girin → **Kaydet ve bağlan**.
2. "Bağlı" yazısını ve WhatsApp / Viber durumunu görün.
3. Sunucu boşsa paneldeki katalog, fiyat ve stok ilk bağlantıda sunucuya yüklenir. Sonraki her değişiklik birkaç saniye içinde siteye yayınlanır.

## 6. Deneme

1. Siteden kendi numaranızla küçük bir sipariş verin, WhatsApp'ı seçin. Kod 1-2 saniyede gelmelidir.
2. Kodu girin. "Haberler WhatsApp ile gelecek" sayfası açılır ve "sipariş alındı" mesajı gelir.
3. Panelde sipariş en geç 30 saniyede düşer (ya da "Şimdi eşitle"). Durumu **Onaylandı** yapın; müşteriye mesaj gider, panel "müşteriye mesaj gönderildi" der.
4. Panel → Sunucu ve yedek → **Gönderilen mesajlar**: her kodun ve bildirimin sonucu burada görünür.

## Akış özeti

```
Müşteri (site)                     Sunucu (Supabase "api")                Panel
--------------                     -----------------------                -----
Sepet → Adres → Numara onayı
  "WhatsApp ile kod" ───────────▶  /otp/send  → WhatsApp/Viber kodu
  6 haneli kod ─────────────────▶  /otp/verify → doğrulama anahtarı (90 gün)
  Siparişi ver ─────────────────▶  /order  → kaydet, stoktan düş,
                                             "sipariş alındı" mesajı
                                                         ◀──────────── /admin/orders (30 sn'de bir)
                                   /admin/status → müşteriye mesaj ◀── Durum: Onaylandı / Yolda…
Hesabım / Sipariş takibi ◀─────── /my-orders (güncel durum)
```

## Güvenlik ve sınırlar

- **Kod sınırları:** bir numaraya 10 dakikada en çok 3 kod, aynı IP'den saatte 12 kod, iki kod arasında en az 55 saniye. Kod 10 dakika geçerlidir; 5 yanlış denemede iptal olur. Kodlar düz metin değil, özet (hash) olarak saklanır.
- **Doğrulanmış numara:** sipariş yalnızca doğrulama anahtarındaki numarayla kaydedilir. Başkasının numarasına sipariş verilemez.
- **Fiyat:** sunucu toplamın makul aralıkta olduğunu denetler (0 – 5000 €) ama fiyatları kendi katalogundan **yeniden hesaplamaz**. Kapıda ödeme olduğu için risk düşüktür; yine de siparişi onaylarken paneldeki tutarı kontrol edin. Kartla ödeme eklenmeden önce fiyatın sunucuda yeniden hesaplanması şarttır.
- **Panel kullanıcıları** hâlâ tarayıcıda tutulur. Sunucuya erişim `ADMIN_KEY` ile olur; anahtarı yalnızca Sahip ve Yönetici girer. Bir çalışan ayrılırsa anahtarı değiştirin (`supabase secrets set ADMIN_KEY=...`) ve panellere yenisini girin.
