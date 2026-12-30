# Kâğıt kollar — algoritma ve hata kataloğu

**30 Aralık 2026'dan beri durdu:** asıl model kutudan kutuya (`KUTUDAN_KUTUYA.md`) iken kollar yeni işlem açmaz, açık olanlar kendi kuralıyla biter. `MODEL=kutu_13` seçilince kaldığı yerden sürer.

Kod bu belgeye göre yazıldı (`kagit.py`, `kume.py`). Üç kol **yalnız kâğıttır**: cüzdana hiç bağlanmaz, borsaya emir göndermez, kutu_13'ün yerlerini, sayacını ve risk sınırını etkilemez. Amaç: `ARASTIRMA_70_40.md`'de geçmişe bakarak seçilen üçlünün canlıda tutup tutmadığını görmek.

## Algoritma

**Her işlem formasyona dayanır:** giriş her zaman botun bulduğu bir kutudan (kutu → dönüş → ChoCh → BoS) gelir; formasyonun adı, dilimi ve kutu sınırları sonuç dosyasına yazılır. Puan tek başına giriş açmaz.

**Short kolu (S)**: zayıf coinde short formasyonu.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| S1 | Coin listesi: işlem gören USDT vadelileri (hisse ve dolar coinleri hariç), 24 saat hacmi ≥ 4,5 milyon USDT | exchangeInfo, ticker | aday coinler | Liste gelmezse bu tur atlanır, dakikada bir denenir |
| S2 | Her coin için 2200 saatlik mum bellekte tutulur; açılışta turda en çok 25 coin doldurulur, sonra yalnız yeni mumlar istenir | 1h mum | saatlik seri | Gelmeyen coin "eksik" sayılır |
| S3 | 4 saatte bir (00, 04, … UTC) ve açılışta, son T anı için: seriler T'ye kadar tamamlanır, son 14 günün fonlaması alınır | mum, fonlama | tam veri | Coinlerin %90'ından azı tamamsa ya da coin 50'den azsa puan yok, yeniden denenir |
| S4 | Özellikler yalnız T'den önce kapanan mumlardan; coinler arası sıra ve ortanca | S3 | satır başına 125 dolayında sayı | 24 saat hacmi < 5 milyon, yaşı < 7 gün ya da son mumu eksik coin sıralanmaz |
| S5 | 9 LightGBM modelinin (3 etiket × 3 ağaç boyu) sıra ortalaması | `kagit_model.npz` | coin sırası | Model dosyası yok ya da özellik adları uymuyor → kol kapalı, sahibine mesaj |
| S6 | Taramada giriş veren **short** kutularından coini en zayıf %20'de olanlar. Fiyat kapanıştan en çok %1,2 uzakta, coinde bir işlem, sayı sınırı yok | taramanın adayları, son puan | kâğıt işlem + formasyon | Puan yoksa, girişten sonrasına aitse ya da 4 saat 30 dakikadan eskiyse giriş yok |
| S7 | Stop 3 × günlük oynaklık (en az %1, en çok %45), hedef stopun 0,35'i, en çok 10 gün | giriş | fiyatlar | – |

**Geniş kol (G)**: geniş stop kuralı bütün kutu girişlerinde.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| G1 | Taramada giriş mumu kapanan **her** kutu (stopu geçersiz olanlar dahil) | taramanın adayları | aday | – |
| G2 | Coin 4h EMA200 trendi ve `SADE_ALGORITMA.md` G2-G4 şartları | bot ölçüleri | geçti / nedeni | Veri eksikse giriş yok |
| G3 | Coinde bir, toplamda en çok 20 açık; aynı anda önce hacimli kutu; fiyat kapanıştan en çok %1,2 uzakta | aday, anlık fiyat | kâğıt işlem | Yer yoksa giriş yok |
| G4 | Stop %12, hedef 0,5R (%6), en çok 14 gün | giriş | fiyatlar | – |

**Kutudan kutuya kolu (B)** (2026-12-30, koddan önce yazıldı; `kume.py` + `kagit.py`): üst üste taze büyük kutulara limitle gir, karşı kutuda çık. Long: alıcı kutusundan gir, satıcı kutusunda çık; short tam tersi. Kural `ARASTIRMA_70_40.md` 21. turdaki F2'dir (kümede paylaşılan işlemin formasyonları) ve **orada geçmedi** (2020-21 ayda +2,0R, 2022-23 -5,3R, 2024-26 +0,7R). Kullanıcı istediği için kâğıtta izlenir; geçmişe göre beklenti sıfır dolayıdır.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| B1 | Taramanın zaten çektiği mumlar kullanılır, ek istek yok. 1h mumlardan 2s, 4s, 6s, 8s, 12s, 1g mumları toplanır | 1h (120 gün), 15m, 5m mum | kapanmış büyük mumlar | Son mum bayatsa ya da arada boşluk varsa coin bu taramada atlanır; bir saat içinde düzelirse aradaki dokunuşa yine bakılır, sonra bakılmaz |
| B2 | Kutular: dürbün, at nalı, engulf, doji+engulf, doji (yönü kutuyu kıran ilk 15m kapanış; 10 günden eskide 1h kapanış) | büyük mumlar | yön, alt, üst, dilim, bilindiği an | – |
| B3 | Taze: bilindiği andan beri fiyat yakın kenara hiç değmemiş, en çok 60 gün | B2, mumlar | taze kutular | – |
| B4 | Fiyat bir long kutusunun üst kenarına ilk kez değince: o anda taze ve bu kutuyla kesişen engulf, doji ve doji+engulf long kutuları en az 4 ayrı dilimdeyse, içlerinde 8s ya da üstü engulf ve 4s ya da altı doji (veya doji+engulf) varsa üst kenara limit. Short: aynısı satıcı kutularında, alt kenara. Hedef kutusu her formasyondan olabilir | B3, 5m mum | emir adayı | Küme yoksa işlem yok |
| B5 | Stop: kümenin en uzak kenarının %0,1 ötesi; %0,5-12 dışındaysa ya da mum stopun ötesinde açıldıysa işlem yok | B4 | stop, R | işlem yok |
| B6 | Hedef: önde duran en yakın taze karşı kutunun yakın kenarı; 1,5R'den yakınsa işlem yok, 8R'den uzak ya da yoksa 8R | B3 | hedef | işlem yok |
| B7 | Dolum: fiyat limiti %0,05 aşarsa. 4 saat dolmazsa ya da dolmadan 1R kaçarsa emir düşer | 5m mum | açık işlem | Mum gelmezse beklenir; 5 saat sonra hâlâ yoksa emir düşer |
| B8 | Yer: coinde bir, toplamda en çok 20; aynı anda önce çok dilimli küme | dolanlar | açık işlem | Yer yoksa işlem yok |
| B9 | Takip T1-T3 ile aynı; dolum mumunda yalnız stop sayılır; en çok 14 gün | 5m mum | R | T1-T3 |
| B10 | Sahibine mesaj: fiyat girişe 0,5R kala "limit yeri", dolunca "girildi", bitince "kapandı". İçinde coin, yön, formasyonlar ve dilimleri, giriş, stop, hedef (hangi kutu) ve R | B4-B9 | Telegram | Mesaj kuyruğu yeniden dener; işlem kaydı mesaja bağlı değildir |

**Takip (bütün kollar)**

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| T1 | Kapanan 5m mumlar sırayla: önce stop (boşlukta açılıştan), sonra hedef, sonra süre | 5m mum | sonuç | Mum gelmezse beklenir; bot kapalı kaldıysa kaldığı yerden okunur |
| T2 | R = yön × fiyat farkı − %0,15 masraf − gerçek fonlama, hepsi stop mesafesine bölünür | sonuç, fonlama | R | Fonlama gelmezse işlem kapanmış yazılmaz, yeniden denenir |
| T3 | Sonuç CSV'ye, açıklar duruma yazılır | – | `canli_kagit_islemler.csv`, `canli_kagit.json` | Yazılamazsa işlem açık kalır, sonraki tur yeniden denenir |
| T4 | Günde bir özet: kollar ayrı ve üçü birlikte (kutu_13 kâğıt sonucu dahil) isabet, R, aylık hız | CSV | sahibine mesaj | – |

**Karar ölçüsü (önceden yazıldı):** en az 3 ay ve 1000 kapanan üçlü işlem (sayım 2026-12-30 sürümünden başlar; önceki short işlemler yanlış modelle açıldığı için sayılmaz). Tuttu demek için üçlüde isabet ≥ %68, ayda ≥ 20R ve short kolu tek başına artıda. Tutmazsa kollar silinir, ayar değiştirilip aynı sonuçla yeniden savunulmaz.

**Kutudan kutuya kolunun karar ölçüsü (önceden yazıldı):** üçlünün toplamına girmez, kendi başına sayılır. En az 3 ay ve 200 kapanan işlemden önce karar yok; tuttu demek için ayda artı ve haftalık t ≥ 2. Tutmazsa kol silinir.

## Hata kataloğu

| No | Tür | Hata | Önlem | Test |
|---|---|---|---|---|
| K1 | Kullanıcı | Kâğıt kol borsaya emir gönderir | Modül cüzdanı almaz ve içe aktarmaz | test_cuzdana_dokunmaz |
| K2 | Eşzamanlılık | Kolun ağ işi ana döngüyü, borsa takibini geciktirir | Ayrı iş parçacığı; ana döngü beklemez | test_ana_donguyu_bekletmez |
| K3 | Eşzamanlılık | Kolun hatası taramayı ya da botu durdurur | Bütün hatalar modülde yakalanır, hız sınırı dahil | test_hata_taramayi_durdurmaz |
| K4 | Test↔canlı | Canlı özellik eğitimdekinden farklı hesaplanır | Eğitim koduyla aynı veride karşılaştırılır | test_ozellikler_egitimle_ayni, test_alici_payi_oran |
| K5 | Test↔canlı | Model dosyası LightGBM'den farklı tahmin verir | Saklanan örnek tahminlerle karşılaştırılır | test_model_tahmini |
| K6 | Test↔canlı | Çıkış hesabı ölçümden farklı | Rastgele mumlarda iki kod karşılaştırılır | test_cikis_olcumle_ayni |
| K7 | Veri | Eksik coinlerle sıralama kayar | %90 ve 50 coin şartı | test_eksik_veride_sinyal_yok |
| K8 | Veri | Fonlama gelmedi, sıfır sanılır | Coin eksik sayılır; kapanışta beklenir | test_fonlama_gelmezse_beklenir |
| K9 | Saat | Kapanmamış mum kullanılır | T'den sonra açılan ve T'de kapanmamış mum atılır | test_kapanmamis_mum |
| K10 | Saat | Bayat ya da girişten sonraki puanla girilir | Puan anı ≤ giriş ve en çok 4 saat 30 dakika eski | test_bayat_puanla_giris_yok |
| K11 | Yeniden başlatma | Aynı sinyale ikinci kez girilir | Kutunun anahtarı ve açıklar dosyada | test_yeniden_baslatma |
| K12 | Yeniden başlatma | Sonuç iki kez yazılır | CSV'de anahtar aranır | test_yeniden_baslatma |
| K13 | Limit | İlk doldurma hız sınırını yer | Turda 25 coin; ortak ağırlık bütçesi (data.py) | test_ilk_doldurma_parca_parca |
| K14 | Veri | Coin listeden kalktı | 3 gün mum yoksa son fiyattan kapatılır | test_kaldirilan_coin |
| K15 | Ayar | Spot veriyle çalışıyor | Short kolu kapalı (fonlama yok), geniş kol sürer | test_spotta_short_kapali |
| K16 | Ayar | Model dosyası exe'ye girmedi | Açılışta bakılır, sahibine yazılır; CI exe'nin logunda "short modeli yüklendi" satırını arar | test_model_yoksa |
| K17 | Sayısal | Sıfır hacim, sabit fiyat, sıfıra bölme | Sonsuz → eksik; model eksik değeri bilir | test_ozellikler_egitimle_ayni |
| K18 | Veri | Durum dosyası bozuk | Kenara alınır, boş başlanır, yazılır | test_bozuk_durum |
| K19 | Sırlar | – | Modül anahtar okumaz, yalnız açık piyasa verisi ister | test_cuzdana_dokunmaz |
| K20 | Veri | Eğitimde alıcı payı fiyatla çarpılmıştı (2026-12-30'da bulundu), model canlıda başka sayı görüyordu | Pay 0-1 dışındaysa eğitim kodu durur; model dosyasındaki eşikler de denetlenir | test_alici_payi_oran |
| K21 | Yeniden başlatma | Eski sürümün hatalı short işlemleri yeni sonuca karışır | İlk açılışta eski short'lar ayıklanır, eski dosya kenarda saklanır, geniş kolun sonuçları kalır | test_eski_surumden_gecis |
| K22 | Kullanıcı | İşlemin hangi formasyondan açıldığı bilinmez | Formasyon her işlemle saklanır, yoksa işlem açılmaz | test_short_formasyon |
| K23 | Test↔canlı | Kutular ölçümdekinden farklı bulunur | Aynı mumlarda ölçüm koduyla karşılaştırılır | test_kume_kutulari_olcumle_ayni |
| K24 | Test↔canlı | Giriş, stop, hedef ölçümden farklı çıkar | Coin geçmişi 5 dakika 5 dakika canlı gibi oynatılır, `arastirma/kume19.py` ile karşılaştırılır | test_kume_girisleri_olcumle_ayni |
| K25 | Saat | Kapanmamış büyük mumdan ya da sonradan oluşan kutudan girilir | Kutu ancak mumu kapandıktan sonra bilinir; mum açılışında bilinmeyen kutu sayılmaz | test_kume_gelecegi_gormez |
| K26 | Veri | Mumlar arasında boşluk var, değilmiş kutu taze sanılır | Boşluk ya da bayat mum varsa coin atlanır | test_kume_bosluk |
| K27 | Yeniden başlatma | Bot kapalıyken gelen dokunuşa geçmişten girilir | İlk görülen coinde yalnız sonraki mumlara bakılır; bir saatten uzun arada da öyle | test_kume_acilista_gecmise_girmez |
| K28 | Yeniden başlatma | Bekleyen emir kaybolur ya da ikinci kez konur | Emirler ve anahtarlar durum dosyasında | test_kume_emir_yeniden_baslatma, test_kume_ayni_dokunus_bir_emir |
| K29 | Eşzamanlılık | Aynı anda dolanlar 20 yeri ya da coinde bir şartını aşar | Yer dolum anında kilit altında sayılır | test_kume_yer |
| K30 | Sayısal | Limit değince doldu sayılır, kâr şişer | %0,05 aşma şartı | test_kume_dolum |
| K31 | Sayısal | Dolum mumunda hedef sayılır | O mumda yalnız stop | test_kume_dolum_mumunda_hedef_yok |
| K32 | Limit | Kol fazladan istek gönderip hız sınırını yer | Hiç istek göndermez, taramanın mumlarını kullanır | test_kume_istek_gondermez |
| K33 | Kullanıcı | Mesaj yağmuru | Aynı limit yeri bir kez yazılır, bir turdaki mesajlar birleşir, yer yoksa "limit yeri" yazılmaz | test_kume_mesaj |
| K34 | Kullanıcı | Kâğıt işlem gerçek sanılır | Her mesajda "kâğıt, borsaya emir gitmedi" yazar | test_kume_mesaj |
| K35 | Eşzamanlılık | Kolun hatası ya da yavaşlığı taramayı aksatır | Hata coin başına yakalanır; süre ölçüldü, kutular büyük mum kapanana kadar bellekte | test_kume_hata_taramayi_durdurmaz |
| K36 | Yeniden başlatma | Eski durum dosyasında bu kolun alanları yok | Eksik alan boş kabul edilir, sayım başlangıcı o an yazılır | test_kume_eski_durum |
| K37 | Kullanıcı | Kol hata verip sessizce hiç işlem açmaz, "sinyal yok" sanılır | Hatalı coin bakılandan çoksa günde bir sahibine yazılır; sayılar her taramada loga | test_kume_sessizce_olmez |
| K38 | Ayar | Kolun modülü exe'ye girmedi | CI, exe'nin logunda kolun en az bir coine baktığını arar | durbun-exe.yml |
| K39 | Yeniden başlatma | Kural değişti, eski kuralın işlemleri yeni sayıma karışır | Kural adı durumda; değişince açıklar ve emirler silinir, sayım yeniden başlar, eski satırlar özete girmez | test_kume_kural_degisince |
| K40 | Kullanıcı | İşlem paylaşılan örnekteki formasyonlara dayanmaz | Dizilim şartı ölçümdekiyle aynı fonksiyon sonucunu verir | test_kume_formasyonlari, test_kume_girisleri_olcumle_ayni |

## Bilinen farklar (ölçüm ↔ canlı)

- Kutudan kutuya: 10 günden eski dojinin yönü 15m yerine 1h kapanışla bulunur (15m mumlar o kadar geri gitmez). Aralık 2026 denemesi (formasyon şartından önceki kuralla): ETH, BTC, SOL ve DOGE'de ölçümün 19 işleminin 19'u aynı giriş, stop ve hedefle çıktı, canlı kod bir tane fazla buldu (`arastirma/kume_denk.py`). 10-24 Aralık'ta 142 coinde ölçümün 694 dolumunun 661'i (%95) giriş, stop ve hedefiyle birebir aynı; canlı kod 721 dolum buldu. Yer sınırından önceki sayılardır; tarama coin başına 1,8 ms uzar. Karşı kutuya aynı 15 dakikada değilip değilmediği canlıda ancak o ana kadar bilinir.
- Ölçümde alıcı hacmi 5m mumlardan toplanır, canlıda Binance'in saatlik alıcı hacmi (USDT) kullanılır; fark küçüktür.
- Fiyatı neredeyse donmuş coinde (ANTUSDT, ICPUSDT) pandas çarpıklığı boş bırakır, canlı kod hesaplar. Gerçek verinin dört anında karşılaştırıldı: üçünde short listesi aynı, birinde sınırdaki 18 coinden biri farklı (1000PEPE yerine MRVL).
- Beklenti (sonuç görüldükten sonra seçildi, kanıt değildir): botun 200 coininde 2022 - Kasım 2026 ayda 162 short, %74,2 isabet, +5,4R, düşüş 99R; 2023 zararda. Üçü birlikte %64,8 ve ayda +23,4R, düşüş 175R.
- Bu kuralın long tarafı 2024-26 sınavında kaldı (`ARASTIRMA_70_40.md`, FP1), o yüzden yalnız short denenir.
- Geniş kolun ölçümü spot fiyat ve sabit fonlama kullanır, canlı kol vadeli fiyat ve gerçek fonlama kullanır.
- Model her yıl başında yeniden eğitilir. Bu dosyadaki model 24 Aralık 2026'ya kadarki veriyi görmüştür, 2027 boyunca değişmez.

# Aday kural kaydı (2026-12-30, koddan önce yazıldı)

`arastirma/kagit_aday.py`. Geçmiş veri yıprandığı için aday kurallar yalnız ileriye dönük kâğıtta sınanır. Bota, cüzdana ve borsaya dokunmaz. Fiyat Binance'in resmî vadeli arşivinden gelir; bot da vadelide çalışır. Sayım **2026-12-31 00:00 UTC**'de başlar.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Arşivi yeni günlerle uzat | günlük 5m dosyalar | coin başına mum, 2026-01-01'den beri | ağ hatası 6 denemeden sonra: tur durur, eski kayıt kalır |
| A2 | Son günü seç: bütün coinlerin dosyası yayımlanmış en yeni gün | dosya listesi | gün D | hazır değilse bir gün geri; art arda 3 gün dosyası olmayan coin kapatılmış sayılır |
| A3 | Botun girişlerini ve elemelerini aynen hesapla | mumlar | girişler | eksik günü olan coin o turda alınmaz, adı yazılır |
| A4 | Kolları seç, her kol kendi yer sınırıyla | girişler | temel; ikinci deneme (E2); yalnız short; at nalı ilk 4-24s short 0,5R | - |
| A5 | İşaretle | canlı izlemenin `defter.jsonl` kaydı | **canlı**: aynı coin, yön ve 30 dk içinde canlıda da görüldü; **sonradan**: yalnız mumdan tamamlandı | defter yoksa hepsi "sonradan" |
| A6 | Yaz | sonuç | `kagit_aday.csv` ve özet; canlı ve sonradan ayrı satır | geçici dosyaya yazıp taşınır |

**Karar (önceden yazıldı):** bir kol en az 3 ay ve 200 kapanan işlemden önce değerlendirilmez. Bota önerilmesi için ayda artı, haftalık t ≥ 2 ve temelden yüksek R/işlem; dört koldan şansla birinin iyi görünebileceği yazılır. Bota ekleme kararı kullanıcınındır.

| Hata | Önlem | Test |
|---|---|---|
| Açık işlem yer tutmaz, fazladan işlem sayılır | açık işlemin bitişi sonsuz alınır, R'si toplama girmez | test_acik_islem_yer_tutar |
| Canlı ve sonradan karışır | işaret yalnız defterden, birebir eşleme | test_isaret |
| Spot canlı girişi vadelide hiç yok | ayrıca "vadelide çıkmadı" diye sayılır | test_isaret |
| 1000 katlı vadeli adı | ad eşlemede 1000 öneki atılır | test_isaret |
| Yarım yayımlanmış gün | A2 | test_gun_secimi |
| Kapanmış sonuç sonradan değişir | önceki dosyayla karşılaştırılır, sayısı yazılır | test_degisen |
| Bir gün iki kez eklenir | zaman tekil, sıralı; 5 dk boşluk denetlenir | canli.bir ve boşluk denetimi |
| Sonradan tamamlanan işlemde dolum ve kayma bilinmez | maliyet %0,15 varsayılır, canlıda ölçülen kayma ayrı yazılır | - |

**Deneme koşusu (1-29 Aralık 2026, sayıma girmez):** 29 günde kapanan işlemler: temel 113, %61, +7,6R; ikinci deneme 100, %51, -30,1R; yalnız short 123, %55, -2,7R; at nalı short 25, %60, -3,3R. Kollar kendi yer sınırıyla ayrı çalışır, toplamları birbirine eklenmez.

# Paylaşılan işlemler kaydı (2026-12-30, koddan önce yazıldı)

`arastirma/paylasilan.py <klasör>`. Elle paylaşılan işlemler yalnız kâğıtta izlenir; aday kuralların sayımına girmez, borsaya emir gitmez. Liste depoda tutulmaz (depo herkese açık).

1. **Girdi:** `islemler.json`: coin, yön, giriş (limit), stop, hedef, paylaşım anı. Eksik ya da ters sıralı fiyat: işlem alınmaz, nedeni yazılır.
2. **Fiyat:** OKX vadeli 1 dakikalık mum, paylaşım anından sonra **açılan** ilk mumdan itibaren. Gelmezse ya da arada boşluk varsa durum değişmez.
3. **Dolum:** fiyat girişe değince, giriş fiyatından. Paylaşım anında fiyat zaten girişin iyi tarafındaysa hemen doldu sayılır; R yine paylaşılan girişle ölçülür, o anki fiyat ayrıca yazılır.
4. **Sonuç:** aynı mumda stop önce; dolum mumunda hedef sayılmaz; girişe değmeden hedefe giderse "dolmadan kaçtı". R'den %0,15 masraf düşülür.
5. **Çıktı:** `sonuc.json`, geçici dosyaya yazıp taşınır; aynı mumlarla yeniden çalışınca aynı sonuç.

| Hata | Test |
|---|---|
| Paylaşımdan önceki dokunuş dolum sayılır | test_onceki_mum_sayilmaz |
| Aynı mumda stop ve hedef | test_stop_once |
| Fiyat boşluğu ya da kapanmamış mum | test_bosluk |
| Ters yazılmış stop / hedef | test_gecersiz |
