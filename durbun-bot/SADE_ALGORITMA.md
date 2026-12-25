# Dürbün Bot — algoritma ve hata kataloğu

Motor: `sade.py`. Ölçüm: `gecmis_test.py` (aynı kuralların bağımsız ikinci kodu). Önceki modeller `eski/` klasöründedir, bot onları kullanmaz.

**Yol:** yön → kutu → kırılım (kapanışla) → kutuya dönüş → giriş → stop → 3 TP. Bir adım eksikse işlem yok, nedeni "Elenenler"e yazılır.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin (dolara sabitler hariç), 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır, sahibine haber. Vadeli veriye ulaşılamazsa spota GEÇİLMEZ, işlem olmaz |
| A2 | Kutu: üst dilimde (1h, 4h, 6h, 12h, 1d, 1w) kapanmış mumlarla dürbün (K-K-Y-Y), at nalı (K-Y-K-Y, 4. mum 3.'yü yutar) ya da doji (gövde ≤ %10) | kapanmış mumlar | kutu (alt, üst), yön (doji: yönsüz) | Coin/dilim atlanır, sayılır |
| A3 | Kırılım: alt dilimde (1h/4h→15m, 6h/12h/1d→1h, 1w→4h; 1h kutu yalnız Giriş 3'te) formasyondan sonra en çok 6 üst mum içinde kutunun dışındaki ilk **kapanış**. Doji'de yönü bu verir. Dürbün/at nalında 4. mumun içinde de olabilir | alt mumlar | yön, kırılım anı | Ters taraftan kapanırsa kutu biter |
| A4 | Büyük kutu baz: giriş fiyatını kapsayan, en çok 6 mumluk, bozulmamış en büyük kutu bulunur. O kutu kırılıp yön vermeden (A3) küçük kutudan işlem yok; verdikten sonra yalnız onun yönünde. Bozulma = kendi yönünün tersindeki kenarın ötesinde kapanış | büyük dilim mumları | izin var/yok | Büyük dilim verisi alınamadı → işlem yok |
| A5 | Eleme (hepsi şart): kutu ve kırılım hacmi ≥ 1.5 × önceki 20 mum; coin ve BTC 4h EMA200'ün işlem yönünde; coin 4h EMA50'den ≥ %4, günlük EMA50'den < %20 uzakta; piyasa ısısı < 0.22 | 4h, 1d, 1h mumlar | geçti / neden | Veri yok ya da bayat → işlem yok |
| A6a | **Giriş 1 — kutuya değince:** kırılan kutu kenarına limit, 10 üst mum geçerli. Stop: formasyonun son 4 mumunun ucu ± %0.5, en az %2 | A3 | giriş, stop | Fiyat şimdiden kutuda / stop > %12 → işlem yok |
| A6b | **Giriş 2 — mum kapanışı:** kırılımdan sonra 10 üst mum içinde fiyat kutuya iğne atar ve **üst dilim mumu yeniden kutunun dışında kapanır** → o kapanıştan giriş. Stop: iğnenin ötesi + alt dilim ATR14'ün yarısı, en az %1 | A3, üst mumlar | giriş, stop | Mum uzak kenarın ötesinde kapanırsa iptal; fiyat 0.25R'den çok kaçtıysa / stop > %12 → işlem yok. Kayda o anki gerçek fiyat yazılır |
| A6c | **Giriş 3 — grup kurgusu:** formasyon kutusundan (1h ve üstü) çıkış **kapanışı** → 16 üst mum içinde kutuya dönüş → alt dilimde son küçük tepenin (2 sol, 2 sağ mum) üstünde kapanış → o kapanıştan giriş. Stop: kutudaki iğnenin ötesi + alt dilim ATR14'ün yarısı, en az %1 | A2, alt mumlar | giriş, stop | Uzak kenarın ötesinde kapanış → iptal; fiyat 0.25R'den çok kaçtıysa / stop > %12 → işlem yok |
| A7 | Hedef: TP1/TP2/TP3 = 1R/2R/3R, her birinde 1/3 kapanır; stop taşınmaz | A6 | seviyeler | – |
| A8 | Yer: giriş türü başına coinde 1, toplam en çok 20 kayıt. Sinyal en çok 15 dk eski | açık kayıtlar | kayıt | Yer yok / geç → işlem yok |
| A9 | Takip (dakikada bir, 1m mumla): dolum (fiyat kenarı %0.05 geçince) → aynı mumda önce stop → TP'ler. İşlem en uzun 20 gün | 1m mumlar | sonuç R | Veri yok → o tur atlanır, kaldığı mumdan sürer |
| A10 | Kayıt + mesaj + (cüzdan açıksa) borsa emri. **Borsaya yalnız Giriş 1 gider** | A5-A9 | CSV, Telegram | Yazılamazsa sahibine uyarı |

## Borsa adımları (cüzdan açıksa)

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| B1 | Niyet: emir gitmeden önce "belirsiz" listesine yazılır, durum kaydedilir | A10 | kayıt | Kaydedilemezse 3. turda uyarı |
| B2 | Kontrol: acil durdurma yok, coinde pozisyon/emir yok, yer var (varsayılan 5), günlük zarar sınırı aşılmamış | hesap | izin | Emir yok, nedeni sahibine |
| B3 | Adet = bakiye × risk ÷ stop mesafesi. Kaldıraç, tasfiye fiyatı stopun ötesinde kalacak kadar düşürülür | hesap | adet, kaldıraç | Adet küçükse emir yok |
| B4 | Limit emir | B3 | emir no | Sonuç bilinmiyorsa B1 kaydı kalır, her turda emir kimliğiyle sorulur |
| B5 | **Stop, emir dolmadan hemen konur** (bot kapansa da borsada durur) | B4 | stop no | Konamazsa giriş emri geri çekilir: stopsuz emir beklemez |
| B6 | Dolunca TP1/2/3 konur | dolum | TP'ler | Her turda yeniden denenir |
| B7 | Kâğıt TP1'e vardı ya da süre bitti, borsada hâlâ dolmadı → emir silinir | A9 | – | Her turda yeniden denenir |
| B8 | Kapatma: önce giriş emri iptal edilir ve doğrulanır, sonra pozisyon kapatılır, sonra kalan emirler silinir | A9, /acil | "kapandı" | Borsada bir şey kaldıkça kayıt silinmez, her turda yeniden denenir |

## Geçmiş test (2026-12-25)

201 coin, 15m mum, 2020-01 → 2026-12, komisyon %0.1, aynı anda giriş türü başına en çok 20 işlem. t = haftaya göre kümelenmiş.
Yeniden üretmek için: `python gecmis_test.py`.

**Borsaya gitme ölçütü:** iki dönemde de artı ve en az birinde t ≥ 2. Giriş 2 ve 3 iki dönemde de artı ama sıfırdan ayrılmıyor (t 0.3 / 0.8 ve 0.7 / 1.2),
bu yüzden kâğıtta kalırlar. İlk ölçüt yalnız "iki dönemde de artı" idi; t şartı sonuçlar görüldükten sonra eklendi.

| Giriş (elemeden geçenler) | 2020-23 | 2024-26 | Düşüş |
|---|---|---|---|
| **1 — kutuya değince** | 177 işlem, +0.28R (t 2.2) | 416 işlem, +0.09R (t 0.9) | 24R / 38R |
| **2 — mum kapanışı** | 174 işlem, +0.04R (t 0.3) | 446 işlem, +0.07R (t 0.8) | 17R / 25R |
| **3 — grup kurgusu** | 341 işlem, +0.06R (t 0.7) | 695 işlem, +0.08R (t 1.2) | 24R / 26R |
| 3, büyük kutu kuralı (A4) olmadan | 649 işlem, +0.02R (t 0.2) | 1280 işlem, +0.02R (t 0.4) | 37R / 60R |
| 3, eleme (A5) olmadan | −0.08R (t −6.0) | −0.03R (t −1.9) | 1204R / 419R |
| 1, büyük kutu kuralı (A4) olmadan | 314 işlem, +0.24R (t 2.3) | 628 işlem, +0.14R (t 1.7) | 28R / 55R |
| **1, borsadaki gibi en çok 5 yer** | 153 işlem, +0.29R (t 2.1) | 269 işlem, **+0.01R (t 0.1)** | 20R / 19R |
| 1, en çok 10 yer | 175 işlem, +0.28R (t 2.2) | 353 işlem, +0.02R (t 0.3) | 23R / 31R |
| 1 ve 2, eleme (A5) olmadan | −0.02 / −0.05R | −0.03 / −0.04R | 181R / 556R |
| Kaldırıldı: kutu içi fib 0.5 | −0.10R (t −0.8) | +0.27R (t 2.4) | 31R |
| Kaldırıldı: alt dilim mum kapanışı | +0.07R | −0.06R | 27R / 83R |

A4 Giriş 1'de işlem sayısını ve düşüşü azaltıyor, işlem başı kazancı artırmıyor; Giriş 3'te kazancı da artırıyor. Kullanıcı tercihi olarak açık.

Giriş 3 grubun kurgusudur (kutu → dönüş → alt dilim kırılımı → iğnenin ötesinde stop); işlemi seçen A4 ve A5 ise botundur, grubun kendi seçimi
bilinmiyor. Aynı kurgunun denenip alınmayan biçimleri (elemesiz, 201 coin; 2020-23 / 2024-26): kutu içi 0.5 geri çekilme −0.15 / −0.16R, 0.618 −0.18 / −0.19R,
kenara limit + uzak kenar stop −0.15 / −0.16R, eşit dip/tepe + süpürme şartı −0.07 / −0.06R. 15m kutu → 5m kırılım yalnız 13 coin, 70 günde
ölçüldü: −0.13R; bota alınmadı.

Giriş 1, yıllara göre işlem başı: 2020 +0.50R · 2021 +0.28R · 2022 +0.05R · 2023 +0.42R · 2024 +0.19R · **2025 −0.17R** · 2026 +0.19R.
2024-26'da short +0.22R, **long −0.08R**. Aynı dönemin toplam kârı (+35R) iki haftadan geliyor (29 Ocak ve 28 Mayıs 2026, +37R); o iki hafta
olmadan sonuç sıfır. Stop %0.2 kötü dolarsa Giriş 1 +0.26 / +0.07R, Giriş 2 +0.00 / +0.02R.

**Bu bir kâr kanıtı değildir.** Borsa cüzdanının varsayılan ayarıyla (5 yer) 2024-26'da gösterilmiş bir kazanç yok. 2024-26 sonucu istatistik olarak sıfırdan ayrılmıyor (t < 2), 2025 eksi geçti. Eleme şartları iki dönem de
görülerek seçilmişti, yani 2024-26 tam "görülmemiş veri" değildir. Test spot fiyatla ve bugün yaşayan coinlerle yapıldı; fonlama ücreti,
fiyat kayması ve silinen coinler yok. Gerçek sınav kâğıttaki sonuçtur.

## Hata kataloğu

| # | Alan | Hata | Önlem | Test (`tests/`) |
|---|---|---|---|---|
| 1 | Veri | Kapanmamış mumla formasyon/kırılım | Yalnız kapanmış mumlar | test_kapanmamis_mum |
| 2 | Veri | Mum eksik / az / fiyat bozuk | Bir kez daha denenir, olmazsa coin atlanır, diğerleri sürer | test_anlik_kopma_tekrar_denenir, test_veri_yok_coin_atlanir |
| 3 | Veri | Eleme verisi yok ya da bayat | İşlem yok | test_eleme_veri_yoksa_islem_yok |
| 4 | Ağ | Tek coinde hata bütün taramayı durdurur | Coin bazında yakalanır; %20'den çoğu hatalıysa sahibine saatte bir uyarı | test_veri_yok_coin_atlanir |
| 5 | Limit/ban | Binance 429/418 | `data.py` bütün istekleri durdurur; tarama kesilir, sonra tekrar denenir | test_ban_taramayi_keser |
| 6 | Saat | Geç fark edilen sinyal | 15 dakikadan eskiyse işlem yok | test_gec_sinyal |
| 7 | Saat | Bilgisayar uykudan kalkar | Takip kaldığı mumdan sürer (gerekirse 15m mumla) | test_takip_uyku_sonrasi_ve_kayit |
| 8 | Ayar | Yanlış TP / dilim / coin sayısı | Geçersizse varsayılan, log'a yazılır | test_ayar_hatali |
| 9 | Sırlar | Token log'a/ekrana düşer | Log'un son metninden (hata dökümü dahil) silinir; anahtar DPAPI ile saklanır | test_token_loga_yazilmaz |
| 10 | Yeniden başlatma | Aynı sinyal iki kez | `gorulen` anahtarı durum dosyasında | test_emir_ve_ayni_sinyal_bir_kez |
| 11 | Yeniden başlatma | Durum dosyası bozuk | Yedeğe alınır, temiz başlanır, sahibine haber | test_bozuk_durum |
| 12 | Eşzamanlılık | İki bot aynı klasörde | İşletim sistemi dosya kilidi; ikinci bot başlamaz | test_iki_bot |
| 13 | Eşzamanlılık | Panel durum dosyasını yarım okur | Atomik yazma | test_guvenli_dosya.py |
| 14 | Sayısal | Stop sıfır / ters / aşırı | En az %2 (giriş 1) / %1 (giriş 2), en çok %12 | test_stop_sinirlari |
| 15 | Sayısal | Aynı mumda stop ve TP | Önce stop sayılır | test_ayni_mumda_once_stop |
| 16 | Test↔canlı | Bot testten farklı davranır | `gecmis_test.py esit`: bot kodu ile ölçüm kodu geçmiş anlarda karşılaştırılır | test_olcum_kodu_ayni |
| 17 | Test↔canlı | Kâğıt stopu sabit, borsa TP1'de girişe çekiyor | Cüzdan stopu taşımaz | test_cuzdan_stop_tasimaz |
| 18 | Kullanıcı | Eski bottan borsada pozisyon kaldı | Açılışta sahibine liste; bot dokunmaz | test_eski_pozisyon_uyarisi |
| 19 | Kullanıcı | Testte kazanmayan giriş gerçek parayla açılır | Borsaya yalnız Giriş 1 | test_borsaya_sadece_giris1 |
| 20 | Mesaj | Grafik çizilemez | Yazı olarak gider | test_grafik_hatasi |
| 21 | Veri | Listeden kalkan coinde açık kayıt | Bot **çalışırken** 3 gün boyunca hiç veri gelmezse kayıt silinir, sahibine haber; borsa kaydı kapatılır. Botun kapalı kaldığı süre sayılmaz | test_veri_gelmeyen_kayit, test_uzun_kapanis_kaydi_silmez |
| 22 | Eşzamanlılık | Borsada süre dolunca kapatma başarısız | `kapat` işareti, her turda yeniden denenir | test_cuzdan_sure_doldu_tekrar_dener |
| 23 | Kullanıcı | Panelde yanlış ayar | Kaydedilmez, alanın altında yazar | test_panel_ayar_kontrol |
| 24 | Kullanıcı | Kural değişti, eski sonuçlar yenisiyle toplanır | Eski sonuç dosyası arşivlenir; eski kuralla dolan işlem biter ama sayılmaz; eski kuralın dolmamış emirleri silinir | test_eski_sonuclar_arsivlenir, test_eski_kural_kaydi_sayilmaz, test_eski_emirler_silinir |
| 25 | Veri | Dolara sabit coin (RWUSD gibi) taranır | Adı USD ile biten coinler listeden çıkar | test_dolar_coinleri_yok |
| 26 | Mantık | Küçük kutudan büyük kutuya ters işlem | A4 | test_buyuk_yon, test_buyuk_kutu_baz |
| 27 | Ağ | Büyük dilimin verisi alınamaz, kural sessizce atlanır | İşlem yok, coin hatalı sayılır | test_buyuk_kutu_verisi_yoksa_islem_yok |
| 28 | Saat | Giriş 2 ve 3'te tarama gecikir, fiyat kapanıştan uzaklaşır | Kapanıştan 0.25R'den çok uzaksa ya da fiyat alınamazsa işlem yok | test_kapanis_fiyat_kacti |
| 29 | Kullanıcı | "Neden almadık?" cevapsız kalır | Kırılımı olan her kurulum nedeniyle 7 gün saklanır (stop çok uzak, fiyat kutuda dahil); taranmayan coin ayrıca söylenir | test_elenen_nedeni, test_giris_olmayan_nedeni, test_panel_neden_yok |
| 30 | Yeniden başlatma | Borsaya emir gitti, bot kaydedemeden kapandı: sahipsiz emir | B1: "belirsiz" kaydı; aynı kimlikli emir borsada varsa takibe alınır; botun sahipsiz emirleri 10 dakikada bir aranıp silinir | test_emir_hemen_kaydedilir, test_cuzdan_cift_kimlik, test_cuzdan_sahipsiz_emir |
| 31 | Ağ | TP emri konamaz, pozisyon hedefsiz kalır | Konamayan TP her turda yeniden denenir, sahibine bir kez haber | test_cuzdan_tp_tekrar_dener |
| 32 | Test↔canlı | Bot işlemi kapattı, borsada pozisyon açık kaldı | Bir sonraki turda piyasadan kapatılır | test_kagit_kapaninca_borsa_kapanir |
| 33 | Yeniden başlatma | Bot kapalıyken (uyku, elektrik, panel kapandı) dolan emir stopsuz kalır | B5: stop emirle birlikte; konamazsa emir de yok | test_stop_emirle_birlikte, test_stop_kabul_edilmezse_emir_yok, test_bot_kapaliyken_dolup_stop_oldu |
| 34 | Ağ | Emir gitti, yanıt da sorgu da gelmedi: bot unutur | B1/B4: belirsiz kaydı sonuç öğrenilene kadar her turda sorulur, o arada yer ve coin dolu sayılır | test_belirsiz_emir_bulunur, test_belirsiz_emir_yoksa_birakilir |
| 35 | Ağ | İptal/kapatma başarısız ama "kapatıldı" denir | B8: borsadan doğrulanır, kalan varsa kayıt silinmez | test_acil_iptal_hatasi, test_kismi_dolumda_kapatma_sirasi, test_acil_panel |
| 36 | Limit/ban | Veri tarafındaki bekleme stop koymayı da durdurur | Stopsuz kayıtta ve kapatmada cüzdan veri beklemesini dinlemez | test_koruma_veri_beklemesini_dinlemez |
| 37 | Yeniden başlatma | İlk bağlantı koparsa 10 dk hiçbir koruma yapılmaz | Borsada kaydı varken her turda yeniden bağlanılır | test_kayit_varken_hemen_baglanir |
| 38 | Veri | Kısa kopmada kalıcı olarak spot fiyata geçilir (borsa vadeli) | Otomatik geçiş yok; vadeli veri yoksa işlem yok, saatte bir haber | test_spota_gecmez, test_spot_ayari, test_liste_yoksa_haber |
| 39 | Ağ | "STOP KONULAMADI" mesajı kaybolur | Sahip mesajı kuyrukta bekler, ulaşana kadar her turda denenir; biçim hatasında düz yazı gider; hepsi log'a yazılır | test_sahip_mesaji_kuyrukta, test_sahip_mesaji_bicim_hatasi |
| 40 | Kullanıcı | Yüksek kaldıraçta tasfiye stoptan önce gelir | B3: kaldıraç stop mesafesine göre düşer | test_kaldirac_stopa_gore |
| 41 | Test↔canlı | Kâğıt TP aldı, borsada giriş emri hâlâ bekliyor | B7 | test_kagit_ilerledi_borsa_emri_silinir |
| 42 | Veri | Borsa "böyle emir yok" der, kayıt sonsuza kadar yer tutar | Pozisyon yoksa kayıt kapanır, varsa korumaları kurulur | test_emir_borsada_yok |
| 43 | Saat | Günlük zarar sınırı günün ilk emrinde başlar, sabahki zarar sayılmaz | Gün başı bakiyesi günün ilk turunda alınır | test_gun_basi_ilk_turda |
| 44 | Yeniden başlatma | Sonuç yazıldıktan hemen sonra kapanan bot aynı işlemi iki kez yazar | Aynı anahtar ikinci kez yazılmaz, durum hemen kaydedilir | test_sonuc_iki_kez_yazilmaz |
| 45 | Kullanıcı | Az coinle ısı hesaplanamaz, bot hiç işlem açmaz | TOP_N en az 50 | test_ayar_hatali, test_panel_ayar_kontrol |
| 46 | Kullanıcı | Kazanmayan bot şansla gerçek hesaba geçer | Şart ortalamaya değil alt sınıra bakar, yalnız borsa yerine sığan işlemler sayılır | test_gercek_hesap_sarti |
| 47 | Kullanıcı | "Neden aldık?" cevapsız | Ölçülen değerler mesajda ve panelde | test_neden_alindi |
| 48 | Kullanıcı | Bilgisayar uyur, kurulumlar kaçar, kimse bilmez | Bot çalışırken Windows'un kendiliğinden uyuması engellenir; 10 dakikadan uzun ara sahibine yazılır | test_ara_bildirilir |
| 49 | Kullanıcı | Program açıkken güncellenir, eski sürüm sessizce kalır | `EXE_OLUSTUR.bat` açık programı görürse durur, kopyalama hatasını söyler | elle (Windows) |
| 50 | Bağlantı | Parça doğru ama bota bağlı değil | `main` ve `tur` sahte borsa ve sahte veriyle uçtan uca çalıştırılır | test_uctan_uca.py |
| 51 | Mantık | 1h kutudan ölçülmemiş Giriş 1/2 açılır | 1h dilimde yalnız Giriş 3 üretilir | test_1h_yalniz_grup |
| 52 | Mantık | Kutuya dönmeden ya da kutu bozulduktan sonra gelen kırılım sinyal sayılır | A6c sırası zorunlu; uzak kenar kapanışı kutuyu bitirir | test_grup_giris, test_grup_iptal |
| 53 | Kullanıcı | Grup kurgusu gerçek parayla açılır | Borsaya yalnız Giriş 1 | test_borsaya_sadece_giris1 |
| 54 | Ayar | Kullanıcının eski `.env` dosyasında dilim listesi 1h'siz, güncelleme sessizce eksik çalışır | Eski varsayılan liste görülürse 1h eklenir | test_eski_dilim_listesi |

"elle" yazan satırın otomatik testi yok: **EKSİK**.
