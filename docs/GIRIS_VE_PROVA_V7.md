# Giriş, kolay ulaşım ve gönderim provası (V7)

Kod bu belgeye göre yazıldı. Değişiklikte belge ve testler birlikte güncellenir.

## 1. Gözden geçirmede bulunanlar
| Yer | Eksik | Karar |
|---|---|---|
| Büro girişi | Yanlış denemeden sonra ne kadar bekleneceği yazmıyor | Kalan dakika yazılır |
| Büro girişi | Yazılan parola görülemiyor, Caps Lock fark edilmiyor | "Parolayı göster" ve Caps Lock uyarısı |
| Büro girişi | Parolasını ya da telefonunu kaybeden ne yapacağını bulamıyor | Giriş sayfasında "Giremiyor musunuz?" |
| Büro girişi | İki adımda kod istenince ekran belirsiz | Ayrı adım: yalnız kod alanı, "Geri" |
| Büro girişi | E-posta sabit (`muhasebeci@demo.local`), değiştirilemiyor | Ayarlar'da değiştirilir; giriş sayfası son kullanılanı hatırlar |
| Telefon girişi | Bir kişinin yanlış denemeleri **bütün** müşterileri bir saat kilitleyebiliyor (toplam 50 sınırı) | Toplam sınır kalktı, §2B |
| Telefon girişi | Kullanıcı adını bilen biri o müşteriyi sürekli kilitleyebiliyor | Kilit kişi + adres başına |
| Telefon girişi | Oturum düşünce neden giriş istendiği yazmıyor | Not gösterilir |
| Telefon uygulaması | Adres, ad ve parola elle yazılıyor; klavye düğmeyi örtebiliyor | Muhasebecinin mesajı yapıştırılır; ekran kayar |
| Hesap açma | Müşteriye verilecek kartta **adres yok** | Adres, ad ve parolayı içeren hazır mesaj |
| Panel | Firma menüsü 13 maddelik düz liste, aranan iş zor bulunuyor | Beş başlık altında gruplanır, §2E |
| Panel | Bir firmanın ayını tek bakışta gösteren sayfa yok | Firma özeti, §2F |
| Panel | Fatura, müşteri ya da çalışan aranamıyor | Her sayfadan "Ara" (Ctrl+K), §2E |

## 2. Algoritma
### A. Büro girişi
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Sayfa | Bu bilgisayarda son giren e-posta | Alan dolu gelir; yoksa yalnız programın kendi bilgisayarında ilk hesap yazılır | Depo okunamazsa alan boş |
| 2. Parola | E-posta, parola | Oturum ya da "kod gerekli" | Tek ileti: "E-posta veya parola hatalı" (hangisi olduğu söylenmez) |
| 3. Kod | 6 hane ya da kurtarma kodu | Oturum | Yanlış kod sayaca yazılır, alan boşalır |
| 4. Başarı | – | E-posta hatırlanır (parola asla), kaldığı sayfa açılır | – |

### B. Deneme sınırı (15 dakikalık pencere)
| Sayaç | Sınır | Neden |
|---|---|---|
| hesap + adres | 5 | Parola deneme |
| adres | 30 | Tek yerden çok hesap deneme. Mobil şebekede çok kişi aynı adresten çıkar, bu yüzden 5 değil |
| büro hesabı, her yerden | 20, yalnız iki adım **kapalıyken** | Dağınık deneme. İki adım açıkken uygulanmaz ki dışarıdan biri muhasebeciyi kilitleyemesin |
| doğrulama kodu, hesap | 10 | Kodu deneyen parolayı zaten biliyordur |

Müşteri parolası rastgele 12 karakterdir (60 bit), hesap başına toplam sınır gerekmez. IPv6'da adres ilk 64 bittir. Başarılı giriş kendi sayacını sıfırlar. Muhasebeci yeni parola verince o müşterinin sayacı sıfırlanır. Sıfırlama satırı silmez, sayım dışı bırakır (saklama kararı: hiçbir kayıt silinmez).

### C. Müşteriye verilecek mesaj
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Adres | Ayarlı telefon adresi; yoksa bilgisayarın büro içi adresleri | Adres seçimi | Hiçbiri yoksa mesaj adressiz ve uyarılı |
| 2. Mesaj | Adres, ad, parola, dil | Arnavutça ya da Türkçe metin | – |
| 3. Kopyala | Metin | Pano | Kopyalanamazsa metin seçili kalır |
| 4. Uygulamaya yapıştır | Metnin tamamı ya da yalnız adres | Adres, ad ve parola alanları dolar | Adres bulunamazsa "Adres geçersiz"; hiçbir yere bağlanmaz |

Telefon adresi: internette yalnız `https`, büro içinde özel ağ adresi. Yol, sorgu ve kullanıcı bilgisi içeren adres kabul edilmez. Mesajı program göndermez.

### E. Ara ve git
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Aç | Menüdeki "Ara" ya da Ctrl+K | Arama kutusu; boşken işlem ve sayfa listesi | Açık başka kutu varsa Ctrl+K çalışmaz (yazılan silinmesin) |
| 2. Yaz | En az 2 harf ya da tutar | Sayfalar, firmalar, alışlar, satışlar, çalışanlar; harf ve aksan farkı gözetilmez | Ağ yoksa sayfalar yine bulunur, hata yazılır |
| 3. Seç | Ok tuşları ve Enter ya da tık | O kaydın firmasına ve ayına gider | Kayıt silinemez olduğundan hep vardır; firma kapalıysa sonuçta çıkmaz |

Sonuç başına en çok 8 kayıt, en yeni önce; iptal edilenler "İptal" diye işaretlenir. Arama yalnız büro oturumuyla çalışır, müşteri telefonuna açık değildir.

### F. Firma özeti
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Aç | Firma, ay | Gelir, gider, sonuç, KDV, alacak, borç; ayın adımları; yaklaşan günler; son altı ay | Hata iletisi ve "Yeniden dene" |
| 2. İlerle | Sıradaki adım | O işin sayfası | – |

Rakamlar defterden ve beyan hesabından gelir, ayrı hesap yapılmaz; aynı işlev müşterinin telefonunu da besler. Ay kilitli değilse "kesin değil" yazar.

### D. Gönderim provası (masaüstü)
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. "Prova yap" | Onaylı dosya | Aynı pencere, ama site **bu bilgisayardaki sahte sayfa** | Sahte sayfa açılamazsa pencere açılmaz, gerçek siteye **geçilmez** |
| 2. Giriş | Herhangi bir ad ve parola | Sahte menü | Yazılan parola saklanmaz, denetlenmez |
| 3. Yerleştir, öğret, doldur | Gerçek gönderimle aynı kod | Aynı denetimler | Aynı uyarılar |
| 4. Gönder | Sahte sayfadaki düğme | "PROVA" numarası | – |
| 5. Kapat | – | Sahte sayfa kapanır, geçici dosya silinir | Açılışta temizlenir |

Prova: gerçek siteye hiçbir istek gitmez, onay numarası **kaydedilemez**, öğretilen kutu yerleri gerçek sitenin kaydına karışmaz. Sahte sayfa ATK'nın bugünkü sayfası **değildir**; gerçek sayfalar görülünce ona benzetilecek.

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | E-posta biçimi bozuk ya da kullanımda | Sunucu reddeder, eski kalır | v7: e-posta |
| Veri | Yapıştırılan metinde birden çok adres | İlk geçerli adres; ekranda görünür, onaysız bağlanılmaz | telefon: mesaj |
| Ağ | Sunucu kapalı | "Programa ulaşılamadı", yazılanlar kalır | ekran turu |
| Limit/ban | Bir saldırgan herkesi kilitler | §2B | v7: başkası kilitlenmez |
| Limit/ban | Dağınık parola deneme | Hesap geneli 20 | v7: hesap geneli |
| Saat | Saat geri alınır, bekleme süresi büyür | Kalan dakika 1–15 arasına sıkıştırılır | v7: süre |
| Ayar | Telefon adresi http ve dışarıda | Reddedilir | v7: adres |
| Sırlar | Parola hatırlanır ya da günlüğe düşer | Yalnız e-posta saklanır; mesaj yalnız ekranda | v7: kaynak taraması |
| Sırlar | Yabancı bilgisayarda ilk hesabın adı görünür | Yalnız 127.0.0.1'de önceden yazılır | ekran turu |
| Yeniden başlatma | Sayaç sıfırlanır | Veritabanında durur | v7: süre |
| Eşzamanlılık | Çift tıklama | Düğme kilidi (var olan) | – |
| Sayısal | Deneme tablosu büyür | Adres başına 15 dakikada en çok 30 satır; silinmez | v7: sıfırlama silmez |
| Veri | Aramada `%`, `_`, tırnak | Kalıp değil düz metin aranır, parametre olarak gider | v7: arama |
| Veri | İptal edilmiş kayıt geçerli sanılır | "İptal" işareti | v7: arama |
| Eşzamanlılık | Yavaş arama yanıtı yenisinin üstüne yazılır | Sıra numarası; eski yanıt atılır | ekran turu |
| Sırlar | Müşteri oturumu arama yapar | Uç yalnız büro oturumunda | v7: arama |
| Sayısal | Özetteki tutar beyandakinden farklı | Aynı işlevler kullanılır | v7: özet |
| Test-canlı farkı | Prova gerçek siteye gider | Prova penceresinde tek izinli köken yerel sayfadır | masaüstü ve uçtan uca |
| Test-canlı farkı | Prova gerçek beyan sanılır | Pencerede ve sayfada "PROVA"; numara kaydedilmez | uçtan uca |
| Kullanıcı hatası | E-posta değişti, unutuldu | Giriş sayfası son e-postayı yazar; "Parolamı unuttum" e-postayı da gösterir | v7: e-posta |

## 4. Açık kalanlar
- Büroda tek kullanıcı var; çalışan başına ayrı hesap ve yetki yok.
- Telefon uygulaması QR okumaz.
- Gerçek ATK sayfaları görülmedi (`ATK_SAYFA_LISTESI.md`).
