# V3 — bordro, mükellefin telefonu ve ATK dosyaları (29 Aralık 2026)

Kod bu belgeye göre yazılır; davranış değişirse belge ve test birlikte güncellenir. İlke: **şüphe varsa kayıt yazılmaz, gösterilmez, gönderilmez.**

## 1. Dayanak (29.12.2026'da kontrol edildi)
| Kural | Kaynak |
|---|---|
| Aylık ücret vergisi: 0–250 € %0; 250–450 € %8; 450 € üstü %10 (dilim dilim). 23.08.2024'ten beri | [ATK duyurusu, Kanun 08/L-142 m. 5](https://www.atk-ks.org/en/notice-to-taxpayers-personal-income-tax-rates-are-changed/) |
| İkinci (asıl olmayan) işverende dilimsiz %10; vergi, çalışanın emeklilik payı düşüldükten sonra hesaplanır | [ATK bordro semineri](https://www.atk-ks.org/wp-content/uploads/2018/05/Seminar_Tatimi-ne-Paga_Kontribute-Pensionale.pdf) (oranları eski, yöntemi geçerli) |
| Emeklilik: çalışan %5 + işveren %5, brütten; 65 yaşta biter; üst sınır yok. Tam zamanlı ücret asgariden düşükse işveren payı asgari ücretten | [Kanun 04/L-101 m. 6](https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=2815) |
| Zam: fazla mesai %30, gece %30, hafta sonu ve tatil %50; her ödemede bordro kâğıdı verilir | [Kanun 03/L-212 m. 55-56](https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=2735) |
| Asgari ücret (brüt): 2026 ilk yarı 425 €, 1 Temmuz 2026'dan beri 500 €. **Vergiden muaf değil** (muafiyet yalnız vaat) | [Reporteri, 16.10.2026](https://reporteri.net/lajme/paga-minimale-ende-tatohet-barren-e-mbajne-punetoret/), haber kaynağı |
| Bordro bildirimi: Excel, izleyen ayın 15'i; sütunlar a–j; PO/JO; "Deklarim"/"Korrigjim" | [ATK EDI bordro kılavuzu](https://www.atk-ks.org/wp-content/uploads/2017/12/Manuali-EDI-Versioni-FINAL.pdf) |
| Alış/satış defteri: Excel, EDI'den inen örnek dosyaya (Mostra) doldurulur, izleyen ayın 20'si | [ATK kılavuzu](https://www.atk-ks.org/wp-content/uploads/2017/12/1-Deklarimi-i-Librit-t%C3%AB-Blerjes-dhe-Librit-t%C3%AB-Shitjes.pdf), [alış](https://www.atk-ks.org/wp-content/uploads/2024/04/ENG-Udhezues-per-plotesimin-e-LIBRIT-TE-BLERJES-me-TVSH.pdf) ve [satış](https://www.atk-ks.org/wp-content/uploads/2024/04/ENG-Udhezues-per-plotesimin-e-LIBRIT-TE-SHITJES-me-TVSH.pdf) sütunları |

**ATK'ya otomatik gönderim:** Beyan ve defterler için yazılımlara açık resmî bir bağlantı (API) **bulunamadı**. Resmî yol, EDI sitesine girip Excel yüklemek; girişte ekrandaki yazı (robot engeli) istenir. ATK'nın yazılıma açtığı tek bağlantı fiskal fiş yazılımı (SEF) içindir, ATK sertifikası ister ve beyan göndermez. Program bu yüzden EDI'ye robotla girmez, parola saklamaz: dosyayı hazırlar, denetler, muhasebeci onaylar. V5'ten beri masaüstünde yardımlı pencere vardır: girişi, doğrulama yazısını ve göndermeyi muhasebeci yapar, program yalnız dosyayı yerleştirir (`SATIS_VE_ATK_V5.md` §2D). Resmî bağlantı açılırsa yalnız §2E adım 5 değişir.

**Muhasebeci teyidi bekleyenler:** yeni hesap kodları (1310, 2310, 2320, 2330, 5110, 5120); kuruş yuvarlaması (en yakın cent); saat ücreti = brüt×12/(52×haftalık saat); hareketsiz ay satırı; iki yarım zam türünün aynı saatte toplanması.

## 2. Algoritmalar (girdi → çıktı → başarısızlık)
### 2A. Çalışan
1. Girdi: ad, soyad, kişisel no (10 rakam), doğum ve işe giriş tarihi, çıkış tarihi, brüt ücret, haftalık saat, asıl iş mi, emeklilik katkısı var mı, vergiden muaf mı. *Geçersiz:* 422, kayıt yok.
2. Aynı firmada aynı kişisel no → 409. Çalışan silinmez, çıkış tarihi verilir. Denetim kaydına ücret ve kimlik **yazılmaz**, yalnız değişen alan adları.
### 2B. Aylık bordro
1. Girdi: dönem, çalışan başına bu ayki temel brüt, fazla mesai / hafta sonu-tatil / gece saati, ek ödeme, netten kesinti (avans). Dönem gelecekteyse veya oran tanımlı değilse (2024-09 öncesi) → 422.
2. Temel brüt önerisi: ay ortasında giriş/çıkış varsa takvim gününe göre oran.
3. Brüt = temel + mesai×saat×1,30 + tatil×saat×1,50 + gece×saat×0,30 + ek. Çalışan payı = %5; vergi matrahı = brüt − pay; vergi = dilimler (ikinci işverense %10, muafsa 0); net = brüt − pay − vergi − kesinti. Hepsi cent.
4. Net eksiyse → 422. Tam zamanlı, tam ay ve brüt < asgari ücretse bilinçli onay ister; işveren payı asgari ücretten.
5. Önizleme sunucuda hesaplanır, kayıtta **yeniden** hesaplanır; önizleme toplamı ile kayıt toplamı farklıysa 409.
6. Tek işlemde fiş (ayın son günü, ay bitmediyse bugün): Borç 5110 brüt, 5120 işveren payı; Alacak 2310 net, 2320 vergi, 2330 katkılar, 1310 avans kesintisi. Satırlar değişmez saklanır (ad, no, oran sürümü dahil). *Hata:* tamamı geri.
7. Aynı dönem için ikinci canlı bordro → 409. Düzeltme: iptal (ters kayıt) + yeni bordro. Ödemesi kayıtlı bordro önce ödemesi iptal edilmeden iptal edilemez.
8. Ödeme: "maaşlar" Borç 2310; "vergi ve katkı" Borç 2320+2330; Alacak kasa/banka. Her biri bir kez.
### 2C. Mükellefin telefonu
1. Yetki hesap başınadır ve **varsayılan kapalıdır**: büro "gelir-gider ve bordro görebilir" açmadıkça telefon yalnız fatura gönderir. Yetki her istekte veritabanından okunur; kapatılınca anında biter. Davet koduyla bağlanan eski telefonlarda hep kapalı.
2. Özet: seçili ayın geliri, gideri, farkı; son 6 ay; KDV; alacak/borç; en büyük giderler; yaklaşan son günler; bekleyen belge. Rakamlar deftere işlenmiş kayıtlardır; ay kilitli değilse "geçici" yazar.
3. Tazeleme: açılışta, öne gelince ve açıkken dakikada bir. Ulaşılamazsa son özet saatiyle gösterilir; bordro telefonda **saklanmaz**. Çıkışta özet silinir.
4. Bordro: dönem listesi → çalışanlar → bordro kâğıdı (yazdır/PDF).
5. İstek: tür (bordro, çalışma belgesi, KDV beyanı, hesap ekstresi, vergi durumu, başka), not. Büro panelinde "Müşteri istekleri" listesine düşer. Büro yazıyla ve/veya PDF/JPEG/PNG dosyayla yanıtlar ya da gerekçeyle reddeder. Açık istek sınırı firma başına 20.
6. Dosya veritabanında saklanır (yedeğe girer), yalnız o firmanın yetkili telefonuna verilir.
### 2D. ATK dosyası hazırlama
1. Tür: bordro, alış defteri, satış defteri, KDV beyanı (kutu özeti; sitede elle yazılır). Yalnız KDV mükellefi (bordro hariç).
2. Denetim: **hata** (kararsız KDV, bekleyen belge, geçersiz/eksik vergi no, KDV fişi, bordro yok) varsa onay kapalı; **uyarı** gösterilir.
3. Dosya: büro EDI'den indirdiği Mostra dosyasını bir kez yüklediyse program onun kutu numarası/başlık satırını tanıyıp içine yazar; tanıyamazsa reddeder. Mostra yoksa aynı sütunlarla kendi dosyasını üretir ve bunu açıkça söyler.
### 2E. Onay ve yükleme
1. Son ekran: firma, dönem, tür, satır sayısı, toplamlar, uyarılar. 2. Muhasebeci **parolasını** yazıp onaylar. 3. Onay; verinin özeti (SHA-256), dosyanın kendisi, kişi ve saatle değişmez saklanır; yanlış parola → kayıt yok. 4. Dosya ancak onaydan sonra iner. 5. Muhasebeci EDI'ye yardımlı pencereyle ya da elle yükler, onay numarası ve gününü programa yazar. 6. Onaydan sonra defter değişirse kayıt "veri değişti" olur; yeni onay "düzeltme" sayılır.

### 2F. Büro dışından erişim (güvenli tünel, Yigit'in seçimi)
1. Masaüstü program ikinci bir kapı açar: `127.0.0.1:47821`. Girdi: yalnız bu bilgisayardaki tünel programı (cloudflared). *Kapı açılamazsa:* günlüğe yazılır, büro ve Wi-Fi kullanımı sürer, dış erişim kapalı kalır.
2. Bu kapı **yalnız telefon yollarını** verir; büro paneli, büro girişi ve büro API'si 403. `X-Forwarded-Proto: https` yoksa 403.
3. İstemci adresi `CF-Connecting-IP`'den alınır; istek sınırı ve giriş kilidi kişiye göre işler.
4. Tünel yanlışlıkla ana kapıya bağlanırsa: yerelden gelen ama vekil başlığı (`cf-ray`, `cf-connecting-ip`, `x-forwarded-for`, `forwarded`) taşıyan istek dışarıdan sayılır, panel yine kapalıdır.
5. Telefon, alan adı yazılınca adresi kendiliğinden `https://` yapar; HTTP yalnız büro içi adreslerde çalışır.
6. Cloudflare anahtarı programa girilmez ve saklanmaz. Kurulum: `docs/BURO_DISI_ERISIM.md`. Trafik Cloudflare'de çözülüp yeniden şifrelenir; Cloudflare teknik olarak içeriği görebilir.

## 3. Hata kataloğu → önlem → test (`v3:` = `app/test/v3.test.ts`, `mobil:` = `mobile/test/core.test.ts`)
| Grup | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Aynı kişi iki kez / geçersiz kişisel no | benzersizlik + biçim | v3: çalışan |
| Veri | Aynı ay iki bordro | tetikleyici | v3: bordro fişi |
| Veri | Bordro iptal, ödemesi duruyor | 409 | v3: ödeme |
| Veri | Onaydan sonra defter değişti | özet karşılaştırma | v3: onay |
| Veri | Eksik vergi no ile dosya | hata, onay kapalı | v3: denetim |
| Sayısal | Dilim sınırı, yuvarlama, eksi net | tamsayı cent, bilinen örnekler, rastgele denge | v3: vergi örnekleri |
| Saat | Gelecek dönem, ay ortası giriş | red, takvim günü | v3: dönem |
| Ayar/mevzuat | Oran değişir | tarihli kural tablosu; kontrol tarihinden sonraki yılda uyarı | v3: dönem |
| Ayar | Tanınmayan Mostra | red, dosya yazılmaz | v3: şablon |
| Yetki | Başka firmanın bordrosu/dosyası | firma oturumdan, istekten değil | v3: yalıtım |
| Yetki | Kasiyer hesabı maaşları görür | yetki varsayılan kapalı, anında kapanır | v3: yalıtım |
| Sır | Denetim kaydına maaş/kimlik sızar | yalnız alan adı/id | v3: çalışan |
| Sır | Excel formül enjeksiyonu | değerler metin hücresi | v3: şablon |
| Sır | EDI parolası | hiç istenmez, saklanmaz | tasarım |
| Ağ | Telefon çevrimdışı | son özet + saat, bordro saklanmaz | mobil: önbellek |
| Ağ | Ofis Wi-Fi'ında HTTP dinlenebilir | LAN'da kalan bilinen risk; dış erişimde HTTPS zorunlu | guvenlik: https |
| Ağ/yetki | Tünelden büro paneline girilmesi | ayrı kapı, yalnız telefon yolları | v3: yalıtım |
| Ayar | Tünel ana kapıya bağlanır | vekil başlığı olan istek dış sayılır | v3: tünel yanlış kapı |
| Sır | Alan adı `http://` ile yazılır, parola açık gider | telefon https'e çevirir, sunucu HTTP'yi reddeder | mobil: sunucu adresi |
| Limit/ban | Bütün dış telefonlar tek IP görünür, biri herkesi kilitler | adres Cloudflare başlığından | v3: tünel yanlış kapı |
| Yeniden başlatma | Bilgisayar kapalı/uykuda | telefon son özeti saatiyle gösterir, fatura sırada bekler | mobil: önbellek |
| Limit/ban | İstek yağmuru, büyük dosya | 20 açık istek, 10 MB, dakikalık sınır | v3: istek |
| Yeniden başlatma | Yarım bordro | tek işlem | v3: bordro fişi |
| Eşzamanlılık | Çift tıklama | istek anahtarı + tetikleyici | v3: bordro fişi |
| Test-canlı | Gerçek Mostra elimizde yok | örnek şablonla test; ilk yüklemede ATK denetim ekranı kontrol edilir | **elle, gerçek EDI'de denenmedi** |
| Kullanıcı | Onaylamadan yüklemek / yanlış firma | onaysız dosya inmez, son ekranda firma ve dönem | v3: onay |
| Kullanıcı | Asgarinin altında ücret | bilinçli onay | v3: asgari ücret |

## 4. Bu sürümde olmayanlar
(Banka ekstresi, demirbaş, KDV devri, döviz, yatırım kutuları ve telefona bildirim V4 ile geldi: `KALAN_KONULAR_V4.md`.) İthalat kutuları, KDV mükellefi olmayan firmanın üç aylık defteri, isteğe bağlı ek emeklilik payı, izin takibi. (EDI'ye çalışan kaydı ve diğer beyanlar geldi: `DIGER_BEYANLAR.md`.)
