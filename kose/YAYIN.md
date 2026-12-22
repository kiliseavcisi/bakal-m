# Tuana's: yayın kontrol listesi ve eksikler

Tarih: 2026-12-18. Hedef: `kose/prototip/index.html` (site), `kose/prototip/admin.html` (panel), `kose/sunucu` (Supabase sunucusu).

Durum işaretleri: ✅ var · 🟡 kısmen · ❌ yok · 🆕 bugün eklendi

---

## 1. Bugün yayına almak için senin yapacakların (sırayla)

| # | Adım | Süre | Nerede |
|---|---|---|---|
| 1 | Supabase projesi aç (bölge: Frankfurt), `pg_cron` eklentisini aç, `schema.sql`'i çalıştır | 15 dk | `kose/sunucu/KURULUM.md` §1 |
| 2 | Sunucu fonksiyonunu yükle, `ADMIN_KEY` (en az 24 karakter), `OTP_SALT`, `ALLOWED_ORIGINS` gir | 15 dk | §1–2 |
| 3 | `config.js` → `api` adresini yaz, siteyi yükle | 2 dk | §5 |
| 4 | Panel → Sunucu ve yedek → yönetim anahtarını gir → "Bağlı" yazısını gör | 2 dk | §5 |
| 5 | Panel → Marka: **gerçek telefon, e-posta, işletme unvanı, adres, site adresi** | 5 dk | Panel |
| 6 | Cloudflare Turnstile (ücretsiz robot koruması): site anahtarı `config.js`'ye, gizli anahtar sunucuya | 10 dk | §5b |
| 7 | WhatsApp Business (Meta) şablon onayı **ya da** Infobip Viber. Onay gelene kadar sipariş alınamaz (kod gitmez) | 1–5 gün | §3–4 |
| 8 | Alan adı `tuanasks.com` işlendi ✅. Netlify'da alan adını bağla, HTTPS'i aç, `www` → `tuanasks.com` yönlendirmesini seç; Search Console'a `https://tuanasks.com/sitemap.xml` gönder | 10 dk | Netlify, Search Console |
| 9 | Kendi numaranla deneme siparişi, panelde durumu değiştir, mesajın geldiğini gör | 10 dk | §6 |
| 10 | Satış koşulları, iade ve gizlilik metnini bir hukukçuya okut | — | Site → Privatësia |

> WhatsApp/Viber onayı gelmeden "sipariş alma" açılamaz; site o sürede vitrin olarak yayında kalabilir.

---

## 2. Site: benzer alışveriş sitelerine göre

Karşılaştırma: Trendyol, Hepsiburada, Gjirafa50 (Kosova), ÇiçekSepeti (hediye odaklı).

### Alışveriş

| Özellik | Onlarda | Bizde | Not |
|---|---|---|---|
| Arama, kategori, sıralama | ✅ | ✅ | |
| Fiyat aralığı ve özellik filtresi | ✅ | ❌ | Ürün sayısı az; 50+ ürünü geçince gerekli |
| Ürün fotoğraf galerisi ve yakınlaştırma | ✅ | ❌ | Şu an tek çizim. **En büyük eksik: gerçek fotoğraflar** |
| Müşteri yorumları ve puan | ✅ | ❌ | Gerçek yorum toplanınca. Sipariş sonrası WhatsApp ile yorum isteme eklenebilir |
| Benzer ürünler / birlikte alınanlar | ✅ | ❌ | Kolay eklenir |
| Son baktıkların | ✅ | ❌ | Kolay eklenir |
| Favoriler | ✅ | ✅ | |
| Stok bilgisi, "son 3 adet" | ✅ | ✅ | |
| "Gelince haber ver" (tükenen ürün) | ✅ | ❌ | WhatsApp ile bildirim yapılabilir |
| Kişiye özel ürün (tepsi, çanta oluşturucu) | 🟡 | ✅ | **Bizim farkımız** |
| Adet indirimi (çok al az öde) | ✅ | ✅ | |
| Kupon | ✅ | ✅ 🆕 | Kodlar artık gizli, kuralları sunucu denetliyor |
| Hediye notu, alıcı bilgisi, teslim günü/saati | ✅ (ÇiçekSepeti) | ✅ | |
| Ürünü paylaş | ✅ | 🟡 | Paylaş düğmesi var; ürünün kendi adresi yok (aşağıda SEO) |

### Ödeme ve teslimat

| Özellik | Onlarda | Bizde | Not |
|---|---|---|---|
| Kapıda ödeme | ✅ | ✅ | Kosova'da yaygın |
| Kartla ödeme | ✅ | ❌ | Ayrı proje: banka/ödeme kuruluşu sözleşmesi gerekir |
| Fatura / makbuz | ✅ | ❌ | Muhasebe yazılımına bağlanmalı ya da panelden yazdırma |
| Aynı gün teslim (Wolt), kurye, Balkan | ✅ | ✅ | |
| Sipariş takibi | ✅ | ✅ 🆕 | Artık her cihazdan çalışıyor (numara + son 4 hane) |
| Tekrar sipariş | ✅ | ✅ | |
| Adres defteri (birden çok adres) | ✅ | ❌ | Son adres hatırlanıyor |
| İade talebi formu | ✅ | 🟡 | WhatsApp'tan fotoğraf ile |

### Hesap ve iletişim

| Özellik | Onlarda | Bizde | Not |
|---|---|---|---|
| Telefonla giriş (kod) | ✅ | ✅ | WhatsApp/Viber kodu |
| Canlı destek | ✅ | ✅ | WhatsApp |
| Bülten / kampanya bildirimi (izinli) | ✅ | ❌ | Önce açık rıza kutusu gerekir |
| Hakkımızda sayfası | ✅ | ❌ | Footer'daki "Rreth nesh" Yardım'a gidiyor. Metnini sen vermelisin |
| Mobil uygulama | ✅ | 🟡 | Site telefona eklenebilir (manifest var) |

---

## 3. Admin paneli: Shopify, WooCommerce, ikas'a göre

| Özellik | Onlarda | Bizde | Not |
|---|---|---|---|
| Sipariş listesi, durum, müşteriye otomatik mesaj | ✅ | ✅ | |
| Sipariş yazdırma (paket fişi) | ✅ | ✅ | |
| Ürün/kategori ekle-sil-sırala, görsel yükleme | ✅ | ✅ | |
| Stok, düşük stok uyarısı | ✅ | ✅ | Sunucuda kilitli düşüm 🆕 |
| Kupon, geri kazanma kampanyası | ✅ | ✅ | |
| Raporlar, grafikler | ✅ | ✅ | |
| Müşteri listesi, CSV indirme | ✅ | ✅ | |
| Metin, menü, sayfa düzeni düzenleme | ✅ | ✅ | |
| İşlem geçmişi, yedek alma | ✅ | ✅ | |
| Çanta adet indirimi ayarı | 🟡 | ✅ | |
| **Kullanıcı başına sunucu girişi ve rol** | ✅ | ❌ | Roller şu an yalnızca ekranda. Sunucuya tek ortak anahtarla bağlanılıyor. Anahtarı yalnızca sahibi girmeli |
| İki adımlı giriş (2FA) | ✅ | ❌ | Yukarıdakiyle birlikte (Supabase Auth) |
| Toplu ürün içe aktarma (CSV) | ✅ | ❌ | |
| Terk edilmiş sepet listesi | ✅ | ❌ | Sepet tarayıcıda; sunucuya taşınmalı |
| İade / para iadesi kaydı | ✅ | ❌ | |
| Fatura kesme, muhasebe bağlantısı | ✅ | ❌ | |
| Ziyaretçi istatistiği ve reklam ölçümü | ✅ | ✅ 🆕 | Panel → Marka: Google Analytics (G-…) ve Meta Pixel kimliği. Doluysa sitede çerez onay bandı çıkar; onay verilmeden hiçbir izleme kodu yüklenmez. Olaylar: sayfa, ürün görüntüleme, sepete ekleme, ödemeye geçiş, satın alma |
| Kargo firması entegrasyonu | ✅ | ❌ | Kurye elle aranıyor |

---

## 4. Güvenlik

| Konu | Durum |
|---|---|
| Fiyatı sunucu kendisi hesaplıyor, oynanmış tutar reddediliyor | ✅ 🆕 |
| Kupon kodları herkese açık ayarlarda gizli; kurallar sunucuda | ✅ 🆕 |
| Stok düşümü tek işlemde ve kilitli (fazla satış yok) | ✅ 🆕 |
| Günlük toplam kod sınırı (`OTP_DAILY_MAX`), robot koruması (Turnstile) | ✅ 🆕 Turnstile'ı senin açman gerekiyor |
| Admin anahtarı en az 24 karakter, yanlış denemede IP engeli | ✅ 🆕 |
| Öneri formu ve sipariş takibi deneme sınırları | ✅ 🆕 |
| Veritabanı tarayıcıya kapalı (RLS + yetki kaldırma) | ✅ 🆕 sıkılaştırıldı |
| Güvenlik başlıkları (CSP, HSTS, çerçeveye gömme yasağı) | ✅ 🆕 `kose/prototip/_headers` (Netlify) |
| Doğrulama kodları özetli, oturum 90 gün | ✅ |
| Kullanıcı başına sunucu girişi ve rol denetimi | ❌ Sonraki aşama |
| Admin şifresi yalnızca o tarayıcıda; başka cihazdan girişte panel kullanıcıları yok | 🟡 Sonraki aşamayla çözülür |

Test: 4 sipariş senaryosunda (tepsi + çanta + ürün, 3 kupon türü, Wolt/kurye) sitenin ve sunucunun tutarı kuruşu kuruşuna aynı çıktı. Veritabanı fonksiyonu Postgres'te denendi: stok yetmezse ret, aynı sipariş iki kez kaydedilmiyor.

---

## 5. Kişisel veriler (Kosova Kanunu Nr. 06/L-082, KVKK ve GDPR benzeri)

İşletme Kosova'da olduğu için geçerli olan Kosova'nın Kişisel Verilerin Korunması Kanunu'dur (denetleyici kurum: AIP, Agjencia për Informim dhe Privatësi). Türk KVKK'sı yalnızca Türkiye'deki kişilere özel olarak satış yapılırsa gündeme gelir. Metinler GDPR yapısında yazıldı; her ikisini de karşılayacak şekilde.

| Konu | Durum |
|---|---|
| Aydınlatma metni (veri sorumlusu, veriler, amaç, hukuki dayanak, alıcılar, yurt dışı aktarım, süre, haklar, şikâyet yolu) | ✅ 🆕 4 dilde, Site → Privatësia |
| Veri sorumlusu unvanı ve adresi | ✅ 🆕 Panel → Marka'dan doldurulacak |
| Kişisel veri saklama süreleri ve otomatik silme | ✅ 🆕 Kod ve IP 2 gün, mesaj kaydı 180 gün |
| "Bu cihazdaki verilerimi sil" düğmesi | ✅ 🆕 |
| Sipariş öncesi koşul ve gizlilik onayı | ✅ Linkler artık doğru sayfalara gidiyor 🆕 |
| Pazarlama izni (ayrı onay kutusu) | ❌ Bülten/kampanya mesajı başlamadan önce eklenmeli |
| Veri işleme sözleşmeleri (Supabase, Netlify, Meta, Infobip, Cloudflare) | ❌ Senin tarafında: her firmanın DPA'sını kabul et |
| Hukukçu kontrolü | ❌ Metinlerde "taslak" notu duruyor |

## 6. Çerezler

| Konu | Durum |
|---|---|
| Çerez | ✅ Kullanılmıyor |
| Reklam veya analiz izleyicisi | ✅ Yok |
| Google Fonts | ✅ 🆕 Artık siteden yükleniyor; ziyaretçi IP'si Google'a gitmiyor |
| Tarayıcı hafızası (sepet, dil, favori, oturum) | ✅ Yalnızca sitenin çalışması için gerekli; gizlilik metninde açıklandı |
| Çerez onay bandı | Gerekmiyor: yalnızca zorunlu depolama var. İleride analiz veya reklam aracı eklenirse onay bandı şart olur |

## 7. SEO

| Konu | Durum |
|---|---|
| Başlık, açıklama, paylaşım görseli, Store ve Product yapılandırılmış verisi | ✅ |
| Ürün listesi yapılandırılmış verisi (ItemList) | ✅ 🆕 |
| Dil sürümleri adreste (`?lang=en`) ve hreflang | ✅ 🆕 |
| Canonical | ✅ 🆕 |
| `robots.txt` (admin kapalı) | ✅ |
| `sitemap.xml`, tam adresli `og:image`, sabit canonical ve hreflang | ✅ 🆕 `https://tuanasks.com` |
| Her ürün ve kategori için ayrı adres | ❌ Adresler `#` ile ayrıldığı için Google yalnızca ana sayfayı ve dil sürümlerini görür. **En büyük SEO işi bu.** Sayfa yönlendirmesinin değiştirilmesi gerekir (1–2 günlük iş) |
| Blog ve içerik sayfaları | ❌ Menüde "Blog" var, içerik yok |
| Google Business Profile, Search Console | ❌ Senin tarafında (ücretsiz) |
| Sayfa hızı | ✅ Dış istek yok, tek dosya, fontlar önbellekli |

## Çerezler (eklendi)

| Konu | Durum |
|---|---|
| Gerekli depolama (sepet, dil, giriş) | localStorage, onay gerekmez |
| Onay kaydı | `tuanas_consent` çerezi, 6 ay, SameSite=Lax, HTTPS'te Secure |
| Analiz (Google Analytics 4) | Yalnızca "Analiz" onayıyla yüklenir; Consent Mode v2 ile reklam izinleri ayrı |
| Pazarlama (Meta Pixel) | Yalnızca "Pazarlama" onayıyla yüklenir |
| Reddetme | "Yalnızca gerekli" butonu kabul butonuyla aynı görünür ve aynı kolaylıktadır |
| Onayı geri alma | Sayfa altındaki "Çerez ayarları". Geri alınca `_ga` ve `_fbp` çerezleri silinir, sayfa yenilenir |
| Gizlilik metni | Kimlik girilince çerez bölümü 4 dilde kendiliğinden güncellenir |
| CSP | Yalnızca googletagmanager.com, google-analytics.com, connect.facebook.net ve facebook.com açıldı |

Yapılacak: Google Analytics'te mülk aç ve veri akışı olarak `https://tuanasks.com` ekle. Meta Etkinlik Yöneticisi'nde Pixel oluştur. İki kimliği panelde Marka sayfasına yaz ve sunucuya yayınla.

## Yayın paketi (ürün, kategori ve dil sayfaları)

`kose/prototip` kaynaktır, doğrudan yüklenmez. Paketi üretici çıkarır:

```
node kose/araclar/yayin.js <boş klasör>
```

- Her ürün, kategori, tepsi ve bilgi sayfası için 4 dilde içeriği hazır HTML, `sitemap.xml`, `llms.txt`, `404.html` ve ayrı kod/stil dosyaları üretir.
- Panelden yayınlanan ürünleri canlı sunucudan okur. **Panelde ürün ya da kategori eklenince veya adı değişince yeniden üretip yükleyin.** Fiyat ve stok için gerekmez, onlar canlı gelir.
- `sluglar.json` verilen adresleri saklar, silmeyin: adresler değişirse Google'daki sıralama kaybolur.
