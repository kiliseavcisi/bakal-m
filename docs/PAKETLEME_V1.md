# Paketleme ve teslim — V1 (Windows masaüstü + mobil)

Hedef: muhasebeci **Muhasebe.exe**'ye çift tıklar, kurulum/PATH/Node gerekmez. Müşteri telefonu Expo Go (geliştirme) veya APK (EAS) ile bağlanır.

## 1. Eksik listesi ve karar
| # | Eksik | Karar |
|---|---|---|
| E1 | Windows `.exe` yok | Taşınabilir paket üretilir (`desktop/scripts/paketle.mjs`), zip olarak teslim |
| E2 | Tesseract dil dosyaları (sqi/tur) yönetici izni ister | `eng/sqi/tur.traineddata` pakete gömülür, `TESSDATA_PREFIX` ile verilir (kurulum klasörüne yazmak gerekmez) |
| E3 | Tesseract programı kendisi | Pakete **gömülmez** (Windows ikilisi buradan indirilemez/doğrulanamaz); yoksa OCR "elle giriş"e düşer, rehberde 1 komut |
| E4 | Mobil APK | Bu ortamda yerel derlendi (2026-12-22, §5); `eas.json` yedek yol |
| E5 | Tek sayfa başlangıç rehberi yok | `BASLA.md` (kök) |
| E6 | İmza yok | SmartScreen uyarısı rehberde; imzalama V2 |

## 2. Algoritma — paketle.mjs
1. **Girdi:** Electron sürümü (package.json'daki sabit 45.7.0), hedef `win32-x64`. **Çıktı:** `dist/Muhasebe-win-x64/` ve `dist/Muhasebe-win-x64.zip` + `.sha256`. **Hata:** herhangi bir adımda dur, yarım çıktıyı bırakma (önce `dist/.tmp`, bitince taşı).
2. **İndir:** Electron zip + `SHASUMS256.txt` (resmi sürüm sayfası). SHA-256 eşleşmezse **dur** (bozuk/değiştirilmiş indirme). Önbellek varsa özet yine doğrulanır.
3. **Aç:** zip → geçici klasör. Beklenen dosyalar yoksa (`electron.exe`, `resources/`) dur.
4. **Uygulamayı koy:** `resources/app/` ← `desktop/{package.json,src}` (test, node_modules hariç). `resources/server/` ← `app/{package.json,src,public,samples,scripts}` + `npm ci --omit=dev` (yalnız exceljs, csv-parse; yerel/native modül olmamalı — kontrol: `.node` dosyası bulunursa dur).
5. **Dil verisi:** `resources/tessdata/{eng,sqi,tur}.traineddata` (tessdata_fast); her dosya > 1 MB ve ilk baytlar geçerli değilse dur.
6. **Adlandır:** `electron.exe` → `Muhasebe.exe`; `resources/default_app.asar` silinir (kendi app'imiz yükler).
7. **Doğrula (statik):** zorunlu dosya listesi, pakette `.env`/`data/`/`*.db`/gizli anahtar yok, toplam boyut makul. Linux Electron ile **aynı yerleşim** (paketlenmiş mod) xvfb altında başlatılıp `/api/health` ve giriş denenir.
8. **Zip + özet:** `Muhasebe-win-x64.zip`, SHA-256 yazılır.
9. **Çalışma anı (main.cjs):** paketlenmişse sunucu yolu `process.resourcesPath/server`, `TESSDATA_PREFIX=resources/tessdata`; veri klasörü `userData` (Program Files'a yazılmaz).

## 3. Hata kataloğu (yalnız yeni olanlar)
| Hata | Önlem | Test |
|---|---|---|
| İndirme kesildi/bozuk | SHA-256 doğrulama, yarım çıktı yok | özet bozulunca script durur |
| Ağ/limit | sabit sürüm, önbellek, net hata mesajı | indirme başarısızlığı simülasyonu |
| Native modül Windows'ta çalışmaz | `.node` taraması | pakette `.node` yok |
| Eksik dosya (src/public/samples) | zorunlu liste | liste kontrolü |
| Gizli/veri sızması | yasak desen taraması | `.db`, `.env`, `data/` yok |
| Yol boşluk/Türkçe karakter (Windows) | spawn argüman dizisi, `file:` URL'leri | Linux'ta boşluklu/Türkçe yolda başlatma |
| Program Files'a yazma izni | veri `userData`'da | veri klasörü yazılabilir kontrolü (var) |
| Tesseract yok / dil yok | otomatik yol + gömülü dil, yoksa elle giriş | ocr.test (var) |
| SmartScreen "bilinmeyen yayıncı" | rehberde "Daha fazla bilgi → Yine de çalıştır" | — (V2: imza) |
| Antivirüs yanlış alarm | imzasız risk açıkça yazılır | — |
| Windows'ta denenemedi | açıkça belirtilir; ilk gerçek deneme geri bildirimi | — |
| Zip > 100 MB git'e giremez | `dist/` .gitignore; teslim dosya olarak | — |
| Gömülü `tessdata`'da Tesseract ayar dosyası (`configs/tsv`) yok → OCR boş döner | komut ayar dosyasına bağımlı değil (`-c tessedit_create_tsv=1`) | paketli düzende OCR 7 alan döndürür (elle doğrulandı) |

---

## 4. İmza (Windows) — karar 2026-12-20
**Gerçek:** SmartScreen uyarısını yalnızca **güvenilir bir CA'dan alınmış kod imzalama sertifikası** kaldırır (OV/EV, kimlik doğrulamalı, ücretli; veya Azure Trusted Signing — yalnız uygun ülke/işletme). Bu sertifikayı ben alamam. Kendi ürettiğim (self-signed) sertifika uyarıyı **kaldırmaz**, yalnızca "yayıncı bilinmiyor" yerine kendi adını gösterir; bu yüzden **paketi sahte sertifikayla imzalayıp "imzalı" demem**.
Yapılan: `paketle.mjs` sertifika verilirse imzalar, verilmezse imzasız üretir ve bunu açıkça yazar.
1. **Girdi:** `SIGN_PFX` (dosya yolu) ve `SIGN_PASSWORD` (ortam değişkeni; **komut satırı argümanı değil**, loga yazılmaz). İkisi de yoksa → imzasız, uyarı. Yalnız biri varsa → **dur** (yarım ayar sessizce imzasız bırakmasın).
2. **İmzala:** `osslsigncode sign` (SHA-256, zaman damgası `http://timestamp.digicert.com`; zaman damgası sunucusuna ulaşılamazsa **dur** — damgasız imza sertifika bitince geçersiz olur). Hedef: `Muhasebe.exe`.
3. **Doğrula:** `osslsigncode verify` başarısızsa **dur**, zip üretme.
4. **Gizlilik:** PFX/parola pakete, loga, git'e girmez (`*.pfx`, `*.p12` .gitignore; paket taramasında yasak dosya).
| Hata | Önlem | Test |
|---|---|---|
| Parola loga sızar | yalnız ortam değişkeni, çıktıya yazılmaz | log taraması |
| Yanlış parola/bozuk PFX | imza adımı hata verir → dur | yanlış parolayla dur |
| Zaman damgası sunucusu kapalı | dur (damgasız imza yok) | — |
| Sahte sertifikanın "güvenilir" sanılması | belge ve rehber açıkça yazar | — |
| `osslsigncode` yok | net hata mesajı | — |

## 5. Android APK
**Gerçek:** Telefon APK'sı Android SDK + Gradle ister. Seçenek A (burada yerel derleme): `expo prebuild` → Gradle `assembleRelease`; ağ izinleri gerekir (kullanıcı onayıyla eklenir). Seçenek B (EAS bulutu): Expo hesabı + token ister. A denenir; olmazsa B için hazır komut verilir.
1. **Girdi:** `mobile/` (kontrol: `tsc`, 18 test geçmeli). **Çıktı:** `mobile/dist/muhasebe-fatura.apk` + `.sha256`.
2. `npx expo prebuild --platform android --no-install` (yerel `android/` klasörü üretilir, git'e girmez).
3. SDK: `dl.google.com` komut satırı araçları → `sdkmanager` lisans + `platforms;android-<hedef>`, `build-tools`, (gerekirse) `ndk`/`cmake`. Sürüm/özet doğrulanır.
4. `./gradlew assembleRelease` (zaman aşımı, günlük dosyaya). **İmza:** kimlik bilgisi yoksa Android'in *debug* anahtarıyla imzalanır → telefona **yan yükleme (sideload)** için yeterli, **mağaza için değil** (belgede yazılır).
5. **Doğrula:** `apksigner verify`, `aapt dump badging` (paket adı, sürüm, izin listesi: yalnız CAMERA ve internet), boyut makul.
| Hata | Önlem | Test |
|---|---|---|
| Ağ/izin yok (Gradle, Maven, SDK) | hangi hostun reddedildiği kaydedilir, onayla eklenir; olmazsa B | — |
| SDK lisansı | `sdkmanager --licenses` açık onay (yalnız resmi Android lisansları) | — |
| Disk/zaman | önce boş alan kontrolü, günlük dosyası | — |
| Debug anahtarının mağazada kullanılması | belge: mağaza için kendi keystore'unuz (V2) | — |
| Fazla izin | `aapt` çıktısı denetlenir | izin listesi |
| Gerçek telefonda denenmedi | açıkça belirtilir | — |
| `usesCleartextTraffic` app.json'da düz anahtar olarak yok sayılır → APK sunucuya hiç bağlanamaz | `expo-build-properties` eklentisi | `aapt dump xmltree` ile bayrak denetlenir (yapıldı) |
| Gereksiz izin (mikrofon, ekran üstü, biyometrik) | `blockedPermissions` | `aapt dump badging` (yapıldı) |
| Maven Central art arda derlemede 429 verir | Google'ın aynası (`maven-central.storage-download.googleapis.com`) geçici Gradle `init` betiğiyle öne alınır | 29.12.2026 derlemesi |
| Debug anahtarı herkese açık şablon anahtarıdır | yalnız elden/yan yükleme; dağıtım öncesi kendi keystore'unuz (V2) | — |

**Derleme (yeniden üretmek için):** JDK 17, Android SDK `platforms;android-37.0`, `build-tools;37.0.0`, `ndk;27.1.12297006`, `cmake;3.22.1`; ağda `dl.google.com`, `repo.reactnative.dev`. `cd mobile && npx expo prebuild -p android --clean && cd android && ./gradlew assembleRelease -PreactNativeArchitectures=arm64-v8a`. Yalnız 64-bit ARM telefonlar (arm64-v8a).
