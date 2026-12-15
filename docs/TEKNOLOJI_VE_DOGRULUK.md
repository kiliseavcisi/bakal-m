# Teknoloji Seçimi, Foto Doğruluğu ve Mükerrer Kontrolü (v0.1, kod YOK)

Ana belge: `ALGORITMA_VE_YOL_HARITASI.md`. Bu belge onu tamamlar. Araştırma tarihi: 15.12.2026.

## 0. Araştırmanın sınırı (dürüst not)
- Arnavutça/Sırpça (Latin+Kiril) fatura üzerinde yayınlanmış **hiçbir OCR karşılaştırması bulamadım**. Bu yüzden "en doğru" motoru bugünden seçmek **mümkün değil**; seçim, kendi fatura setimizle yapılacak **kıyas testi (bake-off)** ile yapılır (F0).
- Aşağıdaki öneriler kaynaklara + mühendislik muhakemesine dayanır; kaynak/sürüm/lisans/bakım durumu seçimden önce yeniden kontrol edilir **[DOĞRULA]**.
- Genel bulgular (Azure/Google/PaddleOCR/Tesseract, ikincil kaynaklar): Tesseract temiz baskıda kullanılır ama küçük/bozuk metinde zayıf; PaddleOCR ondan belirgin iyi; ticari tarafta Azure Document Intelligence tablo/satır kalemlerinde ve akademik karşılaştırmada önde. Kaynaklar: [OCR model karşılaştırması](https://ocrrouter.ai/blog/best-ocr-model), [ScienceDirect, belge OCR sistemleri](https://www.sciencedirect.com/science/article/pii/S0306457326004383), [OCR hız/doğruluk](https://imagetotable.ai/blog/ocr-speed-vs-accuracy-tradeoff).

## 1. Teknoloji önerisi (ilk tercih + alternatif + karar yöntemi)

**İlke:** Para/KDV/defter kuralları **tek bir ortak çekirdek kütüphanede** yazılır (tamsayı cent, yuvarlama, borç=alacak, KDV hesabı, doğrulama kuralları) ve mobil, masaüstü, sunucu aynı çekirdeği kullanır. Böylece üç yerde üç farklı hesap çıkmaz. Bu, dil seçimini belirleyen ana etken.

| Katman | İlk tercih | Neden | Alternatif / risk |
|---|---|---|---|
| Ortak dil | **TypeScript** (monorepo) | Mobil+masaüstü+sunucu tek dil; ortak doğrulama/para çekirdeği; geniş geliştirici havuzu | Dart (Flutter) ile ortak çekirdek mümkün değil; Kotlin Multiplatform ekosistemi daha dar (tarayıcı kütüphanesi bulamadım) |
| Mobil | **React Native (Expo)** + yerel belge tarayıcı modülleri (iOS VisionKit, Android ML Kit tabanlı) | Gerçek zamanlı kenar algılama + perspektif düzeltmeyi işletim sisteminin hazır tarayıcısı yapar; kendi görüntü işleme yazmayız | Flutter + doclens/document_scan eklentileri (bakım ve sürüm **[DOĞRULA]**); tam yerel (Swift/Kotlin) en iyi kamera denetimi, iki kod tabanı maliyeti |
| Masaüstü | **Tauri + React + TS** (Windows öncelik) | Hafif, yerel dosya/SQLite erişimi, yoğun tablo/klavye odaklı arayüz için olgun web veri-grid kütüphaneleri | Electron (daha ağır, daha olgun); Flutter desktop (grid/rapor olgunluğu daha az) |
| Yerel veri | **SQLite** (iki istemci) | Çevrimdışı, ACID | — |
| Sunucu | **TypeScript (Node)** + **PostgreSQL** | Kısıtlar (benzersiz anahtar, borç=alacak kontrolü), satır-düzeyi kiracı güvenliği, transaction | — |
| AI/OCR | Ayrı **Python** servisi (FastAPI) + iş kuyruğu | OCR/ML ekosistemi Python'da; ana sistemden izole, değiştirilebilir | Doğrudan bulut API'leri çağırıp servisi ince tutmak |
| Senkron | Olay günlüğü (özel) **veya** hazır motor (PowerSync/Electric benzeri) | Finansta çakışma = insan kararı; hazır motor bunu desteklemeyebilir | Karar: F0 mini-denemesi **[DOĞRULA]** |
| Dosya deposu | Nesne depolama (S3 uyumlu), şifreli, sürümlü | Orijinal belge değişmez | — |

**Karar yöntemi:** F0'da 3 küçük deneme (spike), her biri 3–5 gün, ölçülebilir geçme ölçütüyle: (1) mobil tarayıcı + yükleme, (2) masaüstü grid + yerel DB + senkron, (3) ortak çekirdeğin üç ortamda aynı sonucu vermesi. Geçmezse alternatife dönülür.

## 2. OCR / çıkarım motoru: kıyas testi (bake-off)

**Adaylar:** (A) Azure Document Intelligence (hazır fatura modeli), (B) Google Document AI fatura ayrıştırıcı, (C) PaddleOCR (kendi sunucumuzda, ücretsiz, Latin+Kiril), (D) çok-modlu LLM ile görüntüden şemalı çıkarım, (E) Tesseract (yalnız taban çizgisi).
**Önerilen mimari: tek motor değil, çift yol + çapraz doğrulama**
1. Motor 1: yapılandırılmış fatura ayrıştırıcı (A veya B) → alan + kutu koordinatı + güven.
2. Motor 2: çok-modlu LLM, **yalnız görüntüde görünen** değeri şemaya yazar, her alan için kaynak bölge ister.
3. **Anlaşma kuralı:** kritik alanlar (toplam, KDV, tarih, fatura no, satıcı no) iki motorda aynıysa + aritmetik tutuyorsa → "yüksek güven". Anlaşmazlık → insan.
4. QR/barkod varsa **önce o** okunur (en doğru kaynak, §3.4).

**Ölçüt (kıyas):** 200+ gerçek fatura/fiş; dil (sq, sr-Latin, sr-Kiril), tür (A4 fatura, termal fiş, el yazısı not), koşul (ışık, buruşuk, solmuş) kırılımında. Metrikler: alan-düzeyi tam eşleşme (tutar, tarih, no), kalem satırı doğruluğu, **doğru-olduğunu-iddia-edip-yanlış-çıkan oranı** (en tehlikeli), süre, belge başı maliyet, veri konumu/gizlilik. Kazanan ucuz/doğru dengesine göre seçilir; yedek motor tutulur.
**Gizlilik:** faturalar kişisel/ticari veri içerir; bulut sağlayıcıya göndermek müşteri onayı + sözleşme gerektirir **[DOĞRULA: Kosova veri koruma]**; hassas müşteri için kendi sunucuda PaddleOCR modu.

## 3. Fotoğraf doğruluğu — algoritma

### 3.1 Çekim anı (telefon): en ucuz doğruluk burada kazanılır
1. **Canlı rehber**: belge çerçeve içinde mi, kenarlar bulundu mu, titreme, parlama (glare), karanlık, bulanıklık (keskinlik ölçümü), metin yüksekliği yeterli mi. Hata: eşik altı → çekimi **engelle/uyar** ("ışığa dön", "yaklaş").
2. **Otomatik çekim** (belge sabit + kalite geçti) + manuel yedek.
3. **İşletim sistemi tarayıcısı** ile perspektif düzeltme/kırpma. Hata: algılanamazsa manuel köşe ayarı.
4. **Uzun fiş / çok sayfa**: çoklu çekim, sıra numarası, "son sayfa" işareti; birleştirme sunucuda. Hata: sayfa eksikse işaretle, "eksik sayfa" uyarısı.
5. **Çözünürlük tabanı**: küçük yazı için minimum piksel; üstünde gereksiz büyütme/sıkıştırma yok (kayıpsız veya yüksek kalite yükle). Orijinal + işlenmiş **ikisi de saklanır**.
6. **Kullanıcıya anında geri bildirim**: "okunabilir görünüyor" / "tekrar çekin" — OCR sonucunu beklemeden.

### 3.2 Sunucu tarafı kalite kapısı
1. Yeniden kalite puanı (OCR güveni + keskinlik + kırpma + dönüklük). 2. Dönüklük/ters yön düzeltme. 3. Düşük puan → müşteriye **otomatik geri çağrı** ("fotoğrafı yeniden çekin") veya muhasebeciye "okunamadı" etiketi. Hata: asla "tahmin ederek" doldurma.

### 3.3 Çıkarım sonrası doğruluk kontrolleri
- Aritmetik (Σkalem+KDV=toplam, cent), KDV oranı tablosu, tarih makullüğü, satıcı no biçimi/geçmiş eşleşmesi, tutar aykırılığı (müşterinin geçmişine göre), para birimi.
- **Alan başına güven + kaynak kutusu** arayüzde gösterilir: muhasebeci yalnız şüpheli alanı hızlıca görsel doğrular.
- Düzeltmeler etiketli veriye gider (§5).

### 3.4 Kosova'ya özgü doğruluk kaynakları
- **Fiskal fişte QR kod** (MF 01/2026'da QR doğrulama geçiyor): içeriğini okumak OCR'dan çok daha doğru olabilir. Veri yapısı ve ATK doğrulama yolu **[DOĞRULA]** — F0'da örnek fişlerle denenecek.
- Gelen **PDF/XML elektronik fatura**: OCR yerine doğrudan ayrıştır.
- Banka hareketi ile eşleştirme: tutar+tarih çapraz teyit (ikinci bağımsız kaynak).

## 4. Mükerrer kayıt — algoritma (çok katmanlı, filtrele-sonra-doğrula)
Not: yalnız görüntü özeti (perceptual hash) güvenilmez; şablonlu belgeler birbirine çok benzer ([arXiv denetimi](https://arxiv.org/pdf/2610.32126)), literatürde de iki aşamalı yaklaşım öneriliyor ([USPTO patent örneği](https://patents.google.com/patent/US11501344)). Bu yüzden: **görüntü = aday üretir, alan eşleşmesi = karar verir.**

| Katman | Yöntem | Sonuç |
|---|---|---|
| L1 Birebir dosya | SHA-256 aynı | **Engelle**, mevcut kayda bağla ("zaten yüklendi") |
| L2 Aynı belgenin yeniden çekimi | Düzeltilmiş görüntüde pHash/dHash yakınlığı, **yalnız aday** | Aday listesine ekle |
| L3 İş anahtarı | (müşteri + satıcı no + **normalize fatura no** + tarih + toplam) benzersiz; normalizasyon: boşluk/sıfır/O-0/büyük-küçük harf | Eşleşirse **engelle** |
| L4 Fiş (fatura no yok) | (satıcı + tarih-saat + toplam + fiskal fiş no/QR kimliği) | Eşleşirse engelle |
| L5 Bulanık/yakın | Aynı satıcı + aynı toplam + ±N gün, fatura no benzer (edit mesafesi) | **İncelemeye al**, yan yana göster; otomatik silme yok |
| L6 Kaynaklar arası | Müşteri fotosu ↔ gelen e-fatura/e-posta ↔ banka ödemesi | Birleştir/uyar |
| L7 Çift ödeme | Aynı faturaya iki banka ödemesi | Muhasebeciye uyarı |

**Aday azaltma:** karşılaştırma yalnız (müşteri, satıcı, ±ay) kovasında yapılır; tüm tabloyla değil.
**Karar kuralları:** kesin eşleşme → engelle + bağla; olası → insan; **meşru tekrarları engelleme** (aylık kira/elektrik aynı tutar, iade/alacak dekontu negatif tutar, fatura sayfa 2, "KOPYA" damgalı nüsha, proforma ↔ nihai fatura = ayrı belge; tutar tek başına anahtar değildir).
**Eşzamanlılık:** son söz **veritabanı benzersiz kısıtı** (uygulama kontrolü yalnız hızlı yoldur); aynı anda iki cihazdan yükleme → biri düzgün hata alır, ikisi de kaydedilmez.
**Geri alma:** birleştirme/ayırma geri alınabilir; hiçbir belge silinmez, "mükerrer" olarak işaretlenir ve bağlanır.

### Mükerrer hata kataloğu
| Hata | Önlem | Test |
|---|---|---|
| Aynı foto iki kez | L1 | Aynı dosya, iki cihaz |
| Aynı fatura farklı fotoğraf (ışık/açı) | L2 aday + L3 anahtar | 10 farklı çekim |
| Fatura no OCR farkı ("0012" vs "12", O/0) | Normalizasyon + bulanık eşleşme | Karıştırma tablosu |
| Meşru tekrar yanlışlıkla engellenir | Tutar tek anahtar değil; L5 yalnız inceleme | Kira/abonelik örnekleri |
| Fatura no yok/okunmadı | L4 yedek anahtar, yoksa L5 | No'suz fişler |
| Yarış (eşzamanlı yükleme) | DB benzersiz kısıt | 50 paralel yükleme |
| Kısmi yükleme sonrası tekrar | İdempotency anahtarı | Ortada kes + tekrar |
| Alacak dekontu/iade yanlışlıkla mükerrer | Negatif tutar ayrı sınıf | İade senaryosu |
| Şablon benzerliği yüzünden yanlış aday | Görüntü yalnız aday, karar alanda | Aynı şablonlu farklı faturalar |
| Kaçırılan mükerrer (yanlış negatif) | Aylık denetim raporu: aynı satıcı+tutar listesi | Gömülü mükerrer enjekte et |

## 5. Doğruluğu ölçme ve iyileştirme döngüsü
1. **Altın veri seti** (gerçek, anonim, elle doğrulanmış; dil/tür/koşul etiketli); sürümlü, değişmez.
2. **Hedefler (başlangıç önerisi, F0'da yeniden belirlenir):** kritik alanlarda (toplam, KDV, tarih, no, satıcı no) tam eşleşme ≥%95; **"yüksek güven" etiketli ama yanlış oranı ≤%0,5**; mükerrer yakalama (recall) ≥%99 kesin eşleşmede.
3. **Üretimde izleme:** düzeltme oranı, alan başına hata, reddedilen foto oranı, motor anlaşmazlık oranı; eşik aşılırsa alarm.
4. **Sürüm kontrolü:** motor/model/prompt değişiminde altın sette regresyon; düşüşte yayın durur.
5. **Geri bildirim:** muhasebeci düzeltmeleri etiketli veri olur; müşteri bazlı öğrenme izole.
6. **Müşteri eğitimi:** uygulamada kısa "iyi fotoğraf nasıl çekilir" rehberi; en çok reddedilen nedenler panosu.

## 6. Yol haritasına etkisi (ana belgeye işlendi)
- **F0 (4 hf)** şunları da içerir: OCR kıyas testi, mobil tarayıcı denemesi, masaüstü+senkron denemesi, ortak çekirdek denemesi, QR/fiskal fiş örnekleri, altın veri setinin kurulması.
- **F1**: çekim rehberi + kalite kapısı + QR okuma + L1/L3 mükerrer; **F2–F3**: L2/L4–L7; **F4a**: AI geri bildirim döngüsü.
- Her fazın çıkış ölçütü §5 hedefleriyle ölçülür.

## 7. Açık sorular (cevap bekleyen)
1. Elinizde gerçek (anonim) fatura/fiş örneği var mı? Yoksa kıyas testi yapılamaz — en kritik girdi.
2. Müşterilerin faturaları çoğunlukla **A4 fatura mı, termal fiş mi**, hangi dilde? (OCR seçimini değiştirir.)
3. Faturalar bulutta işlenebilir mi, yoksa bazı müşteriler için tamamen yerel işleme şart mı?
4. Geliştirici ekibi büyüklüğü ve mevcut dil deneyimi? (TypeScript önerisi tek dil varsayımına dayanıyor.)
