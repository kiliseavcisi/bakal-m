# V7: eski muhasebe programından Defteri'ye geçiş

Kod bu belgeye göre yazılır. Değişiklikte belge ile `app/test/aktarim.test.ts` birlikte güncellenir.
Ortak kurallar V4-V6 ile aynı: tutar tamsayı cent, silme yok ters fiş var, bir dosya ya tam alınır ya hiç, kilitli aya yazılmaz, muhasebeci onaylamadan hiçbir şey yazılmaz, dosya bilgisayardan çıkmaz. Şüphede sistem durur ve nedenini yazar.

## 1. Kapsam
Hangi programdan geçileceği **belli değil** (Yigit'e soruldu). Bu yüzden her programın verebildiği ortak yol kullanılır: Excel (.xlsx) ya da CSV dökümü. Programın adı bilinip gerçek dosyası görülünce yalnız başlık adları (`app/src/import/mapping.ts`) genişletilir; akış değişmez.

| Aktarılan | Eski programdan istenen döküm | Deftere etkisi |
|---|---|---|
| Firmalar | firma listesi (var olan ekran: Firmalar → Excel'den aktar) | yok |
| Açılış mizanı | geçiş günündeki ya da yıl başındaki mizan | bir açılış fişi |
| Eski fişler (isteğe bağlı) | yevmiye / ditari, açılıştan geçiş gününe kadar | fiş başına bir fiş, eski numarası açıklamada |
| Müşteri ve satıcı bakiyeleri | cari bakiye ya da açık fatura listesi | fiş yazmaz; mizandaki alacak ve borcun kişilere dağılımıdır |
| Demirbaşlar | demirbaş listesi | fiş yazmaz; tutarlar mizandadır |
| Çalışanlar | personel listesi | yok |
| KDV devri | son beyandaki kutu 71 | var olan ekran: KDV beyanı |

Alınmayanlar: eski faturaların tek tek kaydı ve görüntüsü, eski bordrolar, stok, eski beyanlar. Bunlar eski programda ya da dökümünde saklanmalıdır (defter en az 10 yıl, belge en az 5 yıl). Yüklenen her dosyanın kendisi Defteri'de saklanır ve yedeğe girer.

## 2. Algoritma
**Geçiş tarihi:** eski programda tutulan son gün; ayın son günü olmak zorundadır, çünkü KDV beyanı aylıktır. Sonraki gün Defteri'de başlanır.

### 2A. Ortak dosya akışı (bütün dökümler)
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Geçiş tarihi ve eski programın adı | muhasebeci | kayıt | gelecek ya da ay sonu olmayan tarih → ret |
| 2 | Dosyayı aç | xlsx/csv, en çok 5 MB ve 20.000 satır | tablo | ret |
| 3 | Başlığı ve sütunları bul (Türkçe, Arnavutça, İngilizce, Sırpça) | tablo | eşleme | tanınmazsa ya da iki aday varsa sütunu muhasebeci seçer |
| 4 | Sayı biçimi | bütün tutar hücreleri | 1.234,56 ya da 1,234.56 | belirsizse tahmin yok, sorulur |
| 5 | Satırları çöz | satırlar | kayıtlar | tek satır okunamazsa hiçbiri alınmaz; satır no yazılır |
| 6 | "Toplam" satırı | varsa | denetim toplamı | bizim toplamla tutmazsa ret |
| 7 | Önizleme | – | sayı, toplam, uyarılar, örnek | hiçbir şey yazılmaz |
| 8 | Onay | sayı + toplam | tek işlemde kayıt | önizlemeden sonra değiştiyse 409; bir kayıt yazılamazsa hiçbiri |

### 2B. Hesap eşleme (mizan ve fişler)
1. Eski kodlar ana koda göre gruplanır: ayraçla bölünen kodda en az üç rakamlı ilk parça ("120.01.005" → "120").
2. Her grup için karar: Defteri'deki bir hesap (ör. 1200 Müşteriler) ya da "kendi koduyla yeni hesap" + tür.
3. Öneri sırası: aynı eski programdan geçen önceki firmadaki karar → hesap adındaki sözcük. Bakiyenin yönü öneriyle çelişirse öneri yapılmaz.
4. Kararsız grup varken kayıt yapılmaz. Karar firmada saklanır; sonraki dosya aynı karara uyar.
5. Yeni hesabın kodu Defteri'de başka bir hesapsa kod "E-" ile açılır (eski 1200 "Stok" ise E-1200). Eski kod sessizce Defteri'nin hesabına yazılmaz.

### 2C. Açılış mizanı
Tutar sırası: borç/alacak bakiye sütunları → net bakiye → borç/alacak toplamı (farkı alınır). Ana hesap satırları (tutarı alt hesaplarının toplamına eşit) atlanır, yoksa her şey iki kez sayılır. 120'nin altı 120.01'dir, 1200 değildir. Borç = alacak değilse ret. Firmada geçişten gelmeyen canlı fiş varsa ret. Sonuç: geçişin açılış fişi; her eski hesap ayrı satır, eski kodu açıklamada.

### 2D. Eski fişler
Satırlar tarih + fiş no ile fişe toplanır; numara sütunu yoksa gün başına bir fiş. Devam satırında tarih ve numara boşsa üsttekinden gelir. Eksi tutar (kırmızı kayıt) karşı tarafa geçer. Her fiş ayrı ayrı dengeli olmalı. Tarih açılıştan sonra ve geçiş gününe kadar olmalı. Açılış fişine benzeyen fiş, açılış mizanı da varsa reddedilir. Büyük dökümler ay ay, tarih sırasıyla alınabilir; tarihleri önceki dosyayla çakışan dosya reddedilir.

### 2E. Müşteri ve satıcı bakiyeleri
Kişi başına bir ya da açık fatura başına bir satır. Toplam, aktarılan defterdeki 1200 (müşteri) ya da 2010 (satıcı) bakiyesine **kuruşu kuruşuna** eşit olmalı; değilse fark yazılır ve alınmaz. Eksi satır avanstır. Alındıktan sonra tahsilat ve ödeme eski borca girilebilir, yaşlandırma belge tarihinden işler.

### 2F. Demirbaş
Sınıf: hesap sütunu (2B kararından) ya da bütün dosya için seçilen sınıf. Maliyet toplamı sınıf başına 15xx, birikmiş amortisman toplamı 1590 bakiyesine eşit olmalı. Geçiş 31 Aralık'ta ise amortisman izleyen yıl başlar; yıl ortasındaysa başlangıç yılını muhasebeci seçer.

### 2G. Çalışan
Ad, soyad, 10 haneli kişisel numara, doğum, işe giriş, brüt ücret. Saat sütunu yoksa 40 yazılır ve söylenir. Aynı kişisel numara zaten varsa atlanır.

### 2H. Karşılaştır ve tamamla
| # | Adım | Başarısız olursa |
|---|---|---|
| 1 | Fiş aktarıldıysa: eski programın geçiş günündeki mizanı yüklenir, hesap hesap karşılaştırılır | farklı hesaplar iki rakamla listelenir, tamamlanamaz |
| 2 | Denetim: cari, demirbaş, defter dengesi, geçiş gününden önceki tarihe Defteri'de girilmiş kayıt | eksikler listelenir |
| 3 | Tamamla: önceki yılın başından geçiş ayına kadar aylar kilitlenir; eski döneme ikinci kez kayıt girilemez | – |
| 4 | Yeniden aç: yalnız bu adımın kilitlediği aylar açılır | – |

### 2I. Geri alma
Sıra terstir: önce cari ve demirbaş, sonra fişler (son dosyadan başlayarak), sonra açılış. Fişler ters kayıtla iptal edilir; numaralar silinmez. Çalışan ve hesap kararı silinmez, iptal işareti alır; aynı kişi yeniden alınınca kayıt canlanır. Tamamlanmış geçiş, tahsilatı girilmiş cari, amortismanı yazılmış demirbaş ve bordrosu yapılmış çalışan geri alınmaz. Aktarılan tek fiş defterden iptal edilemez; elle fişle düzeltilir ya da dosya geri alınır.

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test (`aktarim.test.ts`) |
|---|---|---|---|
| Veri | Eski kod Defteri'de başka hesap (1200 = Stok) | 2B/5 "E-" kodu | eşleme: kod çakışması |
| Veri | Ana hesap satırları iki kez sayılır | 2C atlama + denge | mizan: ana hesaplar |
| Veri | Mizan dengesiz ya da eksik satırlı | ret; toplam satırı denetimi | mizan: denge |
| Veri | Dönem hareketi bakiye sanılır | bakiye sütunu öncelikli; fark alınır | mizan: sütunlar |
| Veri | Hesap türü yanlış, kâr/zarar bozulur | tür kararı zorunlu | eşleme: karar zorunlu |
| Veri | Fiş dengesiz, satır eksik | fiş no ile ret | fiş: denge |
| Veri | Açılış iki kez (mizan + fiş) | açılışa benzeyen fiş ret | fiş: açılış |
| Veri | Aynı dosya ya da ay ikinci kez | tarih çakışması ret | fiş: çakışma |
| Veri | Cari toplamı deftere uymaz | kuruşu kuruşuna eşitlik | cari: fark |
| Veri | Vergi numarası yok, sonraki faturayla iki ayrı cari olur | uyarı, sayısı yazılır | cari: numarasız |
| Veri | Döviz bakiyesi | ret | cari: döviz |
| Veri | Türkçe/Arnavutça harf bozuk, UTF-16 dosya | kod sayfası uyarısı; UTF-16 tanınır | dosya: utf-16 |
| Sayısal | 1.234 binlik mi ondalık mı | sorulur | dosya: sayı biçimi |
| Sayısal | Excel'de 0,30000004 gibi kalıntı | altı basamağa yuvarlanır, gerçek üçüncü ondalık ret | mizan: kalıntı |
| Saat | Geçiş ay ortasında, gelecekte | ret | ayar: tarih |
| Saat | Gün/ay sırası karışık (12/31/2026) | gün önce okunur, olmazsa ret | fiş: tarih |
| Limit | Çok büyük döküm | 5 MB / 20.000 satır; ay ay alınır | dosya: sınır |
| Ağ | Yanıt kopar, yeniden gönderilir | istek anahtarı | çift istek |
| Yeniden başlatma | Program ortada kapanır | tek işlem, yarım kayıt kalmaz | hata: hiçbiri |
| Yeniden başlatma | Eski veritabanı açılır | yeni tablolar açılışta eklenir | geçiş: eski veri |
| Eşzamanlılık | Önizleme ile onay arasında defter değişir | sayı ve toplam yeniden hesaplanır | değişen önizleme |
| Eşzamanlılık | İki firma karışır | her kayıt firma kimliğiyle; başka firmanın dosyası görünmez | firma ayrımı |
| Ayar | Eski programın adı yazılmaz | karar yalnız o firmada kalır | eşleme: hafıza |
| Sırlar | Dökümdeki kişisel veri | dosya veritabanında kalır, günlüğe içerik yazılmaz | denetim kaydı |
| Kullanıcı | Yanlış dosya alındı | dosyayı geri al | geri al |
| Kullanıcı | Aktarılmış cariye tahsilat girildi, sonra geri alındı | ret | geri al: tahsilat |
| Kullanıcı | Eski döneme Defteri'de yeniden fatura girilir | tamamlama ayları kilitler | tamamla |
| Kullanıcı | Aktarılan tek fiş iptal edilir, karşılaştırma bozulur | ret | fiş: tek iptal |
| Kullanıcı | Yıl ortası geçişte amortisman iki kez | başlangıç yılı seçtirilir | demirbaş: yıl |
| Test-canlı | Gerçek bir eski program dökümü görülmedi | sütun seçme ekranı; tutmayan dosya alınmaz | **elle denenecek** |

## 4. Açık konular
- Eski programın adı ve gerçek dökümü yok; başlık sözcükleri yaygın karşılıklardan yazıldı.
- Hesap önerileri ve Arnavutça metinler bir muhasebecinin kontrolünü bekliyor.
- Yıl ortası açılış mizanında gelir ve gider, geçiş ayının kâr/zararında tek tutar görünür; ay ay görmek için eski fişler alınmalıdır.
- Eski .xls desteklenmez; Excel'de .xlsx olarak kaydedilir.
- Ölçüm (yapay 19.980 satır, 9.990 fiş): önizleme 0,2 sn, kayıt 2 sn, geri alma 3 sn.
- Örnek dosyalar: `app/samples/eski-program/` (uydurma firma).
