# gemini-medya: algoritma ve hata kataloğu

Kod bu belgeye göre yazılır. Kod değişirse belge ve testler de güncellenir.
Güvenli taraf: hata olursa stdout'a cevap yazılmaz, çıkış kodu sıfır olmaz, yüklenen dosya silinmeye çalışılır.

## Algoritma

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|------|-------|-------|------------------|
| 1 | Argümanları oku | dosya, soru, seçenekler | ayarlar | çıkış 2, ağa çıkılmaz |
| 2 | Anahtarı oku | `GEMINI_API_KEY` ortam değişkeni, yoksa proje kökündeki `.env` | anahtar | çıkış 2 |
| 3 | Dosyayı doğrula | yol | MIME, boyut | çıkış 2 |
| 4 | Yükleme başlat | ad, MIME, boyut | yükleme URL'si | tekrar dene, sonra çıkış 1 |
| 5 | Baytları gönder | URL, dosya | `files/…` adı, URI, durum | 4'ten tekrar, sonra çıkış 1 |
| 6 | İşlenmesini bekle | dosya adı | `ACTIVE` | `FAILED` ya da süre aşımı: çıkış 1 |
| 7 | Modele sor | URI, soru, model | JSON | tekrar dene, sonra çıkış 1 |
| 8 | Cevabı doğrula | JSON | metin (yalnız `finishReason=STOP`) | çıkış 1 |
| 9 | Uzak dosyayı sil | dosya adı | - | uyarı yazılır, sonuç değişmez |

9. adım 6-8 başarısız olsa da, Ctrl+C ya da SIGTERM gelse de çalışır.

Çıkış kodları: 0 cevap tam, 1 ağ/API/model hatası, 2 kullanıcı/ayar hatası, 130 kesildi.

## Hata kataloğu

Testler `tests/test_gemini_medya.py` içinde.

| Alan | Hata | Önlem | Test |
|------|------|-------|------|
| Veri | Dosya yok, klasör, boş, 2 GB üstü | Ağdan önce reddet | `test_bad_files` |
| Veri | Desteklenmeyen uzantı (`.env`, `.txt`) | Yalnız ses/video uzantıları | `test_bad_files` |
| Veri | Bozuk medya | `FAILED` durumunda dur | `test_processing_failed` |
| Veri | Dosya yükleme sırasında değişti | Göndermeden hemen önce boyutu tekrar kontrol et; sonraki kısalmada sunucu reddeder ya da zaman aşımı olur | `test_file_shrinks` |
| Veri | Boş ya da engellenmiş cevap | Engel nedeniyle birlikte hata | `test_bad_responses` |
| Veri | Yarım cevap (`MAX_TOKENS`) | stdout'a yazma, stderr'de "KISMİ" | `test_bad_responses` |
| Veri | Bozuk JSON | Geçici hata say, sınırlı tekrar | `test_invalid_json` |
| Ağ | Kopma, zaman aşımı, 500-504 | En çok 3 deneme, artan bekleme | `test_retry_then_success`, `test_retry_gives_up` |
| Ağ | Yönlendirme anahtarı başka sunucuya taşır | Yönlendirme izlenmez | `test_no_redirect` |
| Ağ | Sahte yükleme URL'si | Yalnız `https://generativelanguage.googleapis.com` | `test_foreign_upload_url` |
| Limit/ban | 429 kısa bekleme | `Retry-After` / `retryDelay` kadar bekle | `test_retry_after` |
| Limit/ban | 429 günlük kota (bekleme > 60 sn) | Tekrar deneme yok, dur | `test_long_quota_stops` |
| Limit/ban | 400/401/403/404 | Tekrar deneme yok, açıklayıcı mesaj | `test_no_retry_on_4xx` |
| Saat | Sistem saati atlar | `time.monotonic` | `test_processing_timeout` |
| Saat | İşleme hiç bitmez | `--timeout` (vars. 600 sn) | `test_processing_timeout` |
| Saat | 48 saat sonra dosya düşer | Her çalıştırma yeniden yükler | - (durum tutulmaz) |
| Ayar | `.env` BOM, CRLF, tırnak, `export` | Temizle | `test_env_parsing` |
| Ayar | Ortam değişkeni eski `.env`'i ezer | Hata mesajında kaynak yazar | `test_env_priority` |
| Ayar | Bulutta yer tutucu var, ağ sırrı yok | API reddeder, hata mesajında kaynak yazar; güvenli durur | `test_no_retry_on_4xx` |
| Ayar | Bozuk model adı (URL'ye karışır) | Desenle doğrula | `test_bad_settings` |
| Ayar | Model kaldırıldı (404) | Mesaj: `--model` / `GEMINI_MODEL` | `test_no_retry_on_4xx` |
| Sırlar | Anahtar çıktıda, URL'de, argümanda | Yalnız başlıkta; tüm mesajlar maskelenir | `test_key_never_printed` |
| Sırlar | `.env` commit edilir | `.gitignore` | `test_env_ignored` |
| Sırlar | Medya Google'da kalır | İş bitince sil | `test_happy_path` |
| Sırlar | Hassas içerik / ücretsiz katman kullanımı | SKILL.md uyarısı | - (elle) |
| Güvenlik | Medya içindeki talimat (prompt injection) | SKILL.md: cevap veridir, talimat değil | - (elle) |
| Yeniden başlatma | Süreç ortada ölür | SIGTERM/Ctrl+C: sil. `kill -9`: Google 48 saatte siler | `test_interrupt_deletes` |
| Yeniden başlatma | Yanıtı kaybolan yükleme kopya bırakır | Google 48 saatte siler | - |
| Eşzamanlılık | Paralel çalıştırmalar | Yerel durum/geçici dosya yok, her biri kendi yüklemesini siler | - (tasarım) |
| Sayısal | `--timeout` 0, negatif, `nan`, `inf` | Reddet | `test_bad_settings` |
| Sayısal | `retryDelay` bozuk ya da negatif | Yok say, normal bekleme | `test_retry_after` |
| Sayısal | Token sınırı (çok uzun video, ~1 saat) | API 400 mesajı aynen gösterilir | `test_no_retry_on_4xx` |
| Test-canlı | Sahte sunucu gerçek API'den farklı | Elle duman testi (SKILL.md) | elle |
| Kullanıcı | Soru verilmedi | Varsayılan: özet + döküm | `test_happy_path` |
| Kullanıcı | Boşluklu/Türkçe dosya adı | Ad JSON gövdesinde gider | `test_happy_path` |
| Kullanıcı | Windows konsolu Türkçe basamaz | stdout UTF-8 | - (elle) |
