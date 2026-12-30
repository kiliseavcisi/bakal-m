# iPhone: telefon sayfasını ana ekrana ekleme (V9)

iPhone uygulaması için yıllık ücretli Apple hesabı gerekir. Ücretsiz yol: müşteri telefon sayfasını (`/m`) Safari'de açıp ana ekrana ekler; sayfa kendi simgesiyle, adres çubuğu olmadan açılır.

## 1. Algoritma
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Sayfa açılır | muhasebecinin adresi + `/m` | giriş ekranı, logo | ağ iletisi görünür |
| 2. İpucu | iPhone ya da iPad, ana ekrandan açılmamış, daha önce kapatılmamış | "Paylaş, sonra Ana Ekrana Ekle" satırı | koşul tutmazsa hiçbir şey görünmez |
| 3. Ekleme | müşterinin seçimi | ana ekranda "Defteri" simgesi | sayfa Safari'de çalışmayı sürdürür |
| 4. Simgeden açma | `/m` | tam ekran sayfa; iPhone kaydı ayrı tuttuğu için bir kez daha giriş ister | giriş ekranı |

## 2. Hata kataloğu
| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Çevrimdışı kopyada eski rakam görünür | çevrimdışı kopya tutulmaz; bağlantı yoksa ileti çıkar | kaynakta `serviceWorker` yok |
| Ağ | Logo ve simge telefona engellenir (ağ sınırı) | telefon yolları listesine eklendi | `v8.test.ts`: `m.html`deki her dosya telefona açık |
| Limit/ban | Yok: Apple mağazası kullanılmaz | – | – |
| Saat | Yok | – | – |
| Ayar | Ad değişir, simge adı eski kalır | dosya `AD`den üretilir | `ad.test.ts` |
| Sırlar | Parola simge adresine girer | başlangıç adresi yalnız `/m` | `v8.test.ts` |
| Yeniden başlatma | İpucu her açılışta çıkar | kapatınca saklanır | elle |
| Eşzamanlılık, sayısal | Yok | – | – |
| Test-canlı farkı | Gerçek iPhone'da denenmedi | açık konu | elle |
| Kullanıcı | Büro bilgisayarının adresi değişir, simge açılmaz | yeni adresle yeniden ekler; büro dışı tünelde adres değişmez | – |
