# Urime — Konsept (taslak)

**Tek cümle:** Kosova'da insanların kendi hediye tepsisini tasarlayıp sevdiklerine gönderebildiği, zamanla çiçek ve diğer hediyelerle büyüyen bir hediye platformu.

Referanslar: `arastirma/referans/tepsi-dikdortgen-altin.jpg`, `arastirma/referans/tepsi-yuvarlak-kristal.jpg`

## Referans görsellerden ürünün parçaları
| Parça | Görsellerdeki seçenekler |
|---|---|
| Tepsi | Dikdörtgen altın ayaklı metal tepsi · yuvarlak kristal (cam) tepsi |
| Bölmeler | 6–9 bölme: fıstıklı dürüm lokum, renkli lokum (gül, sade), hindistan cevizli lokum, kuru kayısı, hurma, çikolata topları, Antep fıstığı, badem, ceviz |
| Ambalaj | Şeffaf selofan, üstte toplanmış |
| Kurdele | Bordo, şampanya, pudra pembe (saten) |
| Süs | Kuru çiçek demeti (cipsofil) |
| Etiket | "Afiyet Olsun", "Thank you", kalpli; dikdörtgen veya yuvarlak altın kenarlı kart |

## Fazlar
1. **Kendi tepsini oluştur + hazır tepsiler** (ilk lansman)
   - Adım adım oluşturucu: tepsi → bölme içerikleri → kurdele → çiçek süsü → etiket metni → kart mesajı. Canlı önizleme ve canlı fiyat.
   - Hazır tepsiler (ör. "Fejesë", "Bajram", "Faleminderit", "Lindje"), tek tıkla sepete ya da "bunu düzenle".
   - Hediye teslimatı: alıcı adı/telefonu/adresi, teslim günü ve saat aralığı, kart mesajı, "göndereni gizle".
2. **Çiçek** — önce Urime'nin kendi çiçek seçkisi ya da tepsiye çiçek eklentisi; sonra şehir bazlı çiçekçi ortakları (pazaryeri).
3. **Diğer hediyeler** — giyim, aksesuar vb. Mevcut çok kategorili vitrin altyapısı bunu taşıyor.

## Mevcut prototipten ne kalıyor
- 4 dil, üyelik (şifresiz telefon), favoriler, sepet, mobil sekme çubuğu, yardım, denetimden geçmiş erişilebilirlik.
- Kapıda ödeme ve SMS doğrulama (ödemeyi kimin yapacağı aşağıda açık soru).

## Ne değişiyor
- Ana sayfa: "Tepsini oluştur" ana aksiyon; vesileye göre hazır tepsiler (nişan, bayram, doğum, teşekkür).
- Yeni ürün tipi: **yapılandırılabilir ürün** (tepsi). Admin panelinde tepsi tipleri, bölme sayısı, içerik ürünleri (fiyat/100 g ya da bölme başı), kurdele renkleri, etiket şablonları yönetilecek.
- Sipariş: alıcı ≠ gönderen, teslim tarihi/saat, kart mesajı.
- Veri modeli baştan **satıcı** alanıyla kurulacak (Faz 2'de çiçekçiler satıcı olacak).

## Kararlar (01.12.2026)
- **Teslimat:** Wolt'un olduğu şehirlerde Wolt (şu an Priştine ve Ferizaj; şehir listesi admin'den), Kosova'nın diğer şehirleri kuryeyle 1–3 gün, Balkanlar (Arnavutluk, Kuzey Makedonya, Karadağ, Sırbistan) 3–5 gün.
- **Ödeme:** şimdilik kapıda ödeme; banka API'leri gelince kart. Kart seçeneği "yakında" olarak görünüyor.
- **Lansman alanı:** Priştine + büyük şehirler.
- **Renk dili:** hediye dünyası (bordo, şampanya, altın). Ayrıntı `DESIGN.md`.
- **Oluşturucu:** hazır şablon + düzenle. Boş başlangıç da mümkün ("Krijo tabakanë").

- **Doğrulama (02.12.2026):** telefon kodu varsayılan olarak WhatsApp ile, istenirse SMS. 21 ülke kodu (Kosova, Balkanlar, Türkiye, diaspora ülkeleri), her biri kendi numara kuralıyla.
- **Sipariş onayı:** sipariş oluşunca müşteriye WhatsApp'tan özet + "Po, e konfirmoj / Dua të ndryshoj" düğmeleri. Onaylanan sipariş hazırlanır; "değiştir" diyene ekip 15 dakika içinde döner. Hesabımda durum: Pret konfirmimin → Në përgatitje / Do të të telefonojmë.

- **Yönetim paneli (prototip, 02.12.2026):** `prototip/admin.html` (Türkçe). Gösterge paneli, siparişler (durum, WhatsApp onayı, teslim alınmadı), müşteriler (engelleme, not), tepsi/içerik fiyat ve stok, kurdele, etiket, hazır tepsiler, vesileler ve menü, teslimat ücretleri, Wolt şehirleri, teslimat ülkeleri, dört dilde site metinleri ve SSS, marka adı, logo, ana görsel, renkler, iletişim; ayar yedeği. Site ile aynı tarayıcı hafızasını kullanır; değişiklik siteye anında yansır.
- **Panel girişi ve dil:** ilk açılışta yönetici hesabı oluşturulur; şifre PBKDF2 (150.000 tur, rastgele tuz) ile tarayıcıda saklanır, 5 yanlış denemede 60 sn kilit, oturum 8 saat (istenirse 7 gün). Panel Türkçe ve Arnavutça (TR | SQ). Bildirim paneli: yeni sipariş, WhatsApp onayı, değişiklik isteği, 30 dakikadır onay bekleyen; site açıkken anında uyarı.

## Ürünler, kategoriler ve stok (02.12.2026)
- **Ürünler** (panel → Ürünler): tepsi dışında satılan her şey (hediye kutusu, çiçek, aksesuar, ileride giyim). Dört dilde ad ve açıklama, kategori, fiyat, eski fiyat, fotoğraf (en çok 300 KB), stok, "Yeni" ve görünürlük.
- **Kategoriler** (panel → Kategoriler ve menü): eski "vesileler". Bir kategoride hem hazır tepsi hem ürün olabilir; içi dolu kategori silinemez.
- **Stok** (panel → Stok): tepsi, bölme içeriği (birim = 1 bölme) ve ürün adetleri. Sipariş verilince düşer; iptal edilen veya kapıda reddedilen siparişte geri eklenir. Sıfırlanan kalem sitede "Tükendi" olur. Az stok sınırının altına inince panele "Stok azaldı" bildirimi gelir.
- Prototipte stok tarayıcıda tutulur; gerçek sitede iki kişi aynı son ürünü aynı anda alamasın diye sunucuda tutulmalı.

## Hâlâ açık
1. **Hediyede kapıda ödeme:** prototipte gönderici uyarılıyor ("ödemeyi alıcı yapar"). Diaspora (Almanya, İsviçre vb.) büyük müşteri kitlesi olabilir ve nakit ödeyemez; kart ödemesi bu yüzden öncelikli olmalı.
2. **Wolt Drive:** Kosova'da mağaza teslimat API'sinin açık olup olmadığı ve Wolt kuryesinin nakit tahsil edip edemediği Wolt'tan teyit edilmeli. API, teklif vermeden önce adresin teslimat alanında ve çalışma saatinde olduğunu kontrol etmeyi gerektiriyor.
3. **Balkanlar'a gıda gönderimi:** gümrük ve gıda belgeleri; para birimleri (ALL, MKD) ve fiyatlar.
4. **Gıda mevzuatı:** Kosova'da AUV kaydı/izni gerekebilir; doğrulanmadı.
5. **WhatsApp Business API (Meta Cloud API):** doğrulanmış işletme hesabı, onaylı mesaj şablonları (kod için "authentication", sipariş onayı için düğmeli "utility" şablonu) ve mesaj başı ücret gerekir. SMS yedeği için ayrı bir SMS sağlayıcısı gerekir.
6. **Sırbistan'a gönderim:** Kosova–Sırbistan arasında gümrük ve ticaret kısıtlamaları zaman zaman değişiyor; kurye ve gıda belgeleri ayrıca teyit edilmeli. Sırbistan'ın para birimi dinar (RSD).
7. **Gerçek panel için:** sunucu ve veritabanı; girişin sunucuda doğrulanması (prototipteki tarayıcı içi şifre, sayfa kodu herkese açık olduğu için gerçek güvenlik sağlamaz), roller (sahip, sipariş personeli), telefona anlık bildirim (push/WhatsApp), WhatsApp ve kurye entegrasyonları.
9. **Fiyatlar ve kargo ücretleri prototipte örnek:** tepsi 10–24 €, bölme 3–5,50 €, çiçek 2,50 €, Wolt 2,50 €, kurye 2 € (30 € üstü bedava), Balkan 6 €.

## Rakip analizi ve hata taraması sonrası eklenenler (08.12.2026)

- **WhatsApp:** her sayfada (sepet/ödeme hariç) yüzen "Bize yazın" düğmesi; ürün sayfasında "WhatsApp'tan sor" ve "Paylaş"; yardım sayfasında toplu/organizasyon siparişi bölümü. Numara panelde Marka → Telefon/WhatsApp alanından gelir.
- **Teslim tarihi:** ürün ve tepsi sayfasında "bugün Wolt ile" ya da son saat geçtiyse "yarın Wolt ile"; kurye ve Balkan seçeneklerinde tahmini tarih aralığı. Son sipariş saati panelde Marka → İletişim'den ayarlanır (varsayılan 18:00). Saat geçince ödeme ekranında "en kısa sürede" ve geçmiş saat dilimleri çıkmaz.
- **Sipariş takibi:** #track sayfası (sipariş no + telefonun son 4 hanesi); hesap sayfasında "Tekrar sipariş ver".
- **Koşul sayfaları:** #terms, #privacy, #returns: taslak metin, işletme ve hukukçu tarafından kontrol edilmeli.
- **Ürün bilgileri:** panelde ağırlık, raf ömrü ve alerjenler (alerjen satırı yalnızca "kontrol edildi" işaretliyse görünür). Tepsilerde alerjen satırı bölme içeriklerinden otomatik çıkar.
- **Kart mesajı önerileri** vesileye göre 4 dilde.
- **Bekleyen (gerçek veri gerekir):** gerçek yorumlar, ürün başına birden çok fotoğraf, hediye gönderenin önden ödemesi (havale), bayram takvimi.
- **Panelde otomatik çeviri (08.12.2026):** ürün, hazır tepsi ve kategori adlarını tek bir dilde yazmak yeterli. Boş diller kaydederken MyMemory ücretsiz çeviri servisiyle doldurulur (sarı arka planla işaretlenir); "Boş dilleri çevir" ile önceden görülebilir. Servise ulaşılamazsa boş diller yazılan metinle doldurulur. Sırpça çeviri Latin harflere çevrilir. Günlük ücretsiz kota sınırlıdır; gerçek sistemde ücretli bir çeviri API'si (DeepL/Google) ya da Claude kullanılabilir.
