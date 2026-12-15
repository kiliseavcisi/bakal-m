# Muhasebe Platformu — Algoritma, Hata Kataloğu, Yol Haritası (v0.2, kod YOK)

Hedef ülke: **Kosova** (idare: ATK/TAK — Kosova Vergi İdaresi). Para birimi: EUR.
Kapsam: Mobil (foto→OCR→fatura kaydı) + Masaüstü (tam muhasebe) + ATK'ya aktarım.
İlke: **Şüphede dur, yazma, kullanıcıya sor.** Hiçbir otomatik adım sessizce yanlış veri üretmez; beyan onaysız gönderilmez.

> v0.2 değişikliği: Türkiye varsayımları (GİB, e-Fatura, TCKN, TCMB, Tek Düzen Hesap Planı) kaldırıldı, Kosova'ya uyarlandı.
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

## 1. Açık kararlar
| # | Karar | Öneri |
|---|---|---|
| K1 | ATK entegrasyonu: (a) resmî EDI/ATK servisi (erişim izni gerekir), (b) ATK'nın kabul ettiği dosya formatını üretip kullanıcı yükler, (c) portal otomasyonu | **(b) ile başla, (a) için ATK'ya başvur.** (c) yapılmaz (ban/hukuk riski). |
| K2 | Satış/fiskal fiş | MVP'de **yok**; satış faturası dışında fiskal fiş için ATK-sertifikalı SEF ile entegrasyon veya sertifikasyon (F5) |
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

## 5. Test stratejisi
Birim + property (para) + sözleşme (ATK/EDI) + uçtan uca (foto→kayıt→beyan taslağı) + kaos + güvenlik taraması. OCR için sabit altın veri seti; eşik altı regresyonda yayın durur. Her değişiklikte bu belge ve testler birlikte güncellenir.

## 6. Yol haritası
| Faz | İçerik | Çıkış ölçütü |
|---|---|---|
| **F0 (3–4 hf)** Keşif | **ATK teknik/EDI görüşmesi**, alış/satış defteri formatı, MF 01/2026 okuması, mali müşavir ile hesap planı, K1–K7, 50–200 gerçek fatura | [DOĞRULA] maddeleri kapalı |
| **F1 (6–8 hf)** Yakalama | Mobil foto, kalite, kuyruk, OCR (sq/sr/en), doğrulama, onay, belge deposu, giriş/yetki | Kritik alan doğruluğu hedefi (≈%95) |
| **F2 (8–10 hf)** Masaüstü + çekirdek | Senkron, cari, fişler, alış faturası, KDV defterleri, mizan | Borç=alacak %100, çakışma testleri |
| **F3 (8 hf)** Banka/stok/raporlar | Ekstre eşleştirme, bilanço, gelir tablosu, dönem kapama | Pilot mizan mutabakatı |
| **F4a (4–6 hf)** ATK dosya çıktısı | KDV beyan + elektronik defter dosyası, beyan takvimi | Mali müşavir kabulü |
| **F4b (8 hf)** ATK doğrudan aktarım | EDI bağlayıcısı (erişim alınırsa), durum takibi | Test ortamı uçtan uca; gözetimli pilot |
| **F5** Satış/fiskal, bordro | SEF entegrasyonu/sertifikasyon, bordro, duran varlık | Pilot geri bildirimi |
| **F6** Sertleştirme | Güvenlik testi, DR, veri koruma, mağaza yayını | Denetim raporu |

## 7. Başlıca riskler
1. ATK'nın aktarım kanalı ve erişim izni (F4b'yi belirler) — F0'da netleşmeli.
2. Sık mevzuat değişimi (2025–2026'da fiskal sistem talimatları yenilendi).
3. OCR doğruluğu: Arnavutça/Sırpça karakter ve Kiril.
4. Kapsam büyüklüğü — fazlama şart; küçük pazar, çok dil.
