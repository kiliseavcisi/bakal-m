# 0,618 yöntemi (`fib_1`) ve trend filtresinin kapanması (`karma_2`): algoritma ve hata kataloğu

Kod: `fib.py` (yöntem), `golge.py` (filtreli karşılaştırma), `sade.py`, `cuzdan.py`, `bot.py`. Testler: `tests/test_fib.py`.

**Geçmişteki sonuç (açıkça):** aynı kural bütün coinlerde (stop ≥%0,5, masraf dahil) para kazandırmadı. Dipte ≥2,5 kat hacim: ayda ~455 kurulum, %50, işlem başına -0,045R (2020-21) ve -0,068R (2022-23). Hacim zayıfsa -0,080R ve -0,164R. Bu yüzden yöntem **yalnız Demo ve kâğıttadır**, gerçek hesaba hiçbir ayarla emir göndermez.

## A) 0,618 yöntemi

| Adım | Girdi | Yapılan | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| F1 | Kapanmış 5m, 15m, 1h vadeli mumlar | 5 dakikada bir, Karma'nın çektiği mumlarla; ek istek yok | mumlar | Eksik ya da bayat mum → o coinde yeni kurulum yok, sonraki taramada denenir |
| F2 | 15m mumlar | ChoCh/BoS yönü: iki yanında 5 mum olan son tepe ya da dibin ötesinde kapanış | yön | Kırılım yok → kurulum yok |
| F3 | 5m mumlardan 15dk, 30dk, 45dk, 1s, 2s | Bacak: iki yanında 3 mum olan dip; dipten sonra önceki onaylı tepenin üstünde 5m kapanış. Short'ta ayna | dip, tepe | Önceki tepe geçmişte yoksa, bacak %1,5'ten kısaysa, dip 3 günden eskiyse ya da kırıldıysa kurulum yok |
| F4 | Bacak | Giriş = tepe - 0,618 × bacak. Stop = dibin bacağın %5'i kadar arkası | giriş, stop | Stop girişe %0,5'ten yakın ya da %12'den uzaksa kurulum yok. Fiyat 0,618'e değdiyse bacak biter |
| F5 | Taze kutular (15dk-2hf) | Hedef: girişten en az %0,45 uzaktaki en yakın taze karşı kutunun yakın kenarı. Sabit R yok | hedef | Karşı kutu yoksa kurulum yok |
| F6 | 1h hacim | Dibin saati ile sonraki saatin büyüğü / önceki 168 saatin ortalaması | hacim katı | Ölçülemezse kurulum yok. ≥2,5: güçlü. Altı: zayıf |
| F7 | Güçlü kurulum, fiyat girişe ≤1R | Coin başına bir. Hacmi büyük olan önce. 10 yer; Karma'nın 30 + 10 yerine ek | limit emir (Demo) + stop | Yer, toplam risk (%10) doluysa ya da coinde Karma işlemi varsa yalnız kâğıtta izlenir |
| F8 | Zayıf kurulum | Coin başına bir, bildirimsiz | kâğıt kayıt | - |
| F9 | Bekleyen emir | Her taramada yeniden hesaplanır: tepe yenilendi, ChoCh döndü, dip kırıldı → emir silinir; dönünce yenisi konur | emir ya da silme | Borsa silemezse kayıt durur, her dakika yeniden denenir |
| F10 | 1m (yerdekiler), 5m (kâğıttakiler) mumlar | Dolum: fiyat girişi %0,05 geçince ya da borsa doldurunca | pozisyon | Değip 4 saatte dolmazsa ya da 1R kaçarsa emir düşer |
| F11 | Açık işlem | Karşı kutuda yarısı satılır, stop girişe gelir. Karşı kutu 15m kapanışla kırılırsa stop onun arkasına geçer. En çok 30 gün | sonuç | Aynı mumda önce stop sayılır. Veri yoksa borsadaki stop durur |
| F12 | Güçlü ve yeri olan emir | Bot sahibine bildirim: hacim katı, giriş, stop, hedef, kutular, Al/Geç düğmesi. Günde en çok 15 | mesaj | Sınır dolunca emir yine açılır, bildirim gitmez, sonucu "bildirilmedi" sayılır |
| F13 | Düğme | Seçim kaydedilir; **emri açmaz, silmez, engellemez** | al / geç / yok | Fiyat girişe değdikten sonra gelen seçim sayılmaz ve söylenir |
| F14 | Biten işlem | `canli_fib_islemler.csv`: güçlü/zayıf ve al/geç/yok ayrı sayılır | satır | Dosya açılamazsa kayıt silinmez, her dakika yeniden denenir |
| F15 | Dolan her işlem | "0,5R'de çıksaydı" kâğıtta yan yana: aynı giriş, aynı ilk stop, hepsi +0,5R'de kapanır. Demo emrinin çıkışı karşı kutu kalır | `r_yarim` sütunu, bitiş mesajı, günlük özet | Asıl işlem önce biterse yer boşalır, karşılaştırma kâğıtta sürer; ikisi de bitince satır yazılır |

Karma'nın sayımına, yerlerine ve gerçek hesap şartına hiçbiri girmez. Karma aynı coinde işlem açacaksa bekleyen 0,618 emri Demo'dan çekilir, kâğıtta sürer.

## B) Trend filtresi

| Adım | Girdi | Yapılan | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| T1 | `.env TREND_FILTRE` (Ayarlar'da) | 0 ya da boş: kapalı, kural adı `karma_2`. 1: açık, `karma_1` | kural adı | Tanınmayan değer → kapalı, kayda uyarı |
| T2 | Eski modelin adayı | Kapalıyken 4h EMA200'e göre ters işlem de açılır; kayda uygun / ters / yeni coin yazılır | işlem | 4h mum hiç gelmediyse aday yeniden denenir |
| T3 | Trend yönündeki aday | `golge.py` filtreli hali kâğıtta kendi 30 yeri ve %10 riskiyle sürdürür | `canli_filtreli_islemler.csv` | Hatası Karma'ya geçmez |
| T4 | İki sonuç | Günlük özette yan yana, risk payıyla çarpılmış R | satır | - |

Ölçüm (eski modelin 30 yeri, ayda R): filtreli +21,4 / +13,1 / +11,8; filtresiz +10,8 / +9,5 / +2,4 (2020-21 / 2022-23 / 2024-Kasım 2026). En büyük düşüş 82 / 91 / 142R yerine 102 / 153 / 249R. Kapatma kullanıcının kararıdır.

## C) Destek etiketi (yalnız bilgi, işlem kuralı değil)

| Adım | Girdi | Yapılan | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| D1 | Açılan işlem ya da konan limit emri; emir borsaya gittikten **sonra** | 4 saat - 2 hafta dilimde, işlem yönünde, 60 günden genç, kırılmamış (uzak kenarın ötesinde kapanış yok) engulf ve at nalı kutuları aranır. Yer: eski modelde ChoCh dibi ile giriş arası, limit emirlerinde giriş fiyatı. İşlemin kendi kutusu ve at nalının son mumundaki engulf sayılmaz | `engulf`, `at nalı`, `engulf + at nalı`, `yok` | Veri yok ya da hata → `` (bilinmiyor); işlem ve emir etkilenmez |
| D2 | Etiket | Bildirime bir satır, üç sonuç dosyasında son sütun `destek` | mesaj, satır | Bilinmiyorsa satır yazılmaz |
| D3 | Eski sütunlu sonuç dosyası | Açılışta sona boş `destek` sütunu eklenir; kural adı aynı, sayaç ve gerçek hesap şartı değişmez | aynı satırlar | Dosya kilitli → Karma'nınkinde açılış uyarıyla durur; ötekilerde satır bekler, sonraki tur denenir |
| D4 | Kapanan işlemler | Günlük özette etikete göre ayrı sayım; eski ve etiketsiz satırlar girmez | satırlar | - |

Geçmiş ölçüm: `ARASTIRMA_70_40.md` 34. tur (şart olarak kaldı). Bot kodu ile ölçüm 300 girişte karşılaştırıldı, 287 etiket aynı; fark, botun 10 günden eski kırılmayı 15 dakikalık yerine 1 saatlik kapanışla görmesinden beklenir.

## Hata kataloğu

| No | Tür | Belirti | Önlem | Test |
|---|---|---|---|---|
| Z1 | Güvenlik | Yöntem gerçek hesaba emir gönderir | `cuzdan.niyet` ve `_emir_ver` yalnız Demo'da kabul eder; onay da açmaz | test_gercek_hesaba_gitmez |
| Z2 | Güvenlik | Sonuçları gerçek hesap şartını açar | Ayrı dosya; şart yalnız Karma'nın dosyasına bakar | test_ayri_sayilir |
| Z3 | Veri | Kapanmamış mumla bacak ya da hacim ölçülür | Yalnız kapanmış mumlar | test_kapanmamis_mum |
| Z4 | Veri | Hacim ya da önceki tepe bilinmiyor | Kurulum yok | test_hacim_bilinmiyorsa_yok, test_bacak_sartlari |
| Z5 | Veri | Coinin verisi kesilir, emir eski bilgiyle bekler | Bir saat doğrulanamayan emir silinir | test_dogrulanamayan_emir |
| Z6 | Kural | Değilmiş seviyeye ikinci emir | Değilen bacak biter, kimliği 4 gün saklanır | test_degen_bacak_biter |
| Z7 | Kural | Tepe yenilendi, emir eski fiyatta kalır | Her taramada karşılaştırılır | test_tepe_yenilenince |
| Z8 | Limit | Yer ya da toplam risk aşılır | 10 yer, Karma ile ortak %10 sınırı; cüzdanda ayrıca | test_yer_ve_risk |
| Z9 | Limit | 0,618 emirleri Karma'nın borsa yerini doldurur | Cüzdanda iki sayaç ayrı | test_cuzdan_yeri_ayri |
| Z10 | Limit | Telegram mesaj yağmuru | Günde 15, yalnız yeri olan güçlüler | test_bildirim_siniri |
| Z11 | Limit | Ek istek hız sınırına takılır | Tarama mumları kullanılır; dakikada en çok 10 ek istek. Sınırda takip durur, borsadaki stop kalır | test_hiz_siniri |
| Z12 | Eşzamanlılık | Aynı coinde Karma ve 0,618 borsada birleşir | Coin doluysa kâğıt; Karma gelince bekleyen emir çekilir | test_karma_onceliklidir |
| Z13 | Eşzamanlılık | Emir silinirken dolar | Borsadaki kayıt durdukça silinmez; dolduysa kâğıt da dolar | test_silinirken_dolar |
| Z14 | Eşzamanlılık | Düğme ayrı iş parçacığında basılır | Sıraya yazılır, ana döngü işler | test_dugme_yolu |
| Z15 | Saat | Fiyat değdikten sonra basılan seçim sayılır | Seçimin alındığı an, değen mumdan önce olmalı | test_gec_secim |
| Z16 | Kullanıcı | Abone ya da yabancı düğmeye basar | Yalnız `.env`'deki sohbet | test_dugme_yolu |
| Z17 | Kullanıcı | Düğme emri engelledi sanılır | Onay mesajı "emir yine açık" der; seçim emre dokunmaz | test_secim_emre_dokunmaz |
| Z18 | Kullanıcı | Eski mesajın düğmesine basılır | "Bitmiş, sayılmadı" | test_gec_secim |
| Z19 | Yeniden başlatma | Emir, seçim ya da sayaç kaybolur | Hepsi durum dosyasında; emirden önce kaydedilir | test_yeniden_baslatma |
| Z20 | Yeniden başlatma | Kapalıyken geçen süre | Takip son bakılan mumdan sürer; açık pozisyonun stopu borsada | test_yeniden_baslatma |
| Z21 | Dosya | CSV Excel'de açık | Kayıt silinmez, yeniden yazılır; aynı satır iki kez yazılmaz | test_dosya_kilitli |
| Z22 | Ayrılık | Yöntemin hatası Karma'yı durdurur | Bütün girişler hata yakalar, 3 turda bir kez sahibine yazar | test_hata_karmaya_gecmez |
| Z23 | Test↔canlı | Canlı kural ölçümden farklı bacak bulur | Aynı mumlarla `fib28` dolumları karşılaştırılır | elle: `arastirma/fib_denk.py` |
| Z24 | Test↔canlı | Ölçüm bütün kurulumları alır, bot coin başına bir ve 10 yer | Güçlü ve zayıfın tamamı kâğıtta; yerdekiler ayrıca işaretli | test_guclu_zayif_ayri |
| Z25 | Sayısal | Çok ucuz coinde yuvarlama girişle stopu birleştirir | En az %0,5 stop; borsa yuvarlaması cüzdanda | test_bacak_sartlari |
| Z26 | Ayar | `TREND_FILTRE` bozuk ya da boş | Kapalı sayılır, kayda yazılır | test_trend_ayari |
| Z27 | Ayar | Filtre değişince iki kuralın sonucu karışır, eski gerçek hesap onayı geçerli kalır | Kural adı değişir: sonuçlar arşivlenir, onay düşer | test_trend_ayari |
| Z28 | Kural | Filtresizken ters işlemler ayırt edilemez | Kayıtta ve dosyada `trend` sütunu | test_trend_kapali |
| Z29 | Kural | Filtreli karşılaştırma, ters işlemlerin tuttuğu yer yüzünden eksik kalır | Kendi yeri ve riski | test_filtreli_karsilastirma |
| Z30 | Para | Demo günlük zarar sınırı iki model için ortak | Aynı hesap: sınır dolunca ikisi de durur (bilinçli) | mevcut cüzdan testleri |
| Z31 | Kural | Stop girişe çekilip işlem kapanınca 0,5R sonucu yarım kalır ya da yer dolu görünür | Kayıt kâğıtta sürer, yer ve borsa takibinden çıkar | test_yarim_r |
| Z32 | Kural | Etiket işlemi eler, geciktirir ya da hatası emri durdurur | Emirden sonra hesaplanır; her hata yutulur, etiket boş kalır | test_destek_islemi_etkilemez |
| Z33 | Yeniden başlatma | Yeni sütun yüzünden sonuçlar arşivlenir, sayaç sıfırlanır | Eski başlık yeninin başıysa sütun eklenir, satırlar kalır | test_yeni_sutun_sayaci_sifirlamaz |
| Z34 | Kural | At nalı aynı zamanda engulf diye, ya da işlemin kendi kutusu destek diye sayılır | İkisi de ayıklanır | test_destek_kurali |
| Z35 | Veri | Kırılmış, ters yönlü, küçük dilimli ya da daha kapanmamış kutu etiket olur | Yalnız kapanmış mum, 4 saat ve üstü, kırılmamış, aynı yön | test_destek_kurali |
