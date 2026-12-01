# Kose — Konsept (taslak)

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
2. **Çiçek** — önce Kose'nin kendi çiçek seçkisi ya da tepsiye çiçek eklentisi; sonra şehir bazlı çiçekçi ortakları (pazaryeri).
3. **Diğer hediyeler** — giyim, aksesuar vb. Mevcut çok kategorili vitrin altyapısı bunu taşıyor.

## Mevcut prototipten ne kalıyor
- 4 dil, üyelik (şifresiz telefon), favoriler, sepet, mobil sekme çubuğu, yardım, denetimden geçmiş erişilebilirlik.
- Kapıda ödeme ve SMS doğrulama (ödemeyi kimin yapacağı aşağıda açık soru).

## Ne değişiyor
- Ana sayfa: "Tepsini oluştur" ana aksiyon; vesileye göre hazır tepsiler (nişan, bayram, doğum, teşekkür).
- Yeni ürün tipi: **yapılandırılabilir ürün** (tepsi). Admin panelinde tepsi tipleri, bölme sayısı, içerik ürünleri (fiyat/100 g ya da bölme başı), kurdele renkleri, etiket şablonları yönetilecek.
- Sipariş: alıcı ≠ gönderen, teslim tarihi/saat, kart mesajı.
- Veri modeli baştan **satıcı** alanıyla kurulacak (Faz 2'de çiçekçiler satıcı olacak).

## Kritik açık sorular
1. **Hediyede kapıda ödeme kimden alınacak?** Alıcıdan para istemek hediyede uygun değil. Seçenekler: kurye önce göndericiden tahsil eder · gönderici mağazaya/kuryeye öder · ilk etapta banka havalesi · yalnızca kendine siparişte kapıda ödeme.
2. **Teslimat alanı:** ilk etapta sadece Priştine (aynı gün/ertesi gün) mi, tüm Kosova mı? Lokum ve kuru meyve dayanıklı ama çiçek ve çikolata değil.
3. **Renk dili:** mavi-beyaz (bayrak) mı kalsın, yoksa görsellerdeki hediye dünyasına (bordo, şampanya, altın, mermer beyazı) mı geçelim?
4. **Gıda mevzuatı:** Kosova'da gıda satışı için Gıda ve Veteriner Ajansı (AUV) kaydı/izni gerekebilir; doğrulanmadı, işletme açılışında kontrol edilmeli.
