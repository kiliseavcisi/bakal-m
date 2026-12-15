# Temel Mimari, Değişmezler (Invariants) ve Hata Önleme Sistemi (v0.1, kod YOK)

Amaç: "hata payı sıfır" hedefini **süreç + mimari + otomatik denetimle** karşılamak. Gerçekçi not: sıfır hata iddia edilemez; **mümkün olan, hatanın (a) imkânsız kılınması, (b) yayılmadan yakalanması, (c) geri alınabilir olması, (d) asla sessiz kalmamasıdır.** Bu belge o dört katmanı tanımlar. Tüm kod bu belgeye uyar; sapma gerekiyorsa önce bu belge ve testler güncellenir.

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
| I3 | Onaylı/işlenmiş kayıt değişmez; düzeltme ters kayıtla | DB: UPDATE/DELETE yetkisi yok, yalnız INSERT | Yetki testi, doğrudan SQL denemesi |
| I4 | Kilitli dönemde yeni kayıt yok | DB + servis kontrolü | Kilitli döneme yazma testi |
| I5 | Fiş numarası kesintisiz, tekrarsız, firma+dönem başına | Atomik numaratör (kilit/sıra), boşluk dedektörü | 100 paralel yazma testi |
| I6 | Her satır/belge tek bir firmaya aittir; çapraz firma erişimi imkânsız | Satır-düzeyi güvenlik (RLS) + her sorguda firma kimliği | Çapraz kiracı sızıntı testleri (otomatik, her PR) |
| I7 | Mükerrer fatura engellenir: (firma, satıcı no, normalize fatura no, tarih, toplam) benzersiz | DB benzersiz indeks | 50 paralel yükleme testi |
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
| 12 | Davet kodu çalınır | 3 | 3 | 3 | Tek kullanım, süre, iptal, cihaz bağlama | Düşük |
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
