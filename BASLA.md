# Defteri: başla (3 adım)

Programın adı "Muhasebe" iken kullandıysanız: eski klasörün yerine yenisini açın, telefona yeni dosyayı üstüne kurun. Verileriniz, yedekleriniz ve oturumunuz kalır.

## 1) Muhasebeci — Windows masaüstü
1. `Defteri-win-x64.zip` dosyasını bir klasöre açın → **Defteri.exe**'ye çift tıklayın (kurulum yok).
2. "Windows bilgisayarınızı korudu" çıkarsa: **Daha fazla bilgi → Yine de çalıştır** (uygulama henüz imzalı değil).
3. İlk açılışta gösterilen **parolayı not edin** (bir daha gösterilmez). Giriş: `muhasebeci@demo.local`.
4. Panelde **Ayarlar ve yedek** bölümünü açın: **Kodu göster** ile yedek kurtarma kodunu kâğıda yazın, sonra **iki adımlı girişi** açın. Yedekler her gün `Belgeler\Defteri-Yedek` klasörüne (eski sürümü kullandıysanız `Muhasebe-Yedek`, aynı klasör sürer) şifreli alınır; bu klasörü ara sıra USB diske kopyalayın.
5. Fatura okuma programın içindedir, ayrıca bir şey kurulmaz.
6. Güvenlik duvarı sorarsa **Özel ağlar**'a izin verin.

Giriş sayfasındaki **Giremiyor musunuz?** ne yapacağınızı yazar. Parolayı unutursanız: menü → **Yardım → Parolamı unuttum**. Giriş e-postasını **Ayarlar ve yedek** sayfasından kendi e-postanızla değiştirin. Yeni bilgisayara geçerken: **Yardım → Yedekten geri yükle** (kurtarma kodu gerekir).

**Dil:** Panel Türkçe ve Arnavutçadır (Shqip). Giriş sayfasındaki ya da menünün başındaki düğmeden değişir; menü, ATK yan penceresi ve indirilen CSV raporlar da o dilde olur. Kayıtlı veriler ve ATK dosyaları değişmez.

## 2) Müşteri hesabı aç
Panelde firmayı seç → **Müşteri telefonu** → kullanıcı adı yaz → **Hesap aç** → **Mesajı kopyala** → müşteriye gönderin (parola bir kez gösterilir). Mesaj Arnavutça ya da Türkçe hazırlanır; içinde adres, kullanıcı adı ve parola vardır.
Büro dışından bağlanılıyorsa adresi aynı sayfanın altındaki **Telefonların adresi** alanına bir kez yazın.

## Aradığınızı bulma
Her sayfada **Ctrl+K** ya da menüdeki **Ara**: firma, satıcı, fatura numarası, tutar, çalışan ya da sayfa adı yazın, Enter'a basın. Bir firmaya tıklayınca **Özet** açılır: o ayın geliri, gideri, KDV'si, sıradaki işi ve yaklaşan günleri.

## Her ay
1. **Bugün** ekranı bekleyen belgeleri ve her firmanın sıradaki işini gösterir. **İncelemeye başla** ile belgeleri tek tek onaylayın.
2. **Alış ve satış → Satışlar**: kasa programının Excel/CSV dosyasını **Kasa dosyası al** ile yükleyin (örnek: `ornek-kasa-satis.csv`) ya da **Günlük satış gir** ile Z raporunun fotoğrafını okutun. Müşteri Z raporunu telefondan da çekebilir; belgeler arasına düşer, siz onaylarsınız. Aynı gün ikinci kez girilmez. Kesilen faturaları **Satış faturası gir** ile yazın.
3. **Banka**: e-bankacılıktan indirdiğiniz Excel ya da CSV ekstresini yükleyin, önerileri kontrol edip onaylayın. **Mutabakat** banka ile defterin tutup tutmadığını gösterir. PDF ekstre okunmaz.
4. **Bordro**: çalışanları bir kez ekleyin. Her ay mesai, ek ödeme ve avansı yazıp kaydedin, kâğıtları yazdırın, ödemeleri girin.
5. **Vergi dairesi**: eksikleri tamamlayın, **Son kontrol ve onay** ile parolanızla onaylayın, sonra **ATK'ya gönder**'e basın. ATK sitesi açılır; girişi siz yaparsınız, yükleme sayfasında **Dosyayı yerleştir** dersiniz, rakamlara bakıp gönderme düğmesine siz basarsınız, numarayı kaydedersiniz. KDV beyanında ilk seferde **Kutuları öğret** ile her kutunun sitedeki yerine bir kez tıklarsınız; sonra **Rakamları doldur** yeter, program yazdıklarını geri okuyup karşılaştırır. Fark varsa "GÖNDERMEYİN" yazar. Program sayfayı tanımazsa durur; o zaman dosyayı elle yüklersiniz. Program kendiliğinden göndermez, ATK parolanızı saklamaz. Önce denemek isterseniz **Prova yap**: aynı adımlar bu bilgisayardaki deneme sayfasında yapılır, ATK sitesine bağlanılmaz. İlk kullanımda EDI'den indirdiğiniz boş örneği (Mostra) aynı sayfadan yükleyin.
6. **KDV beyanı** sayfasındaki adımlar bitince ayı kilitleyin. Önceki aydan kalan KDV alacağı kendiliğinden düşülür; programdan önceki alacağı aynı sayfadan bir kez yazın.
7. **Müşteri istekleri**: telefondan gelen istekleri yazıyla veya dosyayla yanıtlayın.
Yılda bir kez, 31 Aralık'tan sonra **Demirbaşlar** sayfasından amortismanı yazın. Yeni demirbaşı alış faturasında hesap olarak demirbaş türünü seçerek girin. Dövizli faturada para birimini seçip Merkez Bankası kurunu yazın.
Yanlış kaydı **İptal et** ile düzeltirsiniz; hiçbir kayıt silinmez.

## Mükellef gelir giderini ve bordrosunu görsün
**Müşteri telefonu** sayfasında hesabın yanındaki **Aç** düğmesine basın. Bu hesap bütün maaşları görür, yalnız firma sahibine açın.
Büro dışından bağlanmak için: `BURO_DISI_ERISIM.md`.

## 3) Müşteri — telefon
**Android:** `defteri.apk` dosyasını telefona atıp açın, "bilinmeyen kaynaklardan yüklemeye" izin verin (64-bit telefon; Play Protect uyarabilir).
Alternatif (iPhone/deneme): telefonda **Expo Go** → `cd mobile && npm install && npx expo start` → QR okut (telefon ve bilgisayar aynı Wi-Fi).
**Uygulama kurmadan:** telefonun tarayıcısında `http://ADRES/m` (örn. `http://192.168.1.20:3000/m`) → kullanıcı adı + parola.
Uygulama Arnavutça ve Türkçedir (üstteki düğmeden değişir). Uygulamada: muhasebecinin mesajının tamamını yapıştırın (ya da adresi yazın) → **Giriş yap** → **Fatura çek**. İnternet yoksa fotoğraf telefonda bekler, bağlantı gelince gider.
**Bildirimleri aç** düğmesine basılırsa yeni bordro, yanıt, belge isteği ve yaklaşan ödeme telefona bildirim olarak düşer. Telefon en erken 30 dakikada bir sorduğu için bildirim gecikebilir; büro bilgisayarı açık olmalıdır.

## Geliştirici: paketi yeniden üret
`cd desktop && npm install && node scripts/paketle.mjs` → `desktop/dist/Defteri-win-x64.zip` (+ `.sha256`). Ayrıntı: `docs/PAKETLEME_V1.md`.

## Doğrulanmayanlar (dürüst liste)
Vergi dosyaları ve yardımlı gönderim gerçek EDI sitesinde, Z okuma gerçek fişle, kasa dosyası gerçek kasa programıyla, tünel gerçek bir Cloudflare hesabında denenmedi. Bordro hesabı ve yeni hesap kodları ve amortismanda yarım yıl kuralı muhasebeci teyidi bekliyor. Banka ekstresi yalnız örnek dosyalarla denendi; arka plan bildirimi gerçek telefonda denenmedi.
Arnavutça metinleri anadili Arnavutça olan bir muhasebeci henüz kontrol etmedi.
Windows'ta ve gerçek telefonda çalıştırma denenmedi (burada yalnız Linux; APK derlendi ve dosya olarak denetlendi, telefonda açılmadı). Windows paketi imzasız. Paketin klasör düzeni Linux Electron ile, boşluklu/Türkçe yolda doğrulandı (giriş, tohum veri, OCR çalıştı).
