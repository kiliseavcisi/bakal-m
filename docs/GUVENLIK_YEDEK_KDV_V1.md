# Güvenlik, yedek, KDV kuralları ve müşteri girişi — V1 (29 Aralık 2026)

Kod bu belgeye göre yazılır; davranış değişirse belge ve test birlikte güncellenir. Genel ilke: **hata veya şüphe varsa işlem yapılmaz, kayıt yazılmaz.**

## 1. Mevzuat dayanağı (29.12.2026'da kontrol edildi)
| Kural | Uygulamadaki karşılığı | Kaynak |
|---|---|---|
| Standart oran %18 | `vat.ts` | Ligji 05/L-037 m. 26(1), [ATK'daki kanun metni](https://www.atk-ks.org/wp-content/uploads/2017/07/LIGJI_NR._05_L-037__PER_TATIMIN_MBI_VLEREN_E_SHTUAR_SHTOJCA.pdf) |
| İndirimli oran %8 (su, elektrik, ısıtma, atık, tahıl ürünleri, yağ, süt, tuz, yumurta, ders kitabı, BT ekipmanı, ilaç ve tıbbi cihaz; 2019 kararıyla canlı hayvan) | Oranı satıcının faturası belirler; ekranda kısa hatırlatma var | m. 26(2); UA 03/2015 m. 36 ve Ek 1; [ATK duyurusu](https://www.atk-ks.org/en/notification-to-taxpayers-vat-rate-reduction-from-18-to-8/); [PwC, 7.8.2026](https://taxsummaries.pwc.com/Kosovo/Corporate/Other-taxes) |
| Oranların başlangıcı 1.9.2015 (önce %16) | Daha eski tarihli fatura reddedilir | [GAP Enstitüsü](https://www.institutigap.org/documents/40429_Ligji%20p%C3%ABr%20TVSH-%20final.pdf) |
| Karma kullanılan binek araç: KDV'nin en çok %50'si indirilir | `car50` | m. 36(5.2) |
| Temsil ve ağırlama gideri: indirilemez | `none` | m. 36(5.3) |
| İndirim hakkı, doğduğu yılı izleyen takvim yılının son döneminde biter | `deductible`/`car50` seçiliyse süresi geçen fatura reddedilir | m. 38(2) |
| Alış defteri kutuları 31, 33, 43, 45, K1, K2, 67 | "ATK kutu özeti" | [ATK alış defteri kılavuzu](https://www.atk-ks.org/wp-content/uploads/2024/04/ENG-Udhezues-per-plotesimin-e-LIBRIT-TE-BLERJES-me-TVSH.pdf) |
| Zorunlu tek bir hesap planı yok; defter "işletmenin hesap planındaki" hesapları içerir | Büro hesap ekler, içe aktarılan hesabı sınıflandırır | [Law 06/L-032](https://cps.rks-gov.net/wp-content/uploads/2020/09/LAW_NO._06_L-032___ON_ACCOUNTING_FINANCIAL_REPORTING_AND_AUDITING-2.pdf) m. 11(4) |
| Saklama: yevmiye/büyük defter en az 10 yıl, dayanak belge en az 5 yıl, KDV kaydı 6 yıl | Uygulama hiçbir şeyi silmez, hepsini karşılar | aynı kanun m. 20; PwC |

**Uzman teyidi bekleyenler:** başlangıç hesap planının büroya uygunluğu; `car50` matrahının 43/45 ile 33 kutularına yarı yarıya bölünmesi (kılavuz açık söylemiyor); 06/L-032'yi değiştiren 2026 taslağının son hali.

## 2. Algoritmalar (girdi → çıktı → başarısızlık)
### 2A. Müşteri telefon sayfası (`/m`)
1. Kullanıcı adı + parola → `POST /api/device/login`. *Boş alan:* istek gönderilmez.
2. Jeton → `localStorage`, ana ekran. *401/429:* sunucu mesajı gösterilir, jeton yazılmaz.
### 2B. KDV indirimi
1. Girdi: kalemler, faturadaki KDV, `vatRule` ∈ `suspect` (varsayılan) · `deductible` · `car50` · `none`. *Bilinmeyen değer:* `suspect`.
2. Tarih < 2015-09-01 → `BAD_RATE`. İndirim süresi geçmiş ve kural `deductible`/`car50` → `DEDUCTION_EXPIRED` (red).
3. İndirilecek KDV: `deductible`=tamamı; `car50`=⌊KDV/2⌋ (artan cent gidere); `none`=0; `suspect`=0 (1820 havuzu).
4. Fiş: gider = net + indirilemeyen KDV (`car50`, `none`); 1810 = indirilen; 1820 = şüpheli; 2010 = toplam. *Borç≠alacak:* tamamı geri alınır.
5. ATK özeti (dönem): 31=%0 matrah; 43/45=indirilen %18/%8 matrah; 33=indirilemeyen matrah; K1=43×%18; K2=45×%8; 67=K1+K2. Şüpheli faturalar hiçbir kutuya girmez, ayrı sayılır; sayı > 0 ise "beyana hazır değil".
### 2C. Hesap planı
1. Ekle: kod (2–10 rakam), ad, tür (asset/liability/equity/income/expense) → yeni hesap. *Kod varsa:* 409.
2. Sınıflandır: yalnız `unclassified` hesap, bir kez. *Zaten türü varsa:* 409. Her ikisi denetim kaydına yazılır.
### 2D. Büro girişi ve iki adımlı doğrulama (TOTP, RFC 6238)
1. Parola doğru + iki adım kapalı → oturum. Parola doğru + açık + kod yok → 401 `MFA_REQUIRED` (sayaç artmaz, oturum yok).
2. Kod: ±1 adım (30 sn) kabul; son kullanılan adım ve öncesi reddedilir (tekrar kullanım). *Yanlış:* 401, deneme sayacı artar.
3. Kurtarma kodu: 8 adet, özet olarak saklanır, tek kullanımlık.
4. Kurulum: parola + gizli anahtar → doğru kod girilene kadar **etkin değildir**. Kapatma: parola + kod.
5. Gizli anahtar veritabanında `secret.key`'den türetilen anahtarla AES-256-GCM şifreli durur. *Çözülemezse:* giriş reddedilir.
6. Parola değiştirme: eski parola gerekir, en az 12 karakter, diğer büro oturumları kapanır.
7. Unutulan parola: yalnız bilgisayarın başında (masaüstü menüsü / `scripts/parola-sifirla.mjs`); iki adımı kapatır, bütün büro oturumlarını iptal eder, denetim kaydına yazar.
### 2E. Ağ sınırı
1. `LAN_PHONE_ONLY=1` (masaüstü): bu bilgisayar dışından yalnız `/m`, statik dosyalar, `/api/health`, `/api/device/*`, `/api/m/*`. *Diğerleri:* 403.
2. İstek sınırı: IP başına dakikada 300. *Aşılırsa:* 429 + `Retry-After`. Bellekte tutulur; en çok 10.000 IP, dolunca en eskisi düşer.
3. `TRUST_PROXY=1`: IP, `X-Forwarded-For`'un **son** değeridir. Kapalıyken başlık yok sayılır. `X-Forwarded-Proto` `https` değilse büro ve müşteri API'si 403 `HTTPS_REQUIRED`.
4. `NODE_ENV=production` + dışa açık HOST + `TRUST_PROXY` yok → sunucu başlamaz (`ALLOW_HTTP=1` ile bilinçli geçilir).
5. Masaüstü her açılışta önceki portu kullanır (`port.txt`), yoksa telefondaki kayıtlı adres bozulurdu. *Port doluysa:* yeni boş port; telefondaki adres menüden yeniden alınır.
### 2F. Yedek
1. Anahtar: `backup.key` (32 bayt rastgele) ilk açılışta oluşur. Panelde **kurtarma kodu** olarak gösterilir; yedeğin yanına yazılmaz.
2. Veritabanı `VACUUM INTO` ile tutarlı kopyalanır, AES-256-GCM ile şifrelenir → `db/<damga>.enc`. Düz kopya hemen silinir.
3. Belgeler içerik özetiyle adlandırılır → `docs/<sha256>.enc`; varsa yeniden yazılmaz. Kaynak özeti tutmazsa yedek **başarısız** sayılır.
4. Bildirim dosyası (şifreli) en son ve atomik yazılır: `yedek-<damga>.manifest`. Bildirimi olmayan yedek yok sayılır.
5. Veritabanı `integrity_check`'ten geçer; yeni yazılan her dosya geri okunup özeti karşılaştırılır, eskilerin boyutu denetlenir (kısalmışsa yeniden yazılır). Bütün belgelerin tam denetimi geri yüklemede ve `geri-yukle.mjs --yalniz-dogrula` ile yapılır. *Hata:* durum "başarısız", panelde kırmızı uyarı, eski yedeklere dokunulmaz.
6. Otomatik: `BACKUP_DIR` tanımlıysa açılışta ve saatte bir bakılır; son başarılı yedek 24 saatten eskiyse alınır. Aynı anda tek yedek.
7. Geri yükleme (`scripts/geri-yukle.mjs`): kurtarma kodu + yedek klasörü + **boş** hedef. Hepsi doğrulanır, geçici klasöre açılır, en son yerine taşınır. *Herhangi bir hata:* hedef oluşmaz. Masaüstünde eski veri `data-yedek-…` adıyla durur.

## 3. Hata kataloğu → önlem → test
| Grup | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Şüpheli KDV beyana girer | kutu dışı + "hazır değil" | kdv: ATK özeti |
| Veri | Süresi geçmiş indirim | `DEDUCTION_EXPIRED` | kdv: süre sınırı |
| Veri | Bozuk/değiştirilmiş yedek | GCM etiketi + SHA-256 | yedek: tek bayt değişince red |
| Veri | Eksik belge dosyası | yedek başarısız | yedek: eksik belge |
| Sayısal | Tek cent bölünmesi | taban yuvarlama, artan gidere | kdv: car50 tek cent |
| Ağ | LAN'dan büro paneline erişim | `LAN_PHONE_ONLY` | guvenlik: ağ sınırı |
| Ağ | Sahte `X-Forwarded-For` | başlık yalnız `TRUST_PROXY` ile, son değer | guvenlik: IP |
| Ağ | Program yeniden açılınca port değişir, telefon bağlanamaz | önceki port saklanır | lib: port tercihi |
| Limit/ban | Kaba kuvvet, istek seli | adres başına 5 deneme/15 dk, hesap ve adres geneli sınırlar (`GIRIS_VE_PROVA_V7.md` §2B); 300/dk | guvenlik: 429 |
| Limit/ban | Sınır tablosu belleği doldurur | 10.000 IP tavanı | guvenlik: tavan |
| Saat | Telefon/bilgisayar saati kayık | ±1 adım, kurtarma kodu | guvenlik: TOTP penceresi |
| Saat | Saat geri alınır, yedek hiç alınmaz | gelecekteki "son yedek" geçersiz sayılır | yedek: zamanlama |
| Ayar | `BACKUP_DIR` veri klasörünün içinde | reddedilir | yedek: konum |
| Ayar | HTTPS'siz yayın | sunucu başlamaz | guvenlik: başlatma kuralı |
| Sır | Kod/parola/anahtar günlüğe düşer | hiç yazılmaz; anahtar betiğe ortam değişkeniyle geçer | kod incelemesi |
| Sır | Kurtarma kodu kaybolur | panelde her zaman (parola ile) yeniden gösterilir; bilgisayar da giderse yedek **açılamaz**, ekranda yazar | — |
| Yeniden başlatma | Yedek yarıda kesilir | manifest en son yazılır | yedek: manifestsiz yok sayılır |
| Yeniden başlatma | Eski veritabanı | sütunlar eklenir, eski faturalar aynı yorumlanır | kdv: geçiş |
| Eşzamanlılık | İki yedek aynı anda | tek kilit, 409 | yedek: kilit |
| Eşzamanlılık | Aynı TOTP kodu iki kez | son adım koşullu güncellenir | guvenlik: tekrar |
| Test-canlı | Sahte veri gerçek sanılır | panelde "DEMO" yazısı durur | — |
| Kullanıcı | Yanlış kurtarma kodu | sağlama ekli kod; açık mesaj, hedefe dokunulmaz | yedek: yanlış kod |
| Kullanıcı | Dolu klasöre geri yükleme | red | yedek: dolu hedef |
| Kullanıcı | İki adım kurulurken yarıda bırakma | doğru koda kadar etkin değil | guvenlik: kurulum |

## 4. Kapsam dışı / bilinçli sınırlar
- Belgeler bilgisayarda düz durur; anahtar aynı diskte olacağı için uygulama içi şifreleme gerçek koruma sağlamaz. Bilgisayarda **BitLocker** açılmalıdır. Yedekler şifrelidir.
- Telefon ile bilgisayar arası yerel ağda HTTP'dir; yalnız güvenilen Wi-Fi kullanılmalı. İnternete açılacaksa HTTPS zorunludur (§2E).
- Barındırıcı `X-Forwarded-For` sonuna kendi vekilini yazıyorsa bütün istemciler aynı IP sayılır; sınırlar daha erken devreye girer (güvenli taraf).
- PostgreSQL/çok ofisli yapı, devlet sistemine gönderim, iade faturası ve döviz bu sürümde yok.
