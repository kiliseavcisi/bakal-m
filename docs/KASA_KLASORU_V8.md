# V8: kasa satışının kendiliğinden gelmesi (klasör izleme)

Kod bu belgeye göre yazılır. Değişiklikte belge ile `app/test/kasa.test.ts` birlikte güncellenir. Masaüstündeki klasör seçme kutusu Windows kurulumunda elle denenir.
Dosyanın satıra ve güne çevrilmesi, mükerrer gün ve geri alma kuralları `SATIS_VE_ATK_V5.md` §2A-2C'dedir; burada değişmez.

## 1. Seçilen yol
| Yol | Yetki | Karar |
|---|---|---|
| Kasa programı günlük satış dosyasını bir klasöre bırakır, Defteri klasörü izler | Gerekmez: fiş kesilmez, yalnız hazır dosya okunur | **Seçildi** |
| Defteri'nin fiş kesmesi (SEF) | ATK sertifikası | Yapılmadı, §5 |
| ATK'dan satış çekme | Yazılımlara açık böyle bir hizmet bulunamadı | Yok |
| Kasa programının veritabanına bağlanma | Üreticinin izni ve programın adı gerekir | Program belli olunca bakılır |

Klasör büro bilgisayarında, büro ağında ya da dükkânla ortak bir bulut klasöründe (OneDrive, Google Drive, Dropbox) olabilir. Dosya kendiliğinden **gelir**, deftere **muhasebeci onayıyla** geçer.

## 2. Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Klasörü tanıt | firma, klasör yolu, başlangıç günü | kayıt | Klasör yok, okunamıyor, disk kökü, programın veri ya da yedek klasörü, başka firmanın klasörü → kaydedilmez. Yalnız programın kurulu olduğu bilgisayardan |
| 2 | Tara: dakikada bir, sırayla; ayrıca "Şimdi bak" | klasörler | dosya listesi | Klasöre ulaşılamazsa ya da 15 saniyede yanıt gelmezse sorun olarak gösterilir, sonraki turda yeniden denenir. Abonelik bittiyse taranmaz |
| 3 | Seç | dosya adları | .xlsx, .csv, .txt | Geçici ve gizli dosyalar atlanır; 5 MB üstü ve okunamayan tür (.xls, .pdf…) adıyla bildirilir |
| 4 | Yazımı bitmiş mi | boyut ve değişme zamanı | durağan dosya | 15 saniye boyunca aynı kalmadıysa beklenir. Süre bilgisayar saatine değil, geçen süreye bakar |
| 5 | Oku, özetini (SHA-256) çıkar | dosya | içerik | Okurken değiştiyse bırakılır, sonraki turda yeniden |
| 6 | Bekleyenlere al | içerik | bekleyen dosya; içeriğin kopyası saklanır | Aynı içerik o firmada varsa alınmaz. 200 bekleyen varsa yenisi alınmaz, bildirilir |
| 7 | Eski sürümü kapat | aynı adlı bekleyen dosya | "yenisi geldi" | Yalnız yeni dosya eskinin **bütün günlerini** içeriyorsa; emin olunamazsa ikisi de bekler |
| 8 | Tanı | başlık satırı | daha önce onaylanmış düzen ya da "ilk kez" | Başlık bir sütun bile farklıysa düzen tanınmaz, sütunları muhasebeci yeniden onaylar |
| 9 | Değerlendir | düzen, defter | alınacak gün ve toplam | Dosya hatası gösterilir, hiçbir gün alınmaz. Bütün günleri zaten kayıtlı ya da başlangıçtan önceyse kendiliğinden kapanır |
| 10 | **Muhasebeci onaylar** | önizleme, sayı ve toplam | gün başına bir satış fişi | Sayı ya da toplam değiştiyse 409; bir gün yazılamazsa hiçbiri |
| 11 | Kapat | sonuç | "işlendi"; düzen hatırlanır | İçinde bitmemiş gün varsa dosya beklemede kalır, ertesi gün kalan günü gösterir |
| 12 | Geri al | işlenen dosya | ters fişler; dosya yeniden bekler | Kilitli ay varsa hiçbiri |

Klasördeki dosyalar **asla** silinmez, taşınmaz, değiştirilmez. Saklanan kopya işlemden 60 gün sonra bırakılır (asıl dosya müşterinin klasöründedir, Z raporu belge olarak ayrıca saklanır).

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test (`kasa.test.ts`) |
|---|---|---|---|
| Veri | Yarım yazılmış dosya alınır | Adım 4 ve 5 | yarım dosya |
| Veri | Kasa her gün aynı adla yazar, onaylanmamış gün kaybolur | Adım 7: kapsamıyorsa ikisi de bekler | aynı ad |
| Veri | Ay boyunca büyüyen dosya her gün yeniden gelir | Kapsayan sürüm eskinin yerine geçer; kayıtlı gün alınmaz | büyüyen dosya |
| Veri | Kasa programı güncellenir, sütunlar kayar | Adım 8 | düzen değişti |
| Veri | Başka firmanın dosyası | Dosya başındaki vergi numarası ya da aynı içerik başka firmadaysa alınmaz | başka firma |
| Veri | Açılış bakiyesinden önceki günler ikinci kez girer | Başlangıç günü | başlangıç günü |
| Veri | Alınmış gün sonradan değişmiş gelir | "Çakışıyor", alınmaz, gösterilir | çakışan gün |
| Veri | Bozuk dosya, yanlış tür, çok büyük dosya | Ötekiler işlenir, bu dosya bildirilir | bozuk ve büyük |
| Ağ | Paylaşım kopar, bulut klasörü yok olur | Sorun Bugün sayfasında; geri gelince kendiliğinden sürer | klasör yok |
| Ağ | Paylaşım yanıt vermez, program takılır | 15 saniye sınırı; takılan klasöre ikinci istek gitmez; aynı anda en çok 2 takılan | takılan klasör |
| Limit | Klasörde binlerce dosya | En yeni 500 dosya; fazlası bildirilir | sınır |
| Limit | Bekleyen dosya birikir | 200 | sınır |
| Limit | Kopyalar veritabanını büyütür | Sıkıştırma, 60 gün, kapanan eski sürümün kopyası bırakılır | kopya süresi |
| Saat | Saat yanlış ya da geri alınmış | Durağanlık geçen süreyle; dosya kimliği içerikle | yarım dosya |
| Saat | Gün bitmeden gelen dosya | Bugünün günü alınmaz, dosya bekler | bugünün günü |
| Ayar | Veri ya da yedek klasörü, disk kökü seçilir | Ret | klasör kuralları |
| Ayar | İki firmaya aynı klasör | Gerçek yol karşılaştırılır | klasör kuralları |
| Sırlar | Panelden sunucudaki başka dosyalar okunur | Yalnız yerel bilgisayardan; yalnız tablo dosyası; bağlantı (symlink) izlenmez | klasör kuralları, bağlantı |
| Sırlar | Dosya içeriği günlüğe düşer | Günlüğe yalnız hata türü | gözden geçirme |
| Yeniden başlatma | Tarama ortasında kapanır | Kayıt tek işlemde; içerik özeti tekildir | yeniden başlatma |
| Eşzamanlılık | İki tarama üst üste | Tek tarama; ikinci çağrı aynı sonucu bekler | tek tarama |
| Eşzamanlılık | Çift tıklama, iki sekme | İstek anahtarı ve işlem içinde durum denetimi | çift onay |
| Eşzamanlılık | Aynı gün fotoğraftan da girilmiş | Tek kural `createSale`/`sameDay` | çakışan gün |
| Sayısal | Tutarlar yanlış okunur | V5 sağlamaları; onayda sayı ve toplam yeniden karşılaştırılır | değişen toplam |
| Kural | %0 nedeni ve tahsilat hesabı bilinmez | İlk onayda sorulur, sonra önerilir; onay ekranında görünür | düzen hatırlanır |
| Kural | Abonelik bitti | Taranmaz, onay kapalı, görüntüleme açık | abonelik |
| Kullanıcı | Yanlış dosya yok sayıldı | "Yeniden aç" | yok say |
| Kullanıcı | Dosya gelmediği fark edilmez | Son dosya günü yazılır, 3 günden eskiyse uyarı; girilmeyen günler Satışlar'da | ekran turu |
| Test-canlı | Gerçek kasa dosyası ve gerçek paylaşılan klasör denenmedi | Sütun eşleme ekranı, elle yükleme durur | **elle denenecek** |

## 4. Kurulum (muhasebeci)
1. Kasa programında günlük satış raporunu Excel ya da CSV olarak bir klasöre kaydetmeyi açın (program bunu yapamıyorsa rapor elle o klasöre kaydedilir).
2. Klasör dükkândaysa bulut klasörü olarak büroyla paylaşın; büro bilgisayarında "her zaman bu cihazda tut" seçin.
3. Defteri → Alış ve satış → Satışlar → Kasa klasörü: klasörü ve başlangıç gününü seçin. İlk dosyada sütunları kontrol edip onaylayın.

## 5. ATK yetkisi (SEF) ne istiyor
Bilgi içindir; başvuru yapılmadı, fiş kesen kod yazılmadı. Kaynaklar 30.12.2026'da okundu.
- Dayanak: Yönetmelik (MF) 01/2026. Yazılım, sertifikadan **önce** satılamaz ve kurulamaz (m. 35/3); komisyon 15 iş gününde karar verir (m. 35/4); yazılıma tekil SEF kodu verilir (m. 35/8); koşul bozulursa sertifika geri alınır (m. 36). [Yönetmelik](https://apps.atk-ks.org/sefaplikimi/uploads/documents/87a43adf-6ee2-42e5-a5af-043c031f514f.pdf)
- Yazılımın yapması gereken: her fişi imzalayıp anında ATK'ya göndermek, bağlantı yoksa saklayıp 48 saat içinde göndermek, fişe QR kod basmak (m. 32, 39, 44).
- Başvuru ekleri: kimlik, işletme ve vergi kayıt belgeleri, teknik açıklama, yazılımın sahiplik/telif kanıtı, gönderilemeyen fişlerin saklanma çözümü, kullanım ve denetim modülü kılavuzları, uygunluk beyanı, deneme sürümü, bileşen listesi, kaynak kod belgesi, sabıka kaydı. [Başvuru formu](https://www.atk-ks.org/wp-content/uploads/2018/12/Forma-e-kerkeses-SEF.pdf)
- Başvurudan önce ATK'nın deneme portalında satış, iptal ve iade fişleri başarıyla gönderilmelidir. [ATK başvuru sayfası](https://apps.atk-ks.org/sefaplikimi/), [EasyPos'un anlatımı](https://easypos-ks.com/en/blog/testimi-aplikimi-certifikim-sef-portali-atk)
- ATK'nın 03.07.2026 tarihli koşulları ([7 sayfa, taranmış PDF](https://apps.atk-ks.org/sefaplikimi/uploads/documents/0d8c2056-98ad-403a-a685-57e8cf33d1cc.pdf)):
  - Gerçek kişi, işletme ve tüzel kişi başvurabilir; kimlikte yerleşik olan ve olmayan kişi ayrımı geçer (m. 5/2, 5/5.2).
  - Başvuru elden ya da elektronik yapılır (m. 5/4). İstenenler: form, kimlik ya da işletme kaydı (ARBK), yazılımın ve ATK bağlantısının açıklaması, kullanım kılavuzu, imzalı uygunluk beyanı (m. 5/5). Yukarıdaki form bundan uzun bir liste verir; başvurudan önce ATK'ya hangisinin geçerli olduğu sorulmalıdır.
  - Eksik belge ve küçük teknik kusur için 7'şer iş günü verilir (m. 5/7, 6/4); ret olursa 30 gün sonra yeniden başvurulur (m. 7/6).
  - Sertifika geri alınana kadar geçerlidir; fiş üretimini, saklamayı ya da gönderimi etkileyen her değişiklik önceden ATK'ya bildirilir (m. 7/3, 7/4).
  - Ücret, teminat tutarı ve vergi borcu şartı bu metinde yazmıyor; ATK sonradan ek belge ve teminat isteyebilir (m. 5/9).
- **Okunamadı:** teknik şartname (taranmış PDF).
- "Dosya okumak sertifika gerektirmez" sonucu yönetmeliğin SEF tanımından (perakende satışı kaydeden, fiş üreten, ATK'ya bildiren yazılım, m. 4) çıkarıldı; hukuk görüşü değildir.
