# V5: satış verisini alma ve ATK'ya yardımlı gönderim

Kod bu belgeye göre yazılır. Değişiklikte belge ile `app/test/v5.test.ts`, `desktop/test/atk.test.cjs`, `mobile/test/queue.test.ts` birlikte güncellenir.
Ortak kurallar V4 ile aynı: tutar tamsayı cent, silme yok ters fiş var, kayıt ya tam yazılır ya hiç, kilitli aya yazılmaz, öneri kendiliğinden deftere geçmez, belge ve satış verisi dışarı gitmez. Şüphede sistem durur ve elle yola döner.

## 1. Dayanaklar (2026-12-30'da okundu)
| Konu | Bulgu | Kaynak |
|---|---|---|
| Z raporu (RFD) içeriği | Başlık "Raport ditor fiskal", 4 haneli numara; kasa hareketleri, net ciro, iade ve iptal sayı/tutarı, ödeme türleri; her oran için KDV'siz, KDV, KDV dahil; gün toplamı; mali bellekten beri birikimli toplam; "PEF i fshirë" | ATK [işlev ve teknik şartname](https://www.atk-ks.org/wp-content/uploads/2017/08/specifikat-funksionale-dhe-teknike-sh.pdf) m. 10.5, Ek 3 |
| Satışsız gün | O gün de sıfır tutarlı Z alınır | aynı şartname m. 8.24 |
| Oran harfleri | A muaf %0, C %0, D %8, E %18 | A şartnamede; C, D, E yazılım üreticilerinin belgelerinde ([Fisko](https://docs.fisko.net/), [NovaSEF](https://novasef.com/)). **ATK metninde görülmedi** → kâğıtta yüzde yazıyorsa o esas, yalnız harf varsa sarı işaret |
| X raporu | Silinmeden alınan ara rapordur; gün sonu değildir | kasa kılavuzları → deftere alınmaz |
| ATK sitesinin koşulları | Yazılımla doldurmayı ya da otomatik aracı adıyla yasaklayan madde yok. Yasak: zararlı program, işleyişi bozma, yetkisiz erişim. Parolayı koruma sorumluluğu kullanıcıda. İçerik ticari olmayan kullanım içindir | [EDI koşulları](https://edeklarimi.atk-ks.org/Account/Download). Hukuk görüşü değildir |
| Siteye giriş | Kullanıcı, parola ve ekrandaki doğrulama yazısı | [EDI kılavuzu](https://edeklarimi.atk-ks.org/Home/UserManual) (2015) |
| Bordro yükleme | "Deklarimi i Pagave dhe Pensioneve" → "Arsyeja", "Periudha", dosya seç, "Dërgo", denetim, özet, "Deklaro"; sonunda UNIREF numaraları | [bordro kılavuzu](https://www.atk-ks.org/wp-content/uploads/2017/12/Manuali-EDI-Versioni-FINAL.pdf) |
| Güncellik | EDI Temmuz 2026'da yenilendi; kılavuzlar eski | [ATK duyurusu haberi](https://kosovapress.com/atk-publikon-versionin-e-ri-te-sistemit-elektronik-edi-shtohet-sherbimi-kerkese-per-fiskalizim) → **giriş sonrası sayfalar görülmedi; ekran görüntüsü gerekir** |

## 2. Algoritmalar
### 2A. Kasa dosyasından satış
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Dosyayı aç, başlığı bul | xlsx/csv | tablo | ret; başlık tanınmazsa sütunu kullanıcı seçer |
| 2 | Tür: günlük kasa satışı ya da kesilen faturalar | seçim | — | — |
| 3 | Satırı çöz: tarih, tutar, oran, ödeme | eşleme | satırlar | tek satır okunamazsa hiçbiri alınmaz, satır no söylenir |
| 4 | Oran: oran sütunu → oran başına sütun → KDV tutarından tek sonuç veren oran | satır | %18/%8/%0 | belirlenemezse ret; tahmin yok |
| 5 | Topla: gün + kasa + Z no (faturada: belge no) | satırlar | günler | iade o günü eksiye düşürürse gün alınmaz |
| 6 | KDV sağlaması: dosyadaki KDV ile hesaplanan | gün | tamam / not | fark büyükse ret (sütun yanlış) |
| 7 | Durum: yeni, zaten var, aynı gün başka kayıt, ay kilitli, gün bitmedi | defter | durum | yalnız "yeni" alınır |
| 8 | Muhasebeci sayıyı ve toplamı görüp onaylar | onay | gün başına bir satış fişi | sayı ya da toplam değiştiyse 409; bir gün yazılamazsa hiçbiri |
| 9 | Geri al: dosyanın bütün satışları ters fişle | dosya | — | kilitli ay varsa hiçbiri geri alınmaz |

### 2B. Z raporu fotoğrafı
1. Telefonda ya da panelde "Z raporu" olarak yüklenir (işaret belgeyle saklanır); işaretsiz yüklenen de başlığından tanınır. 2. Yerel motor yazıyı okur. 3. Alanlar: Z no, kasa no, tarih, oran başına KDV'siz/KDV/dahil, toplam, nakit, kart, iade. Birikimli toplamlar alınmaz. 4. Sağlama: KDV'siz + KDV = dahil; KDV = oran × matrah; oranların toplamı = gün toplamı. Tutmayan alan sarı işaretlenir, bulunamayan boş kalır. 5. Muhasebeci belgeyle karşılaştırıp onaylar → satış fişi, kaynak bağı, belge "Onaylandı". 6. X raporu ise uyarı ve ayrı onay kutusu. 7. Satış iptal edilirse belge yeniden incelemeye döner, form eski değerlerle açılır.

### 2C. Mükerrer gün
Bir firmada bir gün için kayıtlı günlük satış varsa ikinci kayıt durur (409). İstisna: ikisinin de kasa numarası yazılı ve farklıysa ayrı kasadır; aynı kasada ikinci Z ancak muhasebeci işaretlerse alınır; aynı kasa + aynı Z no her durumda reddedilir. Kural tek yerde (`createSale`), elle giriş, fotoğraf ve dosya aynı yoldan geçer. Satışlar sayfası Z girilmeyen günleri ve atlanan Z numaralarını listeler (bilgi; kapalı gün olabilir).

### 2D. ATK'ya yardımlı gönderim (yalnız masaüstü programında)
| # | Adım | Kim | Başarısız olursa |
|---|---|---|---|
| 1 | Dosya hazırlanır, denetlenir, muhasebeci parolasıyla onaylar (V3) | muhasebeci | pencere açılmaz |
| 2 | "ATK'ya gönder": ATK sitesi ayrı pencerede; yanında firma, dönem ve rakamlar | program | site açılmazsa elle yükleme |
| 3 | Giriş ve doğrulama yazısı | **muhasebeci**; program parola alanını okumaz, yazmaz, saklamaz | — |
| 4 | Doğru sayfayı açar | muhasebeci | — |
| 5 | "Dosyayı yerleştir": sayfa denetlenir (ATK adresi, giriş alanı yok, sayfa türü (dosya alanına en yakın yazıdan; menüye bakılmaz), firmanın vergi numarası görünüyor, tek dosya alanı) → dosya seçilir; "Periudha"da tek karşılık varsa dönem seçilir | program | bir koşul bile tutmazsa hiçbir şey yapmaz, nedenini yazar; "Dosyayı klasörde göster" ile elle seçilir |
| 6 | "Dërgo" ve "Deklaro" | **muhasebeci**; programda bu düğmelere basan kod yoktur | — |
| 7 | Sayfada başarı iletisi/UNIREF görünürse öneri; numara ve günü muhasebeci kaydeder | muhasebeci | kaydedilmezse dosya "yüklenmedi" görünür |
Pencere kapanınca oturum, çerez ve geçici dosya silinir.

### 2E. KDV beyanı kutularını program doldurur ("bir kez öğret")
Sitenin sayfa yapısı önceden bilinmez; yerleri muhasebeci bir kez gösterir. Kayıt bu bilgisayarda `atk-alanlar.json` içindedir: alanın adı, yanındaki yazı, sayfanın yolu. Rakam, parola ve firma bilgisi yazılmaz. Bütün firmalar aynı sayfayı kullandığı için kayıt ortaktır.
| # | Adım | Girdi → çıktı | Başarısız olursa |
|---|---|---|---|
| 1 | "Kutuları öğret" | sıradaki kutu numarası → muhasebecinin tıkladığı alan. Öğretme sürerken sayfadaki hiçbir düğme çalışmaz. Rakamı olan kutular önce sorulur, kalanı sonraya bırakılabilir | parola alanı görünüyorsa ya da adres ATK değilse başlamaz; sayfa değişirse öğretme biter, kaydedilmez |
| 2 | Alan denetimi | alan → kimliği ya da adı sayfada tek, yazı alanı, başka kutuya verilmemiş. Yanında kutu numarası görünmüyorsa uyarır. Yalnız okunan alan "site hesaplıyor" diye saklanır | alan reddedilir, aynı kutu yeniden sorulur |
| 3 | Kuruş biçimi | muhasebeci sitedeki biçimi seçer: 1234,56 ya da 1234.56 | seçilmeden kaydedilmez |
| 4 | "Rakamları doldur": ön denetim | ATK adresi, parola alanı yok, firmanın vergi numarası görünüyor, sayfa yolu aynı, **bütün** öğretilmiş alanlar yerinde ve yanlarındaki yazı aynı, rakamı olan her kutu öğretilmiş, dönem listeden doğrulanmış ya da muhasebeci "dönemi gördüm" demiş | hiçbir alana dokunmaz, nedenini yazar |
| 5 | Yazma | onaylı rakamlar → yazılabilen alanlar; "site hesaplıyor" alanlarına yazılmaz | durur, "göndermeyin, sayfayı yenileyin" der |
| 6 | Geri okuma | bütün alanlar okunup cent olarak karşılaştırılır; site hesabı da karşılaştırılır | tek fark varsa kırmızı uyarı, farklı kutular iki rakamla yazılır |
| 7 | Nöbet | gönderilene kadar 3 saniyede bir yeniden okur | sonradan değişen kutu kırmızıya döner |
| 8 | Gönderme | **muhasebeci** | — |

Dosya sayfalarında tür yazıdan anlaşılamazsa muhasebeci "Bu sayfa doğru, hatırla" der; sayfa yolu ve dosya alanı saklanır. Vergi numarası şartı kalkmaz.

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Fiş satırları ile gün toplamı karışır | türler ayrı; tarih başına toplanır | dosya: fiş satırları |
| Veri | Oran harfle ("E") ya da 0,18 | harf ve ondalık tanınır; B ve bilinmeyen → ret | dosya: oranlar |
| Veri | Oran sütunu yok | KDV'den tek sonuç; belirsizse ret | dosya: oran çıkarma |
| Veri | İptal edilmiş fiş artı tutarla | durum sütunu: iptal atlanır ve sayısı söylenir; artı tutarlı iade → ret | dosya: iptal, iade |
| Veri | KDV'siz tutar dahil sanılır | iki ayrı alan; KDV sağlaması | dosya: sağlama |
| Veri | Döviz satırı | ret | dosya: para birimi |
| Veri | Toplam satırı | tarihsiz satır atlanır | dosya: fiş satırları |
| Veri | Z'deki birikimli toplam gün sanılır | "kumulativ", "nga fiskalizimi" satırları dışlanır | z: birikimli |
| Veri | X raporu Z sanılır | başlık denetimi, sunucuda onay şartı | z: X raporu |
| Veri | Silik kâğıt, tek rakam yanlış | üç yönlü sağlama; tutmazsa sarı | z: bozuk rakam |
| Veri | Alış fişi Z sanılır / tersi | başlık şartı; formda elle geçiş | z: alış fişi |
| Eşzamanlılık | Aynı gün üç yoldan girer | tek kural, işlem içinde | mükerrer |
| Eşzamanlılık | Çift tıklama, kopan yanıt | istek anahtarı | dosya: çift istek |
| Eşzamanlılık | Bir belge iki satışa | tetikleyici | z: belge bir kez |
| Kullanıcı | İki kasanın aynı Z numarası | numara kasa ile birlikte tekil | mükerrer: iki kasa |
| Kullanıcı | Kasadan da geçen fatura iki kez satış olur | fatura alırken o gün Z varsa uyarı | dosya: fatura uyarısı |
| Kullanıcı | Yanlış dosya alındı | dosyayı geri al | dosya: geri al |
| Saat | Gün bitmeden alınan dosya eksik kalır | bugünün günü alınmaz (Z no varsa alınır); gelecek → ret | dosya: bugün |
| Sayısal | Fiş fiş yuvarlanan KDV toplamı farklı | küçük fark not, büyük fark ret; dahil tutar hep korunur | dosya: sağlama |
| Kural | KDV mükellefi olmayan firmada oran | ret | dosya: mükellef değil |
| Kural | %0'ın nedeni bilinmez | %0 varsa neden seçilmeden alınmaz | dosya: oranlar |
| Limit | Çok büyük dosya | 5 MB, 20.000 satır, 366 gün | dosya: sınır |
| Ağ | Telefonda bağlantı yok | kuyruk, "Z" işareti de saklanır | kuyruk: tür |
| Yeniden başlatma | Eski veritabanı ve eski telefon | sütun açılışta eklenir; işaretsiz yükleme çalışır | geçiş |
| ATK | Sayfa değişti | beş koşul; tutmazsa dokunmaz | atk: tanınmayan sayfa |
| ATK | Muhasebeci başka firmanın hesabında | sayfada vergi no yoksa durur | atk: yanlış firma |
| ATK | Sahte site | yalnız https ve atk-ks.org; sertifika hatası açılmaz | atk: adres |
| ATK | Doğrulama yazısını aşma | kod yok; giriş sayfasında yardım kapalı | atk: giriş sayfası |
| ATK | Yanlış iş, eksik vergi no, bozuk dosya | pencere açılmaz | atk: iş denetimi |
| ATK | İki firma karışır | aynı anda tek pencere | uçtan uca |
| Yeniden başlatma | Program ortada kapanır, geçici dosya kalır | açılışta silinir | uçtan uca |
| ATK | Program kendi gönderir | tıklayan kod yok, testle denetlenir | atk: gönderme yok |
| Sır | ATK parolası saklanır | bellek içi oturum, kapanınca silinir | atk: oturum |
| ATK | Onaydan sonra defter değişti | gönderilen, onaylı dosyanın kendisidir; panel "değişti" uyarır (V3) | V3 |
| ATK | Site alan yerini ya da yazısını değiştirdi | yol, kimlik ve yazı birlikte tutmalı; tutmazsa hiçbir alana yazılmaz, yeniden öğretilir | uçtan uca: değişen sayfa |
| ATK | Bir alan iki kutuya verilir | reddedilir | uçtan uca: aynı alan |
| ATK | Öğretirken gönderme düğmesine basılır | öğretme sürerken tıklama sayfaya gitmez | uçtan uca: öğretmede gönderme |
| Sayısal | Site noktayı virgülü farklı okur, yuvarlar | biçim seçtirilir, geri okunup cent olarak karşılaştırılır | atk: tutar biçimi; uçtan uca: bozan site |
| Sayısal | Sitenin hesabı bizimkinden farklı | hesaplanan alanlar da karşılaştırılır | uçtan uca: site hesabı |
| Kullanıcı | Doldurduktan sonra rakam değiştirilir | nöbet | uçtan uca: nöbet |
| Kullanıcı | Yanlış dönem açık | listeden doğrulanır, olmazsa muhasebeci işaretler | uçtan uca: dönem |
| Kullanıcı | Kutu yanlış alana öğretilir | kutu numarası yanında yoksa uyarı; "Yeniden öğret" | atk: kutu numarası |
| Veri | Öğretilmiş kayıt bozuk ya da yazılamıyor | bozuksa yok sayılır, yeniden öğretilir; önce geçici dosyaya yazılır | atk: kayıt |
| Sır | Kayda rakam ya da parola girer | yalnız alan adı, yazı ve yol saklanır | uçtan uca: kayıt içeriği |
| Test-canlı | Gerçek kasa dosyası, gerçek Z fotoğrafı, gerçek EDI denenmedi | eşleme ekranı, sarı işaret, elle yükleme | **elle denenecek** |

## 3b. Yardımlı gönderim denemesi
`desktop/test/atk-e2e.cjs` gerçek programı **yerel sahte sayfayla** baştan sona dener: panelde onay, giriş sayfasında durma, yanlış firma, yanlış ve belirsiz sayfa, dışarı geçiş, dosya ve dönem, gönderme olmaması, numaranın kaydı, geçici dosyanın silinmesi; KDV kutularını öğretme, doldurma, geri okuma ve bozulan hâller. Gerçek ATK sitesine bağlanmaz; gerçek sayfada tür ya da vergi numarası farklı yazılıyorsa program durur ve elle yükleme kalır.

## 4. Bu sürümde olmayanlar
ATK'ya kendiliğinden gönderim (son düğme muhasebecinin), kasa programına doğrudan bağlantı (dosyanın klasörden kendiliğinden gelmesi: `KASA_KLASORU_V8.md`), eski .xls, Z'den ürün kırılımı.
