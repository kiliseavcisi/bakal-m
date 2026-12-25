# Dürbün Bot — algoritma ve hata kataloğu

Motor: `sade.py`. Ölçüm: `gecmis_test.py` (aynı kuralların bağımsız ikinci kodu). Önceki modeller `eski/` klasöründedir, bot onları kullanmaz.

**Yol:** yön → kutu → kırılım (kapanışla) → kutuya dönüş → giriş → stop → 3 TP. Bir adım eksikse işlem yok, nedeni "Elenenler"e yazılır.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin (dolara sabitler hariç), 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır |
| A2 | Kutu: üst dilimde (4h, 6h, 12h, 1d, 1w) kapanmış mumlarla dürbün (K-K-Y-Y), at nalı (K-Y-K-Y, 4. mum 3.'yü yutar) ya da doji (gövde ≤ %10) | kapanmış mumlar | kutu (alt, üst), yön (doji: yönsüz) | Coin/dilim atlanır, sayılır |
| A3 | Kırılım: alt dilimde (4h→15m, 6h/12h/1d→1h, 1w→4h) formasyondan sonra en çok 6 üst mum içinde kutunun dışındaki ilk **kapanış**. Doji'de yönü bu verir. Dürbün/at nalında 4. mumun içinde de olabilir | alt mumlar | yön, kırılım anı | Ters taraftan kapanırsa kutu biter |
| A4 | Büyük kutu baz: giriş fiyatını kapsayan, en çok 6 mumluk, bozulmamış en büyük kutu bulunur. O kutu kırılıp yön vermeden (A3) küçük kutudan işlem yok; verdikten sonra yalnız onun yönünde. Bozulma = kendi yönünün tersindeki kenarın ötesinde kapanış | büyük dilim mumları | izin var/yok | Büyük dilim verisi alınamadı → işlem yok |
| A5 | Eleme (hepsi şart): kutu ve kırılım hacmi ≥ 1.5 × önceki 20 mum; coin ve BTC 4h EMA200'ün işlem yönünde; coin 4h EMA50'den ≥ %4, günlük EMA50'den < %20 uzakta; piyasa ısısı < 0.22 | 4h, 1d, 1h mumlar | geçti / neden | Veri yok ya da bayat → işlem yok |
| A6a | **Giriş 1 — kutuya değince:** kırılan kutu kenarına limit, 10 üst mum geçerli. Stop: formasyonun son 4 mumunun ucu ± %0.5, en az %2 | A3 | giriş, stop | Fiyat şimdiden kutuda / stop > %12 → işlem yok |
| A6b | **Giriş 2 — mum kapanışı:** kırılımdan sonra 10 üst mum içinde fiyat kutuya iğne atar ve **üst dilim mumu yeniden kutunun dışında kapanır** → o kapanıştan giriş. Stop: iğnenin ötesi + alt dilim ATR14'ün yarısı, en az %1 | A3, üst mumlar | giriş, stop | Mum uzak kenarın ötesinde kapanırsa iptal; fiyat 0.25R'den çok kaçtıysa / stop > %12 → işlem yok. Kayda o anki gerçek fiyat yazılır |
| A7 | Hedef: TP1/TP2/TP3 = 1R/2R/3R, her birinde 1/3 kapanır; stop taşınmaz | A6 | seviyeler | – |
| A8 | Yer: giriş türü başına coinde 1, toplam en çok 20 kayıt. Sinyal en çok 15 dk eski | açık kayıtlar | kayıt | Yer yok / geç → işlem yok |
| A9 | Takip (dakikada bir, 1m mumla): dolum (fiyat kenarı %0.05 geçince) → aynı mumda önce stop → TP'ler. İşlem en uzun 20 gün | 1m mumlar | sonuç R | Veri yok → o tur atlanır, kaldığı mumdan sürer |
| A10 | Kayıt + mesaj + (cüzdan açıksa) borsa emri. **Borsaya yalnız Giriş 1 gider** | A5-A9 | CSV, Telegram | Yazılamazsa sahibine uyarı |

## Geçmiş test (2026-12-25)

201 coin, 15m mum, 2020-01 → 2026-12, komisyon %0.1, aynı anda giriş türü başına en çok 20 işlem. t = haftaya göre kümelenmiş.
Ölçüt test edilmeden kondu: **iki dönemde de artı olmayan giriş borsaya gitmez.** Yeniden üretmek için: `python gecmis_test.py`.

| Giriş (elemeden geçenler) | 2020-23 | 2024-26 | Düşüş |
|---|---|---|---|
| **1 — kutuya değince** | 177 işlem, +0.28R (t 2.2) | 416 işlem, +0.09R (t 0.9) | 24R / 38R |
| **2 — mum kapanışı** | 174 işlem, +0.04R (t 0.3) | 446 işlem, +0.07R (t 0.8) | 17R / 25R |
| 1, büyük kutu kuralı (A4) olmadan | 314 işlem, +0.24R (t 2.3) | 628 işlem, +0.14R (t 1.7) | 28R / 55R |
| 1 ve 2, eleme (A5) olmadan | −0.02 / −0.05R | −0.03 / −0.04R | 181R / 556R |
| Kaldırıldı: kutu içi fib 0.5 | −0.10R (t −0.8) | +0.27R (t 2.4) | 31R |
| Kaldırıldı: alt dilim mum kapanışı | +0.07R | −0.06R | 27R / 83R |

A4 işlem sayısını ve düşüşü azaltıyor, işlem başı kazancı artırmıyor; kullanıcı tercihi olarak açık.

**Bu bir kâr kanıtı değildir.** 2024-26 sonucu istatistik olarak sıfırdan ayrılmıyor (t < 2), 2025 eksi geçti. Eleme şartları iki dönem de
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
| 9 | Sırlar | Token log'a/ekrana düşer | Log'a token yazılmaz; anahtar DPAPI ile saklanır | test_token_loga_yazilmaz |
| 10 | Yeniden başlatma | Aynı sinyal iki kez | `gorulen` anahtarı durum dosyasında | test_emir_ve_ayni_sinyal_bir_kez |
| 11 | Yeniden başlatma | Durum dosyası bozuk | Yedeğe alınır, temiz başlanır, sahibine haber | test_bozuk_durum |
| 12 | Eşzamanlılık | İki bot aynı klasörde | İşletim sistemi dosya kilidi; ikinci bot başlamaz | test_iki_bot |
| 13 | Eşzamanlılık | Panel durum dosyasını yarım okur | Atomik yazma | test_guvenli_dosya.py |
| 14 | Sayısal | Stop sıfır / ters / aşırı | En az %2 (giriş 1) / %1 (giriş 2), en çok %12 | test_stop_sinirlari |
| 15 | Sayısal | Aynı mumda stop ve TP | Önce stop sayılır | test_ayni_mumda_once_stop |
| 16 | Test↔canlı | Bot testten farklı davranır | `gecmis_test.py esit`: bot kodu ile ölçüm kodu geçmiş anlarda karşılaştırılır | test_olcum_kodu_ayni |
| 17 | Test↔canlı | Kâğıt stopu sabit, borsa TP1'de girişe çekiyor | `tur=sade` için cüzdan stopu taşımaz | test_cuzdan_stop_tasimaz |
| 18 | Kullanıcı | Eski bottan borsada pozisyon kaldı | Açılışta sahibine liste; bot dokunmaz | test_eski_pozisyon_uyarisi |
| 19 | Kullanıcı | Testte kazanmayan giriş gerçek parayla açılır | Borsaya yalnız Giriş 1 | test_borsaya_sadece_giris1 |
| 20 | Mesaj | Grafik çizilemez | Yazı olarak gider | test_grafik_hatasi |
| 21 | Veri | Listeden kalkan coinde açık kayıt | 3 gün veri gelmezse kayıt silinir, sahibine haber; borsa kaydı kapatılır | test_veri_gelmeyen_kayit |
| 22 | Eşzamanlılık | Borsada süre dolunca kapatma başarısız | `kapat` işareti, her turda yeniden denenir | test_cuzdan_sure_doldu_tekrar_dener |
| 23 | Kullanıcı | Panelde yanlış ayar | Kaydedilmez, alanın altında yazar | test_panel_ayar_kontrol |
| 24 | Kullanıcı | Kural değişti, eski sonuçlar yenisiyle toplanır | Eski sonuç dosyası arşivlenir; eski kuralla dolan işlem biter ama sayılmaz; eski kuralın dolmamış emirleri silinir | test_eski_sonuclar_arsivlenir, test_eski_kural_kaydi_sayilmaz, test_eski_emirler_silinir |
| 25 | Veri | Dolara sabit coin (RWUSD gibi) taranır | Adı USD ile biten coinler listeden çıkar | test_dolar_coinleri_yok |
| 26 | Mantık | Küçük kutudan büyük kutuya ters işlem | A4 | test_buyuk_yon, test_buyuk_kutu_baz |
| 27 | Ağ | Büyük dilimin verisi alınamaz, kural sessizce atlanır | İşlem yok, coin hatalı sayılır | test_buyuk_kutu_verisi_yoksa_islem_yok |
| 28 | Saat | Giriş 2'de tarama gecikir, fiyat kapanıştan uzaklaşır | Kapanıştan 0.25R'den çok uzaksa ya da fiyat alınamazsa işlem yok | test_kapanis_fiyat_kacti |
| 29 | Kullanıcı | "Neden almadık?" cevapsız kalır | Her elenen kurulum nedeniyle saklanır (son 2000, bir hafta kadar), panelde coin adıyla aranır | test_elenen_nedeni |
| 30 | Yeniden başlatma | Borsaya emir gitti, bot kaydedemeden kapandı: sahipsiz emir | Durum emirden önce ve hemen sonra yazılır; aynı kimlikli emir borsada varsa takibe alınır; açılışta botun sahipsiz emirleri silinir | test_emir_hemen_kaydedilir, test_cuzdan_cift_kimlik, test_cuzdan_sahipsiz_emir |
| 31 | Ağ | TP emri konamaz, pozisyon hedefsiz kalır | Konamayan TP her turda yeniden denenir, sahibine bir kez haber | test_cuzdan_tp_tekrar_dener |
| 32 | Test↔canlı | Bot işlemi kapattı, borsada pozisyon açık kaldı | Bir sonraki turda piyasadan kapatılır | test_kagit_kapaninca_borsa_kapanir |
