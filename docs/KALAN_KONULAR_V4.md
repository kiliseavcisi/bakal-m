# V4: banka ekstresi, KDV devri, demirbaş, döviz, telefona bildirim

Kod bu belgeye göre yazılır. Değişiklikte belge ve `app/test/v4.test.ts` / `mobile/test/news.test.ts` birlikte güncellenir.
Ortak kurallar: tutarlar tamsayı cent; silme yok, ters fiş var; her kayıt tek işlemde ya tamamen yazılır ya hiç yazılmaz; kilitli aya yazılmaz; aynı istek anahtarı iki kez işlenmez; hiçbir öneri kendiliğinden deftere işlenmez, muhasebeci onaylar; dışarı veri gitmez.

## 1. Dayanaklar (2026-12-29'da okundu)
| Konu | Kural | Kaynak |
|---|---|---|
| KDV devri | Alacak izleyen dönemlere devreder. İade: üç ay üst üste devir + üçüncü ay sonunda 3.000 € üstü + bütün beyanlar verilmiş | 05/L-037 m. 40; beyan kutuları [68] önceki aydan devir, [69] kalan alacak, [70] iade talebi, [71] sonraki aya devir, [72] ödenecek (ATK KDV beyan formu) |
| Yatırım kutuları | [32] KDV'siz, [34] KDV'si indirilmeyen, [47] %18, [49] %8 yurt içi yatırım alışı | ATK KDV beyan formu |
| Amortisman | Bina %5, taşıt/bilgisayar/mobilya/alet %20, tesis-makine ve kalan %10; düz oran, ilk kullanımda başlar. 1.000 €'ya kadar olan doğrudan gider yazılabilir | 06/L-105 m. 16 |
| Yıl içi alım | İlk altı ayda kullanıma giren tam yıl, son altı ayda giren yarım yıl. **Rehber kısmen eski kanun döneminden; kanunda ayrıntı yok. Muhasebeci teyidi gerekir** | ATK kurumlar vergisi rehberi, Tablo J |
| Maddi olmayan | Sözleşme süresi; süre yoksa en çok 20 yıl | 06/L-105 m. 20 |
| Satış | Kazanç = satış − (maliyet − birikmiş amortisman) | 06/L-105 m. 22 |
| Döviz | BQK'nin yayımladığı en son satış kuru, KDV'nin doğduğu gün. İthalatta gümrük kuru | 05/L-037 m. 25/2. BQK sayfası "1 € = X" biçiminde tek kur verir, API ve geçmiş yok → kuru muhasebeci yazar |
| Banka dosyası | ProCredit Excel/CSV/PDF verir; başlıklar belgede yok | ProCredit kılavuzu. **Gerçek banka dosyası görülmedi** → sütun eşleme ekranı şart |

## 2. Algoritmalar
### 2A. Banka ekstresi
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Dosyayı aç | xlsx/csv, para hesabı | tablo | biçim/boyut hatası; kayıt yok |
| 2 | Başlık satırını bul (ilk 40 satır; üstteki banka bilgisi atlanır) | tablo | başlık + satırlar | bulunmazsa sütunları kullanıcı seçer |
| 3 | Satırları çöz: tarih, tutar (tek sütun ya da borç/alacak), bakiye, para birimi | eşleme, sayı biçimi | hareketler | tek satır bile okunamazsa hiçbiri alınmaz; satır numarası söylenir |
| 4 | Bakiye zinciri: önceki + hareket = sonraki (iki sıralama da denenir) | bakiye sütunu | tamam / işaret ters / kopuk | işaret ters → ret; kopuk → onay kutusu ister |
| 5 | Daha önce alınmış hareketi ayıkla (hesap+tarih+tutar+açıklama+referans+bakiye; aynı olan k. hareket sayılır) | hareketler | yeni / zaten var | hepsi varsa alınmaz |
| 6 | Önizleme → alma. Ekrandaki yeni satır sayısı sunucununkinden farklıysa durur | onay | kayıt | 409, yeniden önizleme |
| 7 | Öneri: (a) defterde zaten olan kayıt, (b) bordro ödemesi, (c) açık cari, (d) aynı açıklamanın son kararı, (e) banka gideri/kasa/KDV ödemesi sözcükleri | açık hareket | sıralı öneriler, "kesin" işareti | öneri yoksa elle seçilir |
| 8 | Muhasebeci onaylar: var olan fişe bağla ya da yeni fiş yaz (ödeme, bordro, hesap) | seçim | fiş + bağ | tutar tutmazsa, ay kilitliyse yazılmaz |
| 9 | Geri al: bağ kalkar; ekstreden doğan fiş ters çevrilir. Fiş defterden iptal edilirse hareket kendiliğinden açılır | hareket | açık hareket | kilitli ayda durur |
| 10 | Mutabakat: banka son bakiyesi ile defter bakiyesi, açık hareketler, bankada olmayan fişler | hesap | fark listesi | bakiye sütunu yoksa yalnız listeler |
"Kesin": tek aday + kuruşu kuruşuna tutar + (belge numarası ya da ad açıklamada geçiyor, ya da var olan fişin tarihi en çok 5 gün uzakta). Toplu onayda bile liste gösterilir.

### 2B. KDV devri
1. Zincir başı: varsa muhasebecinin yazdığı devir (programdan önceki alacak), yoksa ilk alış/satış ayı. 2. Her ay: ay sonucu = [30] − [67]; [68] = önceki [71]. Sonuç − [68] > 0 → [72] ödenecek; değilse [69]; [70] iade düşer; [71] sonraki aya. 3. Önceki aylardan biri kilitli değilse ya da kararsız faturası varsa "kesin değil" uyarısı. 4. İade koşulu (üç ay + 3.000 €) sağlanınca bilgi verir; iade tutarını muhasebeci yazar, [69]'u aşamaz. Hata: devir tutarı eksi ya da dönem kilitli → yazılmaz.

### 2C. Demirbaş
1. Alış faturasında gider yerine demirbaş hesabı seçilir (1500 arsa, 1510, 1520, 1530, 1540) → fatura onayıyla kart kendiliğinden açılır (maliyet = net + indirilemeyen KDV). Fatura iptal → kart düşer; amortismanı yazılmışsa iptal engellenir. 2. Programdan önce alınanlar elle kart: maliyet, birikmiş amortisman, başladığı yıl; fiş yazılmaz (açılış mizanında vardır). 3. Yıllık amortisman: yıl bitince önizleme → onay → tek fiş (5210 borç, 1590 alacak, 31 Aralık). İlk yıl yarım/tam; toplam maliyeti aşamaz; önceki yıl yazılmadan sonraki yazılmaz. 4. Elden çıkarma: önce önceki yılların amortismanı; satılırsa satış faturası (4090) aynı işlemde; kalan değer 5220'ye. Çıkış yılında amortisman yok (kâr toplamı aynı kalır). 5. İptal sırası: son yıldan geriye.

### 2D. Döviz
1. Faturada para birimi seçilir; kur "1 € = X" yazılır; o günün ya da öncesinin son kayıtlı kuru tarihiyle önerilir. 2. Önce belge kendi para biriminde denetlenir, sonra her kalem ayrı ayrı avroya çevrilir; toplam, kalemlerin toplamıdır. 3. Defter yalnız avro; özgün tutar, kur ve kalemler kayıtta durur. 4. Ödemede "kalan kur farkı" işaretlenirse bankadan çıkan avro ile kapanan borç arasındaki fark 4080/5230'a gider (yalnız dövizli belgesi olan tarafta, en çok %20). Hata: kur yok, sıfır, 6 haneden uzun → yazılmaz. Dövizli banka hesabı ve dönem sonu değerleme bu sürümde yok.

### 2E. Telefona bildirim
1. Telefon arka planda en erken 30 dakikada bir büro sunucusuna sorar (`/api/m/news`): yeni belge isteği, geri gönderilen belge, istek yanıtı, yeni bordro, 3 gün içindeki ödeme. 2. İlk soruşta eskiler sessizce "görüldü" sayılır. 3. Yeni olanlar için telefonun kendi bildirimi; tutar ve ad yazmaz (kilit ekranı). Her tür için tek bildirim (en çok 5); yenisi eskisinin yerine geçer. 4. Google/Firebase hesabı ve dış sunucu yok. Bedeli: bildirim anında değil gecikmeli gelir; telefon uygulamayı zorla kapatırsa ya da pil tasarrufu engellerse gelmez, uygulama açılınca görünür. Hata: ağ yok → sessiz, sonraki sefere; oturum bitmiş → görev durur, çıkışta iz silinir.

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Üstte banka bilgisi, altta toplam satırı | başlık arama; tarihsiz satır atlanır ve sayısı söylenir | ekstre: başlık ve dip |
| Veri | "1.234" belirsiz | bütün sütuna bakılır; yine belirsizse biçim sorulur | ekstre: biçim |
| Veri | Gün/ay karışması | gün.ay.yıl; bir satır bile sığmazsa ret | ekstre: tarih |
| Veri | Borç/alacak bankanın gözünden (işaret ters) | bakiye zinciri; ters → ret | ekstre: işaret |
| Veri | Avro dışı hesap | ret | ekstre: para birimi |
| Veri | Eksik satır | zincir kopuk → onay ister | ekstre: kopuk zincir |
| Eşzamanlılık | Aynı ekstre iki kez / örtüşen dönem | sayılı parmak izi | ekstre: tekrar |
| Eşzamanlılık | Hareket iki kez eşlenir, fiş iki harekete bağlanır | işlem içinde denetim + tetikleyici | eşleme: çift |
| Kullanıcı | Zaten girilmiş ödeme ekstreden ikinci kez yazılır | "defterde var" önerisi hep ilk sırada; varken yeni fişe uyarı ve onay | eşleme: çift kayıt |
| Kullanıcı | Yanlış eşleme | geri al | eşleme: geri al |
| Kullanıcı | Cari hesaba doğrudan hesapla yazma (cari bozulur) | 1200/2010/1810/1820 engelli | eşleme: yasak hesap |
| Kayıt | Eşlenen fiş defterden iptal | bağ kendiliğinden düşer | eşleme: iptal |
| Kural | Devir iki kez düşer / iade edilen devreder | zincir tek yerde hesaplanır | devir: zincir, iade |
| Kural | Sonraki ay hesaplanmışken önceki değişir | saklanmaz, her seferinde hesaplanır; kesin değil uyarısı | devir: kesinlik |
| Sayısal | Yuvarlama amortismanı maliyeti aşar | kalanla sınırlı, son yıl kalanı alır | amortisman: tam ömür |
| Kural | Yıl atlanır, iki kez yazılır | sıra zorunlu, yıl benzersiz | amortisman: sıra |
| Kullanıcı | Amortismanı olan faturayı iptal | engel ve açıklama | demirbaş: iptal |
| Kural | Arsa amortismanı | oran 0 | demirbaş: arsa |
| Sayısal | Kur ters yazılır (0,94 yerine 1,07) | son kurdan %10'dan çok sapma → onay ister | döviz: sapma |
| Sayısal | Kalem yuvarlaması toplamı bozar | toplam kalemlerden | döviz: çevrim |
| Saat | Yıl bitmeden amortisman, gelecekteki hareket | tarih denetimi (Priştine saati) | amortisman/ekstre: tarih |
| Ağ | Bildirim sorgusu başarısız | sessiz, sonra yeniden | haber: ağ |
| Limit | Yüzlerce bildirim | en çok 3 + özet | haber: sınır |
| Gizlilik | Kilit ekranında tutar | metinde tutar/ad yok | haber: metin |
| Yetki | Yetkisiz telefon bordro haberi görür | finans yetkisi her istekte | haber: yetki |
| Yeniden başlatma | Eski veritabanı | eksik sütun/tablolar açılışta eklenir | geçiş |
| Test-canlı farkı | Gerçek banka dosyası denenmedi; telefon üreticisi arka planı kesebilir | eşleme ekranı; açılışta da kontrol | elle denenecek |

## 4. Bu sürümde olmayanlar
İthalat ve ters yükümlülük kutuları, dövizli banka hesabı ve dönem sonu kur değerlemesi, MT940/CAMT dosyası, bankaya doğrudan bağlantı, m. 18'deki %10 ek vergi indirimi, KDV mükellefi olmayan firmanın üç aylık defteri, izin takibi, EDI'ye çalışan kaydı.

## 5. Uygulama notları (kodla birlikte güncellenir)
- **Ekran:** Banka (Eşlenecek, Bütün hareketler, Mutabakat, Ekstre dosyaları) ve Demirbaşlar menüde; döviz alanı alış ve satış formunda; KDV devri KDV beyanı sayfasında. Kod: `app/public/banka.js`, `isler.js`, `inceleme.js`.
- **Toplam satırı:** tarih hücresinde hiç rakam yoksa ("Totali") satır atlanır ve atlanan satır sayısı söylenir. Rakam var ama okunamıyorsa dosya reddedilir.
- **Ortak parası:** açıklamada ortak/aksionar geçen yatırım için kasa önerilmez.
- **Telefon:** izin düğmeyle istenir; izin yoksa sunucuya hiç sorulmaz. Uygulama öne gelince haberler görülmüş sayılır. Çıkışta arka plan görevi, ekrandaki bildirimler ve görülenler listesi silinir.
- **Hız:** 60 firma ve 24 aylık kayıtla açılış özeti yaklaşık 0,4 saniye (KDV devri her seferinde baştan hesaplanır, saklanmaz). Kayıt yılı arttıkça süre doğrusal artar.
- **Yükseltme:** V3 veritabanı yeni sürümle iki kez açıldı; defter, kayıt zinciri ve KDV sonucu değişmedi.
- **Denenmedi:** gerçek banka dosyası, gerçek telefonda arka plan bildirimi, Windows.
