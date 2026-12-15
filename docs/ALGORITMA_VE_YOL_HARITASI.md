# Muhasebe Platformu — Algoritma, Hata Kataloğu, Yol Haritası (v0.8, kod YOK)

Hedef ülke: **Kosova** (idare: ATK/TAK — Kosova Vergi İdaresi). Para birimi: EUR.
Kapsam: Mobil (foto→OCR→fatura kaydı) + Masaüstü (tam muhasebe) + ATK'ya aktarım.
İlke: **Şüphede dur, yazma, kullanıcıya sor.** Hiçbir otomatik adım sessizce yanlış veri üretmez; beyan onaysız gönderilmez.

> v0.8: **Yol B (komple paket) seçildi**; faz sırası TEMEL_MIMARI K0–K9. v0.7: vizyon teyidi — mobil artık **iki yönlü kanal** (§0B). v0.6: yasal saklama (doğrulanmamış), müşteri içe aktarma, yılbaşı alfa kapsamı `YASAL_SAKLAMA_VE_YILBASI_MVP.md`'de. v0.5: alıcı = muhasebeci; konumlandırma, satış, fiyat, pilot, ticari riskler `URUN_VE_SATIS.md`'de; faz sırası değişikliği önerisi orada (onay bekliyor). v0.4: teknoloji seçimi, foto doğruluğu ve mükerrer algoritması ayrı belgede: `TEKNOLOJI_VE_DOGRULUK.md` (F0 kıyas testleri oraya bağlı). v0.3: ürün modeli netleşti (§0A), satış tarafı + yapay zekâ katmanı + yeni sorunlar eklendi (§3F, §3G, §4.12–4.14). v0.2 değişikliği: Türkiye varsayımları (GİB, e-Fatura, TCKN, TCMB, Tek Düzen Hesap Planı) kaldırıldı, Kosova'ya uyarlandı.
> **[DOĞRULA]** etiketi = kaynaklarda çelişki var veya bulunamadı; kod yazılmadan önce ATK/mali müşavirden teyit şart.

## 0. Kosova'ya özgü olgular (araştırma, 15.12.2026)
| Konu | Bulgu | Durum |
|---|---|---|
| KDV beyanı | Aylık; beyan+ödeme ertesi ayın **20'si**; ATK'nın **EDI** e-sistemi üzerinden | Kaynaklar tutarlı (PwC, Grant Thornton) |
| KDV oranları | %18 standart, %8 indirimli, %0 | Yaygın kaynak; yürürlük tarihli tablo tutulacak **[DOĞRULA]** |
| Elektronik alım/satım defteri | ATK, KDV alış/satış defterlerinin elektronik beyanına dair açıklama yaptı (Mart 2026) | **[DOĞRULA]** — formatı ve zorunluluğu belirler, F4'ün çekirdeği olabilir |
| Fiskal fiş | İdari Talimat MF 01/2026: fiskal cihazlar/sistemler/**SEF (Elektronik Fiskal Yazılım)**; yazılım ATK sertifikalı olmalı, fişleri ATK'ya gerçek zamanlı bildirir | Satış modülü için kritik **[DOĞRULA]** |
| B2B fatura | Tüketiciye fiskal fiş, işletmeye **vergi faturası**; zorunlu B2B e-fatura ağı bulunamadı | **[DOĞRULA]** |
| Entegrasyon | Herkese açık "e-Tax API" belgesi bulunamadı; bilinen kanal EDI. Kaynak: ATK yeni EDI sürümü (Tem 2026) fiskalizasyon talep servisi eklemiş (ikincil kaynak) | **[DOĞRULA]** — ATK teknik birimiyle yazışma |
| Kimlikler | İşletme: NUI; vergi numarası; KDV no. Kaynaklar çelişkili | Kontrol-basamağı algoritması uydurulmayacak; format/ATK doğrulaması **[DOĞRULA]** |
| Muhasebe standardı | KSRF/SKK (IFRS tabanlı) varsayımı | **[DOĞRULA]** |
| Diller | Arnavutça (öncelik), Sırpça, İngilizce (+Türkçe) | OCR ve arayüz çok dilli |

Kaynaklar: ATK İdari Talimat MF 01/2026, fiscal-requirements.com/Kosova, PwC Kosova vergi özeti, Grant Thornton Kosova dolaylı vergi rehberi, vatupdate.com (Mart 2026).

## 0A. Ürün modeli (kullanıcıyla netleşti)
**Aktörler**
- **Müşteri (işletme, örn. restoran):** telefon uygulamasıyla fatura/fiş fotoğrafı yükler. Sisteme **muhasebeciden aldığı kullanıcı kodu** ile bağlanır; muhasebe bilgisi girmez.
- **Muhasebeci / büro (asıl alıcı):** masaüstü uygulamayı kullanır; birden çok müşteriyi yönetir, kontrol eder, deftere işler, ATK'ya gönderir.
- **Sistem (sunucu):** OCR + yapay zekâ ön işleme, kontrol, eşleme, senkron.

**Akış:** Müşteri foto → OCR/AI çıkarım → **muhasebeci inceleme kutusu** (onay/düzelt/reddet) → defter kaydı → KDV defterleri/beyan taslağı → muhasebeci onayı → ATK. Satış verisi POS'tan ayrı akıştan gelir (§3F).

**Kritik kural:** AI öneri üretir, **karar muhasebecidedir**; ATK'ya gidecek hiçbir şey insan onayı olmadan çıkmaz.

**Kullanıcı kodu modeli:** kod = müşteri firmasına bağlı, tek kullanımlık eşleştirme (davet) kodu → cihaz bağlama → iptal edilebilir oturum. Kalıcı paylaşılan şifre olarak kullanılmaz (bkz. §4.14).

**Satış tarafı (araştırma):** Kosova'da satış kaydı fiskal cihaz/POS ile yapılır; iki onaylı kategori var: bağımsız fiskal yazar kasa ve fiskal yazıcılı elektronik POS. Cihaz günlük özet bildirir. Yeni **SEF** (sertifikalı yazılım) her fişi gerçek zamanlı ATK'ya bildirir; başvurular 2026'da açıldı, ilk sertifika Temmuz 2026 (ikincil kaynak) **[DOĞRULA]**. Satışı **biz fiskalize etmiyoruz**; restoranın mevcut POS'undan veri alırız (dışa aktarım dosyası → sonra API). Hangi POS'lar yaygın, ATK sertifika sicili: F0 araştırması.
**Alış/satış defteri:** KDV mükellefi aylık, KDV'siz (mükellef olmayan) üç aylık, EDI'den, **işlem satırı seviyesinde** beyan [DOĞRULA: kapsam ve dosya şeması]. Bu, fatura verisinin **satır düzeyinde eksiksiz** olmasını zorunlu kılar.
**B2B e-fatura:** zorunlu ağ yok; elektronik fatura, alıcı kabul ederse ve gelişmiş e-imza/EDI ile geçerli (KDV Kanunu md. 50) [DOĞRULA]. Kâğıt/foto fatura hâlâ ana girdi.

## 0B. Vizyon teyidi: iş bölümü mobil ↔ masaüstü (kullanıcıyla netleşti)
**Akış:** Muhasebeci restoranla anlaşır → sistemde firmayı açar → **davet kodu** verir → müşteri kodla mobil uygulamaya girer.
| Mobil (müşteri) | Masaüstü (muhasebeci) |
|---|---|
| **Gönder:** alış faturaları/fişler (foto, PDF), ekstre, sözleşme vb. | **Hesapla:** tüm muhasebe ve mevzuat hesapları (KDV, defterler, vergiler, bordro, mizan, bilanço), onay |
| **Al:** muhasebecinin **belge talepleri** ("Kasım ekstresi eksik", "şu faturanın aslı"), duyurular, hatırlatmalar, (yetkiye bağlı) özet bilgi: beyan durumu, ödenecek vergi ve tarihi | **İste:** belge talebi aç, müşteriye mesaj/hatırlatma, takip panosu |
| **Gör:** yüklediği belgelerin durumu (alındı/okunamadı/onaylandı/eksik) | **Gönder:** onayla → ATK'ya otomatik aktarım (alındı sakla) |
**Kural:** mobil yalnız **kendi firmasının** verisini görür; muhasebecinin paylaşımı **yetki ve belge bazlı**, hassas rakam (kâr, maaş) varsayılan kapalı. Hesaplama mobilde **yapılmaz** (tek doğruluk kaynağı masaüstü/sunucu çekirdeği).
**Yeni modül "Talep ve Mesaj":** talep (tür, firma, dönem, son tarih, durum) → müşteriye bildirim → müşteri belge yükler/yanıtlar → talep kapanır; zamanında gelmezse otomatik hatırlatma. Hata: bildirim gitmezse uygulama içi kutu + durum "iletilmedi"; müşteri yanlış belge yüklerse muhasebeci "uygun değil" ile yeniden ister.
**Talep/mesaj hata kataloğu:** yanlış firmaya talep (aktif firma onayı), talebin kapanmaması (zaman aşımı + yükselme), mesajda hassas veri sızması (şablon + yetki), bildirim izni kapalı (uygulama içi yedek), müşteri uygulamayı silmiş/cihaz değiştirmiş (davet kodu yeniden bağlama), mesaj geçmişinin saklama/silme politikası (bkz. saklama belgesi).

## 1. Açık kararlar
| # | Karar | Öneri |
|---|---|---|
| K1 | ATK entegrasyonu: (a) resmî EDI/ATK servisi (erişim izni gerekir), (b) ATK'nın kabul ettiği dosya formatını üretip kullanıcı yükler, (c) portal otomasyonu | **(b) ile başla, (a) için ATK'ya başvur.** (c) yapılmaz (ban/hukuk riski). |
| K2 | Satış tarafı | Fiskal fiş **kesmeyiz**; POS verisini içe alırız (dosya→API). Kendi satış faturası modülü F5; SEF sertifikasyonu yalnız iş modeli isterse |
| K3 | OCR | Bulut OCR/LLM + cihaz ön işleme; Arnavutça/Sırpça (Latin+Kiril) karakter testi şart |
| K4 | Çevrimdışı-öncelikli | Evet (yerel DB + senkron kuyruğu) |
| K5 | Teknoloji | Ortak çekirdek (örn. Flutter veya KMP/TS+Tauri), sunucu PostgreSQL + nesne depolama; F0'da karar |
| K6 | Çok firma + mali müşavir rolü | Evet |
| K7 | Hukuk | Kosova veri koruma kanunu, belge saklama süreleri, e-belge hükümleri; yerel hukuk/muhasebe danışmanı **[DOĞRULA]** |

## 2. Mimari
```
[Mobil] --foto--> [Yerel kuyruk] --HTTPS--> [Sunucu: API + Kuyruk + OCR akışı + DB + Belge deposu]
                                                |-> [Masaüstü: yerel DB + senkron]
                                                |-> [ATK bağlayıcısı (izole modül, tek yer)]
```
Doğruluk kaynağı: sunucu DB. İstemciler yerel kopya + olay günlüğü ile çalışır. Ülke kuralları (oran, hesap planı, form şemaları) **yapılandırma paketi** olarak ayrılır; kod ülkeden bağımsız kalır.

## 3. Algoritmalar (Girdi → Çıktı → Başarısızlıkta)

### A. Fatura yakalama ve OCR (mobil)
1. **Foto çek** — G: kamera/izin. Ç: ham görüntü. Hata: izin yok → ayara yönlendir, kayıt açma.
2. **Kalite kontrol** (bulanık, karanlık, kırpık) — Ç: skor. Hata: eşik altı → "tekrar çek".
3. **Ön işleme** (kenar, perspektif, döndürme, sıkıştırma) — Ç: temiz + orijinal. Hata: işlenemezse orijinali kullan, uyarı bayrağı.
4. **Yerel kaydet + SHA-256** — Ç: `durum=YEREL`. Hata: disk dolu → çekimi reddet, bildir.
5. **Mükerrer kontrol** (hash + benzerlik) — Hata: yapılamazsa devam, sunucuda tekrar.
6. **Yükleme kuyruğu** (idempotency anahtarı = belge kimliği) — Ç: `YUKLENDI`. Hata: ağ yok → kuyrukta bekle, üstel geri çekilme; belge silinmez.
7. **OCR / alan çıkarımı** (sunucu; dil algılama sq/sr/en) — Ç: alan→değer + **alan başı güven**. Hata: servis/limit → `OCR_BEKLIYOR`, tekrar; kalıcı hata → elle giriş.
8. **Doğrulama** (bkz. B) → `GECERLI | UYARILI | HATALI`.
9. **Kullanıcı onayı** — onaysız fatura deftere **işlenmez**; terk → `TASLAK`.
10. **Belge saklama** — orijinal değişmez, şifreli, sürümlü.

### B. Doğrulama ve alan eşleme
Alanlar: satıcı unvanı, NUI/vergi/KDV no, fatura no, tarih, kalemler, KDV oranı/tutarı, matrah, toplam, ödeme şekli, (varsa) fiskal fiş/QR bilgisi.
1. Kimlik no: biçim (uzunluk/karakter) kontrolü; resmî doğrulama kanalı belli olunca eklenir **[DOĞRULA]**. Hata → `UYARILI`.
2. Tarih geçerli, gelecekte değil, dönem kilitli değil.
3. Aritmetik: Σkalem + KDV = toplam (tamsayı cent). Uyuşmazlık → `UYARILI`; sessiz düzeltme yok.
4. KDV oranı yürürlük tablosunda (tarihli). Bilinmeyen → uyarı.
5. Cari eşleme: no ile bul; yoksa yeni cari **önerisi**.
6. Hesap/kategori önerisi; her zaman değiştirilebilir.
7. Mükerrer: (satıcı no + fatura no + tarih + toplam) benzersiz.
8. KDV indirilebilirlik bayrağı (geçerli vergi faturası mı, işletme amaçlı mı) — belirsizse "indirilemez" varsay, kullanıcıya sor.

### C. Senkron
Olay (kimlik, cihaz, sürüm) → gönder/çek → çakışmada finansal alanlarda **kullanıcı ekranı** (son yazan kazanır yok) → hata: kuyrukta kal, idempotent tekrar.

### D. Muhasebe çekirdeği
- Çift taraflı; Σborç=Σalacak değilse **reddet**. Silme yok, ters kayıt var. Kesintisiz fiş no. Dönem kapama.
- Hesap planı: Kosova'da geçerli plan/standart yapılandırma paketi olarak **[DOĞRULA]**.
- Modüller: cari, stok, kasa/banka (ekstre içe aktarma), alış/satış faturası, KDV defterleri ve beyan taslağı, mizan, bilanço, gelir tablosu; sonra bordro (pension/gelir vergisi oranları paketle **[DOĞRULA]**), duran varlık.
- Para: **tamsayı cent**, EUR ana para; yabancı para varsa tarihli kur tablosu (kaynak seçilecek).

### E. ATK aktarımı
1. **Hazırlama**: onaylı kayıtlardan KDV beyanı + elektronik alış/satış defteri taslağı. Eksik alan → listele, gönderme.
2. **Ön doğrulama**: ATK şeması/format kuralları (belge elde edilince) **[DOĞRULA]**. Hata → gönderilmez.
3. **Onay**: mükellef/mali müşavir özet + fark raporu; onaysız gönderim yok.
4. **Gönderim** (F4a: dosya üret → kullanıcı yükler; F4b: yetkilendirilmişse EDI bağlayıcısı). Kimlik bilgileri kasada. Zaman aşımı → "bilinmiyor", önce durum sorgula, körlemesine tekrar yok.
5. **Alındı** (referans, zaman damgası, yanıt) saklanır.
6. Red → `GONDERILEMEDI` + neden; düzeltme yeni sürüm. Gönderilmiş kayıt değişmez; düzeltme = düzeltme beyanı.
7. **Beyan takvimi**: ayın 20'si, hafta sonu/resmî tatil kuralı yapılandırmada, hatırlatma 7/3/1 gün.

### F. Satış verisi içe alma (POS → muhasebe)
1. **Kaynak seç** (POS dışa aktarım dosyası / API / günlük Z-raporu). Hata: format tanınmazsa reddet, örnek göster.
2. **Ayrıştır + doğrula** (tarih, KDV oranı kırılımı, toplam, iptal/iade). Hata: eksik gün/boşluk → "veri boşluğu" uyarısı (sessiz geçilmez).
3. **Mutabakat**: POS toplamı ↔ banka/kasa tahsilatı ↔ KDV matrahı. Fark → muhasebeciye iş kalemi.
4. **Kayıt taslağı** (günlük satış fişi, KDV ayrımı, ödeme türü kırılımı: nakit/kart). Onaylı değilse deftere gitmez.
5. **Mükerrer**: aynı Z-raporu/gün ikinci kez → engel. 6. Satış defteri satırları ATK formatına eşlenir.

### G. Yapay zekâ / ML katmanı
Görevler: (1) alan çıkarımı, (2) hesap/kategori önerisi, (3) KDV indirilebilirlik önerisi, (4) anomali/hata uyarısı (mükerrer, aykırı tutar, eksik fatura, tutarsız KDV), (5) beyan öncesi kontrol listesi.
1. **Girdi**: belge + müşteri geçmişi. **Çıktı**: öneri + güven + **gerekçe/kaynak alan**. Hata: model/servis yoksa kural tabanlı yedek veya elle akış.
2. **Eşikler**: yüksek güven + düşük tutar → "hızlı onay" listesi; diğerleri tam inceleme. **Hiçbir güven seviyesinde otomatik gönderim yok.**
3. **Geri bildirim döngüsü**: muhasebeci düzeltmesi etiketli veri olur; müşteri bazlı öğrenme **izole** (bir müşterinin verisi diğerine sızmaz).
4. **Sürümleme**: model/prompt sürümü her kayıtta saklanır; sürüm değişince altın veri setinde regresyon, düşüş varsa yayın durur.
5. **Maliyet/limit/gizlilik**: istek başı ve aylık tavan; yurt dışına veri gönderimi ve saklama politikası belgelenir (müşteri onayı) [DOĞRULA: veri koruma].

## 4. Hata kataloğu (önlem + test)

### 4.1 Veri
| Hata | Önlem | Test |
|---|---|---|
| OCR yanlış okur (0/O, 1/7, ë/e, ç/c, ş/š, Kiril) | Alan güveni, aritmetik çapraz kontrol, zorunlu onay, dil-bazlı model | Sq/Sr Latin+Kiril altın veri seti |
| Bozuk görüntü, PDF/foto karışık | Format denetimi | Her format örneği |
| Mükerrer fatura | Hash + iş anahtarı | Aynı foto iki kez / iki cihaz |
| Yanlış cari/kategori | Öneri, otomatik kayıt yok | Benzer unvanlı iki cari |
| Veri bozulması/kayıp | Şifreli yedek, bütünlük hash, geri yükleme tatbikatı | Yedekten geri dönüş |
| Kişisel veri sızıntısı | Şifreleme, log maskeleme, rol yetkisi | Log taraması, yetkisiz erişim |
| Yanlış KDV indirimi (geçersiz fatura) | Bayrak + belirsizse indirilemez | Fişli/faturasız ayrımı |

### 4.2 Ağ
| Bağlantı yok/kopar | Çevrimdışı kuyruk, devam eden yükleme, idempotent | Uçak modu, ortada kes |
| Belirsiz zaman aşımı | Önce durum sorgula | Geciken sahte sunucu |
| ATK/EDI kapalı (20'sine yakın yoğunluk) | Dayanıklı kuyruk, erken gönderim uyarısı, "beklemede" | Servis-kapalı simülasyonu |

### 4.3 Limit / ban
| OCR kota/429 | Hız sınırlayıcı, üstel geri çekilme + jitter, kota panosu | 429 simülasyonu |
| ATK engelleme | Yalnız resmî kanal, scraping yok, makul hız | Hız limiti testi |
| Maliyet patlaması | Aylık bütçe tavanı | Tavan aşımı |
| Mağaza ret | Politika/gizlilik listesi | Yayın öncesi liste |

### 4.4 Saat
| Cihaz saati yanlış | Zaman damgası sunucudan; sapmada uyar | Saat kaydır |
| Saat dilimi/DST | UTC sakla, Europe/Belgrade (Kosova) göster | DST sınırları |
| Kapalı dönem | Dönem kilidi sunucuda | Kapalı döneme yaz |
| 20'sini kaçırma | Takvim + tatil kuralı + hatırlatma | Tarih tablosu testi |

### 4.5 Ayar
| Yanlış KDV/oran tablosu | Tarihli, sürümlü paket | Geçmiş tarihli fatura |
| Eksik firma/hesap planı | Kurulum sihirbazı, eksikse engel | Boş firma |
| Test/canlı karışması | Ortam etiketi, ayrı anahtar, canlıda ek onay | Yapılandırma doğrulama |
| Bozuk ayar dosyası | Şema doğrulama, güvenli varsayılan | Bozuk dosya |
| Yanlış ülke paketi | Firma ülkesi kilitli, paket sürümü kayıtlı | Paket değiştirme denemesi |

### 4.6 Sırlar
| ATK/EDI kimlik bilgisi sızar | Secret manager, cihazda keystore; repoda asla | CI'da secret scan |
| Parola/oturum çalınması | argon2, MFA, kısa token, cihaz iptali | Token iptal testi |
| Loglarda sır | Maskeleme | Log taraması |
| Anahtar rotasyonu | Çift anahtar geçişi | Tatbikat |

### 4.7 Yeniden başlatma
| Yükleme/kayıt ortasında kapanma | Atomik yerel DB, kalıcı kuyruk, açılışta kurtarma | İşlem ortasında kill |
| Yarım fiş | Transaction + borç=alacak transaction içinde | Zorla kes |
| Sunucu restart | Durumsuz API, idempotent işler | Chaos restart |
| Yarım senkron | Olay günlüğü, devam | Ortada kes |

### 4.8 Eşzamanlılık
| İki kişi aynı kaydı düzenler | İyimser kilit, çakışma ekranı | Paralel düzenleme |
| Mobil+masaüstü aynı faturayı ekler | Benzersiz iş anahtarı | Eşzamanlı yükleme |
| Fiş no çakışması | Atomik numaratör | 100 paralel fiş |
| Çift gönderim | Idempotency + durum makinesi | Çift tıklama |

### 4.9 Sayısal
| Cent yuvarlama farkı | Tamsayı cent, tek belgeli yuvarlama kuralı | Property testleri |
| Ondalık ayraç (1.234,56 / 1,234.56) | Yerel ayarlı ayrıştırıcı, belirsizse sor | Karışık biçimler |
| Yabancı para farkı | Tarihli kur, kur farkı | Çok para birimi |
| Taşma/negatif/sıfır | Sınır doğrulama | Sınır değer |

### 4.10 Test–canlı farkı
| Test verisi canlı ATK'ya gider | Ayrı ortam, canlıda "ONAYLIYORUM" | Ortam bayrağı testi |
| Gerçek faturalar test setinden farklı | Gerçek anonim örnekle aylık ölçüm | Doğruluk raporu |
| ATK test ≠ canlı | Sözleşme testleri, ilk canlı gönderim gözetimli | Pilot müşteri |
| Yeni sürüm riski | Gölge mod: gönderme, hesapla-karşılaştır | Gölge rapor |
| ATK format/talimat değişir (ör. MF 01/2026 gibi) | Mevzuat izleme görevi, paket sürümleme | Değişiklik tatbikatı |

### 4.11 Kullanıcı hatası
| Yanlış firma/fatura | Aktif firma her ekranda, gönderim öncesi özet | Kullanılabilirlik testi |
| Yanlışlıkla silme | Silme yok, ters kayıt | Silme denemesi |
| Onaysız veriyle beyan | Kontrol listesi (açık taslak/uyarılı fatura sayısı) | Uyarıyla gönderim engeli |
| Yetkisiz işlem | Rol matrisi, denetim izi | Yetki testi |
| Sorumluluk | "Karar kullanıcıdadır", kural kaynakları görünür | Hukuk incelemesi |

### 4.12 Yapay zekâ / ML
| Hata | Önlem | Test |
|---|---|---|
| Halüsinasyon (olmayan alan/tutar uydurma) | Çıktı yalnız görüntüdeki metne dayanmalı; her alan kaynak bölgeye bağlı; bağlanamayan alan boş | Boş/bozuk görüntü → boş çıktı |
| Aşırı güven | Kalibrasyon ölçümü, eşik ayarı, kritik alanlar (tutar, KDV, no) her zaman gösterilir | Güven-doğruluk grafiği |
| Prompt enjeksiyonu (faturada gizli talimat metni) | Belge içeriği **veri** sayılır, talimat değil; araç yetkisi sıfır; çıktı şema ile kısıtlı | Zararlı metinli sahte fatura |
| Model sapması / sağlayıcı değişimi | Sürüm sabitleme, altın set regresyonu, geri dönüş | Sürüm değişimi testi |
| Müşteriler arası veri sızıntısı | Müşteri bazlı izolasyon, paylaşımlı eğitimde anonimleştirme/onay | Çapraz müşteri sorgu testi |
| Otomasyon körlüğü (muhasebeci körlemesine onaylar) | Rastgele örnekleme denetimi, "neden önerildi" gösterimi, toplu onay sınırı | Denetim örnek raporu |
| Maliyet/kota | Tavan, kuyruk, ucuz yedek yol | 429 / tavan testi |

### 4.13 Satış (POS) ve mutabakat
| Hata | Önlem | Test |
|---|---|---|
| POS formatı değişir/çeşitlidir | Bağlayıcı başına şema doğrulama, sürümleme | Her POS örneği |
| Eksik gün / Z-raporu yok | Boşluk dedektörü, uyarı | Bir gün sil |
| POS ↔ banka farkı | Mutabakat iş kalemi | Kasıtlı fark |
| İade/iptal yanlış işlenir | İşaretli satır, ters kayıt | İade senaryosu |
| Nakit satış gizleme şüphesi | Muhasebeci panosunda aykırı oran uyarısı (karar yine insanda) | Aykırı veri seti |

### 4.14 Çok kiracı, kullanıcı kodu, süreç
| Hata | Önlem | Test |
|---|---|---|
| Kod paylaşılır/tahmin edilir | Tek kullanımlık, süreli, yüksek entropili davet kodu; cihaz bağlama; muhasebeci iptal edebilir; deneme sınırı | Brute-force, süre aşımı |
| Müşteri başka firmanın verisini görür | Satır-düzeyi kiracı izolasyonu (her sorguda firma kimliği) | Çapraz kiracı sızıntı testi |
| Müşteri yanlış belge yükler / kişisel belge | Tür seçimi, "bu fatura değil" bayrağı, muhasebeci reddi | Fatura-dışı foto |
| Müşteri yükler, muhasebeci görmez (kutu şişer) | Durum görünürlüğü, SLA/hatırlatma, öncelik | Yoğun yükleme |
| Müşteri belge eksik bırakır (fatura yok) | Banka hareketiyle "faturasız ödeme" listesi, müşteriye hatırlatma | Hareket var / fatura yok |
| Muhasebeci–müşteri sorumluluk karışıklığı | Rol matrisi, denetim izi, her kayıtta "kim yükledi / kim onayladı" | Yetki testi |
| Büro değişimi / müşteri ayrılması | Veri dışa aktarma, erişim devri, saklama | Devir senaryosu |
| Müşteri fotoğrafı yetersiz, tekrar iletişim | Uygulamada anlık kalite uyarısı (A.2) | Kötü ışık testi |

## 5. Test stratejisi
Birim + property (para) + sözleşme (ATK/EDI) + uçtan uca (foto→kayıt→beyan taslağı) + kaos + güvenlik taraması. OCR için sabit altın veri seti; eşik altı regresyonda yayın durur. Her değişiklikte bu belge ve testler birlikte güncellenir.

## 6. Yol haritası
| Faz | İçerik | Çıkış ölçütü |
|---|---|---|
| **F0 (4–5 hf)** Keşif | **Kıyas testleri (OCR bake-off, mobil tarayıcı, masaüstü+senkron, ortak çekirdek denemesi, QR/fiskal fiş örnekleri; bkz. TEKNOLOJI_VE_DOGRULUK.md)**; 3–5 muhasebe bürosu + 5 restoranla görüşme (mevcut süreç, hangi program, hangi POS); ATK/EDI görüşmesi; alış/satış defteri formatı; MF 01/2026; K1–K7; 50–200 gerçek fatura; **[DOĞRULA] kapatma** | Süreç haritası + onaylı kararlar + veri seti |
| **F1 (6–8 hf)** Yakalama | Mobil: davet kodu, foto, kalite, kuyruk, durum takibi. Sunucu: OCR (sq/sr/en), doğrulama. Masaüstü: **inceleme kutusu** | Kritik alan doğruluğu hedefi (≈%95), uçtan uca foto→inceleme |
| **F2 (8–10 hf)** Çekirdek muhasebe | Çok müşterili büro paneli, senkron, cari, fişler, alış faturası, KDV defterleri, mizan | Borç=alacak %100, kiracı izolasyon testleri |
| **F3 (6–8 hf)** Satış ve banka | POS içe alma (öncelikli 1–2 POS), banka ekstresi, mutabakat, faturasız ödeme listesi | Pilot restoranda satış/KDV mutabakatı |
| **F4a (4–6 hf)** AI katmanı | Hesap/KDV önerisi, anomali uyarıları, geri bildirim döngüsü, beyan öncesi kontrol | Önerilerde kabul oranı + hata yakalama ölçümü |
| **F4b (4–6 hf)** ATK dosya çıktısı | KDV beyanı + alış/satış defteri dosyası, takvim/hatırlatma | Muhasebeci kabulü |
| **F4c (8 hf)** ATK doğrudan | EDI bağlayıcısı (erişim alınırsa), durum takibi | Gözetimli pilot |
| **F5** Genişleme | Bilanço/gelir tablosu, bordro, duran varlık, stok, satış faturası, (isteğe bağlı) SEF | Pilot geri bildirimi |
| **F6** Sertleştirme | Güvenlik testi, DR, veri koruma, mağaza yayını | Denetim raporu |

**Pilot stratejisi:** 1 muhasebe bürosu + onun 3–5 müşterisiyle; ilk aylar **paralel çalışma** (eski elle süreç sürer, çıktılar karşılaştırılır), sonra geçiş.

## 7. Başlıca riskler
1. Muhasebecinin benimsemesi: güven + iş akışına uyum. Eski programdan veri geçişi/uyum.
2. ATK'nın aktarım kanalı ve erişim izni (F4b'yi belirler) — F0'da netleşmeli.
3. Sık mevzuat değişimi (2025–2026'da fiskal sistem talimatları yenilendi).
4. OCR/AI doğruluğu ve aşırı güven: Arnavutça/Sırpça karakter ve Kiril.
5. Kapsam büyüklüğü — fazlama şart; küçük pazar, çok dil.
