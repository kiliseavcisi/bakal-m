# Yıllık abonelik (V7)

Kod bu belgeye göre yazılır. Değişiklikte belge ve testler birlikte güncellenir.

İstek (Yigit, 30.12.2026, sesli görüşme): "Verilerini okuyabilecek ama yeni veri geçiş yapamayacak."
Okunan anlam: abonelik yıllıktır; yenilemeyen büro eski kayıtlarını okur, yeni veri giremez.

## 1. Kurallar
- Ödeyen muhasebe bürosudur (`URUN_VE_SATIS.md` §1). Bir büro = bir veritabanı = bir abonelik. Mükellefler ödeme yapmaz.
- Abonelik, **imzalı bir abonelik koduyla** tutulur (Ed25519). Gizli anahtar yalnız satıcıdadır; programda yalnız açık anahtar bulunur. Büro bilgisayarında ve kiralık sunucuda aynı çalışır, internet ve ödeme şirketi gerektirmez.
- Son gün **dahildir**. Gün Kosova saatine göredir (`Europe/Belgrade`). Ek süre yoktur; gerekirse satıcı daha uzun kod verir.
- Abonelik bitince **hiçbir veri silinmez, gizlenmez**. Okuma, arama, rapor, dosya indirme ve yedek açık kalır. Saklama süresi ayrı konudur.
- Belirsizlikte (bozuk kayıt, okunamayan durum) güvenli taraf: **okuma açık, yeni veri kapalı**.
- Açık anahtar tanımlı değilken denetim kapalıdır (deneme sürümü): bugünkü davranış değişmez. Anahtar satışa çıkarken tanımlanır (§5).
- Anahtar tanımlıyken hiç kodu olmayan kurulum da salt okunurdur. Deneme süresi isteniyorsa satıcı kısa süreli kod verir.
- Ücret ve iletişim bilgisi tek dosyadadır (`app/src/core/abonelik-ayar.ts`), boşken ekranda ücret yazmaz.

### Bittiğinde açık ve kapalı olanlar
| Açık | Kapalı |
|---|---|
| Bütün okuma uçları (GET): defter, rapor, belge, arşiv paketi, bordro, telefon özeti | Diğer bütün yazma uçları: fatura, satış, ödeme, fiş, iptal, bordro, banka ve kasa dosyası, açılış, firma ekleme, veri aktarımı, dönem kilidi, ATK onayı, belge talebi |
| Giriş, çıkış, telefonla giriş, giriş e-postası, telefon adresi, parola, iki adımlı giriş, oturum kapatma | Yeni müşteri hesabı ve davet |
| Yedek alma, kurtarma kodu | Telefondan belge ve istek gönderme |
| Abonelik kodu girme | |
| Erişim kapatma (cihaz, davet, müşteri hesabı) ve müşteri parolasını yenileme, gelir gider yetkisi | |

İzin listesi kullanılır: listede olmayan her yazma ucu **kendiliğinden kapalıdır**. Yeni eklenen uç unutulursa açık değil kapalı kalır.

## 2. Algoritma
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| A. Anahtar üret (satıcı, bir kez; `scripts/abonelik-anahtar.mjs`) | Depo dışında bir klasör, parola | Parolayla şifreli gizli anahtar dosyası, ekranda açık anahtar | Klasör deponun içindeyse, dosya varsa ya da parola kısaysa durur; üzerine yazmaz |
| B. Müşteri numarası | Büronun veritabanı | `DFT-XXXX-XXXX-XXXX` (son harf sağlama) bir kez üretilir, saklanır | Yazılamazsa durum "bilinmiyor": salt okunur |
| C. Kod üret (satıcı; `scripts/abonelik-uret.mjs`) | Gizli anahtar, müşteri numarası, başlangıç, yıl sayısı (1) | `DFT1.…` kodu; ekranda başlangıç ve son gün | Numaranın sağlaması tutmazsa, tarih geçersizse, anahtar açılmazsa kod üretilmez |
| D. Kodu gir (panel, Ayarlar) | Kod metni | Doğrulanıp eklenen abonelik satırı (yalnız ekleme) | İmza, biçim, müşteri numarası, tarih ya da süre tutmazsa reddedilir; var olan abonelik aynen kalır. Aynı kod ikinci kez: değişiklik yok |
| E. Bugünü bul | Bilgisayar saati, son görülen gün | `max(saat, son görülen gün)` | Saat geri alınmışsa son görülen gün geçerli |
| F. Durumu hesapla | Abonelik satırları (her biri yeniden doğrulanır), E | `active`, `ended`, `none`, `unknown`, `off`; bitişik dönemler birleştirilmiş son gün, kalan gün | Doğrulanamayan satır sayılmaz; hata → `unknown` = salt okunur |
| G. Kapı (`createApp`) | Yöntem, uç, F | GET ve izin listesi geçer; gerisi yalnız `active`/`off` iken | `402 SUBSCRIPTION_ENDED`; gövde okunmaz, hiçbir şey yazılmaz |
| H. Uyar (panel) | F | 30 gün kala sarı, bitince kırmızı şerit; müşteri numarası ve kod kutusu | Durum okunamazsa şerit çıkmaz, kapı yine sunucudadır |
| I. Telefon | `readOnly` ve 402 | "Muhasebecin şu an yeni belge ve istek alamıyor" yazısı. Uygulama fotoğrafı saklar, saatte bir yeniden dener; kuyruğu olmayan tarayıcı sayfasında (`/m`) çekim düğmeleri kapanır | Fotoğraf silinmez; abonelik yenilenince kendiliğinden gider |

Telefonda abonelikten ve ödemeden **söz edilmez**: büronun borcu mükellefe açıklanmaz.

### Saat kuralı (E'nin ayrıntısı)
1. Abonelik geçerliyken görülen gün saklanır ve geri gitmez.
2. Bilgisayar saati yanlışlıkla ileri kayarsa abonelik bitmiş görünür. Saat düzelince yeniden açılsın diye "bitti" günü hemen saklanmaz; **üç ayrı günde** görülürse kesinleşir.
3. Yeni kod girilince son görülen gün, kodun veriliş gününe döner. Yanlış saat yüzünden kilitlenen büro böyle kurtarılır.

### Yenileme
Erken yenilemede satıcı başlangıcı eski dönemin ertesi günü verir; süre kaybolmaz. Program bitişik ve çakışan dönemleri birleştirir. Bittikten sonra yenilenirse yeni dönem ödeme günü başlar.

## 3. Hata kataloğu
Testler: `app/test/abonelik.test.ts`, telefon: `mobile/test/queue.test.ts`.

| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Kod kopyalanırken boşluk ya da satır sonu girer | Boşluklar atılır | "kod girme" |
| Veri | Kodun bir harfi değişmiş, başka anahtarla imzalanmış | İmza tutmaz, reddedilir | "sahte ve bozuk kod" |
| Veri | Başka büronun kodu | Müşteri numarası karşılaştırılır | "başka büro" |
| Veri | Veritabanına elle satır eklenir | F'de imza her seferinde yeniden doğrulanır | "elle eklenen satır" |
| Veri | Abonelik tablosu okunamaz | `unknown`: okuma açık, yazma kapalı | "durum okunamıyor" |
| Veri | Bitince veri silinir ya da görünmez | Silen kod yok; GET uçları kapıya girmez | "bütün uçlar" |
| Ağ | İnternet yok | Kod çevrimdışı doğrulanır | kod taraması: dış adres yok |
| Ağ | Kayıt gitti, yanıt gelmedi, bu arada süre bitti | Kayıt durur; yeniden denemede 402 gelir, kayıt listede görünür | belgelendi |
| Limit/ban | Dış hizmet yok. Kod deneme saldırısı | İmza tahmin edilemez; büro girişi ve istek sınırı var | "giriş gerekir" |
| Saat | Saat geri alınıp süre uzatılır | E: son görülen gün | "saat geri" |
| Saat | Saat ileri kayar, sonra düzelir | Üç gün kuralı | "saat ileri" |
| Saat | Gece yarısı ve yaz saati | Yalnız takvim günü, Kosova saati | "son gün dahil" |
| Saat | 29 Şubat başlangıcı | Bir yıl sonraki 28 Şubat son gündür | "yıl hesabı" |
| Ayar | Açık anahtar bozuk yazılmış | `unknown`: salt okunur ve günlükte uyarı; biçimi test denetler | "bozuk anahtar", "ayar dosyası" |
| Ayar | Anahtar unutulur, denetimsiz satılır | Ayarlar'da "abonelik denetimi kapalı" yazar; paketleme uyarır | "anahtar yok" |
| Sırlar | Gizli anahtar depoya girer (depo herkese açık) | Betik depo içine yazmaz, dosya parolayla şifreli; depo taraması | "betikler", "gizli anahtar yok" |
| Sırlar | Anahtar parolası komut satırında ya da günlükte görünür | Yalnız ortam değişkeni; çıktıya yazılmaz | "betikler" |
| Sırlar | Gizli anahtar kaybolur ya da sızar | Programda birden çok açık anahtar olabilir; yenisi eklenir, eskisi çıkarılır | "anahtar değişimi" |
| Yeniden başlatma | Durum unutulur | Satırlar ve son gün veritabanında; yedekle taşınır | "yeniden açma" |
| Yeniden başlatma | Eski yedek geri yüklenir, yeni kod kaybolur | Müşteri numarası aynı kalır, kod yeniden girilir | "yeniden açma" |
| Eşzamanlılık | Kod iki sekmeden aynı anda girilir | Benzersiz kod kimliği, tek işlem | "kod girme" |
| Eşzamanlılık | Sıradaki belge okumaları süre bitince kalır | Önceden gelen belgenin okunması sürer; yeni veri sayılmaz | belgelendi |
| Sayısal | Kalan gün bir eksik ya da bir fazla | UTC gün farkı; son gün 0 | "son gün dahil" |
| Sayısal | Süre yanlışlıkla 10 yıl yazılır | En çok 3 yıl + 31 gün kabul edilir | "tarih sınırları" |
| Test-canlı farkı | Deneme anahtarıyla satış | Test anahtarı her denemede yeniden üretilir, dosyada durmaz | "gizli anahtar yok" |
| Test-canlı farkı | Yeni yazma ucu kapıya bağlanmaz | İzin listesi; test bütün uçları tek tek dener | "bütün uçlar" |
| Kullanıcı hatası | Müşteri numarası yanlış yazılır | Sağlama harfi | "müşteri numarası" |
| Kullanıcı hatası | Yenileme unutulur | 30 gün önceden şerit | ekran denemesi |
| Kullanıcı hatası | "Yedekle ve yeni başlat" yeni numara üretir | Eski veri klasöründe eski numara durur; satıcı yeni kod verir | belgelendi |

## 4. Bilinen sınırlar
- Program büronun kendi bilgisayarındaysa, teknik bilgisi olan biri kaynak dosyayı değiştirip denetimi kaldırabilir. Kesin koruma kiralık sunucudadır, çünkü orada dosyalar satıcıdadır.
- Verilen kod süresi dolmadan geri alınamaz. İade olursa kod süresinin sonuna kadar çalışır.
- Aynı müşteri numaralı veritabanı kopyalanırsa kopya da çalışır.

## 5. Satışa çıkarken
1. `ANAHTAR_PAROLASI=… node app/scripts/abonelik-anahtar.mjs KLASOR` ile anahtar üretilir. Dosya ve parola iki ayrı güvenli yerde saklanır; kaybolursa yeni kod üretilemez.
2. Ekrana gelen açık anahtar `app/src/core/abonelik-ayar.ts` içindeki `PUBLIC_KEYS` listesine yazılır, yeni sürüm çıkar.
3. Ücret (`PRICE_CENTS`) ve iletişim (`CONTACT`) aynı dosyaya yazılır.
4. Her ödemede `ANAHTAR_PAROLASI=… node app/scripts/abonelik-uret.mjs --anahtar DOSYA --musteri DFT-… --baslangic YYYY-AA-GG` ile kod üretilip büroya gönderilir.

Ödeme şirketi seçilirse yalnız C adımı otomatikleşir: ödeme bildirimi aynı kodu üretir. Program tarafı değişmez.

## 6. Açık konular
- Ücret, ödeme yolu ve deneme süresi Yigit'in kararı.
- Kiralık sunucuda her büroya ayrı veritabanı varsayıldı. Tek veritabanında birden çok büro olursa abonelik satırına büro kimliği eklenir.
- Arnavutça metinleri anadili Arnavutça olan biri kontrol etmedi.
