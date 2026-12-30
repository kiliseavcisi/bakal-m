# Defteri demosu ve sunumu: algoritma ve hata kataloğu

Kod (`cek.mjs` ekranlar, `sunum.mjs` slaytlar, `sayfa.mjs` gösterim sayfası; metinler `sunum-metin.mjs` ve `sayfa-metin.mjs`, İngilizcesi `metin-en.mjs`) bu belgeye göre yazılır; değişiklikte belge ve denetimler birlikte güncellenir.
Uygulama koduna dokunulmaz: uygulama bir kopyada, yalnız sahte veriyle çalıştırılır. İzleyici varsayımı: Kosova'daki muhasebe büroları ve mükellefleri.

## Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Uygulamanın kopyasını sahte veriyle aç | uygulama klasörü, boş veri klasörü | çalışan sunucu | tohum uyarısı varsa dur |
| 2 | Mükellef hesabı aç, telefondan fatura ve istek gönder | sahte fatura | telefon ekranları (sq, tr, en) | beklenen yazı gelmezse dur |
| 3 | Büro: okuma, onay, mükerrer engeli | bekleyen belgeler | ekranlar | alan boşsa ya da engel çıkmazsa dur |
| 4 | Kasa dosyası, Z raporu, banka, bordro, KDV, vergi dosyası onayı | örnek dosyalar | ekranlar | dur |
| 5 | Mükellef telefonunda sonuç | adım 3-4 kayıtları | telefon ekranları (sq, tr, en) | dur |
| 5b | Firma özeti ve arama (`cek.mjs`), masaüstü programında "Prova yap" (`prova.cjs`), kırpma (`kirp.py`) | adım 4 kayıtları, Electron | ekranlar (sq, tr, en) | pencerede PROVA yazmıyorsa dur; boyut farklıysa kırpma |
| 6 | Demo sayfasını üret | ekranlar + iki dilde metin | tek sayfa | eksik görsel ya da eksik çeviri varsa üretme |
| 7 | Sunumu üret | aynı ekranlar | iki dilde sunum | görsel eksikse yayımlama |
| 8 | İngilizce sürüm: Türkçe metin `metin-en.mjs` içinde aranır | Türkçe metinler, İngilizce ekranlar (`cek.mjs … en`, `prova.cjs`) | İngilizce sunum, sayfada English düğmesi | karşılığı yoksa üretme |

## Hata kataloğu
| Tür | Hata | Önlem | Denetim |
|---|---|---|---|
| Veri | Gerçek kişi ya da firma görünür | yalnız sahte örnekler | ekranlar tek tek bakılır |
| Veri | Yarım ya da hatalı ekran çekilir | her adımda beklenen yazı aranır | `cek.mjs` bulamazsa hata ile çıkar |
| Veri | Slayttaki rakam ekrandakiyle tutmaz | rakam ekrandan alınır | elle karşılaştırma |
| Ağ | Sunum yerinde internet yok | sayfa ve sunum önceden açılır ya da PDF indirilir | sunum notu |
| Limit | Peş peşe giriş denemesi kilitler | tek giriş, oturum tekrar kullanılır | adım 2 |
| Saat | Tarihler çekim gününe göre değişir | dönem Aralık 2026 sabit; canlı denemede tarih farklı olabilir | not |
| Ayar | Eski veri klasörü akışı bozar | her çekimde yeni klasör | adım 1 |
| Sır | Ekranda parola, kurtarma kodu | parola gösteren ekran çekilmez | elle bakılır |
| Yeniden başlatma | Sunucu yarıda kalır | betik biterken sunucuyu kapatır | adım 5 sonrası |
| Eşzamanlılık | Okuma bitmeden ekran çekilir | "alan dolduruldu" yazısı beklenir | adım 3 |
| Test-canlı farkı | Denenmemiş şey denenmiş gibi anlatılır | slaytta yalnız programın yaptığı yazılır, denenmiş iddiası kurulmaz; ATK ekranı "yandaki prova modu" diye yazılır; sınırlar gösterim planındaki "Sorulursa" bölümünde | metin denetimi |
| Metin | Slaytta soğutan ifade (uydurma, henüz denenmedi) kalır | `sunum.mjs` bu sözleri bulunca durur | `sunum.mjs` |
| Kullanıcı | Sunan kişi gerçek veri girer | ilk adımda uyarı | not |
| Veri | Uygulama değişir, ekran eski kalır | ATK resmi uygulama testinin çıktısından alınır; sürüm değişince `cek.mjs` yeniden çalışır | son çalıştırma: d06f4be (0.9.0); menü dışındaki eski ekranlar piksel karşılaştırmasında aynı çıktı |
| Veri | ATK resmindeki rakam diğer ekranlarla karışır | resim aynı örneğin ücret listesinden, `prova.cjs` çıktısı | elle karşılaştırma |
| Metin | Bir dilde metin ya da görsel eksik | betik hata verip durur, yayımlanmaz | `sunum.mjs`, `sayfa.mjs` |
| Kullanıcı | Örnek veriyle gerçek ATK sitesine gönderim | gösterim sayfasında uyarı; canlı gösterim yalnız "Prova yap" ile | `prova.cjs`: PROVA yazısı yoksa durur |
| Dil | Arnavutça yanlış | anadili Arnavutça olan biri okur | **bekliyor** |
| Dil | Arnavutça anlatımda Türkçe panel resmi kalır | ekranlar `cek.mjs UYGULAMA CIKTI sq` ile ayrı alınır; `-sq` görseli yoksa sayfa üretilmez | `sayfa.mjs`; son çalıştırma 23f458c, iki dilde de geçti |
| Dil | Türkçe metin değişir, İngilizcesi eski kalır | anahtar Türkçe metnin kendisi, değişince karşılık bulunmaz ve üretim durur | `metin-en.mjs` |
| Dil | İngilizce anlatımda başka dilde ekran kalır | düğme adları `DUGME` tablosunda, ekranla birlikte değişir; dil satırı üç dili sayar (Yigit istedi, 2026-12-30); canlı gösterim için masaüstü 0.10.0 ya da yenisi gerekir | son çalıştırma efdc6b5: `cek.mjs` ve `prova.cjs` üç dilde geçti, `kirp.py` boyut tutmazsa durur |
| Veri | Logo bozulur ya da yanlış zeminde kullanılır | logo paketindeki dosya değiştirilmeden, koyu zeminde beyaz, açık zeminde yeşil; genişlik en az 96 px | `sunum.mjs` zemine göre seçer, elle bakılır |
