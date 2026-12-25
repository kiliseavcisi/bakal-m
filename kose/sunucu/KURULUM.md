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

> **Mesaj kanalı bağlanmadan da satış yapılır:** Sunucuda ne WhatsApp ne Viber bilgisi varsa sipariş kodsuz alınır ve panelde "numara doğrulanmadı, arayın" diye görünür (numara başına günde 3 bekleyen, IP başına saatte 10 sipariş sınırı). WhatsApp bağlanınca durum mesajları gitmeye başlar, kod ise ancak `WA_OTP=1` girilince zorunlu olur (önce kod şablonunun onaylandığını deneyin). Viber bilgisi girildiği an kod zorunlu olur. Kodsuz siparişi tamamen kapatmak için `OTP_REQUIRED=1` girin.

> **Not:** Mağazanın WhatsApp Business **uygulamasında** kullandığı numara, Cloud API'ye aynı anda bağlanamaz. Cloud API için ayrı bir numara alın ya da numarayı API'ye taşıyın.

---

## 1. Supabase projesi

1. supabase.com → **New project**. Bölge olarak Avrupa'yı seçin (Frankfurt).
2. **Database → Extensions** → `pg_cron` eklentisini açın (eski kayıtların her gece silinmesi için; açmazsanız da kurulum çalışır).
3. **SQL Editor** → `kose/sunucu/supabase/schema.sql` dosyasının içeriğini yapıştırıp çalıştırın. Tablolar, indeksler, güvenlik (RLS), siparişi stokla birlikte tek işlemde kaydeden `place_order` fonksiyonu ve gece temizliği kurulur. Tablolara tarayıcıdan doğrudan erişilemez; her şey fonksiyon üzerinden geçer. Dosya tekrar çalıştırılabilir: güncellemeden sonra aynı dosyayı yeniden çalıştırmanız yeterli, veriler silinmez.
4. Supabase CLI ile projeye bağlanın (Node.js yeterli, ayrıca kurulum gerekmez):

```bash
npx supabase login
cd kose/sunucu
npx supabase link --project-ref PROJE-KODU
```

5. Fonksiyonu yükleyin (`api` klasöründeki `index.ts` ve `price.ts` birlikte yüklenir; giriş anahtarı istemeden çağrılabilsin diye `--no-verify-jwt`):

```bash
npx supabase functions deploy api --no-verify-jwt
```

Fonksiyon adresi: `https://PROJE-KODU.supabase.co/functions/v1/api`

## 2. Gizli değerler (secrets)

Bu değerler **yalnızca Supabase'de** durur. Site koduna, `config.js`'ye ya da Git'e asla yazılmaz.

```bash
npx supabase secrets set \
  ADMIN_KEY="uzun-rastgele-bir-anahtar" \
  OTP_SALT="baska-uzun-rastgele-bir-deger" \
  ALLOWED_ORIGINS="https://tuanasks.com,https://www.tuanasks.com"
```

| Ad | Açıklama |
|---|---|
| `ADMIN_KEY` | Panelin sunucuya bağlanma anahtarı. **En az 24 karakter** (daha kısaysa sunucu panel isteklerini reddeder); `openssl rand -hex 32` ile üretin. Panelde yalnız ilk hesabı açarken ve "Şifremi unuttum" ekranında istenir. |
| `OTP_DAILY_MAX` | 24 saatte gönderilebilecek toplam doğrulama kodu. Varsayılan 300. Mesaj faturanızın kötüye kullanımla şişmesini önler. |
| `TURNSTILE_SECRET` | İsteğe bağlı, **önerilir**. Cloudflare Turnstile gizli anahtarı. Girilirse kod isteyen herkes robot kontrolünden geçer. Aşağıda "Robot koruması" bölümüne bakın. |
| `OTP_SALT` | Kodların özetini almak için gizli değer. |
| `ALLOWED_ORIGINS` | Sitenin adres(ler)i, virgülle. Başka sitelerin sunucuyu kullanmasını engeller. |
| `RESEND_API_KEY` | E-posta servisi (resend.com) anahtarı, yalnız gönderme izniyle. Girilince sipariş haberleri e-postayla gider. |
| `MAIL_FROM` | Gönderen adres. Varsayılan `Tuana's <porosi@tuanasks.com>`. Alan adı Resend'de doğrulanmış olmalı. |
| `MAIL_REPLY` | İsteğe bağlı. Müşterinin yanıtlarının gideceği adres. |
| `WA_TOKEN` | Meta'dan alınan kalıcı erişim anahtarı (System User token). |
| `WA_PHONE_ID` | WhatsApp numarasının "Phone number ID" değeri. |
| `WA_OTP` | `1` yazılırsa sipariş için WhatsApp kodu zorunlu olur. Boşken yalnız durum mesajları gider. |
| `WA_TPL_OTP` | Kod şablonunun adı. Varsayılan `otp_code`. |
| `WA_TPL_STATUS` | Durum şablonunun adı. Varsayılan `order_update`. |
| `WA_API_VERSION` | Graph API sürümü. Varsayılan `v21.0`. |
| `INFOBIP_BASE` | Infobip hesabınıza özel adres (örn. `xxxxx.api.infobip.com`). |
| `INFOBIP_KEY` | Infobip API anahtarı. |
| `VIBER_SENDER` | Infobip'te onaylanan Viber gönderici adı. |

Rastgele anahtar üretmek için: `openssl rand -hex 32`

### E-posta koduyla sipariş

1. Resend'de `tuanasks.com` alan adını ekleyin, verdiği kayıtları Cloudflare DNS'e girin, "Verified" olmasını bekleyin.
2. `RESEND_API_KEY` değerini Supabase gizli değerlerine ekleyin.
3. Kodu zorunlu yapmak için SQL: `insert into settings (key, value) values ('mail_otp', 'true') on conflict (key) do update set value = 'true';` Kapatmak için `false` yazın.

E-posta servisi üst üste iki kod gönderemezse sipariş 30 dakika boyunca kodsuz alınır, satış durmaz. Ücretsiz planda günde 100, ayda 3.000 e-posta hakkı vardır (sipariş başına yaklaşık 5).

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
npx supabase secrets set WA_TOKEN="..." WA_PHONE_ID="..."
```

## 4. Viber (Infobip)

1. Infobip'te Viber Business Messages için gönderici (sender) başvurusu yapın. Rakuten Viber onayı birkaç gün sürebilir.
2. Onaylanınca:

```bash
npx supabase secrets set INFOBIP_BASE="xxxxx.api.infobip.com" INFOBIP_KEY="..." VIBER_SENDER="Tuanas"
```

Viber mesajları düz metindir; metinler fonksiyondaki `T` sözlüğünde 4 dilde hazırdır.

## 5. Siteyi bağlama

`kose/prototip/config.js` dosyasında yalnızca adres yazılır (gizli bilgi değildir):

```js
window.TUANAS = { api: "https://PROJE-KODU.supabase.co/functions/v1/api", turnstile: "" };
```

Dosyayı yükleyin. Sonra:

1. Paneli açın → "Panel hesabını oluştur" ekranında `ADMIN_KEY` değerini, kullanıcı adını ve şifreyi girin. Sonraki cihazlarda yalnız kullanıcı adı ve şifre sorulur.
2. "Bağlı" yazısını ve WhatsApp / Viber durumunu görün.
3. Sunucu boşsa paneldeki katalog, fiyat ve stok ilk bağlantıda sunucuya yüklenir. Sonraki her değişiklik birkaç saniye içinde siteye yayınlanır.

## 5b. Robot koruması (Cloudflare Turnstile, ücretsiz)

Doğrulama kodu her gönderimde size para yazar. Robotlar binlerce numaraya kod istetebilir. Turnstile bunu önler; gerçek müşteri çoğu zaman hiçbir şey görmez.

1. dash.cloudflare.com → **Turnstile** → **Add widget**. Alan adı olarak sitenizin adresini girin, mod: **Managed**.
2. Verilen **Site Key** değerini `config.js` içindeki `turnstile` alanına yazın (gizli değildir).
3. **Secret Key** değerini yalnızca sunucuya girin: `npx supabase secrets set TURNSTILE_SECRET="..."`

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
  Siparişi ver ─────────────────▶  /order  → fiyatı yeniden hesapla, kaydet + stoktan düş (tek işlem),
                                             "sipariş alındı" mesajı
                                                         ◀──────────── /admin/orders (30 sn'de bir)
                                   /admin/status → müşteriye mesaj ◀── Durum: Onaylandı / Yolda…
Hesabım ◀──────────────────────── /my-orders (güncel durum)
Sipariş takibi (no + son 4 hane) ▶ /track   (yalnızca durum, kişisel bilgi yok)
```

## Güvenlik ve sınırlar

- **Kod sınırları:** bir numaraya 10 dakikada en çok 3 kod, aynı IP'den saatte 12 kod, iki kod arasında en az 55 saniye. Kod 10 dakika geçerlidir; 5 yanlış denemede iptal olur. Kodlar düz metin değil, özet (hash) olarak saklanır.
- **Doğrulanmış numara:** sipariş yalnızca doğrulama anahtarındaki numarayla kaydedilir. Başkasının numarasına sipariş verilemez.
- **Fiyat ve kupon:** panel her kayıtta sunucuya fiyat kataloğunu gönderir (herkese açık değildir). Sunucu her siparişin tutarını bu katalogdan **kendisi hesaplar**: tepsi, çanta ve adet indirimi, ürün, kargo, kupon. Sitenin gönderdiği toplam bundan 1 sentten fazla farklıysa sipariş alınmaz ve müşteriye "fiyatlar güncellendi, sayfayı yenile" denir. Kuponun tarihi, en az tutarı, kullanım sınırı, "ilk sipariş" ve "kişi başı bir kez" kuralları sunucuda veritabanından sayılarak denetlenir.
- **Kupon kodları gizli:** sitenin indirdiği herkese açık ayarlarda kupon kodları düz yazı olarak bulunmaz, yalnızca özetleri bulunur. Panel kodları yalnızca yönetim anahtarıyla görür.
- **Stok:** sipariş ve stok düşümü veritabanında tek işlemde ve kilitli yapılır. Aynı anda gelen iki sipariş son ürünü birlikte alamaz; stok yetmezse sipariş reddedilir.
- **Deneme-yanılma sınırları:** yanlış yönetim anahtarıyla 15 dakikada 10 denemeden sonra o IP engellenir. Sipariş takibi 15 dakikada 15 yanlış denemeyle sınırlıdır. Öneri formu IP başına saatte 5 kayıt alır.
- **Kişisel veri süresi:** doğrulama kodları ve IP kayıtları 2 gün, mesaj kayıtları 180 gün sonra her gece silinir (`pg_cron`). Siparişler muhasebe için saklanır.
- **Panel kullanıcıları** hâlâ tarayıcıda tutulur. Sunucuya erişim `ADMIN_KEY` ile olur; anahtarı yalnızca Sahip ve Yönetici girer. Bir çalışan ayrılırsa anahtarı değiştirin (`npx supabase secrets set ADMIN_KEY=...`) ve panellere yenisini girin.
