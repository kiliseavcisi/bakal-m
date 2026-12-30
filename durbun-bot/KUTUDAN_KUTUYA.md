# Kutudan kutuya (asıl model, `kutudan_2`) — algoritma ve hata kataloğu

Saf kurallar `kume.py`, akış `sade.py`, borsa `cuzdan.py`. Eski model (`kutu_13`, `SADE_ALGORITMA.md`) duruyor, ama yeni işlem açmaz: panel > Ayarlar > İşlem modeli (`.env` `MODEL=kutudan` ya da `kutu_13`) ile geri dönülür.

**Yol:** taze kutular üst üste → ChoCh → kutuya limit emir → fiyat gelir → karşı kutuda yarısı satılır → karşı kutu kırılırsa stop onun arkasına geçer, işlem sürer. Long ve short aynı kuralın aynasıdır. Piyasadan giriş yok, sabit R hedefi yok, trend / hacim / denge / en az R süzgeci yok.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| M1 | Model seçimi: `MODEL` ayarı. Yeni kuralın adı `kutudan_2` | .env | kural adı, yerler | Tanınmayan değer → kutudan kutuya, kayda uyarı |
| M2 | Coin listesi A1 ile aynı; 5 dakikada bir 5m, 15m ve 1h mumlar | Binance | kapanmış mumlar | Eksik, boşluklu ya da bayat mum → o coinde yeni emir yok, dakikada bir yeniden denenir |
| M3 | Kutular: 15 dakikadan 2 haftaya grafikteki bütün dilimlerde (15, 30, 45dk; 1, 2, 3, 4, 6, 8, 12 saat; 1, 2, 3 gün; 1, 2 hafta) beş formasyon (`KAGIT_KOLLAR.md` B2-B3). Saat altı dilimlerde son 10 günün kutuları. Yalnız hiç değilmemiş, 60 günden genç kutu sayılır | 1h, 15m mumlar | taze kutular | Kutu yok → emir yok |
| M4 | ChoCh: 15m mumda, iki yanında 9 mum olan son belirgin tepe ya da dibin ötesinde **kapanış**. En son kırılımın yönü geçerlidir | 15m mumlar (10 gün) | yön, an | Kırılım bulunamadı → emir yok |
| M5 | Kurulum: ChoCh yönünde, üst üste gelen taze kutular örnek ETH işleminin dizilimini **her ölçekte** arar. Ölçek S (90 dakikadan 2 haftaya): S/6 ile S arasındaki dilimlerin kutuları; en az 4 farklı boyda dilim (1,3 kat ara), 2S/3 ve üstünde engulf, S/3 ve altında doji ya da doji+engulf. S = 12 saatte bu 2-4-8-12 saatlik örneğin kendisidir. Aynı coinde büyük ölçek önce gelir ve küçüğün bekleyen emrinin yerini alır. ChoCh, bu kutuların en eskisi başladıktan sonra olmalı | M3, M4 | giriş = kutunun yakın kenarı; stop = üst üste gelen bölgenin %0,1 arkası | Stop %0,5'ten yakın ya da %12'den uzak → emir yok |
| M6 | Hedef: karşı yöndeki en yakın taze kutunun yakın kenarı. Yalnız emir anında (ChoCh ve dizilim tamamlandığında) bilinen kutular; sonradan oluşan sayılmaz. Girişe %0,45'ten (masrafın üç katı) yakın kutu hedef olmaz, sıradaki alınır. Ötedeki karşı kutular da kayda yazılır | M3, M5 | hedef, karşı kutu listesi | Karşı kutu yok → emir yok. S/6'dan küçük dilimin karşı kutusu hedef sayılmaz |
| M7 | Limit emir: fiyat girişe 1R'den yakınsa kutunun kenarına konur, stop da borsada. Fiyat 2R'den uzaklaşırsa ya da kurulum bozulursa (ChoCh ters döndü, kutu eskidi) silinir; hedef değişirse güncellenir. Coin başına tek emir | M5, M6, anlık fiyat | bekleyen emir | Fiyat kenarı geçmişse emir verilmez (piyasadan girmek olurdu) |
| M8 | Yer: emir ve pozisyon birlikte en çok 30, girişe en yakın olan önce. Risk her işlemde aynı: kasa × risk % × 0,25. Toplam açık risk sınırı A8'deki gibi kasanın %10'u; eski modelden kalan işlemler de sayılır | açık kayıtlar | emir ya da neden | Yer yok → "neden almadık" listesi |
| M9 | Dolum (1m mum): fiyat kenarı %0,05 geçince. Borsa daha önce doldurduysa kâğıt da dolar. Kutuya değip 4 saatte dolmayan ya da değdikten sonra 1R kaçan emir silinir. Dolum mumunda yalnız stop sayılır | 1m mumlar, borsa kaydı | açık işlem | Borsadaki emir silinemedi → kayıt durur, dakikada bir denenir |
| M10 | Karşı kutuya değince **yarısı** satılır, kalanın stopu girişe çekilir | 1m mumlar | TP1 | Yarısı borsanın en küçük emrinden azsa tamamı orada satılır |
| M11 | **Devam:** 15m mum bir karşı kutunun uzak kenarının ötesinde kapanırsa o kutu kırılmıştır; stop o kutunun yakın kenarının %0,1 arkasına geçer. Sonraki her karşı kutuda aynısı. Stop hiç geri gitmez | 15m kapanışı, M6 listesi | yeni stop | Yalnız iğneyle geçti → stop yerinde |
| M12 | Bitiş: stop ya da 30 gün. R hep ilk stopla ölçülür; masraf %0,15, long'da günde %0,03 | M10, M11 | `STOP`, `TP1+GİRİŞ`, `TP1+KUTU`, `SÜRE` | A10 ile aynı |

Yarım satış, stopun girişe çekilmesi, 1R / 2R emir mesafesi ve 30 gün bizim seçimimizdir; geçmişte ölçülmedi. Girişlerin ölçümü `ARASTIRMA_70_40.md` 23. turdadır ve **kazandırdığını göstermez**.

**Geçiş:** eski modelin borsada bekleyen emri silinir; açık işlemleri kendi stop ve hedefiyle biter, sayılmaz. Eski sonuç dosyası kenara alınır, sayaç sıfırdan başlar. Kâğıt kollar (short, geniş, eski kutudan kutuya) yeni işlem açmaz, açık olanlar biter. Gerçek hesap onayı kural adına bağlı olduğu için düşer; açılması için bu kuralla 250 kapanan işlem (eskiden 5 yer × 50) ve şansla açıklanamayan kazanç şartı sürer.

## Hata kataloğu

| # | Tür | Belirti | Önlem | Test (`tests/test_kutudan.py`) |
|---|---|---|---|---|
| Y1 | Veri | Gelecekteki mum ChoCh'u ya da hedefi belirler | Yalnız kapanmış mum; hedef emir anında bilinen kutudan | test_choch_gelecegi_gormez, test_hedef_emir_aninda |
| Y2 | Veri | Mum eksik ya da bayat, eski kurulumla emir verilir | Hata sayılır, emir yok; mevcut emir bir saat doğrulanamazsa silinir | test_bayat_mumda_emir_yok, test_dogrulanamayan_emir_silinir |
| Y3 | Kural | ChoCh yok ya da ters yönde, yine emir konur | M4-M5 | test_choch_sarti |
| Y4 | Kural | Emir konduktan sonra ChoCh ters döner ya da kutu değişir | Her taramada yeniden bakılır, bozulan emir silinir | test_kurulum_bozulunca_silinir |
| Y5 | Kural | Hedef masrafı karşılamayacak kadar yakın | %0,45 altı atlanır | test_yakin_hedef_atlanir |
| Y6 | Kural | Fiyat kenarı geçmişken limit konur, piyasadan dolar | Anlık fiyat kenarın doğru tarafında değilse emir yok | test_fiyat_gecmisse_emir_yok |
| Y7 | Limit | Çok sayıda emir yerleri ve marjı doldurur | 1R / 2R mesafe, 30 yer, %10 risk, yakın olan önce | test_yer_ve_risk, test_uzaklasinca_silinir |
| Y8 | Eşzamanlılık | Emir silinirken borsada dolar, kâğıt kaydı kaybolur, pozisyon sahipsiz kalır | Borsada kaydı duran emir silinmiş sayılmaz; pozisyon olduysa kâğıt da dolar | test_silinirken_dolan_emir |
| Y9 | Test↔canlı | Borsa kenarda dolar, kâğıt %0,05 aşmayı bekler | M9: borsa dolduysa kâğıt dolar | test_borsa_once_dolarsa |
| Y10 | Test↔canlı | Kâğıt dolar, Demo fiyatı farklı olduğu için borsa dolmaz | 15 dakika sonra borsadaki emir silinir (B7) | test_borsa_dolmazsa |
| Y11 | Test↔canlı | Dolum mumunun tepesi hedef sayılır, oysa önce olmuştur | O mumda yalnız stop | test_dolum_mumunda_hedef_yok |
| Y12 | Ağ | Tarama fiyatın değdiği emri "kutu artık taze değil" diye siler | Değen emre tarama dokunmaz | test_degen_emir_durur |
| Y13 | Kural | Kutu iğneyle geçilir, stop erken taşınır | 15m kapanış şartı | test_igne_stopu_tasimaz |
| Y14 | Kural | Stop geri gider | Yalnız daha iyi stop yazılır | test_devam_stop_kutuya |
| Y15 | Ağ | Borsada stop taşınırken eskisi silinir, yenisi konamaz | Önceki seviyeye hemen geri konur, her turda yeniden denenir | test_borsa_stopu_kutuya, test_kutu_stopu_konamazsa |
| Y16 | Yeniden başlatma | Stop taşınırken bot kapanır | Emir adındaki sıra numarası borsadan okunur, ikinci kez taşınmaz | test_kutu_stopu_yarida_kalirsa |
| Y17 | Yeniden başlatma | Bekleyen limit emri açılışta "eski kural" diye silinir | Yalnız başka kuralın emri silinir | test_yeniden_baslatmada_emir_durur |
| Y18 | Yeniden başlatma | Bot kapalıyken emir dolar | Stop zaten borsadadır; açılışta pozisyon takibe alınır, hedef konur | test_kapaliyken_dolan |
| Y19 | Sayısal | Tek hedefli kayıt hedefte tamamen bitmiş sayılır | `surer` işareti, pay %50 | test_yarisi_satilir |
| Y20 | Sayısal | Yarısı borsanın en küçük emrinden az | Tamamı ilk hedefte satılır | test_yarisi_kucukse |
| Y21 | Ayar | `MODEL` yanlış yazılır | M1 | test_model_ayari |
| Y22 | Ayar | Eski kuralın gerçek hesap onayı yeni modelde geçer | Onay kural adına bağlı; 250 işlem şartı | test_gercek_onay_duser, test_gercek_sart |
| Y23 | Yeniden başlatma | Eski modelin açık işlemi yeni kuralla yönetilir ya da sayılır | Kayıt kendi paylarını taşır, kural adı farklı olan sayılmaz | test_eski_islem_surer |
| Y24 | Limit | Aynı emir yeniden konunca borsa kimliği çakışır | Anahtar emir anını taşır | test_uzaklasinca_silinir |
| Y25 | Kullanıcı | Emir, dolum ve stop değişikliği görünmez | Hepsi mesaj; bekleyen emir panelde | test_mesajlar, test_panel_bekleyen |
| Y26 | Test↔canlı | Kurallar ölçümden sapar | ETH örneği aynı giriş, stop ve hedefi verir; ChoCh ölçüm koduyla aynı | test_choch_olcumle_ayni; ETH "elle" |
| Y28 | Eşzamanlılık | Taşınan stop pozisyon kapanınca borsada kalır, sonraki işlemi kapatır | Taşınan stop da botun kimliğini (`mk`) taşır, kapanışta silinir | test_borsa_stopu_kutuya |
| Y29 | Yeniden başlatma | Program yeni modelle hiç açılmaz ya da eski kayıtta takılır | Açılış sahte borsayla baştan sona çalıştırılır; ayrıca exe Actions'ta açılıp taratılır | test_main_yeni_modelle |
| Y30 | Kural | Küçük dilimler büyük kurulumun yerini kapar | Büyük ölçek önce; bekleyen küçük emir silinir. Küçük ölçeğin açık işlemi varsa büyük beklemez, kaçar (coinde tek pozisyon) | test_butun_dilimler, test_buyuk_olcek_yerine_gecer |
| Y31 | Kural | 9, 10, 11 saat gibi neredeyse aynı dilimler dört ayrı dilim sayılır | 1,3 kat ara şartı; grafikte olmayan ara dilimler kullanılmaz (ETH'de girişi 1550,8'den 1572'ye kaydırıyordu) | test_bant |
| Y32 | Veri | Haftalık ve 3 günlük mum yanlış günde başlar | Binance'in başlangıç günü kaydırılır | test_oku_dilimler_olcumle_ayni |
| Y27 | Ağ | Bot uzun süre kapalı, borsadaki limit emri yerinde kalır | Stop borsada; açılışta M7 yeniden bakılır. Kapalıyken silinemez | **EKSİK** (bot çalışmadan önlenemez) |

Gerçek mumlarla prova (30 Aralık 2026), botun kendi kodu, 5 dakikalık adım, sahte borsa. Bütün dilimlerle 36 coin, 4 gün: 45 emir, 20 dolum, 18 kapanan işlem, toplam yaklaşık -4,6R; stopsuz kalan pozisyon ve kâğıt-borsa farkı yok. Akışı sınar, kazancı göstermez; saat altı ve saatlik ölçekler geçmişte **ölçülmedi**. ETH (29-30 Aralık): limit 1550,8, stop 1521,6, hedef 1728; 30 Aralık'ta doldu.
