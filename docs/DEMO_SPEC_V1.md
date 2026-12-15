# Demo V1 — Teknik Şartname (kod bu belgeye göre yazılır)

Amaç: ana mimarinin (TEMEL_MIMARI_VE_DEGISMEZLER) **çalışan, test edilmiş dikey dilimi.** Üretim değil; eksikler `V2_NOTLAR.md`'de. Demo'da **gerçek müşteri verisi kullanılmaz.**

## 1. Dil/teknoloji kararı (ADR-001)
- **TypeScript (strict)**, Node 22 (yerel tip soyma, derleme adımı yok), `tsc --noEmit` ile tip denetimi.
- **Neden:** tek dil (mobil web + masaüstü/web + sunucu), ortak çekirdek (para/KDV/defter) üç yerde aynı kod; üretimde React Native/Tauri/Node'a taşınır. Para hesapları Python/JS fark etmeksizin tamsayı cent ile yapılır.
- **Demo'da bilinçli sadeleştirme:** SQLite (`node:sqlite`) — üretimde PostgreSQL+RLS (V2); Node `http` (bağımlılık azaltma) — üretimde Fastify; web arayüz (mobil=duyarlı web) — üretimde React Native/Tauri.
- **Bağımlılıklar (asgari):** `exceljs` (xlsx okuma), `csv-parse` (csv). Dev: `typescript`.

## 2. Kapsam (V1)
1. Büro kullanıcısı (parola+oturum) ve müşteri kullanıcısı (**davet kodu**: tek kullanım, süreli, deneme sınırı).
2. **Firma (müşteri) içe aktarma:** CSV/XLSX → başlık eşleme → doğrulama → **kuru çalıştırma** → atomik uygulama → toplu geri alma.
3. **Açılış mizanı içe aktarma:** CSV/XLSX → doğrulama (Σborç=Σalacak, kontrol toplamı) → tek açılış fişi (atomik).
4. **Belge yükleme (müşteri, telefon):** SHA-256, L1 mükerrer, değişmez orijinal, durum olayları.
5. **Çıkarım:** takılabilir arayüz; `none` (elle giriş) ve `azure` (varsa); çıktı = öneri.
6. **İnceleme/onay (muhasebeci):** alan formu, aritmetik+KDV doğrulama, **I7 mükerrer** (sert engel), onay → fatura + dengeli yevmiye fişi.
7. **Defter:** hesap planı (yer tutucu), append-only fiş/satır, fiş no (kesintisiz), dönem kilidi, **mizan** ve **KDV alış defteri** raporları, CSV dışa aktarım, ters kayıt çekirdeği.
8. **Belge talebi (basit):** muhasebeci açar → müşteri görür → belge yükler → durum.
9. **Denetim izi:** firma başına hash zinciri + doğrulama.

## 3. Algoritmalar (girdi → çıktı → başarısızlık)
**A. Tablo okuma (CSV/XLSX):** dosya (≤5 MB, ≤20.000 satır) → satır nesneleri + başlıklar. Hata: boyut/biçim/boş/şifreli dosya → reddet, kayıt yok. CSV: BOM sil, ayraç (`,` `;` `\t`) tespit, tırnak. XLSX: ilk sayfa, formül hücresi → hesaplanmış değer yoksa hata, bilimsel gösterim/baştaki sıfır kaybı için metin biçimi korunur (hücre metin ise olduğu gibi).
**B. Başlık eşleme:** başlık normalize (küçük harf, aksan/boşluk/nokta temizle) → eş anlamlı sözlük (tr/sq/en). Zorunlu alan eşleşmezse **ilerleme**; belirsiz (iki sütun aynı alana) → reddet, kullanıcı elle eşler.
**C. Firma içe aktarma:** satır doğrula (ünvan boş değil; kimlik no biçimi: 6–15 alfasayısal; tekrar: dosya içi ve veritabanı, normalize ünvan+no) → **dry-run raporu** (yeni/atlanacak/hatalı) → kullanıcı onayı → tek transaction (hata = tamamı geri) → parti kimliği → geri alma (parti içi firmalar hareketsizse; hareket varsa reddet).
**D. Mizan içe aktarma:** satır: hesap kodu, ad, borç, alacak (veya net bakiye + yön). Para ayrıştırma katı (§4). Kurallar: her satırda borç/alacak ikisi birden >0 değil (uyarı → net'e çevir istenir), negatif yok, hesap kodu biçimi, tekrar kodu birleştirilmez (hata). **Σborç = Σalacak değilse tamamı reddedilir**; kullanıcı kontrol toplamı verdiyse eşleşmeli. Başarıda: eksik hesaplar "içe aktarılan" olarak açılır, **tek açılış fişi** (tarih = kesim tarihi, dönem açık olmalı). Hata: kısmi yazma yok.
**E. Belge yükleme:** ham gövde (jpeg/png/pdf, ≤10 MB, sihirli bayt doğrulama) → SHA-256 → aynı firmada aynı hash varsa **engelle + mevcut belgeye bağla** → diske şifresiz demo depolama (V2: şifreli nesne deposu) → `documents` (değişmez) + `document_events(YUKLENDI)`. Hata: disk/DB hatası → dosya silinir, kayıt yok, kullanıcıya yeniden dene.
**F. Onay (fatura+fiş):** girdi: satıcı, satıcı no, fatura no, tarih, kalemler(net, oran), KDV(beyan), toplam, gider hesabı. Sıra: (1) belge firmaya ait ve INCELEMEDE; (2) tarih geçerli ve dönem açık; (3) oran tablosu; (4) Σnet+KDV=toplam (cent) ve hesaplanan KDV ile beyan farkı ≤ tolerans, aksi onay engellenir veya "gerekçeli geçiş"; (5) **I7 anahtar** mevcutsa engelle; (6) **tek transaction**: fatura + dengeli fiş (Dr gider, Dr KDV indirilebilir, Cr satıcılar) + fiş no + denetim olayı + belge durum olayı. Hata: herhangi biri → tamamı geri.
**G. Davet kodu:** üret (CSPRNG, 10 karakter Crockford base32, yalnız hash saklanır, 7 gün) → müşteri girer → oran sınırı (IP+kod öneki başına 5 başarısız/15 dk, ardından kilit) → başarıda **cihaz oturumu** (rastgele 256 bit, hash'li saklanır, 30 gün) ve kod `KULLANILDI`. Yeni cihaz için yeni davet. İptal edilebilir.
**H. Hash zinciri:** olay = {firma, sıra, tür, yük(JSON kanonik), önceki hash}; hash = SHA-256. Doğrulama sıra boyunca; kopukluk = alarm.

## 3B. OCR (eklendi: Demo V1.1) — Tesseract, yerel
**Karar:** Azure uç noktası (502) kullanılamıyor → `TesseractExtractor` (yerel, ücretsiz, veri dışarı çıkmaz). `Extractor` arayüzü aynı; V2'de Azure/LLM eklenir, çift motorla çapraz kontrol.
**I. Çıkarım (muhasebeci "OCR çalıştır" der):** belge (firma kontrolü, hash doğrulamalı okuma) → görüntü ise geçici dosya (0600, ayrı dizin) → `tesseract -l eng+sqi+tur --psm 6 tsv` (execFile, kabuk yok, 45 sn zaman aşımı, aynı anda 1 iş) → kelime+güven → satırlara birleştir → alan ayrıştırıcı (fatura no, tarih, NUI/NIPT, ara toplam, KDV, genel toplam, satıcı = ilk anlamlı satır) → her alan {değer, güven, kaynak satır} → `extractions` tablosuna (değişmez; aynı motor+sürüm tekrar çalışırsa kayıtlı sonuç döner) → arayüz formu **öneri olarak** doldurur, insan onayı şart (I9).
Başarısızlık: motor yok/çöktü/zaman aşımı/boş metin/PDF → "elle giriş" (belge durumu değişmez, hata yutulmaz, kullanıcıya nedeni gösterilir). Alan bulunamazsa boş bırakılır (tahmin uydurulmaz).
**Güvenlik ağı:** Σ tutarlılık (ara+KDV=toplam) sağlanırsa güven artar, sağlanmazsa alan "şüpheli" işaretlenir; tutarlar ayrıca `parseMoney` katı kuralından geçer (belirsiz → boş + uyarı). Önerilen değer hiçbir zaman otomatik onaylanmaz.
| Hata | Önlem | Test |
|---|---|---|
| Tesseract kurulu değil / çöker / takılır | `ENOENT`/zaman aşımı → `OCR_UNAVAILABLE`, elle giriş sürer | sahte komut yolu testi |
| Okuma hatası (0↔O, 1↔l, , ↔ .) | Rakam alanlarında karakter düzeltme + katı para ayrıştırma + toplam çapraz kontrol | ayrıştırıcı birim testleri |
| Yanlış alan (tarih = fatura no) | Anahtar kelime + biçim doğrulama; geçersiz tarih reddi | ayrıştırıcı testleri |
| Düşük kalite/boş görüntü | Boş metin → "okunamadı, daha net foto iste" | boş görüntü testi |
| Komut enjeksiyonu / yol | `execFile` argüman dizisi, yol bizim ürettiğimiz | kod incelemesi + test |
| CPU/DoS (çok çalıştırma) | Tek seferde 1 iş (kuyruk), zaman aşımı, yalnız oturum açmış muhasebeci | eşzamanlılık testi |
| Çapraz firma | `company_id` kontrolü | tenant testi |
| Geçici dosya sızıntısı | `finally` ile silme, 0600 | test: dizin boş |
| PDF | `pdftoppm` ile yalnız 1. sayfa → PNG → OCR; araç yoksa `OCR_UNAVAILABLE` (çok sayfalı PDF = V2) | elle (araç ortamda) |
| OCR sonucuna körü körüne güven | Yalnız öneri; onay formu aynı kontrollerden geçer | e2e |

## 3C. Fatura onayı eklemeleri (V1.2; liste incelemesi K1/K2)
**J. KDV indirilebilirliği:** girdi `vatTreatment` ∈ {`suspect` (varsayılan), `deductible`}. Alan eksik/geçersizse `suspect`. `deductible` → KDV Dr 1810 (indirilebilir); `suspect` → KDV Dr 1820 (şüpheli havuz, indirime alınmaz). Fiş her iki durumda dengeli. KDV defteri iki toplamı ayrı gösterir. Karar fatura kaydında saklanır (değişmez); sonradan değişim = ters kayıt + yeni fatura (V2 arayüzü). Başarısızlık: geçersiz değer → 422, kayıt yok. Hesap 1820 eski planlarda yoksa onay sırasında aynı transaction içinde açılır.
**K. İçerik mükerrer (numaralı fatura):** sert anahtar (satıcı+no) çarpmazsa, aynı firmada aynı satıcı+tarih+toplam kayıt var mı bakılır → `SIMILAR_INVOICE`: bilinçli onay (`acknowledgePossibleDuplicate`) yoksa **hata**, varsa uyarı + gerekçe damgası. Amaç: OCR numarayı yanlış okuyunca sert anahtarın atlanması.
| Hata | Önlem | Test |
|---|---|---|
| Şüpheli KDV yanlışlıkla indirime girer | Varsayılan `suspect`; indirim yalnız açık seçimle | varsayılan → 1820; açık seçim → 1810 |
| Geçersiz `vatTreatment` | Whitelist, aksi `suspect` | hatalı değer testi |
| Plan'da 1820 yok | Onayda `INSERT OR IGNORE` (tx içinde) | eski plan testi |
| OCR numara hatası → mükerrer kaçar | SIMILAR_INVOICE onay şartı | numara farklı, aynı tutar/tarih/satıcı |
| Farklı gerçek fatura (aynı gün aynı tutar) | Engel değil, bilinçli onayla geçer | onayla kayıt |
| KDV defteri indirilebilir/şüpheli karışır | Ayrı toplam sütunları | rapor testi |

## 3D. Arayüz ilkeleri (V1.3, ui-ux-pro-max)
Açık tema (gün boyu masa başı kullanım), lacivert başlık + yeşil vurgu, yoğun/tabular tablolar (sayılar sağa, `tabular-nums`), durum rozetleri (renk + nokta + metin; yalnız renge güvenilmez), görünür klavye odağı (WCAG 2.4.7), "içeriğe geç" bağlantısı, hata `role=alert`, etiket↔alan otomatik bağlama (`autoLabels`; yedek: placeholder=aria-label), dokunma hedefi ≥44 px (telefon 48–64), SVG ikon (emoji yok), `prefers-reduced-motion`, güvenli alan (`safe-area`). CSP korunur: inline stil/innerHTML yok, sistem yazı tipi (harici font yok → veri sızıntısı ve CSP yok).
| Hata | Önlem | Test |
|---|---|---|
| Arayüz CSP ihlali | Stil yalnız CSS dosyası / CSSOM | tarayıcı konsol hatası = 0 |
| Etiketsiz alan | autoLabels + aria-label | otomatik kontrol (etiketsiz alan 0) |
| Geniş tablo taşar | `.tablewrap` kaydırma | görsel kontrol |

## 3E. Belge arşivi ve ibraz (V1.4)
**Amaç:** Onaylanan her faturanın orijinal belgesi değişmez saklanır; vergi idaresi/müşteri/denetçi istediğinde faturalar aranıp **orijinal dosya** ve **ibraz paketi** olarak sunulur.
**L. Arşiv araması:** girdi (firma, tarih aralığı, serbest metin [satıcı/no/NUI], tutar aralığı, sayfa) → onaylı faturalar + belge bilgisi (var/yok, tür, SHA-256) → liste. Başarısızlık: geçersiz tarih/aralık → 400; sonuç yok → boş liste (hata değil). Sınır: ≤200 satır/sayfa.
**M. Fatura belgesini açma:** (firma, fatura) → belge kaydı → dosya okunur → **SHA-256 yeniden hesaplanıp kayıtla karşılaştırılır** → gönderilir + denetim kaydı `DOCUMENT_VIEWED` (kim, ne zaman). Belge yoksa (elle girilmiş) 404 "belge eklenmemiş"; hash uyuşmazsa 500 `INTEGRITY` (bozuk dosya asla ibraz edilmez, alarm).
**N. İbraz paketi (ZIP):** (firma, dönem/tarih aralığı) → her fatura için orijinal dosya okunur+hash doğrulanır → `belgeler/<tarih>_<satıcı>_<no>_<belgeId>.<uzantı>` + `index.csv` (fatura, tutar, KDV, belge no, SHA-256, durum) + `MANIFEST.sha256` + varsa `EKSIK.txt` → ZIP (sıkıştırmasız, bağımlılıksız yazıcı, CRC32) → denetim kaydı `PACKAGE_EXPORTED` (sayılar, aralık). Başarısızlık: bir belge yok/bozuk → pakete **konmaz**, `index.csv` ve `EKSIK.txt`'de açıkça "EKSİK/BOZUK" yazar, yanıt başlığı `X-Package-Complete: false`; sessizce eksik paket verilmez. Hiç fatura yoksa 404.
**Saklama:** belge ve fatura kayıtları silinemez (tetikleyici); saklama süresi doğrulanana kadar silme politikası yok (Ç4).
| Hata | Önlem | Test |
|---|---|---|
| Başka firmanın faturası/belgesi görülür | Her sorguda `company_id` | tenant testi |
| Bozuk/değiştirilmiş dosya ibraz edilir | Okumada hash doğrulama; pakette dışlama + EKSIK raporu | dosyayı bozma testi |
| Dosya diskten kaybolmuş | 404/EKSİK işareti, paket eksik bayrağı | dosya silme testi |
| Elle girilmiş (belgesiz) fatura | "belge yok" açıkça; pakette satır var, dosya yok | belgesiz fatura testi |
| Dosya adında zararlı karakter / yol geçişi | Ad ASCII'ye indirgenir, yol bileşeni yok; zip-slip imkânsız | zararlı ünvan testi |
| CSV formül enjeksiyonu (`=cmd`) | `csvCell` | index.csv testi |
| Büyük paket belleği şişirir | Üst sınır (≤500 fatura, ≤200 MB), aşarsa 413 "aralığı daralt" | sınır testi |
| Görüntüleme/ihraç izsiz kalır | Denetim zincirine yazılır | denetim testi |
| Geçersiz ZIP | CRC32 + merkezi dizin; testte `unzip -t`/okuyucu ile doğrulama | zip doğrulama testi |

## 3F. Dağıtım (V1.5)
**Algoritma:** depo → `docker build` (Node 22 + tesseract + poppler, `npm ci --omit=dev`) → konteyner `HOST=0.0.0.0 PORT DATA_DIR=/data` → ilk açılışta kullanıcı `DEMO_PASSWORD` ile oluşur → `/` 200 → giriş. Başarısızlık: `NODE_ENV=production` ve parola yoksa süreç **başlamaz** (güvenli taraf).
| Hata | Önlem | Test |
|---|---|---|
| Parola günlüğe sızar | Ortam değişkeninden gelen parola yazdırılmaz; rastgele parola yalnız production dışında | elle (günlük kontrolü) |
| Production'da zayıf/boş parola | Zorunlu env; createUser uzunluk kuralı | başlatma denemesi |
| Disk kalıcı değil → veri kaybı | Birim (/data) belgelenir; ücretsiz planda uyarı | belge |
| devDependency gerekir | Üretim kopyasında `npm ci --omit=dev` ile başlatma doğrulandı | elle (yapıldı: `/`,`/m`,giriş 200) |
| Netlify seçimi | Uygun değil (kalıcı disk/Tesseract/uzun süreç); README'de açık | belge |
| İmaj derlenemiyor (bu ortamda docker yok) | Üretim kopyası simülasyonu; ilk gerçek derleme barındırıcıda | **doğrulanmadı: docker build** |

## 3G. Tohum veri (V1.6)
**Algoritma:** `DEMO_SEED=1` ve **ilk kurulum** (kullanıcı yeni oluşturuldu) → firma yoksa: (1) `musteriler.csv` içe aktar → (2) Pëllumbi için `mizan.csv` açılış → (3) davet+cihaz oturumu → (4) `fatura-ornek.png` yükle ve onayla → (5) `fatura-ornek-2.jpg` (yeni fatura) ve `fatura-ornek-bulanik.jpg` (ilk faturanın bulanık kopyası → mükerrer engeli) yükle, **onaylama** (canlı OCR için) → (6) oturumu iptal et → (7) bir belge talebi. Her adım ayrı try/catch; hata uyarıya yazılır, kalan adımlar sürer; tamamen başarısızsa sunucu yine başlar (boş demo).
| Hata | Önlem | Test |
|---|---|---|
| Her açılışta tekrar yüklenir / gerçek veri ezilir | Yalnız ilk kurulumda; firma varsa atlanır | idempotent testi |
| Tohum cihaz oturumu açık kalır (gizli kimlik) | Yüklemeden sonra iptal | açık oturum = 0 testi |
| Sistem saati 12.12.2026'dan önce | Fatura tarihi bugüne çekilir (gelecek tarih engeli) | elle |
| Örnek dosya yok/bozuk | server.ts yakalar, uyarı, boş demo | hata fırlatma testi |
| Tohum defteri dengesiz | Normal servisler (açılış Σborç=Σalacak, fiş dengesi) | mizan dengeli + reconcile testi |
| Gerçek veri sanılır | Tüm veri sahte; başlıkta "DEMO — gerçek veri girmeyin" | görsel |

## 4. Sayısal kurallar
- Para = **tamsayı cent** (`Number.isSafeInteger`), float yasak. Ayrıştırma: `auto` biçimde belirsizlik (`1,234`) **reddedilir**; kullanıcı `eu` (1.234,56) veya `us` (1,234.56) seçer. Negatif yalnız mizan **net** modunda.
- KDV: oran tablosu (tarih aralıklı; **[DOĞRULA]**: 0/8/18 yer tutucu). Hesap: satır net × oran, **yarı-yukarı yuvarlama, satır düzeyinde** (kural ülke paketi sürümüyle değişebilir; K0'da uzmanla sabitlenir). **Faturada yazan KDV esastır**; fark toleransı = kalem sayısı cent.
- Tarih: `YYYY-MM-DD` takvim tarihi (saat dilimi yok). Dönem = `YYYY-MM`.
- Fatura no normalizasyonu: büyük harf, alfasayısal dışı sil, tamamen rakamsa baştaki sıfırlar sil.

## 5. Hata kataloğu (demo kapsamı) ve test eşlemesi
| Hata | Önlem | Test |
|---|---|---|
| Para ayrıştırma belirsiz/yanlış (1.234,56 / 1,234.56 / 1,234) | Katı ayrıştırıcı, belirsizse hata | `money.test` tablo + rastgele gidiş-dönüş |
| Float yuvarlama | Tamsayı cent, güvenli tamsayı denetimi | Rastgele KDV testi: Σ kalem = toplam |
| Dengesiz fiş | Servis + DB tetikleyici (satır toplamı) | `ledger.test` rastgele; doğrudan SQL denemesi |
| Kayıt değiştirme/silme | SQLite tetikleyicileri (fiş, satır, denetim) | UPDATE/DELETE → hata |
| Kilitli döneme yazma | Dönem kilidi kontrolü | `ledger.test` |
| Fiş no boşluğu/tekrarı | Sayaç tablosu, transaction içinde atama | Hata→geri alma testi: numara tüketilmez |
| Mükerrer fatura | Sert anahtar benzersiz indeks (kısmi), servis kontrolü | Aynı fatura iki kez / farklı yazım / numarasız |
| Mükerrer dosya | SHA-256 | Aynı dosya iki kez |
| Çapraz firma erişimi | Her sorguda `company_id`; servis imzası firma ister | Tenant sızıntı testleri |
| Davet kodu kaba kuvvet/yeniden kullanım | Hash saklama, oran sınırı, tek kullanım, süre | `auth.test` |
| Zararlı/yanlış dosya | Boyut, sihirli bayt, içerik tipi | Upload testleri |
| İçe aktarma bozuk veri (Kiril/ë, baştaki sıfır, BOM, `;`) | Kodlama/ayraç tespiti, metin hücre | `import.test` örnek dosyalar |
| Yarım içe aktarma | Tek transaction, dry-run | Ortada hata → hiçbir şey yazılmaz |
| Hash zinciri bozulması | Doğrulama fonksiyonu | Zinciri elle bozma testi |
| XSS / enjeksiyon | Parametreli SQL; arayüzde `textContent`; CSP | Güvenlik testi: `<script>` ünvan |
| Büyük girdi/DoS | Gövde sınırı, satır sınırı, zaman aşımı | Sınır testleri |
| Sırların kodda olması | `.env`, repoda yok; `.gitignore` | Secret taraması (grep) |

## 6. Demo'da kapsam dışı (V2_NOTLAR'a işlenir)
OCR doğruluk ölçümü, çift motor/Azure/LLM, PDF OCR, mobil yerel uygulama/çevrimdışı kuyruk, PostgreSQL+RLS, şifreli depo, push bildirim, ATK dosya/gönderim, KDV beyanı, ters kayıt arayüzü, kur/yabancı para, kısmi indirim/özel KDV, bordro, banka mutabakatı, çok dilli arayüz (sq/sr), MFA, yedek/DR, saklama politikası motoru, crypto-shredding (I16).
