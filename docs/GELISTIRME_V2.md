# Geliştirme V2 — satış, ödeme, düzeltme, beyan, kapanış ve yeni arayüz (29 Aralık 2026)

Kod bu belgeye göre yazılır; davranış değişirse belge ve test birlikte güncellenir. İlke: **hata veya şüphe varsa kayıt yazılmaz; onaylı kayıt silinmez, ters kayıtla düzeltilir.**
Kapsam değişikliği: 15 Aralık kararındaki "V1 = yalnız alış" sınırı, Yigit'in 29 Aralık isteğiyle ("geliştirme yapılacak her alanı geliştirelim") genişledi. Devlete otomatik gönderim, banka bağlantısı, bordro hâlâ yok.

## 1. Mevzuat dayanağı (29.12.2026'da kontrol edildi)
| Kural | Karşılığı | Kaynak |
|---|---|---|
| Satış defteri kutuları 9, 10a, 10b, 10c, 11, 12, 14, 16, 18, K1, K2, 30 | `salesBoxes` | [ATK satış defteri kılavuzu](https://www.atk-ks.org/wp-content/uploads/2024/04/Udhezues-per-plotesimin-e-LIBRIT-TE-SHITJES-me-TVSH.pdf) |
| 16/18 = verilen borç dekontu, **alınan** alacak dekontu (alıştan iade) | alış iadesi satış defterine | aynı |
| 53/55 = alınan borç dekontu, **verilen** alacak dekontu (satıştan iade) | satış iadesi alış defterine | [ATK alış defteri kılavuzu](https://www.atk-ks.org/wp-content/uploads/2024/04/ENG-Udhezues-per-plotesimin-e-LIBRIT-TE-BLERJES-me-TVSH.pdf) |
| Fiskal cihaz günlük satışında alıcı kodu `1`; ihracat `3`; yurt dışı hizmet `2` | satış defteri CSV | satış defteri kılavuzu |
| KDV mükellefi: beyan ve defter izleyen ayın 20'si; mükellef olmayan: üç ayda bir, izleyen ayın 15'i | son gün hesabı | [ATK duyurusu, 2026](https://ekonomiaonline.com/atk-rikujton-tatimpaguesit-per-afatet-e-deklarimit-te-librave-te-blerjes-dhe-shitjes), [PwC](https://taxsummaries.pwc.com/Kosovo/Corporate/Other-taxes) |

**Uzman teyidi bekleyenler:** yeni hesap kodları (1020, 1200, 2210, 4010); önceki aydan devreden KDV alacağının beyana nasıl taşınacağı (program yalnız gösterir, düşmez).

## 2. Algoritmalar (girdi → çıktı → başarısızlık)
### 2A. Satış
1. Girdi: tür (`invoice` satış faturası, `daily` günlük Z raporu, `credit_note` satış iadesi), müşteri, belge no, tarih, kalemler (tutar, oran), KDV'siz kalemin nedeni (`9`,`10a`,`10b`,`10c`,`11`), gelir hesabı, tahsil edildiyse para hesabı. *Eksik/geçersiz:* 422, kayıt yok.
2. Tutar KDV dahil girilirse KDV = yuvarla(brüt×oran/(100+oran)), net = brüt−KDV. Net girilirse KDV = net×oran. Hepsi cent, tamsayı.
3. KDV mükellefi olmayan firmada KDV'li kalem → red. %0 kalemde neden yoksa → red.
4. Mükerrer: aynı firma+tür+belge no (iptal edilmemiş) → red. Numarasız: aynı tarih+toplam → bilinçli onay ister.
5. Tek işlemde: fiş (Borç 1200 veya para hesabı; Alacak gelir, 2210) + satış + kalemler + denetim. İade aynı fişin tersidir, tutarlar eksi saklanır. *Hata:* tamamı geri.
### 2B. Alış ekleri
1. `kind=credit_note`: tutarlar artı girilir, eksi saklanır, fiş ters yönde. 2. `paidAccountCode` verilirse 2010 yerine para hesabı kullanılır. 3. KDV mükellefi olmayan firmada `deductible`/`car50` → red.
### 2C. Ödeme ve tahsilat
1. Girdi: yön (`out` satıcıya, `in` müşteriden), taraf, tarih, tutar, para hesabı. Fiş: `out` Borç 2010/Alacak para; `in` Borç para/Alacak 1200.
2. Tutar açık bakiyeyi aşarsa `ADVANCE` reddi; avans olduğu bilinçli onaylanırsa geçer. Bakiye işlem içinde yeniden hesaplanır.
3. Cari bakiye = açık (peşin olmayan) faturalar − ödemeler. Yaşlandırma: ödemeler en eski faturadan düşülür; 0–30, 31–60, 61–90, 90+ gün.
### 2D. Elle fiş
En az 2 satır, borç=alacak, hesaplar firmaya ait, tarih bugünden ileri değil. KDV hesaplarına (1810, 1820, 2210) dokunan elle fiş beyana **girmez**; kapanışta uyarı çıkar.
### 2E. Düzeltme (ters kayıt)
1. Girdi: fiş, gerekçe (≥3). Açılış ve ters kayıt fişi düzeltilemez. Zaten ters çevrilmişse 409.
2. Ters kayıt **aynı tarihle** yazılır; o dönem kilitliyse 409 (önce kilit bilinçli açılır). Böylece defter ve KDV defteri aynı ayda birlikte düzelir.
3. "İptal" ayrı alan değildir: fişi ters çevrilmiş kayıt iptaldir; KDV defteri, cari, mükerrer denetimi onu saymaz. Arşivde "iptal" olarak görünür.
4. Belgesi olan alış iptal edilince belge `INCELEMEDE` durumuna döner; form eski değerlerle dolar, yeniden onaylanır.
5. KDV kararı değiştirme: iptal + aynı değerlerle yeni kural, tek işlemde. *Herhangi bir hata:* ikisi de olmaz.
### 2F. KDV beyan özeti (dönem)
1. Satış kutuları + alış kutuları → K1 = matrah×%18, K2 = matrah×%8, 30, 67; ödenecek = 30 − 67 (eksi = alacak).
2. Program kutu sonucu ile defterdeki KDV arasındaki farkı (yuvarlama) ayrıca gösterir. 3. Önceki dönem alacaklıysa uyarır, **kendiliğinden düşmez**. 4. Beyana hazır: kararsız fatura yok, satış girilmiş ya da "satış yok" işaretli, bekleyen belge yok.
### 2G. Kapanış ve açılış ekranı
1. Adımlar: belgeler, talepler, KDV kararları, satışlar, kilit. Yüzde = biten/toplam. 2. Kapatılan dönem: ayın 20'sine kadar önceki ay, sonra bu ay (Kosova saatiyle). 3. Son gün: §1.
4. Bütün firmaların bekleyen belgeleri tek listede, en eski önce.
### 2H. Raporlar
Kâr/zarar (tarih aralığı), bilanço (tarih; dönem sonucu özkaynakta), hesap ekstresi (yürüyen bakiye). Türü belirsiz hesap varsa rapor "eksik" uyarısı verir. Bilanço eşit değilse kırmızı uyarı.
### 2I. Belge akışı
1. Büro da belge yükler (sürükle-bırak, çoklu). 2. Yüklenen belge arka planda okunur (tek sıra); okunamazsa sessiz kalır, inceleme açılınca yeniden denenir. 3. Aynı satıcının son gider hesabı öneri olarak seçilir; KDV kuralı yalnız **öneri düğmesi** olur, varsayılan yine "şüpheli".
### 2J. Firma bilgisi ve toplu talep
Ünvan, no, KDV durumu, iletişim düzenlenir (denetim kaydı eski+yeni). Aynı no başka firmadaysa 409. Toplu talep: en çok 500 firma, hepsi ya da hiçbiri.
### 2K. Arayüz
Renk, yazı, köşe değerleri tek yerde (`style.css` :root). Yazı tipi paketin içinde (dış istek yok). Telefon sayfası ve uygulaması: Arnavutça (varsayılan: telefon dili) ve Türkçe.

### 2L. Belge okuma
Ayrı belgede: `OKUMA_MOTORU_V1.md` (algoritma, hata kataloğu, ölçüm).
### 2M. İnceleme masası
Girdi: belge. 1. Belge ve form yan yana açılır, okuma kendiliğinden başlar. 2. Yalnız boş alan doldurulur; güveni %60 altı, şüpheli veya hesaplanmış alan sarı işaretlenir. 3. Her değişiklikte sunucu kontrolü çalışır. 4. Onay → sıradaki belge (bütün firmalar, en eski önce); 9 sn "Geri al". Hata: kayıt yazılmaz, form olduğu gibi kalır. Yarım form, sayfa değişince bellekte tutulur (program kapanınca silinir).

## 3. Hata kataloğu → önlem → test
Test adları: `v2:` → `app/test/v2.test.ts`, `okuma:` → `okuma.test.ts`, `e2e:` → `e2e.test.ts`, `guvenlik:` → `guvenlik.test.ts`, `mobil:` → `mobile/test/core.test.ts`; `tarayıcı:` elle çalıştırılan tarayıcı denemesidir (29.12.2026).

| Grup | Hata | Önlem | Test |
|---|---|---|---|
| Veri | İptal edilen fatura KDV'de kalır | tek ölçüt: ters kayıt var mı | v2: iptal |
| Veri | İptal sonrası aynı no yeniden girilemez / iki kez girilir | koşullu tetikleyici (iptaller hariç) | v2: iptal sonrası yeniden giriş |
| Veri | Eski veritabanında kesin indeks durur | açılışta kaldırılır, tetikleyici kurulur | v2: geçiş |
| Veri | İçe aktarılmış planda 1200/2210 başka türde | tür uyuşmazsa kayıt yok, açık mesaj | v2: hesap çakışması |
| Veri | Elle KDV fişi beyanı bozar | beyana girmez, uyarı | v2: elle fiş |
| Veri | %0 satışın nedeni belirsiz | neden zorunlu | v2: satış reddi |
| Sayısal | KDV dahil tutardan cent kaybı | net = brüt − KDV, toplam korunur | v2: brüt rastgele |
| Sayısal | İade işareti ters | eksi saklama + kutu testi | v2: iade kutuları |
| Sayısal | Bilanço tutmaz | eşitlik hesaplanır | v2: bilanço |
| Limit | Çok firma/uzun liste | sınırlar (500 firma, 200 satır) | v2: toplu talep |
| Limit/ban | Arka plan okuma işlemciyi doldurur | tek sıra, en çok 200 bekleyen | v2: okuma sırası |
| Ağ | Okuma sırasında hata | yutulur, elle okuma sürer | v2: okuma sırası |
| Ağ | Telefonda yazı tipi/dil dosyası engellenir | LAN izin listesine eklenir | guvenlik: ağ sınırı |
| Saat | Ay sınırı/yaz saati | Kosova takvim tarihi | v2: dönem ve son gün |
| Ayar | KDV mükellefi olmayan firmada KDV | red | v2: mükellef değil |
| Sır | Denetim kaydına kişisel ayrıntı taşması | yalnız değişen alanlar | kod incelemesi |
| Yeniden başlatma | Sıradaki okuma kaybolur | açılışta okunmamış belgeler (en çok 50) yeniden sıraya girer | tarayıcı denemesi |
| Eşzamanlılık | Çift tıklama iki ödeme yazar | düğme kilidi; aynı istek anahtarı bir kez | v2: istek anahtarı |
| Eşzamanlılık | İki kez ters kayıt | benzersiz indeks | v2: iptal |
| Test-canlı | Mevzuat değişir | `RULES_VERSION` ve kaynak listesi | — |
| Veri | Bozuk/parolalı PDF okumayı düşürür | süre sınırı, `PDF_UNREADABLE` | okuma: bozuk PDF |
| Sayısal | 1.234 bin mi, bir virgül iki yüz mü | belirsiz tutar reddedilir | e2e: v2 uçları |
| Kullanıcı | Yarım form kaybolur | bellekte taslak | tarayıcı: taslak |
| Kullanıcı | Çeviri eksik kalır | Türkçesi görünür; test ekran metinlerini tarar | mobil: dil |
| Eşzamanlılık | Oturum biterken ekran açık kalır | 401 → giriş ekranı | tarayıcı: oturum bitişi |
| Kullanıcı | Kilitli ayda düzeltme | red + ne yapacağını söyleyen mesaj | v2: kilit |
| Kullanıcı | Fazla ödeme | `ADVANCE` onayı | v2: ödeme |
| Kullanıcı | Yanlışlıkla iptal | gerekçe + onay penceresi | tarayıcı denemesi |
