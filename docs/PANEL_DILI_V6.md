# Büro paneli dili (V6): Türkçe / Arnavutça

Kod bu belgeye göre yazıldı. Değişiklikte belge ve testler birlikte güncellenir.
Kapsam: tarayıcıdaki büro paneli, masaüstü menüsü ve kutuları, ATK yan paneli, indirilen CSV raporlar. Telefon ve bordro kâğıdı zaten iki dillidir (`app/public/i18n.js`).

## 1. Kurallar
- Türkçe metin anahtardır. Karşılığı yoksa **Türkçe görünür**; boş ya da bozuk yazı çıkmaz.
- Çeviri yalnız **ekrana yazarken** yapılır. Veritabanına, sunucuya giden değere, ATK dosyasına ve ATK'ya yazılan rakama dokunmaz.
- Tutar, tarih ve numara aynen geçer (1.234,56 €). Yalnız yüzde işaretinin yeri değişir: "%18" → "18%".
- Tek sözlük vardır: `app/public/dil-sq.js`. Masaüstü kopyasını `node app/scripts/dil-kopyala.mjs` üretir.

## 2. Algoritma
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| A. Metinleri topla (`app/scripts/metin-cikar.mjs`) | Panel, sunucu ve masaüstü kaynak kodu | Görünen Türkçe metin listesi, değişken yerleri `{0}` | Kod okunamazsa betik ve test durur |
| B. Sözlükle karşılaştır (test) | A'nın listesi, sözlük, "çevrilmez" listesi | Eksik metin listesi | Tek eksik varsa test kırılır, sürüm çıkmaz |
| C. Dili seç | Oturumdaki seçim, masaüstünün sakladığı dil, tarayıcıda saklı dil, bilgisayarın dili | `tr` ya da `sq` | Bilinmeyen değer ya da okunamayan depo → sıradaki kaynağa geçilir; bilgisayar dili Arnavutça değilse Türkçe |
| D. Ekrana yaz (`h()` → `t()`) | Türkçe metin | Arnavutça metin: önce tam eşleşme, sonra kalıp (uzun olan önce), sonra cümle/virgül parçaları | Eşleşme yoksa metin olduğu gibi kalır |
| E. Dili değiştir | Menünün başındaki ya da giriş sayfasındaki düğme | Seçim saklanır, sayfa yeniden çizilir | Saklanamazsa seçim bu oturumda geçerlidir. Yarım form varsa kutu sorar, onaysız çizilmez |
| F. Masaüstü | Panelin bildirdiği dil | Menü, kutular ve ATK yan paneli aynı dilde; `dil.txt` | Dosya yazılamazsa sonraki açılışta bilgisayarın dili |
| G. CSV indir | Sunucunun CSV'si | Yalnız bilinen başlık, hesap adı ve karar adları çevrilir | Dosya çözülemezse hata görünür, dosya inmez |

Baştaki ve sondaki numara ("1010 Kasa", "Brüt ücret 2.150,00 €") ayrılır, yalnız yazı çevrilir.
ATK'ya verilen arşiv paketinde (`index.csv`, `EKSIK.txt`) başlık ve durumlar seçimden bağımsız iki dillidir.

Kısa kalıp kuralı: içinde 10 harften az sabit yazı olan kalıp ("{0} için {1}") yalnız değişkenleri rakam taşıyor ya da sözlükte bulunuyorsa uygulanır. Böylece kullanıcının yazdığı "Ofis için masa" bozulmaz.

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test (`app/test/v6.test.ts`) |
|---|---|---|---|
| Veri | Metin çevrilmeden kalır | A ve B adımları; ekranda Türkçe görünür | "eksik çeviri yok" |
| Veri | Kullanıcının yazdığı ad ya da not bozulur | Kısa kalıp kuralı; girilen alan değerleri çevrilmez | "kullanıcı metni" |
| Veri | Seçim kutusunun kaydedilen değeri çeviriyle değişir | `value` verilmemiş seçenekte Türkçe metin değer olarak sabitlenir | "seçenek değeri" |
| Veri | Bordro kâğıdının iki dilli yazısı bozulur | Kâğıt satırları `plain()` ile sözlüğe uğramadan yazılır | "bordro kâğıdı" |
| Veri | Yeni bir fiş türü defterde ham adıyla ("payroll") görünür | Her fiş türünün adı zorunlu | "defterdeki her fiş türü" |
| Sayısal | Yüzde Türkçe biçimde kalır | Yalın yüzde tek kuralla çevrilir | "yalın yüzde" |
| Ağ | Sözlük dosyası yüklenmez | Tek paket halinde aynı sunucudan gelir, sürümle birlikte değişir | e2e: dosya listesi |
| Limit/ban | Yok; dış hizmet kullanılmaz | – | kod taraması: dış adres yok (var olan) |
| Saat | Ay adı ve saat yanlış dilde | Ay adları tek listeden | "tarih" |
| Ayar | Bozuk ya da bilinmeyen dil değeri | C adımı | "dil seçimi" |
| Sırlar | Parola ya da kod çeviriye girer | Alan değeri çevrilmez; çeviri kayıt tutmaz, yalnız bellekte önbellek (en çok 5.000 metin) | "önbellek sınırı" |
| Yeniden başlatma | Seçim unutulur | Tarayıcı deposu + masaüstünde `dil.txt` | masaüstü testi, paket denemesi |
| Eşzamanlılık | İki sekme farklı dilde | Seçim sekmeye özeldir, sonraki açılışta son seçilen geçer | – (davranış belgelendi) |
| Eşzamanlılık | Dil değişirken yarım form kaybolur | E adımındaki soru | ekran turu |
| Sayısal | Çeviri rakamı düşürür ya da yerini karıştırır | Her çeviride aynı `{n}` yerleri zorunlu | "yer tutucular" |
| Sayısal | "GÖNDERMEYİN" uyarısı yanlış çevrilir | Uyarı kuralları metne değil değere bakar; metin ayrıca sınanır | "tehlike uyarıları" |
| Test-canlı farkı | Paketten dosya eksik çıkar | `paketle.mjs` zorunlu dosya listesi | paketleme |
| Kullanıcı hatası | Yanlış dil seçilir, geri dönülemez | Düğmede dillerin kendi adı yazar: "Shqip" / "Türkçe" | ekran turu |

## 4. ATK terimleri ve kaynakları
| Türkçe | Arnavutça | Kaynak |
|---|---|---|
| Alış / satış defteri | Libri i Blerjes / i Shitjes | ATK "Deklarimi i Librit të Blerjes dhe Librit të Shitjes" |
| İndirim hakkı olmayan muaf satış [9] | Shitjet e liruara pa të drejtë kreditimi | ATK "Udhëzues për plotësimin e Librit të Shitjes me TVSH" (2024) |
| Yurt dışına hizmet [10a], ters yükümlülük [10b], diğer muaf [10c], ihracat [11] | Shitjet e shërbimeve jashtë vendit, … ngarkesë të kundërt, Shitjet tjera të liruara me të drejtë kreditimi, Eksportet | aynı |
| Alış iadesi [16] [18] | Nota debitore e lëshuar, nota kreditore e pranuar | aynı |
| Satış iadesi [53] [55] | Nota debitore e pranuar, nota kreditore e lëshuar | ATK KDV beyan formu |
| Hesaplanan / indirilecek KDV | TVSH e llogaritur / TVSH e zbritshme | ATK KDV beyan formu |
| Devreden alacak, kalan alacak, iade talebi, sonraki aya devir | Teprica e bartur nga muaji i kaluar, balanca kreditore e mbetur, kërkesa për rimbursim, kreditimi për muajin pasues | ATK KDV beyan formu |
| Emeklilik katkısı, ücret vergisi, düzeltme | Kontributi pensional, tatimi në paga, korrigjim | ATK EDI kılavuzu |

Beyan formunun bulunan metni eski kutu numaralarını taşır; yalnız **adlar** oradan alındı, numaralar değişmedi.

## 5. Açık konular
- Arnavutça metinleri anadili Arnavutça olan bir muhasebeci **henüz kontrol etmedi**.
- "Storno", "Debi/Kredi", "Bilanci vërtetues" gibi muhasebe sözcükleri ATK belgesinden değil, yaygın kullanımdan seçildi.
- Sunucu günlüğü, komut satırı iletileri ve kurulum belgeleri Türkçe kalır.
- Kayıtlı açıklamalar Türkçe saklanır, ekranda çevrilir; kullanıcının kendi yazdığı metin çevrilmez.
