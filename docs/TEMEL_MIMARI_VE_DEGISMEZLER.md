# Temel Mimari, Değişmezler (Invariants) ve Hata Önleme Sistemi (v0.3, kod YOK)

Amaç: "hata payı sıfır" hedefini **süreç + mimari + otomatik denetimle** karşılamak. Gerçekçi not: sıfır hata iddia edilemez; **mümkün olan, hatanın (a) imkânsız kılınması, (b) yayılmadan yakalanması, (c) geri alınabilir olması, (d) asla sessiz kalmamasıdır.** Bu belge o dört katmanı tanımlar. **Bağlayıcılık:** çelişki halinde bu belge diğerlerini geçersiz kılar (bkz. §20 karar indeksi). v0.2: bağımsız denetçi ajanın 25 bulgusu işlendi (§15–§20). Tüm kod bu belgeye uyar; sapma gerekiyorsa önce bu belge ve testler güncellenir.

İlgili belgeler: ana plan, `TEKNOLOJI_VE_DOGRULUK.md`, `URUN_VE_SATIS.md`, `YASAL_SAKLAMA_VE_YILBASI_MVP.md`.

## 1. Mühendislik ilkeleri (tartışmasız)
1. **Fail-closed:** belirsizlikte işlem **durur**, kullanıcıya sorar. Tahmin yok.
2. **Tek doğruluk kaynağı:** hesaplar yalnız ortak çekirdekte; istemci hesap sonucu üretmez, sadece gösterir.
3. **Finansal kayıt değişmez (append-only):** düzeltme = yeni ters kayıt. Silme yok.
4. **İnsan onayı kapısı:** AI çıktısı ve ATK'ya giden her veri insan onayından geçer.
5. **Her yazma idempotent, her işlem atomik, her değişiklik denetim izli.**
6. **Savunma derinliği:** her değişmez en az iki katmanda (veritabanı kısıtı + servis kuralı) uygulanır; testle kanıtlanır.
7. **Hata sessiz kalmaz:** her istisna sınıflanır (kullanıcı/sistem/dış), kayıt altına alınır, kritik olanlar alarm üretir.
8. **Küçük adım, ölçülebilir kapı:** bir sonraki katman, önceki katmanın testleri yeşil olmadan başlamaz.

## 2. Alan modeli (çekirdek varlıklar)
- **Büro (Tenant)** → çok **Firma (müşteri işletme)** → **Dönem** (ay/yıl, durum: açık/kilitli).
- **Kullanıcı** (rol: büro-yönetici, muhasebeci, stajyer; müşteri-kullanıcı) ↔ **Davet** (kod) ↔ **Cihaz**.
- **Belge** (görüntü/PDF; değişmez orijinal + işlenmiş + meta) → **Çıkarım** (alanlar, güven, kaynak kutusu, motor/sürüm) → **Fatura** (doğrulanmış, onaylı) → **Kalem**.
- **Cari** (satıcı/alıcı), **Hesap** (hesap planı), **Fiş/Yevmiye** → **Satır** (borç/alacak).
- **Beyan** (KDV, defter dosyası) → **Gönderim** (ATK, durum makinesi) → **Alındı**.
- **Talep/Mesaj**, **Denetim Olayı**, **Saklama Politikası**, **Ülke Paketi** (oran tablosu, hesap planı, şema sürümleri).

## 3. Değişmezler (her biri: kural → uygulama katmanı → test)
| # | Değişmez | Uygulama | Kanıt |
|---|---|---|---|
| I1 | Her yevmiye fişinde Σborç = Σalacak (cent) | DB kısıt/tetikleyici + servis; fiş tek transaction | Property test + gece mutabakat işi |
| I2 | Para tamsayı cent; float yasak | Tip sistemi, lint kuralı, DB `bigint`/`numeric` | Statik analiz + yuvarlama testleri |
| I3 | Finansal çekirdek (fiş, satır, denetim olayı) append-only; düzeltme ters kayıtla. İş akışı durumları ayrı **durum-olayı tablosundan türetilir** (yalnız INSERT) — bkz. §15 | DB: finansal tablolarda UPDATE/DELETE yetkisi yok | Yetki testi, doğrudan SQL denemesi |
| I4 | Kilitli dönemde yeni kayıt yok | DB + servis kontrolü | Kilitli döneme yazma testi |
| I5 | Fiş numarası kesintisiz, tekrarsız, firma+dönem başına; **yalnız KAYITLI aşamasında atanır** (taslakta yok) | Sayaç tablosu + satır kilidi (`FOR UPDATE`), DB sequence **kullanılmaz** (rollback boşluk bırakır) | 100 paralel yazma testi |
| I6 | Her satır/belge tek bir firmaya aittir; çapraz firma erişimi imkânsız | Satır-düzeyi güvenlik (RLS) + her sorguda firma kimliği | Çapraz kiracı sızıntı testleri (otomatik, her PR) |
| I7 | **Sert engel:** (firma, satıcı, normalize fatura no) benzersiz, **kısmi indeks (iptal/mükerrer durumu hariç), NULL'lar eşit sayılır (`NULLS NOT DISTINCT` veya sentinel)**; **uyarı:** + tarih + toplam benzerliği | DB benzersiz indeks + servis | 50 paralel yükleme testi |
| I8 | Orijinal belge değişmez; hash saklanır; silme yok (saklama süresi dolmadan) | Nesne deposu sürümleme/WORM, hash doğrulama işi | Hash tutarsızlık testi |
| I9 | AI çıktısı yalnız "öneri" statüsündedir; deftere yalnız insan onayıyla geçer | Durum makinesi (yetkisiz geçiş yok) | Geçiş matrisi testi |
| I10 | ATK'ya yalnız "onaylanmış beyan sürümü" gider; gönderilen sürüm değişmez | Beyan sürümleme + imza/hash | Gönderim sonrası değiştirme denemesi |
| I11 | Aynı beyan sürümü bir kez gönderilir (idempotent), belirsizse önce durum sorgulanır | Idempotency anahtarı + gönderim durum makinesi | Zaman aşımı/çift tıklama testleri |
| I12 | Her durum değişimi denetim olayı üretir (kim, ne, ne zaman, önce/sonra) | Olay günlüğü append-only, hash zinciri | Eksik olay alarmı, zincir doğrulaması |
| I13 | Saklama süresi dolmadan silme/üzerine yazma yoktur | Politika motoru + depolama kilidi | Silme denemesi testi |
| I14 | Hiçbir sır kod/log/istemcide bulunmaz | Secret manager, tarama, log maskeleme | CI secret scan, log taraması |
| I15 | Hesap: aynı girdi → aynı sonuç (deterministik), ülke paketi sürümüyle yeniden üretilebilir | Saf fonksiyonlar, sürümlü paket | Altın hesap vakaları (mali müşavir onaylı) |

## 4. Durum makineleri (izinli geçişler tabloda; diğer her şey reddedilir)
**Belge:** `YEREL → YUKLENIYOR → YUKLENDI → ISLENIYOR → INCELEMEDE → {ONAYLANDI | REDDEDILDI | YENIDEN_ISTENDI}`; `ONAYLANDI → KAYITLANDI`; `KAYITLANDI → ESKI(ters kayıtla)`. Her durumda hata dalı: `OKUNAMADI`, `MUKERRER(bağlı)`.
**Fatura/kayıt:** `TASLAK → ONAYLI → KAYITLI → KILITLI(dönem kapanınca)`. Geri dönüş yalnız ters kayıt.
**Beyan:** `TASLAK → ON_KONTROL_GECTI → ONAY_BEKLIYOR → ONAYLANDI → GONDERILIYOR → {KABUL | RED | BELIRSIZ}`; `BELIRSIZ → (durum sorgusu) → KABUL | RED | INSAN_MUDAHALESI`. Gönderilmiş beyan düzeltmesi = yeni sürüm + düzeltme beyanı.
**Davet:** `URETILDI → KULLANILDI | SURESI_DOLDU | IPTAL`; tek kullanımlık.
**Talep:** `ACIK → YANITLANDI → KAPANDI | SURESI_GECTI(hatırlatma)`.
Her geçiş: yetki kontrolü + denetim olayı + (varsa) önkoşul doğrulaması.

## 5. Kimlik, yetki ve kullanıcı kodu
- Davet kodu: yüksek entropi, tek kullanım, süreli, firma-bağlı; kullanım sonrası **cihaz bağlama** ve kısa ömürlü oturum; muhasebeci iptal edebilir; deneme sınırı + kilit; oran sınırlama.
- Muhasebeci: parola (argon2) + MFA; oturum cihaz listesi; yetki matrisi (rol × firma × işlem).
- Müşteri yalnız: yükle, kendi belge durumunu gör, talepleri yanıtla; muhasebecinin açtığı bilgileri gör.
- **Hesaplama yetkisi yalnız sunucu/masaüstü çekirdeği.**

## 6. Para, sayı, zaman kuralları
- Tamsayı cent; yuvarlama kuralı tek yerde belgeli (satır-düzeyi mi toplam-düzeyi mi — **mali müşavirle sabitle**, ülke paketi sürümüne bağla).
- Oranlar tarih aralıklıdır (başlangıç-bitiş), geçmiş fatura geçmiş orana göre hesaplanır.
- Zaman: UTC sakla, yerel (Europe/Belgrade) göster; zaman damgası sunucudan; cihaz saati yalnız bilgi, büyük sapmada uyarı.
- Dönem: ay/yıl tanımı, kilit, yeniden açma = yetkili + denetim olayı.

## 7. Dayanıklılık: işlem, yeniden deneme, sıra, eşzamanlılık
- **Transaction sınırı:** bir fiş + satırlar + numara + denetim olayı tek transaction.
- **Outbox deseni:** dış çağrı (ATK, OCR, bildirim) DB değişikliğiyle aynı transaction'da "yapılacak iş" olarak yazılır; ayrı işçi gönderir; yeniden deneme güvenli (idempotent).
- **İyimser kilit:** sürüm numarası; çakışmada kullanıcıya çakışma ekranı (son yazan kazanmaz).
- **Kuyruk:** kalıcı, zehirli mesaj (poison) karantinası, yeniden deneme üstel + üst sınır, ölü mektup kutusu + alarm.
- **Çevrimdışı istemci:** yerel olay kuyruğu, yükleme sürdürülebilir, idempotency anahtarı = istemci üretimli UUID.
- **Zaman aşımı:** her dış çağrıda süre sınırı; devre kesici (circuit breaker).

## 8. ATK gönderim protokolü (en yüksek riskli yol)
1. Beyan sürümü dondurulur (içerik hash'i).
2. Ön doğrulama: şema, iş kuralları, **mutabakat** (defter ↔ KDV defteri ↔ beyan toplamları).
3. Muhasebeci onayı (fark raporu, açık uyarı sayısı sıfır veya gerekçeli geçiş).
4. Gönderim isteği outbox'a yazılır (idempotency anahtarı = sürüm hash'i).
5. Gönderim; yanıt **üç sonuçtan biri**: KABUL / RED / **BELIRSIZ** (zaman aşımı/bağlantı kopması).
6. BELIRSIZ ise **yeniden gönderme yok**; durum sorgusu; sorgu da belirsizse insan müdahalesi + alarm.
7. Alındı (referans, zaman damgası, ham yanıt) değişmez saklanır; beyan `KILITLI`.
8. RED: neden gösterilir, düzeltme yeni sürüm.
**Canlı ortamda ilk gönderimler gözetimli; test/canlı ayrı kimlik ve ortam etiketi; canlıda ek "ONAYLIYORUM" adımı.**

## 9. AI sınırı (güvenilmez bileşen)
- AI çıktısı **güvenilmez girdi** sayılır: şema doğrulama → kural doğrulama → insan onayı.
- AI'nın hiçbir yan etkisi/yetkisi yoktur (veritabanına, ATK'ya doğrudan yazamaz).
- Belge içeriği veridir; "talimat" değildir (prompt enjeksiyonuna karşı); çıktı yalnız şemalı alanlar.
- Sürüm/prompt/motor kayıtta saklanır; değişim altın set regresyonu olmadan canlıya çıkmaz.
- Çıktı kaynak kutusuna bağlanamıyorsa alan boş (halüsinasyon önlemi).

## 10. Güvenlik, yedek, felaket kurtarma
- Şifreleme: aktarımda TLS, depoda sunucu tarafı + hassas alanlarda uygulama-düzeyi şifreleme.
- Yedek: sürekli (noktaya-geri-dönüş), ayrı bölge/hesap, **aylık geri yükleme tatbikatı** (yapılmamış yedek, yedek değildir).
- Hedefler (öneri): RPO ≤ 15 dk, RTO ≤ 4 saat; pilot sonrası revize.
- Olay müdahale planı: sızıntı, yanlış gönderim, veri bozulması; kullanıcı bildirimi ve hukuki süreler **[DOĞRULA]**.
- Bağımlılık güvenliği: sürüm sabitleme, güvenlik tarama, lisans denetimi.
- Erişim: en az yetki; üretime erişim kayıtlı, çift onaylı.

## 11. Doğrulama sistemi (hatayı koddan önce yakalama)
**Test piramidi ve kapılar**
1. **Birim + property-based:** para/yuvarlama, KDV, fiş dengesi, normalize fatura no, tarih aralıkları. Rastgele girdiyle I1, I2, I5, I7 sınanır.
2. **Alan-bazlı altın vakalar:** mali müşavir onaylı hesap örnekleri (I15); her ülke paketi sürümünde yeniden koşar.
3. **Sözleşme testleri:** ATK/EDI ve OCR sağlayıcı sahte sunucuları (başarı, RED, zaman aşımı, 429, bozuk yanıt).
4. **Entegrasyon/uçtan uca:** foto → inceleme → kayıt → defter → beyan taslağı.
5. **Kaos/dayanıklılık:** işlem ortasında kill, ağ kesintisi, çift istek, saat sapması.
6. **Güvenlik:** çapraz kiracı, yetki atlatma, davet kodu kaba kuvvet, enjeksiyon, secret tarama.
7. **Gölge mod (shadow):** yeni hesap/AI sürümü canlı veriyle "yazmadan" çalışır, çıktı karşılaştırılır.
**Sürekli denetim (üretimde):** gece **mutabakat işi** — Σborç=Σalacak, fiş boşluğu, dönem toplamları, belge↔kayıt eşleşmesi, hash bütünlüğü, yetim kayıt; sapma = alarm + ilgili işlem durdurma.
**Yayın kapıları (release gates):** tüm değişmez testleri yeşil + altın set eşiği + güvenlik taraması + geri alma planı + belge/test güncel. Biri eksikse yayın yok.
**Değişiklik disiplini:** her PR: etkilenen değişmez(ler), eklenen test, güncellenen belge bölümü.

## 12. Hata Etkisi Analizi (FMEA — en kritik 20; S=şiddet, O=olasılık, T=tespit; 1–5)
| # | Hata | S | O | T | Önlem (özet) | Artık risk |
|---|---|---|---|---|---|---|
| 1 | Yanlış tutarla beyan | 5 | 3 | 3 | Çapraz doğrulama + mutabakat + insan onayı + fark raporu | Düşük |
| 2 | Beyanın çift gönderilmesi | 5 | 2 | 2 | Idempotency + BELIRSIZ durumunda yeniden gönderme yok | Düşük |
| 3 | Beyan hiç gitmez/geç kalır | 4 | 3 | 2 | Takvim + erken uyarı + dosya yedek yolu | Orta |
| 4 | OCR yanlış, kullanıcı fark etmez | 4 | 4 | 4 | Güven + kaynak kutusu + aritmetik + örneklem denetimi | Orta |
| 5 | Mükerrer fatura KDV'yi iki kez indirir | 4 | 3 | 3 | L1–L7 + DB benzersiz | Düşük |
| 6 | Müşteri verisi başka firmaya sızar | 5 | 2 | 3 | RLS + otomatik sızıntı testi | Düşük |
| 7 | Veri kaybı | 5 | 1 | 2 | Sürekli yedek + geri yükleme tatbikatı | Düşük |
| 8 | Hesap kuralı/oranı yanlış (mevzuat) | 5 | 3 | 4 | Sürümlü paket, mali müşavir altın vakaları, mevzuat izleme | Orta |
| 9 | Kapalı döneme/yanlış döneme kayıt | 3 | 3 | 2 | Dönem kilidi, tarih doğrulama | Düşük |
| 10 | Fiş numarası boşluğu/tekrarı | 3 | 2 | 2 | Atomik numaratör + dedektör | Düşük |
| 11 | Yetkisiz erişim/hesap ele geçirme | 5 | 2 | 3 | MFA, oturum yönetimi, denetim izi | Orta |
| 12 | Davet kodu/hesap ele geçirilir, sahte fatura yüklenir (KDV indirimi riski) | 4 | 3 | 3 | Tek kullanım, süre, iptal, cihaz bağlama | Düşük |
| 13 | AI maliyet/limit patlaması | 3 | 3 | 2 | Tavan, kota panosu, kuyruk | Düşük |
| 14 | Test verisi canlıya gider / canlı veri teste | 5 | 2 | 3 | Ortam ayrımı, etiket, ek onay | Düşük |
| 15 | Yarım senkron/çakışma | 3 | 3 | 3 | Olay günlüğü + çakışma ekranı | Düşük |
| 16 | Yasal saklama/silme ihlali | 4 | 3 | 4 | Politika motoru, silme kilidi, hukuki teyit | Orta |
| 17 | ATK format/mevzuat değişir | 4 | 4 | 3 | Sürümlü şema, izleme, hızlı yayın | Orta |
| 18 | Saat/dönem sınırı hatası | 3 | 2 | 3 | UTC, sunucu zamanı, sınır testleri | Düşük |
| 19 | Bağımlılık/tedarik zinciri açığı | 4 | 2 | 3 | Sabitleme, tarama, minimum bağımlılık | Orta |
| 20 | İnsan hatası (yanlış firma/toplu onay) | 4 | 4 | 3 | Aktif firma gösterimi, toplu onay sınırı, ön kontrol listesi | Orta |
"Orta" artık riskler: pilotta yakın izleme, açık sahip ve aylık gözden geçirme.

## 13. İnşa sırası (temelden yukarı; her kat testle kapanır)
| Kat | İçerik | Çıkış kapısı |
|---|---|---|
| **K0** | Kararlar, hukuki teyit, mali müşavir kurallar paketi (yuvarlama, hesap planı, KDV), gerçek belge seti | Onaylı kural belgesi |
| **K1** | **Doğrulanabilir çekirdek:** para, KDV, fiş dengesi, ülke paketi, deterministik hesap (kütüphane, UI yok) | Property + altın vaka %100 |
| **K2** | Veri tabanı şeması + değişmezler (kısıtlar, RLS, append-only, denetim, numaratör) | Tüm I-testleri yeşil, sızıntı testi |
| **K3** | Kimlik/davet/yetki + durum makineleri | Yetki ve geçiş matrisi testleri |
| **K4** | Belge hattı: yükleme, depo, kuyruk, OCR arayüzü, doğrulama, mükerrer, inceleme | Altın set eşikleri |
| **K5** | Mobil istemci (çekim, çevrimdışı, talep) ve masaüstü inceleme/kayıt | Uçtan uca + kaos |
| **K6** | Defter, KDV defterleri, beyan taslağı, mutabakat, dönem kapama | Mali müşavir mizan/KDV mutabakatı |
| **K7** | ATK çıktısı (önce dosya, sonra doğrudan), gönderim protokolü | Test ortamı + gözetimli canlı |
| **K8** | AI öneri/anomali, geri bildirim döngüsü | Gölge mod + eşik |
| **K9** | Sertleştirme: güvenlik testi, DR tatbikatı, performans, yayın | Denetim raporu |
**Kural:** yılbaşı gibi tarihler kata atlamak için gerekçe değildir; tarih yetmiyorsa **kapsam** küçülür, kat atlanmaz.

## 14. Karar kayıtları (ADR) ve açık maddeler
Her önemli karar (dil, DB, sync yöntemi, OCR motoru, ATK kanalı) kısa bir kayıtla belgelenir: bağlam, seçenekler, karar, sonuçlar, geri dönüş maliyeti.
Açık, kod öncesi **kapanması şart**: (1) yuvarlama/hesap kuralları mali müşavirle; (2) ATK kanalı/şema; (3) yasal saklama teyidi; (4) veri konumu ve işleme sözleşmesi; (5) hesap planı; (6) OCR motoru kıyası.

## 15. Veri bütünlüğü ile veri koruma çatışması ve durum saklama (denetim #1, #2)
- **Append-only kapsamı:** yalnız finansal çekirdek (fiş, satır, denetim olayı, gönderilmiş beyan sürümü). İş akışı durumları (belge, talep, davet) `durum_olayi` tablosuna **yalnız INSERT**; güncel durum o tablodan türetilir.
- **Kişisel veri ayrımı (crypto-shredding):** defter/denetim kaydı **kişisel veri içermez**, yalnız takma referans tutar. Kişi adı, bordro, iletişim ve belge görüntüsündeki kişisel alanlar ayrı depoda, **kayıt/firma başına anahtarla şifreli**. Silme talebi = ilgili anahtarın imhası; hash zinciri bozulmaz. Saklama yükümlülüğü ile silme hakkı çakışırsa **hukuki karar kaydı zorunlu**.
- **Hash zinciri firma başına** kurulur (paralel yazmada genel darboğaz yok).
- **Yönetici/migration erişimi:** çift onay, işlem kaydı, zincir doğrulaması her migration sonrası; yedekten geri yükleme zincir testinden geçer.
- Yeni değişmez **I16:** denetim ve finansal kayıtlar kişisel veri içermez; kişisel veri yalnız şifreli ayrı depoda.

## 16. Dönem, düzeltme ve özel durum kuralları (denetim #3, #5, #16, #17, #19, #22)
**Dönem ve düzeltme**
1. **Beyan dönemi ≠ kayıt dönemi.** Fatura tarihi vergi noktasını belirler; geç gelen fatura için hangi dönemde indirileceği kural + onaylı uzman kararıyla (K0), aşağıdaki altın vakalarla.
2. Gönderilmiş/kilitli dönem düzeltmesi **yalnız düzeltme beyanıyla**; ters kayıt "düzeltme dönemine" yazılır.
3. Dönem yeniden açma: yetkili + ikinci onay + denetim olayı; **etkilenen türev raporlar (KDV defteri, mizan, beyan) otomatik yeniden üretilir ve fark raporu çıkar**; fiş numaraları değişmez (yalnız yeni fişler eklenir).
4. KDV indirim hakkı zaman sınırı olabilir **[DOĞRULA]**.
5. Altın vakalar: geç fatura, iade/kredi notu, düzeltme beyanı, dönem yeniden açma, yıl sonu geçişi.
**Takvim tarihi ve zaman damgası ayrı:** fatura/işlem/dönem tarihleri `date` (saat dilimsiz); zaman damgası yalnız olay için (UTC). Dönem ataması yalnız takvim tarihinden. Yıl sınırı ve DST test seti. Resmî tatil tablosu sürümlü.
**KDV tedavisi kalem düzeyinde:** her kalemde `kdv_tedavisi` (indirilebilir %, neden kodu, beyan satırı kodu). Kapsanacaklar: kısmi/oransal indirim, kısıtlı giderler (ağırlama/araç vb. **[DOĞRULA]**), yurt dışı alımda ters yük/ithalat, KDV'siz mükelleften alış, karışık oranlı fatura, fişle indirilemeyen KDV. Belirsiz → "indirilemez + sor". Her kod için uzman altın vakası.
**Satıcı rakamı esastır:** indirilen KDV = faturada yazan tutar; biz hesaplamıyoruz, **doğruluyoruz** (tolerans ±N cent, aşarsa uyarı). Satır/toplam yuvarlama kuralı K0'da kararlaştırılıp ülke paketine yazılır.
**Belge–fatura ilişkisi:** `Belge ↔ Fatura` çoktan çoğa (bir foto çok fatura, bir fatura çok sayfa); `Fatura.ilişkili_fatura_id` (iade/kredi notu/avans/nihai). Ödeme/tahsilat eşleme modeli (kısmi, çoklu, cari kapama) **K6'dan önce** tasarlanır.
**Yabancı para:** K0 kararı: kapsam **dışı** (varsayılan) → yabancı para faturası `ELLE_INCELEME` etiketli, otomatik kayıt yok; kapsam içi olursa kur tablosu sürümü + tarih kuralı + kur farkı muhasebesi.

## 17. ATK kanal durum makineleri (denetim #4, #10)
**Kanal-1 (dosya üret, kullanıcı yükler — başlangıç):** `DOSYA_URETILDI → MUHASEBECI_YUKLEDI → {ALINDI_BELGESI_YUKLENDI | RED_GIRILDI}`. **Alındı belgesi yüklenmeden dönem "gönderildi" sayılmaz ve kilitlenmez.** Gönderim sonucunu ürün göremez; I11 bu kanalda **yalnız bizim tarafımızdan** sağlanır (aynı sürüm ikinci dosya olarak "yeniden üretildi" işaretlenir, çift yükleme uyarısı).
**Kanal-2 (doğrudan, §8 protokolü):** yalnız ATK'dan **yazılı** idempotency/durum sorgusu desteği doğrulanırsa; K0 çıkış kapısı: "ATK yazılı yanıtı".
**İdempotency anahtarı** = (firma, beyan, sürüm, deneme no); RED/geçici hata sonrası yeniden deneme yeni deneme no ile, içerik değişmeden. EDI kimlik bilgisini büro adına saklamak mükellef yetkilendirmesi gerektirir **[DOĞRULA: hukuk]**.
**Dış çağrı tutarlılığı:** DB ile nesne deposu tek transaction değil → yükleme önce depo sonra DB (yetim nesne temizleyici + gece depo↔DB mutabakat işi); OCR sonucu `(belge_id, motor_sürümü)` benzersiz (çift çıkarım/ücret engeli); istemci UUID'si firma kapsamında benzersiz.

## 18. Kimlik, çok kiracılık, çevrimdışı (denetim #8, #11, #12, #23, #24)
**Müşteri kullanıcısı ≠ firma:** firma başına çok kullanıcı (sahip, çalışan); her kullanıcıya ayrı davet; kod telefon/OTP veya bağlantı+kısa kod ile eşlenir; **yeni cihaz bağlama muhasebeci onayı ister**; uzaktan oturum iptali + cihazdaki yerel kuyruğun silinmesi.
**Maker-checker:** girer ≠ onaylar; stajyerin onay yetkisi yok/sınırlı; belirli tutar üstü ve **beyan öncesi ikinci onay**; toplu onayda tutar+adet tavanı ve zorunlu rastgele örnek.
**RLS ayrıntıları:** anahtar = büro + firma (iki katman, rol×firma); kiracı bağlamı **transaction-yerel** (`SET LOCAL`), bağlantı havuzunda sızıntı testi; işçi/kuyruk/OCR rolleri **RLS'ye tabi**, BYPASSRLS yok; satıcı/cari ana verisi **kiracıya özel**, paylaşımlı model kullanılmaz; nesne deposunda kısa ömürlü, firma kapsamlı imzalı URL; tek kiracı yedek geri yükleme tatbikatı.
**Çevrimdışı sınırı:** çevrimdışı yazma yalnız **belge yükleme (taslak, append)**. Fiş numarası, dönem kilidi, onay ve hesap **yalnız çevrimiçi sunucuda**. Masaüstü yerel DB yalnız **okuma önbelleği** (çakışma ekranı azalır).
**Yükleme sanitasyonu:** içerik tipi doğrulama, boyut/sayfa sınırı, zararlı yazılım taraması, EXIF/GPS ayrı hassas sınıfta (orijinal korunur, EXIF erişimi kısıtlı), yükleme hız sınırı; zararlı PDF prompt-enjeksiyon testine dahil.

## 19. Doğrulama sınırları ve yasal çerçeve (denetim #6, #13, #14, #18, #20, #25)
**Kanıtlanamayanlar ve telafisi**
| Test edemediğimiz | Telafi |
|---|---|
| Gerçek ATK davranışı (sahte sunucu bizim varsayımımız) | İlk gerçek gönderimler gözetimli; ATK yazılı yanıtı; yavaş açılış |
| Mevzuat doğruluğu tek uzmana bağlı | **İki bağımsız uzman** onayı (KDV ve yuvarlama için asgari) |
| OCR gerçek dağılımı | Alfa'da tüm alanlar insan onayı; hedefler "ölçüm", garanti değil |
| İnsan körlüğü | Zorunlu örneklem denetimi, ikinci onay |
| Gölge mod ↔ canlı veri | Canlı veri yalnız aynı kiracı/yetki sınırında, test ortamına kopyalanmaz, çıktı kiracı içinde kalır |
**OCR istatistiği:** hedefler **kilitli test kümesi** (ayardan ayrı) üzerinde güven aralığıyla raporlanır; "≤%0,5 yanlış-yüksek-güven" için hatasız ≈600 yüksek-güven alan gerekir (≈3/n kuralı); belge türü başına ayrı hedef; kanıt gelene kadar kritik alanlar daima insan onaylı.
**Alt işleyen/yasal:** bulut OCR/LLM sağlayıcısı = alt işleyen kaydı, sözleşmede **saklamama/eğitimde kullanmama**, veri konumu kilidi; gerçek veri yalnız **imzalı veri işleme sözleşmesi + pilot büronun yazılı izni** ile; bordro ayrı veri sınıfı ve erişim politikası. Mevzuat dayanakları tek **mevzuat dayanak listesi**nde (madde, tarih, doğrulama durumu). Terim: "mali müşavir" = **Kosova'da lisanslı muhasebe uzmanı/sertifikalı muhasebeci** (rol ve lisans gereği **[DOĞRULA]**).
**RPO/RTO iki kademeli:** pilot hedefi RPO ≤1 saat / RTO ≤1 gün; üretim hedefi RPO ≤15 dk / RTO ≤4 saat. DB + nesne deposu **birlikte** geri yükleme tatbikatı alfa çıkış kapısı. Her ayın 15–20'si arası **değişiklik dondurma** penceresi (beyan haftası).

## 20. Alfa asgari değişmezleri ve karar indeksi (denetim #6, #7, #15)
**Alfa'da zorunlu değişmezler:** I6 (kiracı izolasyonu), I7 (sert engel), I8 (belge değişmezliği), I9 (AI=öneri), I12 (denetim izi), I14 (sır yok), I16 (kişisel veri ayrımı), + yükleme sanitasyonu (§18). Defter/beyan yok → I1, I4, I5, I10, I11 sonraki katta, **ama şema bunlara hazır tasarlanır**.
**Alfa şartları:** gerçek veri yalnız imzalı sözleşme + yazılı izinle; pilot başlangıcı yıl sınırında tarih/dönem testleri yeşil olduktan sonra; paralel çalışma.
**KARAR (kullanıcı): Yol B — komple paket.** Gerekçe: muhasebecinin mevcut programındaki yetki/erişim sorunları dış programa bağımlılığı riskli kılıyor. Sonuçlar:
- Doğruluk kaynağı tek: **bizim defterimiz** (çift kaynak riski ortadan kalkar). Dış programa aktarım zorunlu değil, yalnız isteğe bağlı CSV.
- **Açılış verisi:** eski programdan veri alma yetkisi olmayabilir → açılış bakiyeleri **mizan/cari listesi dosyasından veya elle giriş** ile (onaylı, denetim izli, dry-run + geri alma); aktarım yetkisi gerektiren yola bağımlı kalınmaz.
- Defter, KDV, beyan, mizan, bilanço K6'da **çekirdek** olur; müşteri başına geçiş dönemi (yıl ortası açılış) altın vaka olarak eklenir.
- Süre: tam paket uzun; **yılbaşı yalnız iç pilot (yakalama modülü)**, ardından K-katlar sırayla. Kapsam küçülür, kat atlanmaz.
- Risk: geniş yüzey → her K-katı bağımsız yayın kapısı; pilot büro ilk aylarda eski programla paralel kalır (geçiş, ancak mutabakat tutunca).
**Karar indeksi (bağlayıcı):** (D1) çelişki halinde bu belge geçerli; (D2) teknoloji: TypeScript ana, OCR/AI servisi ayrı Python (çelişki değil, sınırlı istisna); önceki "Flutter/KMP" ifadeleri **geçersiz**; (D3) faz sırası: bu belgenin K0–K9'u bağlayıcı; **Yol B seçildi** (defter K6 çekirdek); (D4) mobil=sadece yükle/al, hesap yok.
