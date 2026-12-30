# Abonelik yönetim programı (V10)

Kod bu belgeye göre yazılır. Değişiklikte belge ve testler birlikte güncellenir.

İstek (Yigit, 30.12.2026): "Peki ben bu abonelikleri nerden yöneteceğim"

Okunan anlam: yalnız satıcının (Yigit) kullanacağı, kod bilgisi istemeyen bir ekran. Büroları, deneme ve bitiş tarihlerini, ödemeleri gösterir; abonelik kodu üretir.

## 1. Kurallar
- Ayrı program: **Defteri Yönetim** (`yonetim/`). Müşteriye giden pakette (`desktop/`, `app/`) bulunmaz; paketleme bunu denetler.
- Satıcının kendi bilgisayarında, **internetsiz** çalışır. Hiçbir adrese bağlanmaz.
- Bütün bilgiler (gizli imza anahtarı, bürolar, ödemeler, verilen kodlar) **tek şifreli dosyadadır**: `kasa.dfty`. Şifresiz kopya hiçbir yere yazılmaz.
- Dosyayı iki şey açar: parola ya da kâğıda yazılan **kurtarma kodu**. İkisi de kaybolursa kimse açamaz.
- Her kayıtta dosyanın bir kopyası seçilen yedek klasörüne de yazılır. Klasör seçilmeden uyarı ekranda kalır.
- Gizli anahtar ekranda, günlükte ve hata iletisinde görünmez. Dışarı verilebilen tek şey **açık anahtardır**; o gizli değildir.
- **Kod, kayda geçmeden gösterilmez.** Verilmiş ama kaydı olmayan kod oluşmaz.
- Belirsizlikte (şüpheli tarih, bozuk dosya, başka yerde değişmiş dosya) kod üretilmez.
- Büro silinmez, arşive alınır. Verilen kod geri alınamaz; iade yalnız işaretlenir.
- Program bürolarla konuşmaz. Deneme başlangıcını ve müşteri numarasını büro söyler (Ayarlar ve yedek sayfasında yazar), satıcı girer. Kiralık sunucuda bu kendiliğinden gelebilir (§5).

## 2. Algoritma
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| A. İlk kurulum | Parola (en az 12 karakter, iki kez) | Ed25519 anahtar çifti, şifreli `kasa.dfty`, bir kez gösterilen kurtarma kodu | Dosya zaten varsa kurulmaz, üzerine yazılmaz. Yazılamazsa hiçbir şey oluşmaz |
| B. Kurtarma kodunu doğrula | Kodun son grubu | "Saklandı" işareti | Yanlışsa ilerlemez; program kapanırsa sonraki açılışta uyarı kalır, yeni kod üretilir |
| C. Aç | Parola ya da kurtarma kodu | Bellekte açık kayıtlar | Yanlışsa açılmaz; dosya bozuksa yedekten açma önerilir, dosyaya dokunulmaz |
| D. Kilitle | 15 dakika işlem yok, düğme ya da kapanış | Bellekteki kayıtlar bırakılır | — |
| E. Büro ekle, düzelt | Ad, müşteri numarası (sonradan da olur), iletişim, dil, deneme başlangıcı, not | Büro kaydı | Numaranın sağlaması tutmazsa ya da numara başka bürodaysa kaydedilmez |
| F. Durum hesapla | Dönemler, deneme başlangıcı, bugün | `numara_yok`, `deneme`, `deneme_bitti`, `aktif`, `bitiyor` (≤ 30 gün), `baslayacak`, `bitti`; son gün, kalan gün | Hesap `app/src/core/abonelik.ts` ile aynı işlevlerle yapılır |
| G. Dönem öner | F, süre (1, 2, 3 yıl ya da 1–60 gün ek deneme) | Başlangıç: verilmiş son günün ya da denemenin ertesi günü, geçmişteyse bugün; son gün; arada kapalı kalacak gün sayısı | Verilmiş dönemle çakışma, geçmişte kalan son gün, sınır dışı tarih: kod yok |
| H. Saat denetimi | Bilgisayar tarihi, son kullanılan gün | Bugün | Tarih son kullanılandan geriyse ya da 90 günden çok ileriyse, satıcı bugünün tarihini onaylamadan kod üretilmez |
| I. Kodu üret | G, H, ödeme (tutar, tarih, yol) ya da "sonra ödeyecek" | İmzalı kod; önce kaydedilir (J), sonra gösterilir; üretilen kod açık anahtarla geri okunur | Kayıt yazılamazsa kod gösterilmez, bellekteki kayıt eski hâline döner |
| J. Kaydet | Bütün kayıtlar | Geçici dosya → diske boşalt → eski dosyayı `kopyalar/` içine al → yerine koy → yedek klasörüne kopyala ve geri oku | Dosya son okumadan beri değişmişse yazmaz. Yedek klasörü yoksa kayıt geçerli, kırmızı uyarı çıkar |
| K. İlet | Kod, büronun dili | Kopyalanan hazır ileti (Arnavutça, Türkçe, İngilizce) | Gönderimi satıcı yapar; program ileti göndermez |
| L. Ödeme gir, iade işaretle | Dönem, tutar, tarih, yol | Ödeme kaydı | Tutar okunamazsa ya da tarih geçersiz/ileriyse kaydedilmez |
| M. Numara değişti | Büronun yeni numarası | Kalan her dönem için yeni numaraya kod, ücret yazılmaz | Eski kayıt durur; kaydedilemezse değişmez |
| N. Yedekten aç | Yedek dosyası, parola ya da kurtarma kodu | Kayıtlar yedekteki hâline döner | Önce yedeğin açıldığı denenir; açılmazsa var olana dokunulmaz. Var olan dosya silinmez, `kopyalar/` içine alınır |
| O. Listeyi dışa aktar | Dosya yeri | CSV (kod ve anahtar içermez) | Yazılamazsa ileti |

### Şifreleme
Rastgele 32 baytlık veri anahtarı kayıtları AES-256-GCM ile şifreler. Veri anahtarı iki ayrı kez sarılır: parola ve kurtarma kodu ile (scrypt, N=2^17, r=8, p=1). Parola değişince yalnız sarma değişir; eski yedekler eski parolayla açılır.

## 3. Hata kataloğu
Testler: `yonetim/test/yonetim.test.mjs`, ekran: `yonetim/test/ekran-dene.cjs`.

| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Müşteri numarası yanlış yazılır | Sağlama harfi; küçük harf, boşluk, O/0 düzeltilir | "büro" |
| Veri | Aynı numara iki büroya girilir | Benzersizlik | "büro" |
| Veri | Kasa dosyası bozulur, yarım kalır | GCM denetimi; geçici dosya ve yerine koyma; son 30 kopya | "bozuk dosya", "yarım yazma" |
| Veri | Kod kaydedilmeden verilir | Önce kayıt, sonra gösterme; hata olursa geri alma | "kayıt yazılamazsa" |
| Veri | Üretilen kod büroda çalışmaz | Kod geri okunur; test, kodu gerçek büro programına girer | "uçtan uca" |
| Veri | CSV'de hücre formül olarak çalışır | `= + - @` ile başlayan hücreye tırnak | "dışa aktarma" |
| Ağ | Program dışarıya bilgi gönderir | Ağ isteği yok; dış adresler engelli | "ağ yok", ekran denemesi |
| Limit/ban | Parola denemesi | scrypt her denemeyi yavaşlatır; dış hizmet yok | "parola" |
| Saat | Saat geri | Bugünün tarihi onaylanmadan kod üretilmez | "saat" |
| Saat | Saat ileri (yanlış veriliş günü büronun saatini de ileri iter) | Bugün, onay adımında yazar; 90 gün atlamada onay | "saat" |
| Saat | Gece yarısı, 29 Şubat | Kosova günü; büro programıyla aynı işlev | "dönem önerisi" |
| Ayar | Yedek klasörü seçilmemiş, USB takılı değil, dolu | Kırmızı uyarı; kayıt yine geçerli | "yedek klasörü" |
| Ayar | Yedek klasörü programın kendi klasörü ya da git deposu | Reddedilir (depo herkese açık) | "yedek klasörü" |
| Ayar | Müşteri sürümünde açık anahtar yok, kod çalışmaz | Ayarlar'da açık anahtar ve ne yapılacağı yazar | belge §4 |
| Sırlar | Gizli anahtar ekrana, günlüğe, hataya düşer | Ekrana giden veride alan yok; test bütün yanıtları tarar | "gizli anahtar sızmaz" |
| Sırlar | Gizli anahtar depoya ya da müşteri paketine girer | Dosya uzantısı git'te yok sayılır; müşteri paketlemesi arar ve durur; depo taraması | "müşteri paketi", `abonelik.test.ts` |
| Sırlar | Bilgisayar çalınır | Dosya şifreli; 15 dakikada kilit | "dosyada açık metin yok" |
| Sırlar | Parola unutulur | Kurtarma kodu | "kurtarma" |
| Sırlar | Bilgisayar bozulur | Yedek klasöründeki dosya ve parola yeter | "yedekten açma" |
| Sırlar | Hem dosya hem yedek kaybolur | Yeni anahtar, yeni müşteri sürümü ve bütün bürolara yeni kod gerekir (`ABONELIK_V7.md`, anahtar değişimi) | belgelendi |
| Yeniden başlatma | Kayıt yok sanılıp yeni anahtar kurulur | Dosya varsa kurulum kapalı; eski kopya varsa uyarı | "kurulum" |
| Eşzamanlılık | Program iki kez açılır | Tek pencere kilidi | ekran denemesi |
| Eşzamanlılık | Dosya iki bilgisayardan kullanılır | Yazmadan önce özet karşılaştırılır | "başka yerde değişmiş" |
| Eşzamanlılık | "Kodu üret" iki kez basılır | Çakışan dönem reddedilir; düğme işlem bitene kadar kapalı | "çift basma" |
| Sayısal | Tutar `1.200,50` ya da `1200.50` yazılır | İki biçim de okunur, cent tam sayı; belirsizse reddedilir | "tutar" |
| Sayısal | Son gün bir eksik ya da fazla | Büro programındaki işlev; kopyanın güncelliği test edilir | "kopya güncel", "dönem önerisi" |
| Test-canlı farkı | Kaynakta çalışır, Windows paketinde çalışmaz | Paket gerçek Windows'ta denenir | `.github/workflows/defteri-yonetim.yml` |
| Kullanıcı hatası | Erken yenilemede süre yanar | Başlangıç son günün ertesi günü önerilir | "dönem önerisi" |
| Kullanıcı hatası | Yanlış büroya kod verilir | Kod numaraya bağlıdır, başka büroda çalışmaz | "uçtan uca" |
| Kullanıcı hatası | Yanlışlıkla ödendi işaretlenir | Ödeme yeniden yazılabilir | "ödeme" |
| Kullanıcı hatası | Büro "Yedekle ve yeni başlat" der, numara değişir | M adımı | "numara değişti" |

## 4. Satışa çıkarken
1. Program açılır, parola belirlenir, kurtarma kodu kâğıda yazılır, yedek klasörü (USB bellek gibi) seçilir.
2. Ayarlar'daki **açık anahtar** kopyalanıp geliştirmeye verilir; `app/src/core/abonelik-ayar.ts` içine yazılır ve müşteri paketi yeniden üretilir. Açık anahtar gizli değildir. Parola, kurtarma kodu ve `kasa.dfty` kimseye gönderilmez.
3. Bu sürümden önce verilen paketlerde abonelik denetimi kapalıdır.

Eski komut satırı betikleri (`abonelik-anahtar.mjs`, `abonelik-uret.mjs`) kaldırıldı: müşteri paketine giriyorlardı ve kayıt tutmuyorlardı.

## 5. Kiralık sunucuya geçilirse
| Konu | Bugün | Kiralık sunucuda |
|---|---|---|
| Kod üretme ve kayıtlar | Bu program | Aynı program; gizli anahtar sunucuya **konmaz** |
| Kodu büroya ulaştırma | Satıcı iletiyle gönderir, büro yapıştırır | Program kodu büronun adresine kendisi koyabilir |
| Deneme başlangıcı, müşteri numarası | Elle girilir | Sunucudan okunabilir |
| Denetimi aşma | Teknik bilen aşabilir | Dosyalar satıcıda olduğu için aşılamaz |

Son iki sütundaki "kendisi koyma" ve "okuma" bu sürümde **yoktur**; sunucu seçilince eklenir.

## 6. Bilinen sınırlar
- Dosyayı ele geçiren ve parolayı bilen herkes kod üretebilir. Zayıf parola korumayı düşürür.
- Bilgisayarda zararlı yazılım varsa, program açıkken bellekteki anahtar okunabilir.
- Paket imzasızdır; Windows ilk açılışta uyarır.
