# Muhasebe Platformu — Algoritma, Hata Kataloğu, Yol Haritası (v0.1, kod YOK)

Kapsam: Mobil (foto→OCR→fatura kaydı) + Masaüstü (tam muhasebe) + Devlet sistemi (GİB) aktarımı. Hedef ülke: Türkiye.
İlke: **Şüphede dur, yazma, kullanıcıya sor.** Hiçbir otomatik adım sessizce yanlış veri üretmez, hiçbir beyan onaysız gönderilmez.

## 0. Önce verilecek kararlar (açık sorular)
| # | Karar | Öneri |
|---|---|---|
| K1 | Devlet entegrasyonu nasıl? GİB'in doğrudan API'si yok; seçenekler: (a) özel entegratör API'si (Foriba/Logo/Paraşüt/Uyumsoft vb.), (b) kendimiz özel entegratör oluruz (lisans+denetim, ağır), (c) portal otomasyonu (captcha/e-Devlet/ToS riski, kırılgan) | **(a)** + yedek: GİB'in kabul ettiği dosya formatını (UBL-TR XML, beyanname dosyası) üretip kullanıcı yükler. (c) yapılmaz. |
| K2 | OCR | Bulutta ücretli OCR/LLM (Azure Document Intelligence benzeri) + cihazda ön işleme. Yedek: cihaz-içi OCR. |
| K3 | Çevrimdışı-öncelikli mi? | Evet: telefon ve masaüstü yerel DB, senkron kuyruğu. |
| K4 | Teknoloji | Mobil+masaüstü ortak çekirdek (ör. Flutter veya Kotlin Multiplatform/TS+Tauri), sunucu: PostgreSQL + nesne depolama. Karar MVP öncesi. |
| K5 | Çok kullanıcı/çok firma, mali müşavir erişimi | Evet, rol bazlı. |
| K6 | Hukuk | KVKK, VUK saklama (5/10 yıl), e-belge mevzuatı, mali müşavir sorumluluğu. Hukuki danışman şart. |

## 1. Mimari (üst düzey)
```
[Mobil] --foto--> [Yerel kuyruk] --HTTPS--> [Sunucu: API + Kuyruk + OCR iş akışı + DB + Belge deposu]
                                                |-> [Masaüstü: yerel DB + senkron]
                                                |-> [Entegratör/GİB bağlayıcıları (izole modül)]
```
Tek doğruluk kaynağı: sunucu DB. İstemciler yerel kopya + değişiklik günlüğü (event log) ile çalışır.

## 2. Algoritmalar (her adım: Girdi → Çıktı → Başarısızlıkta)

### A. Fatura yakalama ve OCR (mobil)
1. **Fotoğraf çek** — G: kamera, izin. Ç: ham görüntü. Hata: izin yok → ayara yönlendir, kayıt yaratma.
2. **Kalite kontrol** (bulanık, karanlık, kırpık, çok küçük) — G: görüntü. Ç: skor. Hata: eşik altı → "tekrar çek" (kaydetme).
3. **Ön işleme** (kenar bulma, perspektif düzeltme, döndürme, sıkıştırma) — Ç: temiz görüntü + orijinal. Hata: işlenemezse orijinali kullan, uyarı bayrağı.
4. **Yerel kaydet + hash (SHA-256)** — Ç: belge kaydı `durum=YEREL`. Hata: disk dolu → kullanıcıya bildir, çekimi reddet (veri kaybı yok).
5. **Mükerrer kontrol (hash + yaklaşık benzerlik)** — Ç: aynı hash varsa uyar. Hata: kontrol yapılamazsa devam et, sunucuda tekrar kontrol.
6. **Yükleme kuyruğu** (idempotency anahtarı = belge kimliği) — G: görüntü. Ç: `durum=YUKLENDI`. Hata: ağ yok → kuyrukta bekle, üstel geri çekilmeyle tekrar; belge asla silinmez.
7. **OCR / alan çıkarımı** (sunucu) — Ç: alan→değer + **alan başına güven skoru**. Hata: servis hatası/limit → `OCR_BEKLIYOR`, sonra tekrar; kalıcı hata → elle giriş formu.
8. **Doğrulama kuralları** (bkz. B). Ç: `GECERLI | UYARILI | HATALI`.
9. **Kullanıcı onayı** — Düşük güvenli/uyarılı alanlar vurgulanır; onaysız fatura deftere **işlenmez**. Hata: terk edilirse `TASLAK` kalır.
10. **Belge saklama** — Orijinal görüntü değişmez (WORM mantığı), şifreli, sürümlü.

### B. Fatura doğrulama ve alan eşleme
Alanlar: satıcı unvanı, VKN/TCKN, fatura no, tarih, kalemler, KDV oranı/tutarı, matrah, toplam, para birimi, ödeme şekli, ETTN (e-fatura ise).
1. VKN (10 hane) / TCKN (11 hane) algoritma kontrolü. Hata → `HATALI`.
2. Tarih: geçerli, gelecekte değil, dönem kilitli değil. 
3. Aritmetik: Σkalem + KDV = toplam (kuruş toleransı, tamsayı kuruş). Uyuşmazlık → `UYARILI`, sessiz düzeltme **yok**.
4. KDV oranı ∈ {0,1,8,10,20…yürürlükteki tablo, tarihe bağlı}. Bilinmeyen → uyarı.
5. Cari eşleme: VKN ile bul; yoksa yeni cari **önerisi** (onaya bağlı).
6. Hesap/gider kategorisi önerisi (kural + geçmiş); her zaman değiştirilebilir, öneri ≠ karar.
7. Mükerrer: (VKN + fatura no + tarih + toplam) benzersiz anahtarı.

### C. Senkronizasyon (mobil ↔ sunucu ↔ masaüstü)
1. Her değişiklik = olay (kimlik, cihaz, saat, sürüm). 2. Gönder/çek, sürüm vektörü ile. 3. Çakışmada: aynı alanda → **kullanıcıya çakışma ekranı** (son yazan kazanır YOK finansal alanlarda). 4. Başarısızlık: olay kuyrukta kalır, tekrar idempotent. Ç: iki taraf aynı duruma yakınsar.

### D. Muhasebe çekirdeği
- Çift taraflı kayıt zorunlu: Σborç = Σalacak değilse kayıt **reddedilir**.
- Tek Düzen Hesap Planı; fiş numarası kesintisiz ve sıralı; **silme yok, ters kayıt var**; dönem kapatma.
- Modüller: cari, stok, kasa/banka (ekstre içe aktarma + eşleştirme), fatura (alış/satış), çek/senet, personel/bordro (sonraki faz), duran varlık/amortisman, KDV hesabı, mizan, bilanço, gelir tablosu.
- Para: **tamsayı kuruş** (ondalık/float yok), kur tablosu (TCMB) tarihli.

### E. Devlet (GİB) aktarımı
1. **Veri hazırlama**: onaylı kayıtlardan beyan/e-belge taslağı üret. Hata: eksik alan → listele, gönderme.
2. **Ön doğrulama** (şema XSD, iş kuralları). Hata → gönderilmez.
3. **Mali müşavir/mükellef onayı** (ekranda özet, fark raporu). Onaysız gönderim yok.
4. **Gönderim** (entegratör API'si; kimlik bilgisi kasada). Anahtar: idempotency kimliği. Hata: zaman aşımı → sonuç **bilinmiyor** durumu; körlemesine tekrar yok, önce durum sorgula.
5. **Sonuç/alındı bilgisi** sakla (ETTN, referans no, zaman damgası, yanıt XML).
6. Red/hata → kayıt `GONDERILEMEDI`, neden gösterilir, düzeltme sonrası yeni sürüm.
7. Gönderilmiş kayıt değiştirilemez; düzeltme = iptal/düzeltme belgesi.

## 3. Hata kataloğu (önlem + test)

### 3.1 Veri
| Hata | Önlem | Test |
|---|---|---|
| OCR yanlış okur (0/O, 1/7, virgül/nokta) | Alan güven skoru, aritmetik çapraz kontrol, zorunlu kullanıcı onayı | Bilinen 200 fatura veri seti, alan doğruluğu eşiği; kasıtlı bozuk görüntüler |
| Eksik/bozuk görüntü, PDF/XML karışık gelir | Format denetimi, e-fatura XML varsa OCR yerine XML ayrıştır | Her format için örnek |
| Mükerrer fatura | Hash + iş anahtarı | Aynı fotoyu iki kez / iki cihazdan yükle |
| Yanlış cari/kategori eşleşmesi | Öneri, otomatik kayıt yok, düşük güvende sor | Benzer unvanlı iki cari |
| Veri bozulması/kayıp | Şifreli yedek, bütünlük hash'i, geri yükleme tatbikatı | Yedekten geri dönüş testi |
| Kişisel veri sızıntısı (KVKK) | Şifreleme (saklarken+iletirken), loglarda maskeleme, rol yetkisi | Log taraması testi, yetkisiz erişim denemesi |

### 3.2 Ağ
| Hata | Önlem | Test |
|---|---|---|
| Bağlantı yok/kopar | Çevrimdışı kuyruk, kısmi yükleme devam, idempotent istek | Uçak modu, yükleme ortasında kes |
| Zaman aşımı sonucu belirsiz | Gönderimde önce durum sorgula, tekrar etme | Sahte sunucu: yanıtı geciktir |
| Entegratör/GİB servisi kapalı | Dayanıklı kuyruk, "beklemede" durumu, kullanıcıya bilgi | Servis kapalı simülasyonu |

### 3.3 Limit / ban
| Hata | Önlem | Test |
|---|---|---|
| OCR/API kota aşımı, 429 | Hız sınırlayıcı, üstel geri çekilme + jitter, kuyruk, kota panosu/alarm | 429 simülasyonu |
| Entegratör/GİB'den engellenme | Resmî API dışına çıkma yok (scraping yok), makul istek hızı | Hız limiti birim testi |
| Maliyet patlaması | Aylık bütçe tavanı, aşınca durdur-bildir | Tavan aşım testi |
| Mağaza (App Store/Play) ret | Politika kontrol listesi, gizlilik metinleri | Yayın öncesi liste |

### 3.4 Saat / zaman
| Hata | Önlem | Test |
|---|---|---|
| Cihaz saati yanlış | Zaman damgası sunucudan, cihaz saati yalnız bilgi; büyük sapmada uyar | Saati 1 gün/1 yıl kaydır |
| Saat dilimi/yaz saati | Hep UTC sakla, Europe/Istanbul göster | DST sınır testleri |
| Dönem/ay sonu sınırı, kapalı dönem | Dönem kilidi sunucuda zorunlu | Kapalı döneme kayıt dene |
| Beyan son tarihi kaçar | Takvim + hatırlatma + bayram/tatil kuralı | Tarih tablosu testi |

### 3.5 Ayar / yapılandırma
| Hata | Önlem | Test |
|---|---|---|
| Yanlış KDV/vergi tablosu | Tarihli, sürümlü oran tablosu, merkezi güncelleme | Geçmiş tarihli fatura |
| Hesap planı/firma ayarı eksik | İlk kurulum sihirbazı, eksikse işlem engeli | Boş firma ile akış |
| Test/canlı ortam karışması | Ortam adı ekranda, ayrı anahtar ve hesaplar, canlı gönderimde ek onay | Yapılandırma doğrulama testi |
| Bozuk ayar dosyası | Şema doğrulama, açılışta güvenli varsayılan, başlamayı reddet | Bozuk dosya |

### 3.6 Sırlar
| Hata | Önlem | Test |
|---|---|---|
| Entegratör/mali mühür anahtarı sızar | Sunucu kasası (secret manager), cihazda keystore/Keychain, repoda **asla** | Gizli tarayıcı (secret scan) CI'da |
| Kullanıcı şifresi/oturum çalınması | Parola hash (argon2), MFA, kısa ömürlü token, cihaz iptali | Token süresi/iptal testi |
| Loglarda sır | Maskeleme filtresi | Log çıktı taraması |
| Anahtar döndürme | Rotasyon prosedürü, çift anahtar geçişi | Rotasyon tatbikatı |

### 3.7 Yeniden başlatma / çökme
| Hata | Önlem | Test |
|---|---|---|
| Uygulama yükleme/kayıt sırasında kapanır | Yerel DB işlemleri atomik, kuyruk kalıcı, açılışta kurtarma | İşlem ortasında kill |
| Fiş yarım yazılır | Veritabanı transaction, borç=alacak kontrolü transaction içinde | Zorla kes |
| Sunucu yeniden başlar | Durumsuz API, kuyruk kalıcı, işler idempotent | Rastgele restart (chaos) |
| Senkron yarım kalır | Olay günlüğü, kaldığı yerden devam | Ortada kes |

### 3.8 Eşzamanlılık
| Hata | Önlem | Test |
|---|---|---|
| İki kişi aynı kaydı düzenler | Sürüm numarası (iyimser kilit), çakışma ekranı | Paralel düzenleme |
| Mobil+masaüstü aynı faturayı ekler | İş anahtarı benzersiz kısıt | Eşzamanlı yükleme |
| Fiş numarası çakışması | Sunucuda atomik numaratör | 100 paralel fiş |
| Çift gönderim (GİB) | Idempotency anahtarı + durum makinesi | Çift tıklama / tekrar istek |

### 3.9 Sayısal
| Hata | Önlem | Test |
|---|---|---|
| Kuruş yuvarlama farkı | Tamsayı kuruş, tek yuvarlama kuralı (satır/toplam, belgeli) | Özellik tabanlı (property) testler |
| Ondalık ayraç (1.234,56 vs 1,234.56) | Yerel ayarlı ayrıştırıcı + belirsizse sor | Karışık biçim örnekleri |
| Döviz kuru/çevrim farkı | Tarihli kur, kur farkı hesabı | Çok para birimli senaryo |
| Taşma/negatif/sıfır | Sınır doğrulaması | Sınır değer testleri |

### 3.10 Test–canlı farkı
| Hata | Önlem | Test |
|---|---|---|
| Test verisi gerçek GİB'de | Test ortamı ayrı, canlıda "ONAYLIYORUM" adımı | Ortam bayrağı testi |
| Gerçek faturalar test setinden farklı | Gerçek (anonimleştirilmiş) örnekle düzenli ölçüm, farklı düzen/yazı tipi çeşitliliği | Aylık doğruluk raporu |
| Entegratör test API'si ≠ canlı davranış | Sözleşme (contract) testleri, ilk canlı gönderim kullanıcı gözetiminde | Pilot müşteri |
| Gölge mod | Yeni sürüm önce "göndermeden hesapla", çıktı karşılaştır | Gölge çalışma raporu |

### 3.11 Kullanıcı hatası
| Hata | Önlem | Test |
|---|---|---|
| Yanlış fatura/yanlış firma seçimi | Aktif firma her ekranda görünür, gönderim öncesi özet | Kullanılabilirlik testi |
| Yanlışlıkla silme | Silme yok; iptal/ters kayıt, geri alma penceresi | Silme denemesi |
| Onaysız veri ile beyan | Beyan öncesi kontrol listesi (açık taslak, uyarılı fatura sayısı) | Açık uyarıyla gönderim engeli |
| Yetkisiz işlem | Rol/yetki matrisi, denetim izi (kim-ne-ne zaman) | Yetki matrisi testi |
| Mali müşavirsiz sorumluluk | Metinlerde "karar kullanıcıdadır", sürüm/kural kaynakları gösterilir | Hukuk incelemesi |

## 4. Kalite ve test stratejisi
- Birim + özellik tabanlı (para/yuvarlama) + sözleşme (entegratör) + uçtan uca (foto→kayıt→beyan taslağı) + kaos (ağ/restart) + güvenlik taraması.
- OCR için sabit **altın veri seti**; her model/sürüm değişiminde regresyon raporu; eşik altına düşerse yayın durur.
- Her değişiklikte bu belge ve ilgili testler birlikte güncellenir (PR kontrol listesi).

## 5. Yol haritası
| Faz | İçerik | Çıkış ölçütü |
|---|---|---|
| **F0 (2–3 hf)** Keşif | K1–K6 kararları, mevzuat/entegratör seçimi, 50–200 gerçek fatura örneği, bu belgenin onayı | Onaylı kararlar + veri seti |
| **F1 (6–8 hf)** MVP-1: Yakalama | Mobil foto, kalite kontrol, yükleme kuyruğu, OCR, doğrulama, onay ekranı, belge deposu, giriş/yetki | Altın sette alan doğruluğu hedefi (ör. ≥%95 kritik alanda) |
| **F2 (8–10 hf)** MVP-2: Masaüstü + çekirdek | Senkron, cari, hesap planı, fişler, alış/satış faturası, KDV hesabı, mizan | Borç=alacak %100, senkron çakışma testleri geçer |
| **F3 (8 hf)** Banka/kasa, stok, raporlar | Ekstre içe aktarma + eşleştirme, bilanço, gelir tablosu, dönem kapama | Pilot mali müşavir mizan mutabakatı |
| **F4 (8–12 hf)** Devlet entegrasyonu | Entegratör bağlayıcısı, e-Fatura/e-Arşiv gelen-giden, KDV beyanı **taslak üretimi**, onay+gönderim, durum takibi | Test ortamında uçtan uca; pilot canlı gözetimli |
| **F5** Genişleme | Bordro/SGK, Muhtasar, e-Defter, çek/senet, duran varlık, çoklu kullanıcı/müşavir portalı | Pilot geri bildirimi |
| **F6** Sertleştirme | Güvenlik testi, yedek/DR tatbikatı, KVKK, mağaza yayını | Denetim raporu |

Her fazın sonunda: hata kataloğu gözden geçirilir, yeni riskler eklenir.

## 6. En büyük riskler (sıralı)
1. GİB entegrasyon yolu (K1) — tüm F4'ü belirler, erken netleşmeli.
2. Hukuki sorumluluk ve mevzuat değişkenliği (oranlar, formlar).
3. OCR doğruluğu ve kullanıcı güveni.
4. Kapsamın büyüklüğü — "tüm muhasebe" tek seferde yapılmaz; fazlama şart.
