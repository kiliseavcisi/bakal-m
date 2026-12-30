# Görünen ad: Defteri

Adı Yigit 29 Aralık 2026'da seçti. Marka tescili ve alan adı kontrolü **yapılmadı**; kesinleştirmeden önce bakılmalı.

**Değiştirme (tek yer):** `app/public/i18n.js` içindeki `AD` → `node app/scripts/dil-kopyala.mjs` → testler → paketleri yeniden üret. Betik sayfa başlıklarını, telefon uygulamasının adını, masaüstü adını ve iki adımlı giriş etiketini üretir. `BASLA.md` ve `BURO_DISI_ERISIM.md` elle güncellenir.

**Bilerek değişmeyenler** (değişirse veri kaybolmuş görünür ya da güncelleme yüklenmez):

| Ne | Değer | Neden |
|---|---|---|
| Masaüstü veri klasörü | `muhasebe-masaustu` | paket adından gelir; mevcut veritabanı oradadır |
| Veritabanı dosyası | `muhasebe.db` | mevcut veri ve yedeklerin içi |
| Yedek klasörü | varsa `Muhasebe-Yedek`, yoksa `<Ad>-Yedek` | ilk seçim `yedek-klasoru.txt` içine yazılır, sonraki ad değişikliğinde de sürer |
| Android paket kimliği | `com.example.muhasebefatura` | aynı kalmazsa telefon ayrı uygulama kurar, oturum ve bekleyen fotoğraf eskide kalır |
| Sunucu kimliği | `app: 'muhasebe'` | eski telefon uygulamaları sunucuyu bununla tanır |
| İki adımlı girişte eski kayıt | telefonda eski adla görünür | kod üretimi etkilenmez, yeniden kurmak gerekmez |

## Logo: T hesabı

Yigit 30 Aralık 2026'da karttan "A: T hesabı"nı seçti. Asıl dosyalar ve kılavuz `/mnt/project-files/defteri-logo/paket/` içinde; depoya yalnız kullanılanlar olduğu gibi kopyalandı.

**Algoritma**

| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Kopyala | logo paketi | `app/public/logo/`, `mobile/assets/`, `desktop/simge/defteri.ico` | dosya yoksa test düşer, paket üretilmez |
| 2. Sayfa simgesi | `favicon.svg`, `.ico`, `apple-touch-icon.png` | sekmede ve ana ekranda simge | simge gelmezse sayfa simgesiz ama çalışır |
| 3. Giriş ve menü | `logo.svg` | adın yerine logo | resim açılmazsa yerinde "Defteri" yazısı görünür (`alt`) |
| 4. Telefon uygulaması | `icon`, uyarlanan simge, tek renk simge, bildirim simgesi | `app.json` | dosya eksikse derleme durur |
| 5. Windows programı | `defteri.ico`, `Defteri.exe` | simgesi ve adı değişmiş exe | işlem ya da geri okuma tutmazsa paket üretimi durur, yarım exe kalmaz |

**Hata kataloğu**

| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Logo dosyası eksik ya da bozuk | sabit dosya listesi, imza baytı kontrolü | `v8.test.ts` |
| Ağ | Simge isteği düşer | logo programın kendi sunucusundan gelir, `alt` yazısı var | `v8.test.ts` |
| Limit/ban | Yok: dış hizmet kullanılmıyor | – | – |
| Saat | Yok | – | – |
| Ayar | `AD` değişir, logoda eski ad kalır | logodaki başlık `AD` ile aynı olmalı | `v8.test.ts` |
| Ayar | İçerik güvenlik kuralı resmi engeller | yalnız kendi adresinden resim | `v8.test.ts` |
| Sırlar | SVG içinde betik ya da dış bağlantı | SVG'de `script`, `href`, `on…` bulunamaz | `v8.test.ts` |
| Yeniden başlatma | Paketleme yarıda kesilir | geçici klasörde yapılır, en son taşınır | `paketle.mjs` |
| Eşzamanlılık | Yok: dosyalar yalnız okunur | – | – |
| Sayısal | Küçük boyda simge bulanık | sekme ve 24 pikselden küçük boylar için sade çizim | gözle |
| Test-canlı farkı | İmza simgeden önce atılırsa bozulur | simge önce, imza sonra | `paketle.mjs` sırası |
| Test-canlı farkı | Windows eski simgeyi önbellekten gösterir | yalnız görünüm; program etkilenmez | denenmedi |
| Kullanıcı | Simge değişince "başka uygulama" sanılır | ad ve paket kimliği aynı, veri yerinde kalır | `ad` testleri |
