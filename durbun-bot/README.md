# Dürbün Bot

Binance USDT vadeli coinlerinde hacimli kutu kurulumlarını arar, Telegram'a yazar ve kâğıt üstünde takip eder. Yol hep aynıdır: hacimli kutu, kutuya dönüş, ChoCh, BoS, giriş. Taranan coinlerin hepsinde işlem açabilir, hiçbiri oynak diye elenmez.

**Kutu:** 15 dakikadan 2 haftaya 99 zaman diliminden birinde dürbün ya da at nalı; 1d ve üstünde engulf ve doji+engulf de olur, ama yalnız aynı yönde bir dürbün ya da at nalıyla desteklenirse. Kutunun son mumları önceki 20 mumun ortalamasından en az 1,5 kat hacimli olmalı. Tek doji kutu sayılmaz.

- 15m, 20m, 25m: ChoCh ve BoS 5m mumda.
- 30m'den 235m'ye 5'er dakika arayla (35m, 45m, 1h, 65m, 90m, 2h, 3h dahil): ChoCh ve BoS 15m mumda.
- 4h'ten 30h'e her saat, sonra 32h, 33h, 34h, 36h, 38h, 40h, 42h, 44h, 46h, 2d, 52h, 56h, 60h, 64h, 68h: ChoCh ve BoS 1h mumda.
- 3d, 4d, 5d, 6d: ChoCh ve BoS 4h mumda.
- 1w'den 2w'ye her gün: ChoCh ve BoS 1d mumda.

Bir kutu ters yönde kırılırsa (kırılım mumunda uzak kenarın ötesinde kapanış) ters yönün kutusu olur: kutuya dönüş, ChoCh ve BoS bu kez o yönde aranır.

4 saat ve üstü kutuda ikinci bir giriş yolu daha var: ChoCh kutunun içinde olur, fiyat kutuya geri döner, sonra BoS gelir. ChoCh ve BoS'un ikisi de şarttır. Stop bu yolda geri dönüşün dibinin 0,25 ATR altındadır, bu yüzden daha yakındır. Hedef, yer ve risk öteki girişlerle aynıdır; mesajda ve panelde "geri dönüşlü" yazar.

**Emirli yol:** bütün dilimlerin dürbün ve at nalı kutularında, alt dilimde ChoCh ve BoS geldikten sonra (15m-25m kutuda 5m, 30m-11h'te 15m, 12h-68h'te 1h, üstünde 4h) piyasadan girilmez, limit emir yazılıp fiyat beklenir. Emrin yeri Fibonacci'dir: 0 son hareketin dibi, 1 o dipten önceki son tepe. Emir 1'e, stop 0'ın biraz (0,07) altına, hedef yukarıdaki en yakın baskın satıcı kutusunun önüne konur; short'ta hepsi ters çevrilir. Fiyat gelmezse, önce hedefe giderse ya da aynı coinde başka bir giriş çıkarsa emir silinir. Bu yolda trend, denge ve BTC şartı yoktur.

**Hedef:** girişin önünde en az 1,5R uzakta, 3 kat hacimli bir karşı kutu varsa hedef onun kenarından 0,1R önceye konur (long'da satıcı kutusu, short'ta alıcı kutusu; en çok 16R). Yoksa aşağıdaki tablodaki hedef geçerlidir. Geniş stop bunun dışındadır.

**2R'de BTC'ye bakış:** hedefi 2R'den uzak işlemde fiyat 2R'yi ilk gördüğünde BTC'nin 1h yapısına bakılır. İşleme tersse işlem 2R'de kapanır, değilse hedefini bekler. Cüzdan açıksa borsadaki hedef emri de buna göre 2R'ye ya da son hedefe taşınır.

Girişler altı ayrı yere dağılır ve ayrı ayrı sayılır:

| | 8R | Geniş stop | Küçük kutu | Her coin | Kırılan kutu | Emirli |
|---|---|---|---|---|---|---|
| Kutu | 4h ve üstü | 45m ve üstü, 24 dilim | 4 saatten küçük | öteki yerlere girmeyen hepsi | ters yönde kırılmış kutu | bütün dilimler, yalnız dürbün ve at nalı |
| Coin | sakin yarı | güçlü trenddeki coinler | en sakin çeyrek, BTC aynı yönde | hepsi, oynaklar dahil | hepsi, oynaklar dahil | hepsi, oynaklar dahil |
| Stop | ChoCh mumunun dibinin 1 ATR altı (geri dönüşlü yolda 0,25 ATR) | girişin %12 ötesi | ChoCh mumunun dibinin 2 ATR altı (15m kutuda 4) | kutunun boyuna göre 1, 2 ya da 4 ATR | kutunun boyuna göre | Fibonacci 0'ın 0,07 altı |
| Hedef | 8R | %6 (0,5R) | 8R, büyük kutunun içindeyse 16R | kutunun boyuna göre | kutunun boyuna göre | karşı kutu, yoksa 8R |
| Aynı anda en çok | 10 işlem | 5 işlem | 5 işlem | 5 işlem | 5 işlem | 10 (bekleyen emirler dahil; 4 saatten küçük kutu en çok 5) |
| Risk (kasa 1000 USDT, risk %1) | 1,2 - 7,3 USDT | 8 USDT | 1,2 ya da 3,6 USDT | 1,2 ya da 3,6 USDT | 1,2 ya da 3,6 USDT | 2,4 USDT, 4 saatten küçük kutuda 1,2; açık işlemler ters yönde ağır basıyorsa yarısı |

**Risk işleme göre değişir.** Geniş stop ve emirli dışındaki her girişte dört soru sorulur: kutu büyük bir kutunun içinde mi (4 saatten küçük kutularda), önü açık mı (girişten 1R ile 2R arası uzakta ters yönün kutusu yok), BTC'nin 1h yapısı işlem yönünde mi, coin sakin yarıda mı. En az üçü evetse risk 1,45 katına çıkar, değilse 0,48 katına iner. Coin en sakin çeyrekte ve BTC aynı yöndeyse 8R yerinde temel risk iki katıdır.

**Emirli yolda yarım risk:** emir yazılırken açık işlemlerin riski ters yöne ağır basıyorsa (örneğin çoğu short'ken long emri) o emrin riski yarıya iner. İşlem elenmez.

**Toplam risk sınırı:** açık işlemlerin hepsi birlikte kasanın en çok %10'unu riske atar. Yeni işlem sınırı aşacaksa açılmaz, nedeni **Neden almadık?** sekmesinde yazar.

Emirli dışındaki her girişte coin 4h EMA200'e göre işlem yönünde olmalı. 8R, küçük kutu, her coin ve kırılan kutuda alıcı-satıcı dengesi de işlem yönünde olmalı; değilse bot bekler. Bir coinde aynı anda tek işlem. Stop taşınmaz, kâr tek seferde alınır, 14 günde (16R hedefte 30 günde) ikisi de gelmezse o anki fiyattan kapanır. Risk yazdığın kasadan hesaplanır, kazandıkça büyümez.

Girişe yaklaşan kutular paneldeki **Bekleyen kutular** sekmesinde, elenenler nedeniyle **Neden almadık?** sekmesinde durur (son 7 gün). Açılan işlemin nedeni Telegram mesajında ve panelde (satıra çift tık) yazar.

Kurallar, geçmiş test, yol haritası ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md). **Kâr garantisi yok.** Geçmiş testte (2020-2026, 1000 USDT kasa, risk %1) ayda ortalama 101 USDT kaldı (son üç yılda 97); en derin düşüş 640, en kötü ay −280 USDT oldu, on aydan üçü eksi kapandı. Emirli yol son üç yılda kendi başına 143 USDT zarar etti. Testin iyimserliği düşülünce beklenti ayda 15-30 USDT, sıfır da çıkabilir; bir yılda 725 USDT düşüş olağan sayılmalı. Bu yüzden önce 12 ay Demo.

## Kurulum (Windows)

1. python.org'dan Python kur ("Add Python to PATH" işaretli).
2. `EXE_OLUSTUR.bat`'a çift tıkla. `DurbunBot.exe` bu klasöre gelir.
3. Telegram token'ı al: Telegram'da **@BotFather**'ı aç → `/newbot` yaz → bota bir ad, sonra `bot` ile biten bir kullanıcı adı ver → verdiği `123456:ABC...` satırını kopyala. Bu token şifre gibidir, kimseye gönderme.
4. `DurbunBot.exe`'yi aç → Ayarlar: token'ı yapıştır, Telegram'da kendi botunu açıp bir mesaj at, **Chat ID'mi bul**, **Kaydet** → ▶ Başlat.

Exe yapmadan da çalışır: `PANEL.bat` (pencereli) ya da `KURULUM.bat` + `BASLAT.bat`.

**Bilmen gerekenler**

- Bilgisayar açık, internete bağlı ve uyanık olmalı. Bot çalışırken Windows'un kendiliğinden uyumasını engeller; laptop kapağını kapatırsan yine uyur. Bot kapalıyken doğan kurulum kaçar, 10 dakikadan uzun aradan sonra bot bunu sana yazar.
- Bir iki gün işlem çıkmaması normaldir. Geçmişte günde ortalama 7 işlem çıktı. İlk açılışta geçmiş mumlar 10 dakika kadar iner.
- Veri Binance vadeliden gelir. Vadeliye ulaşılamazsa bot işlem açmaz ve haber verir.

**Güncelleme:** önce programı kapat. Yeni dosyaları eskilerin üstüne kopyala, `EXE_OLUSTUR.bat`'ı yeniden çalıştır. `.env` ve `canli_*` dosyaların zip'te yoktur, silinmez.

## Cüzdan

Varsayılan kapalı, bot sadece kâğıt üstünde çalışır. Önce **Demo** ile dene. Açılan her işlem borsaya o anki fiyata yakın limit emir olarak gider, 15 dakikada dolmazsa silinir; emirli yolun emri kendi fiyatında bekler. Varsayılan risk %1 (gerçek hesapta en çok %0,5), işleme göre bunun 0,06-0,8'i kullanılır; hepsi Ayarlar'daki kasadan hesaplanır. Borsadaki açık ve bekleyen işlemlerin riski birlikte kasanın %10'unu geçmez. Günlük zarar sınırı kasanın %5'i; sınıra açık işlemlerin zararı da girer. İşlem kapanınca borsadaki gerçek giriş, çıkış ve net sonuç `canli_dolum_sade.csv` dosyasına yazılır, panelde kâğıtla yan yana görünür. Stop borsaya emirden önce konur; borsa stopu kabul etmezse emir geri çekilir. Bot yalnız kendi emirlerini siler; botun işlemi olan coinde elle işlem açma, Binance ikisini tek pozisyonda birleştirir. Kaldıraç, tasfiye stoptan önce gelmeyecek kadar düşürülür. Gerçek hesap, altı yerin her birinde en az 50 kapanan kâğıt işlem ve şansla açıklanamayacak bir kazanç olmadan açılmaz; bu sayı geçmişteki hızla 12-15 hafta sürer, şartın tutması daha uzun sürebilir. Telegram'dan `/acil` botun borsadaki her şeyini kapatır, `/devam` yeniden açar.

## Dosyalar

| Dosya | İş |
|---|---|
| `sade.py` | Motor |
| `panel.py` | Pencereli program |
| `sade_grafik.py` | İşlem grafiği |
| `cuzdan.py` | Binance bağlantısı |
| `gecmis_test.py` | Geçmiş test: `indir`, ölç, `esit` (bot koduyla karşılaştır) |
| `canli_islemler_sade.csv` | Kapanan işlemler (kâğıt) |
| `canli_dolum_sade.csv` | Borsadaki gerçek dolumlar |
| `eski/` | Önceki modeller ve araştırma; bot kullanmaz |

Testler: `python -m pytest tests`

Yatırım tavsiyesi değildir.
