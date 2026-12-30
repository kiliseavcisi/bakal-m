# Kâğıt kollar — algoritma ve hata kataloğu

Kod bu belgeye göre yazıldı (`kagit.py`). İki kol **yalnız kâğıttır**: cüzdana hiç bağlanmaz, borsaya emir göndermez, kutu_13'ün yerlerini, sayacını ve risk sınırını etkilemez. Amaç: `ARASTIRMA_70_40.md`'de geçmişe bakarak seçilen üçlünün canlıda tutup tutmadığını görmek.

## Algoritma

**Short kolu (S)**: zayıf coinlerde short.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| S1 | Coin listesi: işlem gören USDT vadelileri (hisse ve dolar coinleri hariç), 24 saat hacmi ≥ 4,5 milyon USDT | exchangeInfo, ticker | aday coinler | Liste gelmezse bu tur atlanır, dakikada bir denenir |
| S2 | Her coin için 2200 saatlik mum bellekte tutulur; açılışta turda en çok 25 coin doldurulur, sonra yalnız yeni mumlar istenir | 1h mum | saatlik seri | Gelmeyen coin "eksik" sayılır |
| S3 | 4 saatte bir (00, 04, … UTC), T anında: seriler T'ye kadar tamamlanır, son 14 günün fonlaması alınır | mum, fonlama | tam veri | Coinlerin %90'ından azı tamamsa ya da coin 50'den azsa sinyal yok, T+15 dakikaya kadar yeniden denenir |
| S4 | Özellikler yalnız T'den önce kapanan mumlardan; coinler arası sıra ve ortanca | S3 | satır başına 125 dolayında sayı | 24 saat hacmi < 5 milyon, yaşı < 7 gün ya da son mumu eksik coin sıralanmaz |
| S5 | 9 LightGBM modelinin (3 etiket × 3 ağaç boyu) sıra ortalaması | `kagit_model.npz` | coin sırası | Model dosyası yok ya da özellik adları uymuyor → kol kapalı, sahibine mesaj |
| S6 | En zayıf %10'a short. Giriş T+5 dakikadan sonraki ilk fiyattan; coinde bir işlem, sayı sınırı yok | sıra, anlık fiyat | kâğıt işlem | T+15 dakikayı geçtiyse giriş yok, "atlanan" sayılır |
| S7 | Stop 3 × günlük oynaklık (en az %1,5, en çok %45), hedef stopun 0,35'i, en çok 10 gün | giriş | fiyatlar | – |

**Geniş kol (G)**: geniş stop kuralı bütün kutu girişlerinde.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| G1 | Taramada giriş mumu kapanan **her** kutu (stopu geçersiz olanlar dahil) | taramanın adayları | aday | – |
| G2 | Coin 4h EMA200 trendi ve `SADE_ALGORITMA.md` G2-G4 şartları | bot ölçüleri | geçti / nedeni | Veri eksikse giriş yok |
| G3 | Coinde bir, toplamda en çok 20 açık; aynı anda önce hacimli kutu; fiyat kapanıştan en çok %1,2 uzakta | aday, anlık fiyat | kâğıt işlem | Yer yoksa giriş yok |
| G4 | Stop %12, hedef 0,5R (%6), en çok 14 gün | giriş | fiyatlar | – |

**Takip (iki kol)**

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| T1 | Kapanan 5m mumlar sırayla: önce stop (boşlukta açılıştan), sonra hedef, sonra süre | 5m mum | sonuç | Mum gelmezse beklenir; bot kapalı kaldıysa kaldığı yerden okunur |
| T2 | R = yön × fiyat farkı − %0,15 masraf − gerçek fonlama, hepsi stop mesafesine bölünür | sonuç, fonlama | R | Fonlama gelmezse işlem kapanmış yazılmaz, yeniden denenir |
| T3 | Sonuç CSV'ye, açıklar duruma yazılır | – | `canli_kagit_islemler.csv`, `canli_kagit.json` | Yazılamazsa işlem açık kalır, sonraki tur yeniden denenir |
| T4 | Günde bir özet: kollar ayrı ve üçü birlikte (kutu_13 kâğıt sonucu dahil) isabet, R, aylık hız | CSV | sahibine mesaj | – |

**Karar ölçüsü (önceden yazıldı):** en az 3 ay ve 1000 kapanan üçlü işlem. Tuttu demek için üçlüde isabet ≥ %68, ayda ≥ 20R ve short kolu tek başına artıda. Tutmazsa kollar silinir, ayar değiştirilip aynı sonuçla yeniden savunulmaz.

## Hata kataloğu

| No | Tür | Hata | Önlem | Test |
|---|---|---|---|---|
| K1 | Kullanıcı | Kâğıt kol borsaya emir gönderir | Modül cüzdanı almaz ve içe aktarmaz | test_cuzdana_dokunmaz |
| K2 | Eşzamanlılık | Kolun ağ işi ana döngüyü, borsa takibini geciktirir | Ayrı iş parçacığı; ana döngü beklemez | test_ana_donguyu_bekletmez |
| K3 | Eşzamanlılık | Kolun hatası taramayı ya da botu durdurur | Bütün hatalar modülde yakalanır, hız sınırı dahil | test_hata_taramayi_durdurmaz |
| K4 | Test↔canlı | Canlı özellik eğitimdekinden farklı hesaplanır | Eğitim koduyla aynı veride karşılaştırılır | test_ozellikler_egitimle_ayni |
| K5 | Test↔canlı | Model dosyası LightGBM'den farklı tahmin verir | Saklanan örnek tahminlerle karşılaştırılır | test_model_tahmini |
| K6 | Test↔canlı | Çıkış hesabı ölçümden farklı | Rastgele mumlarda iki kod karşılaştırılır | test_cikis_olcumle_ayni |
| K7 | Veri | Eksik coinlerle sıralama kayar | %90 ve 50 coin şartı | test_eksik_veride_sinyal_yok |
| K8 | Veri | Fonlama gelmedi, sıfır sanılır | Coin eksik sayılır; kapanışta beklenir | test_fonlama_gelmezse_beklenir |
| K9 | Saat | Kapanmamış mum kullanılır | T'den sonra açılan ve T'de kapanmamış mum atılır | test_kapanmamis_mum |
| K10 | Saat | Bot geç açıldı, bayat sinyalle girilir | T+15 dakikadan sonra giriş yok | test_gec_kalan_sinyal |
| K11 | Yeniden başlatma | Aynı sinyale ikinci kez girilir | Son sinyal anı ve açıklar dosyada | test_yeniden_baslatma |
| K12 | Yeniden başlatma | Sonuç iki kez yazılır | CSV'de anahtar aranır | test_yeniden_baslatma |
| K13 | Limit | İlk doldurma hız sınırını yer | Turda 25 coin; ortak ağırlık bütçesi (data.py) | test_ilk_doldurma_parca_parca |
| K14 | Veri | Coin listeden kalktı | 3 gün mum yoksa son fiyattan kapatılır | test_kaldirilan_coin |
| K15 | Ayar | Spot veriyle çalışıyor | Short kolu kapalı (fonlama yok), geniş kol sürer | test_spotta_short_kapali |
| K16 | Ayar | Model dosyası exe'ye girmedi | Açılışta bakılır, sahibine yazılır; CI exe'nin logunda "short modeli yüklendi" satırını arar | test_model_yoksa |
| K17 | Sayısal | Sıfır hacim, sabit fiyat, sıfıra bölme | Sonsuz → eksik; model eksik değeri bilir | test_ozellikler_egitimle_ayni |
| K18 | Veri | Durum dosyası bozuk | Kenara alınır, boş başlanır, yazılır | test_bozuk_durum |
| K19 | Sırlar | – | Modül anahtar okumaz, yalnız açık piyasa verisi ister | test_cuzdana_dokunmaz |

## Bilinen farklar (ölçüm ↔ canlı)

- Ölçümde alıcı hacmi 5m mumlardan toplanır, canlıda Binance'in saatlik alıcı hacmi (USDT) kullanılır; fark küçüktür.
- Fiyatı neredeyse donmuş coinde (ANTUSDT, ICPUSDT) pandas çarpıklığı boş bırakır, canlı kod hesaplar. Gerçek verinin dört anında karşılaştırıldı: üçünde short listesi aynı, birinde sınırdaki 18 coinden biri farklı (1000PEPE yerine MRVL).
- Ölçümdeki coinlerin içinde 170 kadar hisse/emtia kontratı var (hafta sonu durgunluğundan bulundu), canlı bot bunları almaz. Onlar çıkınca short kolu ayda +16,4R yerine +15,6R, isabet %74,1, düşüş 169R. Sıralama ve eğitim yine hepsiyle yapıldı; hissesiz yeniden eğitim ölçülmedi. Betik: `arastirma/hisse.py`.
- Geniş kolun ölçümü spot fiyat ve sabit fonlama kullanır, canlı kol vadeli fiyat ve gerçek fonlama kullanır.
- Model her yıl başında yeniden eğitilir. Bu dosyadaki model 24 Aralık 2026'ya kadarki veriyi görmüştür, 2027 boyunca değişmez.
