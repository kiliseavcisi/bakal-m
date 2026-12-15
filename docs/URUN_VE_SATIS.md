# Ürün Konumlandırma, Muhasebeciye Satış ve Benimsetme (v0.1, kod YOK)

Ana belgeler: `ALGORITMA_VE_YOL_HARITASI.md`, `TEKNOLOJI_VE_DOGRULUK.md`. Araştırma: 15.12.2026.

## 1. Netleşen model
- **Alıcı (ödeyen): muhasebeci / muhasebe bürosu.** Müşteriler (restoran vb.) ödeme yapmaz; muhasebecinin verdiği kodla telefon uygulamasını kullanır.
- **Amaç:** muhasebecinin elle yaptığı işi (fotoğraf bak → yaz → kontrol et → ATK'ya gir) otomatikleştirmek ve süresini ölçülebilir kısaltmak.
- **Başarı tanımı:** muhasebeci aynı sayıda müşteriye daha az saatte hizmet verir; hata ve ceza riski azalır; müşteri fatura teslimini geciktirmez.

## 2. En önemli stratejik karar — **KARAR: Yol B (komple paket)**
> Kullanıcı kararı: mevcut programın yetki sorunları nedeniyle tam paket. Bu bölümdeki Yol A önerisi geçersiz; fazlar TEMEL_MIMARI K0–K9 sırasındadır. Aşağıdaki tablo karar gerekçesi için saklandı.
Muhasebecilerin zaten bir programı var ve veri geçişi en büyük engel. İki yol:

| Yol | İçerik | Artı | Eksi |
|---|---|---|---|
| **A. Kama (önerim): "yakalama + inceleme + dışa aktarım"** | Müşteri uygulaması, OCR/AI, inceleme kutusu, mükerrer, **muhasebecinin mevcut programına aktarım (dosya/CSV/XML)** + ATK dosya çıktıları; defter modülü sonra | Hızlı satılır, geçiş maliyeti düşük, değer ilk ayda görülür, risk küçük | Muhasebecinin ana programına bağımlılık; dışa aktarım biçimleri öğrenilmeli |
| **B. Komple paket baştan** | Defter+beyan+bordro+her şey | Uzun vadeli tam ürün | Çok uzun (≈12+ ay), muhasebeci "programımı bırakmam" der, hata yüzeyi çok büyük, satış gecikir |

**Öneri:** A ile başla, ana belgedeki tam muhasebe çekirdeğini (F2–F3) A'nın üstüne **modüler** ekle. Böylece "gelişmiş muhasebe uygulaması" hedefi korunur, ama gelir ve geri bildirim erken gelir.
(Not: bu, önceki yol haritası fazlarının sırasını değiştirir; onayınızdan sonra ana belgeye işlenecek.)

## 3. Rekabet / piyasa (araştırma sonucu)
- Bulabildiğim yerel çözümler büyük ölçekli/Odoo-SAP-Business Central tabanlı **fiskalizasyon ve ERP eklentileri**: Odoo Kosova modülü (TechPro, fiyatı ≈$5.553 listelenmiş), Business Central uygulaması (OneTech), SAP yerelleştirmeleri. Kaynaklar: [Odoo Kosova modülü](https://apps.odoo.com/apps/modules/19.0/l10n_xk_fiscalization), [OneTech](https://appsource.microsoft.com/en-gb/product/dynamics-365-business-central/PUBID.onetech-4745471%7CAID.albanianappfiscalisation%7CPAPPID.9f6be90e-583e-4fac-a498-8168d1c6b43f), [SNAP/SAP](https://www.sap.com/mena/products/erp/partners/snap-international-sro-kosovo-localization-for-sap-business-bydesign.html).
- **"Muhasebeciye özel fatura yakalama + Kosova'ya uyarlı + Arnavutça/Sırpça OCR" ürününü bulamadım.** Bu, boşluk olabilir; ama arama sınırlıydı. F0'da yerel muhasebecilerle konuşarak **gerçekten kullandıkları programları** öğrenmek zorunlu **[DOĞRULA]** (Pantheon vb. araştırılmadı).
- Uluslararası emsaller: Dext, AutoEntry, Hubdoc, Datamolino (fatura yakalama, muhasebeciye satılır). Fiyat modelleri: müşteri başına (Dext), belge başına kredi (AutoEntry), belge başına sınırsız müşteri (Datamolino). Şikâyet: müşteri başına fiyat az hacimli çok müşterisi olan büroya pahalı. Kaynak: [fiyat karşılaştırması](https://datamolino.com/blog/pricing-and-features-autoentry-vs-hubdoc-vs-dext-vs-datamolino-in-2026) (satıcı kaynaklı; tarih/rakam doğrulanmalı).
- Kosova'da B2B e-fatura zorunluluğu yok; elektronik fatura yalnız alıcı kabulü + gelişmiş e-imza/EDI ile geçerli. Bu, fotoğraf/kâğıt faturanın uzun süre ana girdi kalacağı anlamına gelir, ürün için olumlu.
- **Mevzuat oynaklığı:** İdari Talimat 01/2025 (SEF) bir kaynağa göre Yüksek Mahkeme kararıyla iptal edilmiş, 01/2026 Nisan 2026'da yayımlanmış **[DOĞRULA]**. Mevzuata sıkı bağlı özellikler (fiskalizasyon) ikinci planda tutulur.

## 4. Muhasebecinin günü — hedef iş akışı (algoritma)
Girdi → Çıktı → Başarısızlık:
1. **Sabah kutusu**: gece yüklenen belgeler, müşteri bazlı gruplanmış; "hazır / şüpheli / okunamadı / eksik" etiketli. Hata: AI çökmüşse tümü "elle" listesine düşer (iş durmaz).
2. **Hızlı onay şeridi**: yüksek güvenli + düşük riskli belgeler toplu onay; **toplu onay sınırı** ve rastgele örnek denetimi. Hata: şüpheli tek belge bile çıkarsa ayrı listeye.
3. **İnceleme ekranı**: solda görüntü, sağda alanlar, şüpheli alan vurgulu, klavye kısayollarıyla düzelt-onayla. Hata: kaydedilemezse yerel taslak korunur.
4. **Müşteriye geri bildirim**: "bu fotoğraf okunamadı / fatura eksik / bu bir fatura değil" tek tıkla müşteriye gider. Hata: iletilemezse kuyrukta bekler.
5. **Kayıt** (kendi defterimiz veya dışa aktarım): hesap/KDV önerisi onaylanır, kayıt oluşur. Hata: borç≠alacak veya kapalı dönem → reddedilir.
6. **Dönem sonu**: KDV defterleri + beyan taslağı + **ön kontrol listesi** (eksik fatura, uyarılı belge, mükerrer şüphesi, mutabakat farkı). Hata: açık madde varsa "gönderime hazır" denmez.
7. **ATK**: dosya üret/yükle (sonra doğrudan), alındı sakla.
8. **Takip panosu**: müşteri başı eksik belge, geciken müşteri, yaklaşan beyan (20'si), hatırlatmalar.

## 5. Değer ölçümü (satış argümanı = ölçülebilirlik)
Ürün içinde otomatik raporlanır; pilotta ve satışta gösterilir:
- Belge başına **ortalama işlem süresi** (elle vs ürünle), pilotta önce-sonra ölçümü.
- **Doğrudan geçen oran** (düzeltmesiz onay).
- Yakalanan hata/mükerrer sayısı, önlenen cezalı gecikme sayısı.
- Müşteri başına "belge teslim gecikmesi" azalması.
- Satış cümlesi ancak pilot verisiyle kurulur; **önceden "%X tasarruf" iddiası yapılmaz.**

## 6. Fiyatlandırma (öneri, pilotla doğrulanacak)
- Birim seçenekleri: (a) müşteri firma başına, (b) işlenen belge/kredi başına, (c) büro başına taban + belge. Emsallerde (a) az hacimli çok müşterili bürolara pahalı, (b) kullanım ile orantılı.
- **Öneri:** büro başına küçük **taban ücret + belge başına kademeli ücret**, belirli kota dahil; kotayı aşan belge ucuz, ani maliyet sürprizi yok (tavan seçeneği). Pilotta ücretsiz/indirimli.
- **Marj hesabı:** belge başına OCR/AI maliyeti ölçülür (bkz. TEKNOLOJI_VE_DOGRULUK §2); fiyat bu maliyetin katıdır; maliyet tavanı ve motor yönlendirmesi (ucuz motor önce) ile korunur.
- Fiyatlar yerel ödeme gücüne göre; **[DOĞRULA]** 5–10 büro ile fiyat görüşmesi.

## 7. Satış ve pilot planı
1. **Tasarım ortakları:** 3–5 büro, her birinden 3–5 müşteri. İlk 2–3 ay ücretsiz, karşılığında haftalık geri bildirim ve gerçek (anonim) belge izni.
2. **Paralel çalışma:** eski elle süreç sürer; çıktılar karşılaştırılır; fark raporu ortak toplantıda gösterilir.
3. **Geçiş:** ancak doğruluk ve süre hedefi iki ay üst üste tutarsa elle sürece dönüş kapatılır.
4. **Referans:** memnun büro → başka bürolara tavsiye (muhasebe sektörü ağız-ağıza).
5. **Dil/yerelleştirme:** arayüz ve destek Arnavutça (Sırpça ikinci), yerel destek hattı.
6. **Eğitim:** büroya 1–2 saatlik kurulum, müşteriye 2 dakikalık uygulama içi rehber ve WhatsApp/telefon destek.

## 8. Hukuk ve sorumluluk (muhasebeci satın alırken ilk sorusu)
- Rol ayrımı: veri sorumlusu (büro/müşteri) ↔ veri işleyen (biz) **[DOĞRULA: Kosova veri koruma mevzuatı]**; veri işleme sözleşmesi şablonu.
- Sorumluluk sınırı: ürün öneri sunar, beyan sorumluluğu muhasebeci/mükellefte; sözleşme ve arayüz metinlerinde açık.
- Belge saklama süresi ve silme politikası; büro ayrılırsa **veri dışa aktarım hakkı**.
- Hizmet seviyesi (SLA): erişilebilirlik, destek yanıt süresi, yedekleme.
- Hukuki inceleme olmadan ücretli satış yapılmaz.

## 9. Ticari risk kataloğu (önlem + test/ölçüt)
| Risk | Önlem | Ölçüt / test |
|---|---|---|
| Muhasebeci benimsemez ("alışık olduğum program") | Kama stratejisi (A), mevcut programa aktarım, 1 günde kurulum | Pilotta haftalık aktif kullanım ≥ %80 |
| Müşteriler uygulamayı kullanmaz | Müşteri tarafı 2 tıkta yükleme, hatırlatma, WhatsApp ile davet, muhasebeci takip panosu | Müşteri aktivasyon oranı, ilk yükleme süresi |
| Ürün hata yapar, muhasebeci güveni kaybeder | Onaysız kayıt yok, her alan kaynak kutusuyla, güven eşiği yüksek tutulur, "yüksek güven ama yanlış" ≤%0,5 | Altın set + pilot düzeltme oranı |
| Hata → mali ceza → itibar/dava | Sorumluluk sınırı sözleşmesi, denetim izi, ön kontrol listesi, sigorta değerlendirmesi | Hukuk incelemesi |
| Dışa aktarım biçimi uyumsuz | Büronun programına göre biçim kataloğu, örnek dosya testi | Her hedef program için aktarım testi |
| ATK mevzuatı değişir | Yapılandırma paketi, mevzuat izleme, hızlı yayın hattı | Değişiklik tatbikatı |
| OCR/AI maliyeti marjı eritir | Belge başı maliyet izleme, ucuz motor önce, kota/tavan | Aylık birim ekonomisi raporu |
| Fiyat yanlış (çok yüksek/düşük) | Pilotta 3 fiyat varyantı görüşmesi | Dönüşüm + ödeme isteği |
| Tek bürodan bağımlılık/özel istek | Tasarım ortaklarının isteklerini ortak ihtiyaç süzgecinden geçir | Özellik öncelik kriteri (≥3 büro) |
| Destek yükü ürünü boğar | Uygulama içi rehber, SSS, durum sayfası, destek aracı, tek yerel destek kişisi | İlk yanıt süresi, biletler/belge |
| Müşteri verisi sızıntısı | Kiracı izolasyonu, şifreleme, yetki, denetim izi, sızıntı olay planı | Güvenlik testi, olay tatbikatı |
| Rakip (yerel ERP eklentisi veya uluslararası araç) girer | Arnavutça/Sırpça OCR kalitesi, Kosova'ya özel (ATK) uyum, muhasebeciye özel arayüz | Rakip izleme, müşteri görüşmeleri |
| Yerel ödeme/fatura altyapısı | Banka havalesi/kart seçeneği, e-fatura ile kendi satışımızın uyumu | Ödeme akışı testi |

## 10. Yol haritasına yansıma (onay sonrası ana belgeye işlenecek)
| Faz | Değişiklik |
|---|---|
| **F0 (5 hf)** | + 5–10 muhasebeci görüşmesi: kullandıkları program, aktarım biçimi, fiyat, süre; tasarım ortağı seçimi |
| **F1 → "Yakala"** | Müşteri uygulaması + OCR + inceleme kutusu + mükerrer (aynı) |
| **F2 → "Aktar"** | Hedef programlara dışa aktarım biçimleri + KDV defteri/ATK dosya çıktısı (kama ürün **yayına çıkar**, pilot başlar) |
| **F3 → "Takip"** | Takip panosu, müşteri hatırlatma, değer raporu |
| **F4 → "Defter"** | Kendi defterimiz (çekirdek muhasebe), satış/POS, banka mutabakatı |
| **F5+** | AI öneri/anomali derinleşir, bordro, doğrudan ATK, genişleme |

## 11. Açık sorular
1. Yol A (kama) mı, B (komple) mı? Önerim A.
2. Tanıdığınız muhasebeci/büro var mı (tasarım ortağı adayı)? Kaç müşterisi var, hangi programı kullanıyorlar?
3. Hedef pazar yalnız Kosova mı, Arnavutluk/Kuzey Makedonya'ya genişleme düşünülüyor mu? (mimariyi etkiler)
4. Ücretli lansman için hedef tarih ve bütçe aralığı?
