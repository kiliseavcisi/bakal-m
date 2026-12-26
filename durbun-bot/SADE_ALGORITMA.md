# Dürbün Bot — algoritma ve hata kataloğu

Motor: `sade.py`. Ölçüm: `gecmis_test.py` (aynı kuralın bağımsız ikinci kodu). Önceki modeller `eski/` klasöründedir, bot onları kullanmaz.

**Yol:** hacimli kutu → çıkış → kutuya dönüş → ChoCh → BoS → giriş → stop ChoCh mumunun dibinin altında → tek hedef 8R. Tek kural vardır. Bir adım eksikse işlem yok.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin (dolara sabitler hariç), 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır, sahibine haber. Vadeli veri yoksa spota GEÇİLMEZ |
| A2 | Kutu: 2h, 4h, 6h, 8h, 12h, 1d, 2d, 3d, 4d, 5d, 6d, 1w kapanmış mumlarda (2d-6d bot içinde günlük mumlardan toplanır; 3d Binance'inkiyle aynı gün başlar). Dürbün (K-K-Y-Y) ve at nalı (K-Y-K-Y, 4. mum 3.'yü yutar) hepsinde; engulf (2. mum 1.'yi yutar) ve doji+engulf (dojinin tepesini kapanışla geçen dolu mum) 1d ve üstünde. Short'ta aynası. Tek doji kutu değildir | üst mumlar | kutu (alt, üst), yön | Coin atlanır, sayılır |
| A3 | Hacim: formasyonun son iki mumundan büyüğü > 1,5 × önceki 20 mumun ortalaması (en az 8 mum) | üst mumlar | hacim oranı | Az mum → kutu sayılmaz |
| A4 | 1 saatlik mumlarda sırayla: (1) kutudan yönünde çıkış **kapanışı**, (2) fiyat kutudan en çok 3 kutu boyu uzaklaşmışken kutuya **dönüş**, (3) **ChoCh:** son belirgin tepenin (9 sol, 9 sağ mum) üstünde kapanış, (4) **BoS:** ChoCh'tan sonra oluşan yeni belirgin tepenin üstünde kapanış. Kutu 16 üst mum yaşar | 1h mumlar | BoS mumu, ChoCh mumunun dibi | Uzak kenarın ötesinde kapanış, çok uzaklaşma ya da süre → kutu biter |
| A5 | Stop: ChoCh yapan 1h mumun dibi − 1 × ATR14 (1h, BoS mumunda ölçülür). ChoCh'tan sonra daha aşağı inen iğne stopun yerini değiştirmez. Short'ta mumun tepesinin üstü | A4 | stop | BoS kapanışı ChoCh mumunun dibinden aşağıdaysa (yön teyidi bozulmuş), stop %0,3'ten yakın ya da %15'ten uzaksa → işlem yok |
| A6 | Coinin trendi: 4h EMA200 işlem yönünde. BTC'ye bakılmaz | 4h mumlar | geçti / neden | Veri yok ya da bayat → işlem yok, o saat yeniden denenir |
| A7 | Sakin coin: son 168 saatin ortalama mum boyu (tepe − dip, %) taranan coinler arasında alt yarıda | bütün coinlerin 1h mumları | sıra | Coinlerin yarısından azı ölçülebildi → işlem yok |
| A8 | Yer: aynı anda en çok 5 işlem, coinde 1. Aynı saatte çok aday varsa kutusu en hacimli olan önce | adaylar | seçim | Yer yok → işlem yok |
| A9 | Giriş: BoS mumu kapanınca o anki fiyattan. Hedef: stop mesafesinin 8 katı, tek parça | anlık fiyat | kayıt | Fiyat kapanıştan 0,25R'den çok uzaksa → işlem yok |
| A10 | Takip (dakikada bir, 1m mumla): aynı mumda önce stop, sonra hedef. 14 günde bitmezse o anki fiyattan kapanır. Stop taşınmaz, ara satış yok | 1m mumlar | sonuç R | Veri yok → tur atlanır, kaldığı mumdan sürer |
| A11 | Kayıt, mesaj ve (cüzdan açıksa) borsa emri | A9, A10 | CSV, Telegram | Yazılamazsa sahibine uyarı |

Sonuçtan işlem başı (giriş + çıkış) %0,15 masraf ve long'da günde %0,03 fonlama düşülür.

## Borsa adımları (cüzdan açıksa)

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| B1 | Niyet: emir gitmeden önce "belirsiz" listesine yazılır, durum kaydedilir | A10 | kayıt | Kaydedilemezse 3. turda uyarı |
| B2 | Kontrol: acil durdurma yok, coinde pozisyon/emir yok, yer var (varsayılan 5), günlük zarar sınırı aşılmamış (gün başı ile şimdi, ikisi de açık kâr/zarar dahil); gerçek hesapta onay bu kural için verilmiş | hesap | izin | Emir yok, nedeni sahibine |
| B3 | Adet = cüzdan bakiyesi × risk ÷ stop mesafesi. Risk varsayılan %1, gerçek hesapta en çok %0,5. Kaldıraç, tasfiye fiyatı stopun ötesinde kalacak kadar düşürülür | hesap | adet, kaldıraç | Adet küçükse emir yok |
| B4 | Hemen dolacak limit emir: o anki fiyatın en çok %0,3 (ya da 0,1R) ötesi. 15 dakikada dolmazsa silinir | B3 | emir no | Sonuç bilinmiyorsa B1 kaydı kalır, her turda emir kimliğiyle sorulur |
| B5 | **Stop, emir dolmadan hemen konur** (bot kapansa da borsada durur) | B4 | stop no | Konamazsa giriş emri geri çekilir: stopsuz emir beklemez |
| B6 | Dolunca hedef emri konur (tek hedef, pozisyonun tamamı) | dolum | hedef emri | Her turda yeniden denenir |
| B7 | 15 dakika geçti ya da kâğıttaki işlem bitti, borsada hâlâ dolmadı → emir silinir | A9 | – | Her turda yeniden denenir |
| B8 | Kapatma: önce giriş emri iptal edilir ve doğrulanır, sonra pozisyon kapatılır, sonra kalan emirler silinir | A9, /acil | "kapandı" | Borsada bir şey kaldıkça kayıt silinmez, her turda yeniden denenir |
| B9 | Pozisyon kapandıktan 1 dakika sonra borsadaki gerçek alış satışlar ve fonlama okunur, `canli_dolum_sade.csv` dosyasına yazılır, sahibine kâğıtla farkı söylenir | kapanan pozisyon | borsa giriş/çıkış fiyatı, net R | Liste eksikse artan aralıklarla yeniden sorulur; 24 saatte gelmezse eldekiyle, eksik diye yazılır. İşlemleri etkilemez |

## Geçmiş test

Veri: bugün listede olan 199 coin, 2020 - Aralık 2026, Binance 15m mumları. Sonuçlar masraf ve fonlamadan sonradır, en çok 5 açık işlemle.

| | 2020-2023 | 2024-2026 |
|---|---|---|
| **Kural (kutu_4)** | 813 işlem, +0,271R (t 2,4), %30 kârda, en derin düşüş 46R | 736 işlem, +0,224R (t 2,1), %29 kârda, en derin düşüş 46R |
| Coin trendi şartı olmadan | +0,176R | +0,065R |
| Sakin coin şartı olmadan | +0,111R | +0,114R |
| Oynak coinlerde | −0,026R | +0,027R |
| Yalnız dürbün ve at nalı | +0,311R | +0,130R |
| Yalnız engulf ve doji+engulf | +0,213R | +0,290R |
| Long / short | +0,410 / +0,286R | +0,074 / +0,266R |

Toplam 1549 işlem, +385R. Yıllara göre: 2020 +28, 2021 +26, 2022 +126, 2023 +40, 2024 +26, 2025 +23, 2026 +116. Stop ortancası %5,3, işlem ortalama 6,3 gün sürer, günde 0,62 işlem çıkar (haftada 4 kadar). Ayların %64'ü artı kapanır; art arda 24 kayıp görülmüştür. 92 işlem 8R'ye gitti; en iyi 60 işlem çıkarılınca toplam eksiye düşer.

**Risk** (bileşik, geçmişteki en derin düşüş): işlem başı %2 ile kasanın %62'si, %1 ile %38'i, %0,5 ile %21'i.

**Kutu dilimleri** (tek başına, 5 yer; 9 mumluk tepe):

| Dilim | 2020-2023 | 2024-2026 |
|---|---|---|
| 2h | +0,39R | −0,11R |
| 4h | +0,21R | +0,29R |
| 6h | +0,19R | −0,16R |
| 8h | +0,50R | +0,02R |
| 12h | +0,96R | +0,40R |
| 1d | +0,21R | +0,44R |
| 2d | +0,50R | +0,18R |
| 3d | +0,08R | +0,12R |
| 4d | +0,05R | +0,20R |
| 5d | +0,61R | +0,18R |
| 6d | +0,33R | +0,61R |
| 1w | +0,61R | +0,08R |

Daha çok dilim kârı artırmaz, işlem sayısını artırır: yalnız 12h, 1d ve 1w ile 982 işlem, +485R, düşüş 29R; 2h ve 6h olmadan 10 dilimle 1427 işlem, +497R, düşüş 37R; 12 dilimin hepsiyle 1549 işlem, +385R, düşüş 46R. 12 dilim kullanıcının isteğiyle seçildi; ölçüme göre 2h ve 6h çıkarılırsa sonuç iyileşir. Bu ikisine yer sınırı koymak denendi, belirgin fark etmedi (+419 ile +432R).

**Tepe genişliği** (12h, 1d, 1w kutularında; sağda ve solda kaç mum):

| Tepe | İşlem | Kârlı | Toplam | En derin düşüş |
|---|---|---|---|---|
| 5 (kutu_2) | 1078 | %28 | +334R | 33R |
| 7 | 1030 | %30 | +399R | 30R |
| **9** | 982 | %33 | +485R | 29R |
| 12 | 929 | %33 | +409R | 30R |

9, sonuç görülerek seçildi; gerçek katkısı daha küçük olabilir. 4-8 saatlik kutularda iyileşme görülmedi, 2-6 günlüklerde görüldü.

**Stop yeri** (5 mumluk tepe ve 12h, 1d, 1w kutularıyla ölçüldü, yalnız stop farklı):

| Stop | Mesafe | İşlem | Kârlı | Toplam | En derin düşüş |
|---|---|---|---|---|---|
| Dönüşten beri en dip − 0,5 ATR (kutu_1, önceki kural) | %6,6 | 930 | %36 | +313R | 26R |
| ChoCh mumunun dibi − 0,5 ATR | %3,8 | 1154 | %26 | +279R | 38R |
| ChoCh mumunun dibi − 1 ATR | %4,3 | 1110 | %27 | +318R | 34R |
| **ChoCh mumunun dibi − 1 ATR, dip BoS'tan önce kırıldıysa işlem yok (kutu_2)** | %4,4 | 1078 | %28 | +334R | 33R |

Dar stop kârı belirgin artırmaz: kazanan oranı düşer, düşüş biraz büyür. Düşüşe göre kazanç önceki kuralda daha iyiydi (12,2'ye karşı 10,2). Son şart, zarar eden 33 işlem görüldükten sonra eklendi.

**FVG** kurala girmedi (kutu_2 ile ölçüldü: +334R, düşüş 33R). BoS'un arkasındaki açık 1h FVG'nin ortasına emir, yoksa piyasadan giriş: +364R, düşüş 39R; emirlerin üçte biri dolmuyor. FVG'yi kutu, hedef, çıkış ya da stop yeri olarak kullanmak sonucu bozdu.

**Bu sayılara ne kadar güvenilir:**

- Kural, aynı veride denenen çok sayıda ayarın içinden seçildi. Canlı sonuç büyük olasılıkla daha düşük olur.
- Kazancın bir kısmı kutudan gelmez: aynı coine, aynı yönde, aynı trendde ve aynı stop yüzdesiyle rastgele saatte girmek işlem başı +0,12 / +0,06R verdi (4h, 8h, 12h, 1d, 2d, 3d, 6d, 1w kutularıyla kural, yer sınırı olmadan +0,43 / +0,27R). 12 rastgele tekrarın hepsi kuralın altında kaldı. 12 dilimle tekrarlanmadı.
- Listeden kalkmış coinler veride yok; sonuç bu yüzden olduğundan iyi görünebilir.
- Son dönemde 8h ve 1w kutuları tek başına neredeyse sıfır kazandırdı.

`gecmis_test.py esit`: bot kodu ile ölçüm kodu 67 coinde 4633 an için karşılaştırıldı; 3319 girişin, 3319 trend ve oynaklık ölçüsünün, 2633 sonucun hepsi aynı çıktı.

## Yol haritası

| Aşama | Ne yapılır | Bitti sayılması için |
|---|---|---|
| 1 | Kural bota yazılır, testlerden geçer | Bu belgedeki testler ve `esit` hatasız |
| 2 | Demo hesap ve kâğıt birlikte çalışır, 1R = kasanın %1'i | İlk 20 işlemde gerçek dolum (B9) kâğıtla aynı; fark varsa nedeni bulunur |
| 3 | Demo sürer | 100 kapanan işlem (geçmişteki hızla 6 ay) ve kötümser tahmin sıfırın üstünde. Kural geçmişteki kadar iyi çalışsa bile bu şart 100 işlemde %7, 300 işlemde %17, 500 işlemde %34 ihtimalle geçilir: uzun sürebilir |
| 4 | Gerçek hesap, küçük riskle (1R = kasanın en çok %0,5'i) | 3. aşama geçilmeden panel açmaz |

Demo sürerken kural değiştirilmez; değişirse sayaç sıfırdan başlar. 3. aşama tutmazsa kural bırakılır.

## Hata kataloğu

| # | Alan | Hata | Önlem | Test (`tests/`) |
|---|---|---|---|---|
| 1 | Veri | Kapanmamış mumla formasyon/kırılım | Yalnız kapanmış mumlar | test_kapanmamis_mum |
| 2 | Veri | Mum eksik, geç ya da bozuk | Coin o saat içinde dakikada bir yeniden denenir (en çok 15 kez), diğerleri sürer | test_bayat_mum_islem_yok, test_veri_yok_coin_atlanir |
| 3 | Veri | Trend ya da oynaklık verisi yok / bayat | İşlem yok; aday kaybolmaz, o saat bitene kadar her dakika yeniden denenir | test_veri_yoksa_islem_yok_sonra_denenir |
| 4 | Ağ | Tek coinde hata bütün taramayı durdurur | Coin bazında yakalanır; %20'den çoğu hatalıysa sahibine saatte bir uyarı | test_veri_yok_coin_atlanir |
| 5 | Limit/ban | Binance 429/418 | `data.py` bütün istekleri durdurur; tarama kesilir, süre bitince aynı saat yeniden denenir | test_ban_taramayi_keser |
| 6 | Saat | Geç fark edilen sinyal | Yalnız son kapanan 1 saatlik mumun BoS'u işlem olur; daha eskisi olmaz | test_gec_sinyal |
| 7 | Saat | Bilgisayar uykudan kalkar | Takip kaldığı mumdan sürer (gerekirse 15m mumla) | test_takip_uyku_sonrasi_ve_kayit |
| 8 | Ayar | Yanlış coin sayısı / saat dilimi | Geçersizse varsayılan, log'a yazılır | test_ayar_hatali |
| 9 | Sırlar | Token log'a/ekrana düşer | Log'un son metninden (hata dökümü dahil) silinir; anahtar DPAPI ile saklanır | test_token_loga_yazilmaz |
| 10 | Yeniden başlatma | Aynı sinyal iki kez | `gorulen` anahtarı durum dosyasında | test_ayni_sinyal_bir_kez |
| 11 | Yeniden başlatma | Durum dosyası bozuk | Yedeğe alınır, temiz başlanır, sahibine haber | test_bozuk_durum |
| 12 | Eşzamanlılık | İki bot aynı klasörde | İşletim sistemi dosya kilidi; ikinci bot başlamaz | test_iki_bot |
| 13 | Eşzamanlılık | Panel durum dosyasını yarım okur | Atomik yazma | test_guvenli_dosya.py |
| 14 | Sayısal | Stop sıfır / ters / aşırı | %0,3'ten yakın ya da %15'ten uzaksa işlem yok | test_stop_sinirlari |
| 15 | Sayısal | Aynı mumda stop ve TP | Önce stop sayılır | test_ayni_mumda_once_stop |
| 16 | Test↔canlı | Bot testten farklı davranır | `gecmis_test.py esit`: bot kodu ile ölçüm kodu geçmiş anlarda karşılaştırılır | test_olcum_kodu_ayni |
| 17 | Test↔canlı | Kâğıtta stop sabit, borsada taşınıyor | Cüzdan stopu taşımaz | test_cuzdan_tek_hedef |
| 18 | Kullanıcı | Eski bottan borsada pozisyon kaldı | Açılışta sahibine liste; bot dokunmaz | test_eski_pozisyon_uyarisi |
| 19 | Kullanıcı | Kural değişince eski gerçek hesap onayı yeni kurala da geçer | Onay kuralın adına bağlıdır. Eski onayla yalnız açık kalan işlemler izlenir, yeni emir verilmez | test_eski_onay_yeni_kurala_gecmez |
| 20 | Mesaj | Grafik çizilemez | Yazı olarak gider | test_grafik_hatasi |
| 21 | Veri | Listeden kalkan coinde açık kayıt | Bot **çalışırken** 3 gün boyunca hiç veri gelmezse kayıt silinir, sahibine haber; borsa kaydı kapatılır. Botun kapalı kaldığı süre sayılmaz | test_veri_gelmeyen_kayit, test_uzun_kapanis_kaydi_silmez |
| 22 | Eşzamanlılık | Borsada süre dolunca kapatma başarısız | `kapat` işareti, her turda yeniden denenir | test_cuzdan_sure_doldu_tekrar_dener |
| 23 | Kullanıcı | Panelde yanlış ayar | Kaydedilmez, alanın altında yazar | test_panel_ayar_kontrol |
| 24 | Kullanıcı | Kural değişti, eski sonuçlar yenisiyle toplanır | Eski sonuçlar arşive ayrılır; eski kuralla dolan işlem biter ama sayılmaz; dolmamış emirleri silinir | test_eski_sonuclar_arsivlenir, test_eski_kural_kaydi_sayilmaz, test_eski_emirler_silinir |
| 25 | Veri | Dolara sabit coin (RWUSD gibi) taranır | Adı USD ile biten coinler listeden çıkar | test_dolar_coinleri_yok |
| 28 | Saat | Tarama gecikir, fiyat kapanıştan uzaklaşır | Kapanıştan 0,25R'den çok uzaksa işlem yok | test_fiyat_kacti |
| 29 | Kullanıcı | "Neden almadık?" cevapsız kalır | BoS olup elenen her kutu nedeniyle 7 gün saklanır; bekleyen kutular aşamasıyla listelenir; taranmayan coin ayrıca söylenir | test_elenen_nedeni, test_izlenen_kutular, test_panel_neden_yok |
| 30 | Yeniden başlatma | Borsaya emir gitti, bot kaydedemeden kapandı: sahipsiz emir | B1: "belirsiz" kaydı; aynı kimlikli emir borsada varsa takibe alınır; botun sahipsiz emirleri 10 dakikada bir aranıp silinir | test_emir_hemen_kaydedilir, test_cuzdan_cift_kimlik, test_cuzdan_sahipsiz_emir |
| 31 | Ağ | Hedef emri konamaz, pozisyon hedefsiz kalır | Her turda yeniden denenir, sahibine bir kez haber | test_cuzdan_tp_tekrar_dener |
| 32 | Test↔canlı | Bot işlemi kapattı, borsada pozisyon açık kaldı | Bir sonraki turda piyasadan kapatılır | test_kagit_kapaninca_borsa_kapanir |
| 33 | Yeniden başlatma | Bot kapalıyken (uyku, elektrik, panel kapandı) dolan emir stopsuz kalır | B5: stop emirle birlikte; konamazsa emir de yok | test_stop_emirle_birlikte, test_stop_kabul_edilmezse_emir_yok, test_bot_kapaliyken_dolup_stop_oldu |
| 34 | Ağ | Emir gitti, yanıt da sorgu da gelmedi: bot unutur | B1/B4: belirsiz kaydı sonuç öğrenilene kadar her turda sorulur, o arada yer ve coin dolu sayılır | test_belirsiz_emir_bulunur, test_belirsiz_emir_yoksa_birakilir, test_borsa_sonucu_bilinmiyor_derse_takip_edilir |
| 35 | Ağ | İptal/kapatma başarısız ama "kapatıldı" denir | B8: borsadan doğrulanır, kalan varsa kayıt silinmez | test_acil_iptal_hatasi, test_kismi_dolumda_kapatma_sirasi, test_acil_panel |
| 36 | Limit/ban | Veri tarafındaki bekleme stop koymayı da durdurur | Stopsuz kayıtta ve kapatmada cüzdan veri beklemesini dinlemez | test_koruma_veri_beklemesini_dinlemez, test_yasakta_acilis |
| 37 | Yeniden başlatma | İlk bağlantı koparsa 10 dk hiçbir koruma yapılmaz | Borsada kaydı varken her turda yeniden bağlanılır | test_kayit_varken_hemen_baglanir |
| 38 | Veri | Kısa kopmada kalıcı olarak spot fiyata geçilir (borsa vadeli) | Otomatik geçiş yok; vadeli veri yoksa işlem yok, saatte bir haber | test_spota_gecmez, test_spot_ayari, test_liste_yoksa_haber |
| 39 | Ağ | "STOP KONULAMADI" mesajı kaybolur | Sahip mesajı kuyrukta bekler, ulaşana kadar her turda denenir; biçim hatasında düz yazı gider; hepsi log'a yazılır | test_sahip_mesaji_kuyrukta, test_sahip_mesaji_bicim_hatasi |
| 40 | Kullanıcı | Yüksek kaldıraçta tasfiye stoptan önce gelir | B3: kaldıraç stop mesafesine göre düşer | test_kaldirac_stopa_gore |
| 41 | Test↔canlı | Kâğıtta işlem bitti, borsada giriş emri hâlâ bekliyor | B7 | test_kagit_ilerledi_borsa_emri_silinir |
| 42 | Veri | Borsa "böyle emir yok" der, kayıt sonsuza kadar yer tutar | Pozisyon yoksa kayıt kapanır, varsa korumaları kurulur | test_emir_borsada_yok |
| 43 | Saat | Günlük zarar sınırı günün ilk emrinde başlar, sabahki zarar sayılmaz | Gün başı bakiyesi günün ilk turunda alınır | test_gun_basi_ilk_turda |
| 44 | Yeniden başlatma | Sonuç yazıldıktan hemen sonra kapanan bot aynı işlemi iki kez yazar | Aynı anahtar ikinci kez yazılmaz, durum hemen kaydedilir | test_sonuc_iki_kez_yazilmaz |
| 46 | Kullanıcı | Kazanmayan bot şansla gerçek hesaba geçer | En az 100 kapanan işlem ve kötümser tahmin sıfırın üstünde olmadan gerçek hesap açılmaz | test_gercek_hesap_sarti |
| 47 | Kullanıcı | "Neden aldık?" cevapsız | Ölçülen değerler mesajda ve panelde | test_neden_alindi |
| 48 | Kullanıcı | Bilgisayar uyur, kurulumlar kaçar, kimse bilmez | Bot çalışırken Windows'un kendiliğinden uyuması engellenir; 10 dakikadan uzun ara sahibine yazılır | test_ara_bildirilir |
| 49 | Kullanıcı | Program açıkken güncellenir, eski sürüm sessizce kalır | `EXE_OLUSTUR.bat` açık programı görürse durur, kopyalama hatasını söyler | elle (Windows) |
| 50 | Bağlantı | Parça doğru ama bota bağlı değil | `main` ve `tur` sahte borsa ve sahte veriyle uçtan uca çalıştırılır | test_uctan_uca.py |
| 51 | Limit/ban | Bot yasaklıyken kapanıp açılır, yasağı unutur, istek atar, yasak uzar | Yasağın bitişi `canli_yasak.json` dosyasına yazılır, açılışta okunur | test_yasak_yeniden_baslatmada_surer, test_yasak_acilista_beklenir |
| 52 | Limit/ban | Bazı istekler sınırlayıcıdan geçmez | Bütün piyasa verisi `data._get` üstünden gider | test_butun_istekler_sinirlayicidan |
| 53 | Mantık | Kutu bozulduktan, kutuya dönmeden ya da ChoCh olmadan BoS sayılır | A4 sırası zorunlu | test_kirilim_sirasi |
| 54 | Mantık | Bitmiş kutudan ikinci kez girilir | Bozulan, süresi dolan ya da BoS'u geçen kutu bir daha bakılmaz | test_bos_gectiyse_girilmez |
| 55 | Mantık | Oynaklık sırası az coinle hesaplanır, anlamsız çıkar | Listenin en az yarısının verisi yoksa işlem yok; TOP_N en az 50 | test_oynaklik_sirasi, test_ayar_hatali |
| 56 | Mantık | Aynı saatte 5'ten çok aday: sırayı coin listesi belirler | Bütün coinler taranır, adaylar kutu hacmine göre sıralanır, en hacimliler alınır | test_en_hacimli_once |
| 57 | Veri | Haftalık kutu 1h mumla 112 gün geriye bakar, tek istek yetmez | Parça parça çekilir, sonra yalnız yeni mumlar | test_uzun_gecmis_parcali, test_gecmis_boyu |
| 58 | Saat | Bot 10 günden uzun kapalı kaldı, takip baştaki mumları atlar | Eksik mumlar parça parça çekilir | test_uzun_aradan_sonra_takip |
| 59 | Test↔canlı | Tek hedefli işlemde borsaya pozisyonun üçte biri kadar hedef konur | Hedef sayısı kayıttan okunur | test_cuzdan_tek_hedef |
| 60 | Test↔canlı | Kâğıtta hemen girildi, borsada emir günlerce bekler | Fiyata yakın limit, 15 dakikada dolmazsa silinir | test_borsa_girisi |
| 61 | Ağ | Taramada çok coin hatalı, o saatin sinyali kaybolur | Yalnız hatalı coinler dakikada bir yeniden denenir; art arda 20 coin hatalıysa tur kesilir | test_cok_hata_yeniden_tarar |
| 62 | Ayar | Eski `.env` dosyasındaki TP ve dilim ayarı yeni kuralı bozar | Kuralın sayıları ayarlanamaz, eski satırlar okunmaz | test_eski_ayarlar_kurali_bozmaz |
| 63 | Saat | Bilgisayarın saati yanlış: açık mum kapanmış sanılır ya da sinyal geç kalır | Binance saatiyle fark saatte bir ve bilgisayarın saati değişince ölçülür, bütün hesaplara eklenir | test_saat_farki, test_saat_degisince_yeniden_olculur, test_onbes_dakika_binance_saatiyle |
| 64 | Saat | Haftalık mum pazartesi kapanır, bot perşembeye kadar eskisini kullanır | Hafıza, son mumun açılışından sayılarak yenilenir | test_haftalik_mum_pazartesi_yenilenir |
| 65 | Kullanıcı | Gerçek hesapta pozisyon açıkken Demo seçilir: bot pozisyonu Demo'da bulamaz, "kapandı" sanır, bırakır | Her kayıt hesabını taşır. Panel hesap değişikliğini kabul etmez; ayar elle değişse bile bot eski hesaptaki işlem bitene kadar onu izler, yeni emir vermez | test_hesap_degisince_acik_islem_dusmez |
| 67 | Mantık | Stop, ChoCh mumu yerine başka bir mumun dibine konur | A4: dip yalnız ChoCh mumunda yazılır, sonraki mumlar değiştirmez | test_stop_choch_mumunda |
| 68 | Mantık | Fiyat BoS'tan önce ChoCh mumunun dibini kırar, BoS onun altında gelir: yön teyidi bozulmuştur, stop da anlamsız dar kalır | A5: işlem yok, nedeni yazılır | test_choch_dibi_kirilmis |
| 69 | Test↔canlı | Aynı mumda aynı hacimli iki formasyon: bot ile ölçüm kodu farklı kutuyu seçer | A2: iki kodda da sıra aynı (dürbün, at nalı, engulf, doji+engulf) | test_ayni_mumda_formasyon_sirasi |
| 66 | Limit/ban | Yasak sürerken açılan bot sahibine her dakika "bağlanamadı" yazar | Yasak bitene kadar sessizce beklenir; yalnız kalan süresi değişen hata yeniden yazılmaz | test_yasakta_acilis |
| 70 | Kullanıcı | Risk fazla: art arda kayıpta kasanın yarısı gider | Varsayılan %1. Gerçek hesapta %0,5'ten fazlası panelde kabul edilmez, ayar dosyasında yazsa da %0,5 uygulanır; Demo'da %1'in üstü mesajda uyarılır | test_risk_siniri, test_panel_risk_siniri |
| 71 | Mantık | Günlük zarar sınırı izole pozisyonun açık zararını görmez (`crossUnPnl` yalnız çapraz marjı sayar) | B2: açık kâr/zarar pozisyonlardan toplanır | test_acik_zarar_sayilir |
| 72 | Ağ | Açık zarar okunamaz, sınır yanlış hesaplanır | O tur yeni emir verilmez, sahibine nedeni yazılır; stop ve kapatma işleri sürer | test_acik_zarar_okunamazsa_emir_yok |
| 73 | Test↔canlı | Borsa kâğıttan kötü fiyata doldurur, kimse fark etmez | B9 | test_dolum_kaydi, test_panel_dolum_ozeti |
| 74 | Ağ | İşlem listesi geç gelir ya da eksiktir, yarım sonuç yazılır | B9: giriş ve çıkış adedi tamamlanana kadar yazılmaz; 24 saat sonra "eksik" diye yazılır | test_dolum_gec_gelir |
| 75 | Yeniden başlatma | Aynı dolum iki kez yazılır ya da kaybolur | Bekleyen kayıt durum dosyasında; yazılmış anahtar bir daha yazılmaz | test_dolum_kaydi |
| 76 | Limit/ban | İşlem listesi en çok 7 günlük istenir, işlem 14 gün sürer | 7'şer günlük parçalarla istenir | test_dolum_yedi_gunluk_parca |
| 77 | Veri | 2d-6d mumları Binance'te yok ya da başka günde başlar, bitmemiş mum kapanmış sayılır | Günlük mumlardan sabit başlangıçla toplanır; süresi dolmamış grup atılır | test_gunlukten_toplama, test_olcum_kodu_ayni |

"elle" yazan satırın otomatik testi yok: **EKSİK**.
