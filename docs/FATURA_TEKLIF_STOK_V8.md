# V8: satış faturası kesme, teklif ve stok

Kod bu belgeye göre yazılır. Değişiklikte belge ile `app/test/fatura.test.ts` ve `app/test/stok.test.ts` birlikte güncellenir.
Ortak kurallar V4 ile aynı: tutar tamsayı cent, silme yok ters kayıt var, kayıt ya tam yazılır ya hiç, kilitli aya yazılmaz. Şüphede sistem durur, sebebini söyler ve hiçbir şey yazmaz.

## 1. Dayanaklar (2026-12-30'da okundu)
| Konu | Bulgu | Kaynak |
|---|---|---|
| Kesme süresi | Fatura, teslimin yapıldığı ayı izleyen ayın 15'inden önce kesilir; ay içindeki teslimler tek faturada toplanabilir | [05/L-037](https://mapl.rks-gov.net/wp-content/uploads/2019/04/ligji-Angl.pdf) m. 44/2, 44/4 |
| Zorunlu alanlar (vergi mükellefine) | Düzenleme tarihi, sıra numarası, iki tarafın KDV ve vergi numarası, ad ve adres, miktar ve cins, teslim tarihi, oran başına matrah, KDV'siz birim fiyat ve indirim, oran, KDV tutarı, muafiyette kanun maddesi, ters yükümlülükte atıf | aynı kanun m. 45/1 |
| Diğer alıcılar | Aynı alanların kısası; oran başına ayrı KDV | m. 46 |
| Düzeltme | Faturadan sonra tutar değişirse alacak ya da borç dekontu: tarih, sıra no, asıl faturaya atıf, taraflar, neden, düzeltilen matrah ve KDV | m. 47 |
| Para birimi | Tutarlar avro | m. 51/1 |
| Elektronik gönderim | Alıcının kabulü ve gelişmiş elektronik imza ya da EDI ister | m. 50/1 → **program yalnız kâğıt/PDF üretir, e-fatura demez** |
| KDV'nin doğduğu gün | Teslim günü; teslimden önce fatura kesilir ya da para alınırsa o gün | m. 22/1, 22/3 |
| Fiskal kupon | Son tüketiciye satışta ödeme türü ne olursa olsun zorunlu; yalnız işletmeye satan kupon yerine vergi faturası keser | MF 01/2026 m. 5 ve 31 ([özet](https://www.lookuptax.com/docs/einvoicing/efs-fiscalisation-einvoicing-kosovo); metnin kendisi okunmadı) |
| Nakit sınırı | 1 Haziran 2026'dan beri işletme ile tüketici arasında 2.000 € üstü banka yoluyla | [PwC, Eylül 2026](https://www.pwc.com/ks/en/Tax_Alert_September_2026.pdf) |

Kanunda sıra numarasının biçimi yazmıyor. Seçilen kural: yıl başına 1'den başlayan, atlamayan seri. **Muhasebeci teyidi gereken üç nokta:** teslimi önceki ayda olan faturanın KDV'sinin teslim ayına yazılması, %0 satırlarda basılan madde numaraları, stok değerleme yöntemi (ağırlıklı ortalama).

## 2. Temel kararlar
1. **Tek kayıt yolu.** Kesilen fatura `createSale` ile yazılır; KDV, alacak, satış defteri ve ATK dosyası mevcut yerlerinden okur. İkinci bir hesap yoktur.
2. **Kesilen fatura değişmez, silinmez, iptal edilmez.** Numarası boş kalmasın diye düzeltme yalnız iade belgesiyle (nota kreditore) yapılır.
3. **Kasadan geçen satış iki kez yazılmaz.** Fiskal kupon numarası yazılan fatura basılır ve stoktan düşer, ama deftere yazılmaz; tutarı o günün Z raporunun içindedir.
4. **Fiskal fişe benzemez.** QR kod, "kupon fiskal" başlığı ya da fiskal numara basılmaz; her faturanın altında fiskal kupon olmadığı yazar.
5. **Stok hareketi deftere dokunmaz.** Alış zaten gidere (5010) yazılmıştır. Ay sonunda yalnız stok hesabının bakiyesi ile eldeki stokun değeri arasındaki fark fişe yazılır.
6. **Maliyet saklanmaz, hesaplanır.** Hareketler tarih sırasıyla yeniden oynatılır; geç girilen alış ortalamayı kendiliğinden düzeltir.

## 3. Algoritmalar
### 3A. Fatura kesme
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Satıcı bilgisi tam mı: ünvan, vergi no, adres; mükellefse KDV no | firma, fatura ayarı | satıcı kopyası | durur, eksik alan söylenir |
| 2 | Alıcı: ad, adres; işletmeyse vergi no | form | alıcı | durur |
| 3 | Tarih: düzenleme ≤ bugün ve serideki son faturadan eski değil; teslim ≤ düzenleme | tarihler | defter günü = teslim günü | durur |
| 4 | Satır: miktar × fiyat × (1 − indirim), tek seferde yarı-yukarı yuvarla | satırlar | tutarlar | okunamayan ya da belirsiz sayı (1.250) durdurur, tahmin yok |
| 5 | %0 satırda neden ve kanun maddesi | seçim | basılacak metin | durur |
| 6 | Uyarılar: tüketici ve kupon yok, nakit sınırı, o gün Z kayıtlı, kupon var Z yok, geç kesim, stok eksiye düşüyor, benzer satış | defter, stok | liste | her biri ayrıca işaretlenmeden kesilmez (409) |
| 7 | Önizleme; muhasebeci toplamı görüp onaylar | onay | — | toplam değiştiyse 409 |
| 8 | Tek işlemde: numara, satış fişi, fatura, satırlar, stok çıkışı, denetim izi | — | numaralı fatura | biri yazılamazsa hepsi geri döner, numara da harcanmaz |
| 9 | Yazdır / PDF kaydet: Arnavutça, istenirse yanında İngilizce ya da Türkçe | kayıt | kâğıt | kayıt durur, yeniden basılır; kâğıt o günkü bilgilerle çıkar |

Numara: `[önek]YYYY-0001`; iade `NK-…`, teklif `OF-…`. Başlangıç numarası yalnız o yılın ilk faturasından önce değişir (başka programdan sürdürenler için).

### 3B. İade belgesi (nota kreditore)
1. Asıl faturanın satırı seçilir. Tür: mal iadesi (miktar) ya da fiyat indirimi (KDV'siz tutar). 2. Neden zorunlu. 3. İade tutarı = kalan net × iade miktarı ÷ kalan miktar; son parça kalanın tamamıdır. KDV, birikimli tutardan hesaplanır; parça parça iadenin toplamı asıl KDV'ye kuruşu kuruşuna eşittir. 4. Kalandan fazlası reddedilir. 5. Kendi serisinden numara, `createSale` (iade), istenirse stoğa giriş; hepsi tek işlem. 6. Asıl fatura kuponluysa iade de deftere yazılmaz (kasada iade alınır).

### 3C. Teklif
1. Form faturayla aynıdır; adres ve vergi no boş kalabilir, faturaya çevrilirken istenir. Deftere ve stoğa dokunmaz. 2. Açıkken düzeltilir; her kayıt sürümü artırır, eski sürümle kayıt 409 döner. 3. Kâğıtta "Ofertë" ve fatura olmadığı yazar. 4. Faturaya çevrilince form teklifle dolar, 3A baştan çalışır. Bir teklif bir kez faturalanır. 5. Süresi geçen teklif işaretlenir; çevirmek uyarı ister.

### 3D. Stok hareketi
| Tür | Kaynak | Miktar | Maliyet |
|---|---|---|---|
| Açılış | elle | + | elle yazılır |
| Alış | kayıtlı alış faturası | + | faturanın gider yazılan tutarını aşamaz |
| Alış iadesi | kayıtlı iade | − | iadenin tutarı |
| Satış | kesilen fatura | − | o anki ortalama |
| Satıştan iade | iade belgesi | + | o anki ortalama |
| Fire | elle, neden zorunlu | − | ortalama |
| Sayım | elle, gün sonu | sayılan miktarın kendisi | fark ortalamayla |

Oynatma sırası: tarih, gün içinde girişler, çıkışlar, sayım. Stok eksideyken çıkışın maliyeti sıfırdır; sonraki alışın eksiyi kapatan kısmı maliyete gider. Kasa satışları ürün ürün düşmez; sayım bu farkı kapatır. Alış iptal edilirse stok girişi birlikte iptal olur; KDV kararı değişirse giriş yeni kayda taşınır.

### 3E. Stok değerini deftere yazma
1. Gün: bitmiş bir ayın son günü. 2. Eksi ya da maliyetsiz ürün varsa durur, listeler. 3. Fark = stok değeri − stok hesabının o günkü bakiyesi. 4. Fark artıysa stok hesabı borç, 5010 alacak; eksiyse tersi. 5. Defterde hiç stok yokken açılış stoku varsa karşı hesabı kullanıcı seçer (özkaynak ya da 5010). 6. Aynı günü yeniden yazmak fark sıfır olduğu için ikinci fiş üretmez. 7. Yanlışsa fiş Defter'den iptal edilir. Daha sonraki ay yazılmışken önceki ay yazılmaz.

## 4. Hata kataloğu
| Sınıf | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Satıcının vergi, KDV no ya da adresi yok | 3A/1 | fatura: eksik satıcı bilgisi |
| Veri | Alıcı işletme ama vergi no yok | 3A/2 | fatura: eksik alıcı |
| Veri | Firma adı sonra değişti, eski fatura değişik basıldı | satıcı kopyası faturada saklanır | fatura: kâğıt o günkü bilgilerle |
| Veri | Elle girilmiş satış aynı numarayı kullanıyor | 409, başlangıç numarası anlatılır | fatura: numara çakışması |
| Veri | Aynı satış hem elle hem faturayla girildi | benzer satış uyarısı | fatura: uyarılar |
| Yasal | Fatura fiskal fiş sanıldı | karar 4 | fatura: kâğıtta fiskal öğe yok |
| Yasal | Tüketiciye kuponsuz satış, nakit sınırı, geç kesim | işaret isteyen uyarı | fatura: uyarılar |
| Yasal | Numara atladı | sayaç aynı işlemde; iptal yok | fatura: numara atlamaz |
| Yasal | Fatura Defter'den iptal edildi, numara boşta kaldı | `voidEntry` reddeder | fatura: iptal edilemez |
| Çift kayıt | Kasadan geçen satış iki kez KDV'lendi | karar 3 | fatura: kuponlu fatura deftere girmez |
| Çift kayıt | Stok hem alışta gider hem stok fişinde | yalnız fark yazılır | stok: değer fişi |
| Çift kayıt | Bir alış iki kez stoğa alındı | faturanın kalan tutarı aşılamaz | stok: alıştan giriş sınırı |
| Çift kayıt | Teklif iki kez faturalandı | benzersiz indeks ve durum | teklif: bir kez |
| Ağ | Çift tıklama, kopan yanıt | istek anahtarı (`once`) | fatura: çift tıklama |
| Ağ | Yazdırma penceresi açılmadı | fatura kayıtlı, listeden yeniden basılır | ekran denemesi |
| Limit | Çok satır, uzun ad, dev miktar | 100 satır, uzunluk ve tutar sınırı, BigInt çarpım | fatura: sınırlar |
| Limit/ban | Dış servis yok | bu bölüm ağa çıkmaz | — |
| Saat | Bilgisayar saati ileri ya da geri | Kosova günü; gelecek tarih ve seriden eski tarih reddedilir | fatura: tarih |
| Saat | Yıl değişti | seri yıl başına 1'den | fatura: yeni yıl |
| Ayar | Seri başladıktan sonra başlangıç no değişti | reddedilir | fatura: başlangıç numarası |
| Ayar | Stok hesabı değer fişinden sonra değişti | reddedilir | stok: hesap değişmez |
| Ayar | Firma KDV mükellefi değil | %0 ve açıklama kendiliğinden; KDV'li satır reddedilir | fatura: mükellef olmayan |
| Sırlar | Fatura verisi dışarı gitti | dış çağrı yok; başka firmanın kaydı 404 | fatura: başka firma |
| Yeniden başlatma | İşlemin ortasında kapandı | tek SQLite işlemi | fatura: yarım kalan işlem |
| Yeniden başlatma | Eski veritabanı açıldı | tablolar `IF NOT EXISTS` ile eklenir | fatura: eski veritabanı |
| Eşzamanlılık | İki kişi aynı anda kesti | `BEGIN IMMEDIATE`, benzersiz numara | fatura: numara atlamaz |
| Eşzamanlılık | İki kişi aynı teklifi düzeltti | sürüm denetimi | teklif: sürüm |
| Eşzamanlılık | Önizlemeden sonra toplam değişti | beklenen toplam | fatura: toplam değişti |
| Sayısal | Yuvarlama, 0,1 + 0,2 | tamsayı; miktar binde bir, fiyat on binde bir | fatura: hesap |
| Sayısal | 1.250 bin mi, bir buçuk mu | belirsizse ret | fatura: sayı okuma |
| Sayısal | Parça parça iadede kuruş kaldı | birikimli KDV | iade: kuruş kalmaz |
| Sayısal | Fazla iade | kalan sınırı | iade: fazlası |
| Sayısal | Eksi stokla değer hesaplandı | 3E/2 durur | stok: eksi |
| Test-canlı farkı | Kilitli ay, gerçek tetikleyiciler | testler aynı şemayla koşar | fatura: kilitli ay |
| Test-canlı farkı | Gerçek yazıcıda taşma | A4 yazdırma stili | ekran denemesi (PDF) |
| Kullanıcı | Yanlış fatura kesildi | önizleme; sonra iade belgesi | iade: tam iade |
| Kullanıcı | Teklif fatura sanıldı | kâğıtta uyarı, ayrı seri | fatura: kâğıtta fiskal öğe yok |
| Kullanıcı | Alış iptal edildi, stokta kaldı | giriş birlikte iptal | stok: alış iptali |
| Kullanıcı | Mal alışı 5010 yerine başka gider hesabına yazılmış | stoğa alırken uyarı; toplam kâr değişmez | ekran denemesi |
| Kullanıcı | Sayımdan sonra geç alış girildi | sayım mutlak miktardır | stok: sayım |

## 5. Yapılmayanlar
Fiskal kupon ve SEF (ATK yetkisi gerekir), elektronik imzalı fatura, dövizli fatura, ön ödeme (avans) faturası, borç dekontu (artış için yeni fatura kesilir), depo ve parti takibi, mükellefin telefondan fatura kesmesi.
