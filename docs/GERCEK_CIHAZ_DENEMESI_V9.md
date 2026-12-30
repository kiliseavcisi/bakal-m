# Gerçek Windows'ta ve Android'de deneme (V9)

Amaç: paketin yalnız Linux'ta değil, gerçek Windows'ta ve Android'de açıldığını her sürümde kendiliğinden görmek. GitHub'ın herkese açık depolara ücretsiz verdiği makineler kullanılır; yalnız sahte örnek veri girer, gerçek ATK'ya bağlanılmaz.

## 1. Algoritma: Windows (`.github/workflows/defteri-windows.yml`)
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Paketle | depo, sabit Electron sürümü | `Defteri-win-x64.zip` | iş durur, sonraki adım çalışmaz |
| 2. Aç | zip | adında boşluk ve Türkçe harf olan klasörde program | iş durur |
| 3. İlk açılış | boş veri klasörü | giriş sayfası, örnek firmalar | günlük yazılır, iş kırmızı olur |
| 4. Fatura oku | örnek fatura resmi | numara, tarih, toplam doğru | iş kırmızı |
| 5. Yedek | çalışan veri | şifreli yedek, kurtarma kodu | iş kırmızı |
| 6. Yardım menüsü | "Parolamı unuttum", "Yedekten geri yükle" | yeni parolayla giriş, geri gelen kayıtlar | iş kırmızı |
| 7. Yeniden aç | aynı veri klasörü | kayıtlar ve dil seçimi yerinde | iş kırmızı |
| 8. ATK penceresi | yerel sahte sayfa | `atk-e2e.cjs` geçer | iş kırmızı |

## 2. Algoritma: Android (`.github/workflows/defteri-android.yml`)
| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Derle | `mobile/` | x86_64 deneme APK'sı (telefona verilen dosya arm64'tür) | iş durur |
| 2. Sunucu | örnek veri | müşteri hesabı | iş durur |
| 3. Giriş | muhasebecinin adresi, kullanıcı adı, parola | ana ekran | ekran görüntüsü alınır, iş kırmızı |
| 4. Dil | üç düğme | her dilde ana ekran yazısı | iş kırmızı |
| 5. Sekmeler | durum, bordro, istekler | dolu sayfalar | iş kırmızı |
| 6. Yeniden başlat | kapatılıp açılan uygulama | oturum ve dil yerinde | iş kırmızı |
| 7. Ağ kesilir | uçak kipi | uyarı çıkar, uygulama kapanmaz | iş kırmızı |

## 3. Hata kataloğu
| Tür | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Gerçek müşteri verisi genel günlüğe düşer | yalnız uydurma örnek veri; gerçek dosya kabul edilmez | iş dosyasında dış veri yok |
| Ağ | İndirme düşer | özet doğrulaması; iş kırmızı olur, yarım paket denenmez | paketle.mjs |
| Limit | Her göndermede uzun iş açılır | yalnız sürüm numarası ya da iş dosyası değişince; eskisi iptal edilir | `concurrency` |
| Saat | Makine saati UTC | beklenen değerler belgedeki tarihlerden | betikler |
| Ayar | Bilgisayarın dili İngilizce | dil betikte seçilir, yazılar ona göre aranır | adım 3 |
| Sırlar | İş, depo sırlarına erişir | `permissions: contents: read`, sır kullanılmaz | iş dosyası |
| Yeniden başlatma | Program kapanmaz, kilit kalır | süre sınırı; kapanmazsa kırmızı | adım 7 |
| Eşzamanlılık | İki iş aynı veriyi yazar | her iş kendi makinesinde | – |
| Sayısal | Okunan tutar yanlış | örnek faturanın bilinen tutarı | adım 4 |
| Test-canlı farkı | Sanal telefon gerçek telefon değildir; kamera, bildirim ve üretici kısıtları görülmez | açık konu olarak yazılır | elle |
| Kullanıcı | SmartScreen uyarısı burada çıkmaz | açık konu; imza gerekir | elle |

## 4. Sonuçlar (30.12.2026)
- **Windows** (`windows-latest`, sürüm 0.10.1): bütün adımlar geçti. Bulunan hata: "Yedekten geri yükle" doğru kodu reddediyordu; düzeltildi, testi var.
- **Android** (sanal telefon, sürüm 0.7.0): açılış, giriş, üç dil, sekmeler, yeniden açılış, internetsiz açılış geçti.
- Denenmedi: gerçek büro bilgisayarı, gerçek telefon, kamera, arka plan bildirimi, SmartScreen.
