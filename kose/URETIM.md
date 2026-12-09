# Tuana's: canlıya çıkış rehberi

Bu belge sitenin (index.html) ve yönetim panelinin (admin.html) satışa açılmadan önce yapılması gerekenleri ve ikinci aşamadaki sunucu planını anlatır.

## 1. Bugün nasıl çalışıyor

- Site ve panel tek dosyalık sayfalardır, sunucu gerektirmez (Netlify, GitHub Pages ya da herhangi bir statik barındırma yeter).
- **Sipariş kanalı:** müşteri formu doldurur, "WhatsApp ile gönder" ya da "Viber ile gönder" düğmesine basar. Sipariş özeti hazır mesaj olarak mağazanın numarasına müşterinin kendi telefonundan gider. Mesaj müşterinin numarasından geldiği için ayrıca SMS kodu gerekmez; numara böylece doğrulanmış olur.
- **Önemli sınır:** siparişler, ayarlar ve panel kullanıcıları **tarayıcının hafızasında (localStorage)** tutulur.
  - Panel, siteyle aynı tarayıcıda açıldığında siparişleri görür.
  - Başka cihazdan verilen siparişler panele **otomatik düşmez**; mağaza bunları WhatsApp/Viber mesajı olarak alır.
  - Panelde yapılan katalog, fiyat ve kupon değişiklikleri yalnızca o tarayıcıdaki siteye yansır. Herkese yayınlamak için aşağıdaki 3. bölüm (sunucu) gerekir.
  - Bu yüzden ilk dönemde: **sipariş takibi WhatsApp/Viber üzerinden**, panel ise **katalog hazırlama, rapor ve kampanya aracı** olarak kullanılır.

## 2. Satışa açmadan önce (zorunlu)

1. **Gerçek numara:** Panel → Marka ve görünüm → "Telefon / WhatsApp / Viber" alanına mağazanın gerçek numarasını `+383 …` biçiminde yazın. Şu an örnek numara (+383 44 000 000) duruyor.
2. **Viber:** Aynı numarada Viber hesabı açık olmalı. Viber Business hesabı önerilir.
3. **WhatsApp Business** uygulamasını kurun. Hazır yanıtlar ve "Siparişiniz onaylandı" etiketleri işinizi hızlandırır.
4. **Alan adı:** `tuanas.com` gibi bir alan adı alın, statik barındırmaya bağlayın, HTTPS açık olsun.
5. **Site adresi:** Panel → Marka ve görünüm → "Site adresi" alanına alan adını yazın. Kupon ve kampanya bağlantıları bu adresle oluşur.
6. **Paylaşım görseli:** `index.html` içindeki `og:image` ve `twitter:image` değerlerini tam adrese çevirin (`https://tuanas.com/og-image.jpg`). Facebook ve WhatsApp önizlemesi tam adres ister.
7. **robots.txt:** alan adı belli olunca şu satırı ekleyin: `Sitemap: https://tuanas.com/sitemap.xml`. Tek sayfalık site için kısa bir sitemap yeterlidir.
8. **Google Search Console** ve **Google Business Profile** (Prishtinë adresi, saatler, fotoğraflar) açın. Yerel aramada en büyük etki buradan gelir.
9. **Panel hesabı:** ilk girişte "Sahip" hesabı oluşur ve bir **kurtarma kodu** gösterilir. Bu kodu kaybetmeyin; şifreyi unutursanız tek yol budur.
10. **Ürün bilgileri:** gıda ürünlerinde alerjen ve raf ömrü alanlarını doldurun (Panel → Ürünler).
11. **Fotoğraflar:** gerçek ürün fotoğraflarını panelden yükleyin. Panel fotoğrafları otomatik küçültür.
12. **Yedek:** Panel → Yedek ve sıfırlama → "Yedeği indir". Haftada bir indirin.

## 3. İkinci aşama: sunucu (çok cihaz, gerçek zamanlı sipariş)

Önerilen yapı **Supabase** (PostgreSQL, giriş ve dosya deposu, ücretsiz başlangıç planı).

### Tablolar

| Tablo | Alanlar |
|---|---|
| `products` | id, cat, name (jsonb, 4 dil), desc (jsonb), price, old_price, stock, img_url, allergens, keep_days, on |
| `categories` | id, name (jsonb), sort, on |
| `templates` | hazır tepsiler: id, occ, cfg (jsonb), name (jsonb), img_url, pop, on |
| `settings` | key, value (jsonb): marka, teslimat, metinler |
| `coupons` | code (pk), type, val, min, from, until, limit, first_only, once_per_phone, on |
| `customers` | phone (pk), name, lang, city, blocked, note, created_at |
| `orders` | no (pk), created_at, phone (fk), items (jsonb), sub, coupon, disc, ship, total, status, channel, note, address alanları, lang |
| `suggestions` | id, created_at, type, text, name, phone, lang, status |
| `staff` | user_id (auth.users), name, role (`owner`, `manager`, `orders`, `catalog`, `viewer`), active |
| `audit_log` | id, at, user_id, action, detail |

### Güvenlik (RLS)

- **Herkes (anon):**
  - `products`, `categories`, `templates`, `settings` tablolarından okuma; yalnızca `on = true` olanlar.
  - `orders` ve `suggestions` tablolarına yalnızca ekleme (insert).
  - Sipariş ekleme bir **Edge Function** üzerinden yapılır. Fonksiyon fiyatları sunucuda yeniden hesaplar, kuponu doğrular ve stoğu düşer; tarayıcıdan gelen fiyata güvenilmez.
- **Personel:** `staff.role` değerine göre politikalar:
  - `orders` rolü: `orders`, `customers`, `coupons`, `suggestions` tablolarını okur ve yazar.
  - `catalog` rolü: `products`, `categories`, `templates` tablolarını okur ve yazar.
  - `viewer` rolü: yalnızca okur.
  - `owner` ve `manager` rolleri: her şey. `staff` tablosunu yalnızca `owner` değiştirir.
- Bugünkü paneldeki roller ve sayfa yetkileri bu yapıyla birebir aynıdır. Taşıma, veri katmanının (get/set) Supabase çağrılarıyla değiştirilmesidir.

### Gerçek WhatsApp / Viber doğrulama ve bildirim (isteğe bağlı)

- **WhatsApp Cloud API** (Meta Business doğrulaması gerekir):
  - Hazır şablonla tek kullanımlık kod (OTP) gönderme.
  - Sipariş durum mesajlarını otomatik gönderme ("onaylandı", "yolda").
  - Ücret, konuşma başına ödenir.
- **Viber Business Messages:** bir Viber iş ortağı aracılığıyla OTP ve bildirim.
- İkisi de bir sunucu fonksiyonu (Supabase Edge Function) ve API anahtarı gerektirir. Anahtar hiçbir zaman site koduna yazılmaz.
- Bugünkü "müşteri siparişi kendi WhatsApp/Viber'ından gönderir" yöntemi ücretsizdir ve numarayı doğrular. API'ye geçiş zorunlu değildir.

### Kart ile ödeme (ileride)

Kosova için Raiffeisen/ProCredit sanal POS ya da Stripe (destekleniyorsa). Ödeme yalnızca sunucu tarafında onaylanır.

## 4. Panel özellikleri (özet)

- **Roller:**
  - Sahip
  - Yönetici
  - Sipariş sorumlusu
  - Katalog sorumlusu
  - Sadece görüntüleme
- **Kullanıcılar:** yeni kullanıcıya geçici şifre verilir; ilk girişte kendi şifresini belirler.
- **İşlem geçmişi:** kim, ne zaman, neyi değiştirdi.
- **Raporlar:**
  - Dönem seçimi: 7, 30 ya da 90 gün.
  - Grafikler: günlük ciro, en çok satanlar, kategori cirosu, sipariş durumları, şehirler ve sipariş kanalı.
  - Her grafik tablo olarak da açılabilir.
- **Kuponlar:**
  - Türler: yüzde indirim, sabit tutar indirim ya da ücretsiz kargo.
  - Koşullar: en az sepet tutarı, tarih aralığı, toplam kullanım sınırı, sadece ilk sipariş, her numaraya bir kez.
  - Paylaşılabilir bağlantı: `?kupon=KOD`.
- **Geri kazanma:**
  - Müşteri grupları: 30–60 gün sessiz, 60+ gün sessiz, tek sipariş, sadık müşteriler.
  - Her müşteriye kendi dilinde, kupon bağlantılı WhatsApp ya da Viber mesajı.
  - "Gönderildi" kaydı tutulur; liste CSV olarak indirilebilir.
- **Müşteri önerileri:** sitedeki "Öneri ve istek" formundan gelenler; durum takibi ve WhatsApp/Viber ile yanıt.
- **Siparişler:**
  - Müşteriye WhatsApp ya da Viber ile kendi dilinde durum mesajı.
  - Paketleme fişi yazdırma.
  - CSV dışa aktarma.
  - İptal etmeden önce onay sorulur.
