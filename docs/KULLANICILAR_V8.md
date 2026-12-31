# Birden çok kullanıcı ve yetki (V8)

Kod bu belgeye göre yazılır. Değişiklikte belge ve testler birlikte güncellenir.

İstek (Yigit, 30.12.2026): "Tüm eksikleri giderelim". Bu işin payı: büroda birden çok kişi kendi hesabıyla çalışsın, herkes yalnız yetkili olduğu işi yapsın.

## 1. Kurallar
- Her çalışanın kendi hesabı vardır. Ortak parola kullanılmaz; kaydı kimin girdiği bellidir.
- Denetim **sunucudadır**. Panel yalnız kolaylık için düğme gizler; gizlenmesi unutulan düğme de sunucuda reddedilir.
- Yetki tek listededir: `app/src/core/yetki.ts` → `ROUTES`. **Listede olmayan büro ucu herkese kapalıdır** (yöneticiye de) ve test başarısız olur.
- Rol ve firma izni her istekte veritabanından okunur; değişiklik açık oturumda hemen geçerlidir.
- Hesap silinmez, **kapatılır**. Eski kayıtlardaki adı durur.
- Yetkisiz firma "bulunamadı" der (404); varlığı açıklanmaz. Yetkisiz iş 403 döner.

### Roller
| Yetki (`Perm`) | Kapsadığı iş | Yönetici `owner` | Muhasebeci `accountant` | Veri girişi `assistant` | Yalnız görme `viewer` |
|---|---|---|---|---|---|
| `self` | Kendi parolası, iki adımı, oturumları | ✓ | ✓ | ✓ | ✓ |
| `view` | Defter, rapor, belge, arşiv, özet | ✓ | ✓ | ✓ | ✓ |
| `entry` | Belge yükleme, alış, satış, ödeme, banka, kasa dosyası, belge talebi, müşteri isteğine yanıt; fatura kesme, teklif, ürün, sayım ve fire, alıştan stoğa, kasa klasöründeki dosyayı işleme | ✓ | ✓ | ✓ | |
| `accounting` | İptal, elle fiş, KDV kararı değiştirme, ay kilidi, hesap planı, açılış, veri aktarımı, demirbaş, devreden KDV, dosya geri alma; iade belgesi, fatura bilgileri, stok hareketi iptali, stok değerini deftere yazma, kasa klasörünü seçme | ✓ | ✓ | | |
| `payroll` | Çalışanlar ve bordro (görme dahil) | ✓ | ✓ | | |
| `filing` | Vergi dairesi dosyaları ve onayı, diğer vergiler (üç aylık, yıllık, stopaj, EDI çalışan kaydı) (görme dahil) | ✓ | ✓ | | |
| `clients` | Müşteri hesabı, davet, cihaz, gelir gider izni | ✓ | ✓ | | |
| `companies` | Firma ekleme, aktarma, bilgilerini değiştirme | ✓ | ✓ | | |
| `office` | Kullanıcılar, yedek, abonelik, telefon adresi, ağ izni | ✓ | | | |

Firma izni: "bütün firmalar" ya da seçilen firmalar. Yönetici hep bütün firmaları görür. Yeni firma eklemek ve listeden aktarmak bütün firmaları görmeyi gerektirir.

### Uç kapsamı
`ROUTES` değeri `yetki` ya da `yetki@kapsam` biçimindedir.
| Kapsam | Anlamı |
|---|---|
| (yok) | Yol `/api/companies/:id…` ile başlar; firma izni yoldaki numaradan **kendiliğinden** denetlenir. Başka yolda kapsam yazılmazsa uç kapalıdır |
| `all` | Bütün firmaları gören kullanıcı gerekir |
| `invite`, `device`, `login` | Kaydın firması veritabanından bulunur ve denetlenir |
| `filter` | Uç, `access` ile sonucu kendisi süzer; her biri için sızıntı testi zorunludur |
| `none` | Firma verisi içermez |

Yeni uç ekleyen: (1) `ROUTES`'a bir satır yazar, (2) `/api/companies/:id/…` yolunu yeğler, (3) `:id2` kaydının o firmaya ait olduğunu serviste denetler, (4) panelde düğmeyi `can('yetki')` ile gösterir.

## 2. Algoritma
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| A. Geçiş (açılışta) | Eski veritabanı | `users` tablosuna `role`, `all_companies`, `disabled_at`, `must_change_pw`; `user_companies` tablosu. **Var olan kullanıcılar yönetici** ve bütün firmalara yetkili olur; parola, iki adım, oturum ve kayıtlar değişmez | Tek işlemdir: yarıda kalırsa tamamı geri alınır, program açılmaz, eski veri aynen durur |
| B. İlk hesap | Boş veritabanı | İlk kullanıcı yönetici; sonraki her hesabın varsayılanı en dar rol (`viewer`, firma izni yok) | – |
| C. Kullanıcı ekle | Yöneticinin parolası, ad, e-posta, rol, firmalar | Hesap ve **bir kez gösterilen** geçici parola; denetim kaydı | Parola yanlışsa, e-posta kullanılıyorsa, rol ya da firma geçersizse, firma seçilmemişse hiçbir şey yazılmaz |
| D. İlk giriş | E-posta, geçici parola | Oturum açılır, yalnız `self` uçları çalışır | Yeni parola belirlenmeden diğer her uç 403 `PASSWORD_CHANGE_REQUIRED` |
| E. Giriş | E-posta, parola, varsa kod | Oturum | Kapalı hesap: parola doğruysa "hesabınız kapatıldı", yanlışsa genel ileti. Oturum açılmaz |
| F. Kapı (`createApp`) | Oturum, uç, yoldaki firma | 1) hesap açık mı 2) uç listede mi 3) parola değişmeli mi 4) rol yetkili mi 5) ağ uygun mu 6) firma izni var mı 7) abonelik | İlk olumsuzda durur; gövde okunmaz, hiçbir şey yazılmaz |
| G. Süzme | `access` | Firma listesi, Bugün, arama ve toplu talep yalnız izinli firmalarla | Toplu talepte bir firma bile izinsizse hiçbiri yazılmaz |
| H. Yetki değiştir | Yöneticinin parolası, rol, firmalar, ekranda görülen sürüm (`rev`) | Yeni yetki; denetim kaydı | Başka yönetici arada değiştirdiyse 409, üzerine yazılmaz. **Kimse kendi rolünü değiştiremez** |
| I. Kapat | Kullanıcı | Hesap kapanır, açık oturumları hemen sonlanır | Kendi hesabı kapatılamaz; böylece en az bir açık yönetici kalır. Yeniden açmak yönetici parolası ister |
| J. Parolasını yenile | Yöneticinin parolası, kullanıcı | Yeni geçici parola; iki adım kapanır, oturumlar sonlanır | Kendi hesabı için kullanılamaz (Ayarlar'dan değiştirir) |
| K. Yönetici parolasını unuttu | Bilgisayar başında "Parolamı unuttum" | En eski **açık yöneticinin** parolası yenilenir | Açık yönetici yoksa değişiklik yapılmaz, hata yazılır |
| L. Bürodaki diğer bilgisayarlar | Yöneticinin parolası, aç/kapat | Açıkken aynı yerel ağdaki bilgisayar paneli tarayıcıdan açar | Varsayılan **kapalı**. Ayar okunamazsa kapalı |

### L'nin ayrıntısı
Masaüstü programında panel bugüne kadar yalnız kurulu olduğu bilgisayardan açılıyordu. Ağ içi bağlantı şifresizdir (http), bu yüzden:
- yalnız özel ağ adreslerinden (`10.`, `172.16-31.`, `192.168.`, IPv6 yerel) gelen doğrudan istek kabul edilir; tünelden ve vekilden gelen kabul edilmez,
- `office` yetkisi isteyen uçlar (kullanıcı, yedek, kurtarma kodu, ağ izni) yine **yalnız kurulu bilgisayardan** çalışır,
- ekranda "yalnız büronun kendi ağında açın, misafir Wi-Fi'da açmayın" yazar.
Kiralık sunucuda (HTTPS) bu ayar gerekmez ve görünmez.

## 3. Hata kataloğu
Testler: `app/test/kullanici.test.ts`.

| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Geçişte tek kullanıcı yetkisiz kalır, büro kilitlenir | Var olanlar yönetici olur; sütun ve değer aynı işlemde | "geçiş: eski veritabanı" |
| Veri | Geçiş yarıda kalır, sonraki açılışta "sütun var" diye atlanır | Tek işlem | "geçiş: yarıda kalırsa" |
| Veri | Geçiş ikinci açılışta yeniden yönetici yapar | Yalnız sütun eklenirken çalışır | "geçiş: ikinci açılış" |
| Veri | Bir firmanın yolunda başka firmanın kayıt numarası yazılır | Servisler kaydı firma ile birlikte arar | "başka firmanın kaydı" |
| Veri | Arama ya da Bugün izinsiz firmayı gösterir | Sorguda süzülür (sınırdan önce) | "sızıntı: liste, arama, bugün" |
| Veri | Aramada çalışan adı bordro yetkisi olmayana görünür | `payroll` yoksa sorgulanmaz | aynı test |
| Veri | Aynı e-posta iki kez | Benzersiz alan, 409 | "kullanıcı ekleme" |
| Ağ | Kullanıcı eklendi, yanıt gelmedi, parola görülmedi | Yeniden denemede "e-posta kullanılıyor"; listede görünür, parolası yenilenir | "kullanıcı ekleme" |
| Ağ | Tünel üzerinden panel açılır | Tünel ve vekil başlığı olan istek ağ izninden yararlanamaz | "ağ izni" |
| Ağ | Bürodaki şifresiz ağda yedek kodu ya da kullanıcı yönetimi dinlenir | `office` uçları yalnız kurulu bilgisayarda | "ağ izni" |
| Limit/ban | Bir çalışanın yanlış denemeleri başkasını kilitler | Sayaç hesap + adres başına; yönetici parola yenileyince o hesabın sayacı sıfırlanır | "parola yenileme" |
| Limit/ban | Açık oturumdan yönetici parolası denenir | Parola tekrarında 5 yanlışta 15 dakika kilit | "yönetici parolası" |
| Saat | Kapatılan hesabın 12 saatlik oturumu sürer | Kapatınca oturum sonlanır, ayrıca her istekte hesap durumu okunur | "kapatma" |
| Ayar | Ağ izni bozuk yazılmış | Yalnız `1` açık sayılır | "ağ izni" |
| Ayar | Veritabanında bilinmeyen rol | Hiçbir yetki verilmez | "bilinmeyen rol" |
| Sırlar | Geçici parola günlüğe ya da denetim kaydına yazılır | Yalnız yanıtta; kayıtta yalnız kullanıcı numarası | "sır taraması" |
| Sırlar | Yönetici çalışanın parolasını bilmeyi sürdürür | İlk girişte değiştirmek zorunlu | "ilk giriş" |
| Yeniden başlatma | Program eski sürüme döner | Eski sürüm rolleri tanımaz, herkes tam yetkili olur. **Eski sürüme dönülmez**; dönülürse önce diğer hesaplar kapatılır | belgelendi |
| Yeniden başlatma | Eski yedek geri yüklenir, kapatılmış hesap açılır | Geri yükledikten sonra kullanıcı listesi kontrol edilir | belgelendi |
| Eşzamanlılık | İki yönetici aynı kişiyi aynı anda değiştirir | `rev` karşılaştırması, 409 | "eşzamanlı değişiklik" |
| Eşzamanlılık | İki yönetici birbirini kapatır | İşlem içinde yapanın hâlâ açık yönetici olduğu yeniden denetlenir | "son yönetici" |
| Eşzamanlılık | Yetki, istek sürerken alınır | Başlamış istek tamamlanır, sonraki istek reddedilir | belgelendi |
| Sayısal | Firma numarası metin, eksi ya da tekrar | Tam sayı denetimi, tekrar atılır, var olmayan firma reddedilir | "kullanıcı ekleme" |
| Test-canlı farkı | Yeni uç yetkisiz eklenir | Listede yoksa 403; test uç listesi ile `ROUTES`'u iki yönlü karşılaştırır | "her uç listede" |
| Test-canlı farkı | Rolün yetkisi sessizce genişler | Rol × uç tablosu bütün uçlarda denenir | "rol × uç" |
| Kullanıcı hatası | Yönetici kendini kapatır ya da rolünü düşürür | Reddedilir | "son yönetici" |
| Kullanıcı hatası | Yanlışlıkla herkese yönetici verilir | Varsayılan rol muhasebeci değil "Veri girişi"; yönetici seçilince uyarı | ekran denemesi |
| Kullanıcı hatası | İşten ayrılanın hesabı açık kalır | Listede son giriş günü yazar | ekran denemesi |
| Kullanıcı hatası | Ortak bilgisayarda oturum açık bırakılır | Oturum sekmeyle kapanır, en çok 12 saat | var olan davranış |

## 4. Bilinen sınırlar
- Bordro yetkisi olmayan kişi tek tek ücretleri göremez, ama defterde ve özette bordro **toplamını** görür. Tek çalışanı olan firmada bu, ücreti belli eder.
- Yardımcı dahil fatura giren herkes deftere yazar; ayrı bir "onaya gönder" adımı yoktur.
- Bilgisayarın başındaki kişi "Parolamı unuttum" ile yönetici parolasını yenileyebilir. Kurulu bilgisayarın Windows oturumu bu yüzden parolalı olmalıdır.
- Arnavutça metinleri anadili Arnavutça olan biri kontrol etmedi.
