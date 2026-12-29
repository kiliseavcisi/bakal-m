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
