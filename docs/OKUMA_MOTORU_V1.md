# Fatura okuma motoru — V1

Karar (29.12.2026): okuma tamamen bilgisayarda çalışır, hiçbir belge dışarı gönderilmez, belge başına ücret yoktur. Bulutta okutma istenmedi.

## 1. Neden bu motor
| Seçenek | Lisans | Boyut | Karar |
|---|---|---|---|
| Tesseract 5 (önceki) | Apache 2.0 | 40 MB | Fotoğrafta ve tabloda zayıf (§5). Yalnız modeller yoksa ve bilgisayarda kuruluysa yedek |
| **PP-OCRv6 small** (bulma + tanıma) | Apache 2.0 | 31 MB | **Seçildi.** Arnavutça, Türkçe, Sırpça (Latin) destekler; ekran kartı istemez |
| PP-OCRv6 medium | Apache 2.0 | yaklaşık 4,5 kat fazla parametre | Bu ortamdan indirilemedi, denenmedi |
| Belge anlayan büyük modeller (PaddleOCR-VL gibi) | Apache 2.0 | yüzlerce MB ve üstü | Ekran kartsız yavaş olduğu bildiriliyor; ayrıca okumadığı rakamı uydurabilir. Denenmedi |

Model dosyaları git'te tutulmaz: `npm run model` PyPI'daki `rapidocr` 3.10.1 paketinden indirir, **SHA-256** tutmazsa kurmaz. Çalıştırıcı: `onnxruntime-web` (WASM; Windows, macOS, Linux'ta aynı dosya).

## 2. Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Tür ayrımı | dosya | metinli PDF → 6; resim / taranmış PDF → 2 | bozuk veya parolalı PDF: anlaşılır mesaj, elle giriş |
| 2 | Resmi aç | JPEG/PNG; PDF'te sayfadaki en büyük resim (ilk 3 sayfa) | piksel; telefonun yön bilgisi uygulanır; uzun kenar en çok 3000 | `OCR_FAILED`, elle giriş |
| 3 | Yazıyı bul | uzun kenarı en çok 1600'e indirilmiş resim | eğik dörtgenler (en çok 400) | hiç yazı yoksa `OCR_EMPTY` |
| 4 | Yön düzelt | dörtgenler | yan veya ters belge çevrilir, 3 yeniden yapılır (en çok bir kez) | emin değilse olduğu gibi |
| 5 | Yazıyı tanı | her dörtgen asıl resimden düzleştirilip kesilir | metin + güven. Yalnız Latin harf, rakam ve işaretler seçilebilir | güveni %50 altı parça atılır |
| 6 | Düzeni çöz | parçalar | sayfa eğimi hesaplanıp düzeltilir, satırlar ve sütun başlıkları kurulur | düzeltme yapılmaz |
| 7 | Alanları seç | satırlar | satıcı, vergi no, fatura no, tarih, KDV'siz, KDV, toplam, oran dağılımı | alan boş kalır; **uydurulmaz** |
| 8 | Çapraz kontrol | tutarlar | KDV'siz + KDV = toplam ve oran %18/%8 (veya arası) ise güven yükselir | tutmuyorsa sarı işaret |
| 9 | Öneri | alanlar | formda ön doldurma | onay yine insanda |

**Alan seçme kuralları.** Tutar: bütün tutar üçlüleri denenir; toplamı tutan, etiketi uyan, oranı 18 veya 8'e uyan üçlü seçilir. Vergi no: alıcı başlığına ("Blerësi", "Klienti", "Bill to", "Kupac"…) yakın olan elenir, firmanın kendi numarası hiçbir zaman satıcı sayılmaz. Tarih: "Afati", "Due", "Valuta" gibi vade etiketleri elenir. Para üstü ve nakit satırı toplam sayılmaz.

**Çalışma.** Motor ayrı iş parçacığında çalışır (panel donmaz), aynı anda tek belge, belge başına en çok 120 sn, 2 dk boş kalınca bellek bırakılır.

## 3. Hata kataloğu → önlem → test
| Grup | Hata | Önlem | Test |
|---|---|---|---|
| Veri | Bozuk, yarım veya dev resim | açma hatası yakalanır; 60 megapiksel sınırı | motor: bozuk resim |
| Veri | Yan veya ters çekilmiş belge | yön düzeltme (EXIF + metin yönü) | motor: yan ve ters |
| Veri | Eğik, gölgeli fotoğraf | eğik kesim + eğim düzeltme | ölçüm (§5), alanlar: eğik satır |
| Veri | Alıcının numarası satıcıya yazılır | alıcı başlığı + firmanın kendi numarası elenir | alanlar: alıcı/satıcı |
| Veri | Vade tarihi fatura tarihi sanılır | vade etiketleri | alanlar: vade |
| Veri | Alıcı firmanın verisi başka firmaya sızar | motor belge dışında yalnız o firmanın adı ve numarasını alır | alanlar: kendi numarası |
| Sayısal | "1.092.87" gibi yanlış ayraç | son ayraç + 2 hane kuruş sayılır; "1,234" gibi belirsiz tutar atılır | alanlar: ayraç |
| Sayısal | Nakit veya para üstü toplam sanılır | etiket eleme + üçlü kontrol | alanlar: fiş |
| Sayısal | Rakam yanlış okunur ama inandırıcıdır | üçlü tutmazsa işaret; tutar onaydan önce sunucuda yine denetlenir | alanlar: tutmayan |
| Sayısal | İki oranlı faturada matrah yanlış bölünür | yalnız belgede yazan ve toplamı tutan matrahlar önerilir | alanlar: iki oran |
| Ağ | Model çalışırken indirilir | asla; yalnız kurulumda | motor: model yok |
| Limit | İşlemci ve bellek dolar | tek iş, sıra en çok 5, süre sınırı, boşta kapanma | motor: süre aşımı |
| Saat | İleri veya çok eski tarih | 2015 öncesi ve bugünden 1 yıl sonrası alınmaz | alanlar: tarih sınırı |
| Ayar | Model dosyası yok veya bozuk | SHA-256; yedek motor ya da elle giriş | motor: model yok |
| Sır | Belge veya metin günlüğe yazılır | motor hiçbir şey yazmaz; hata mesajında metin yok | kod incelemesi |
| Yeniden başlatma | İş parçacığı ölür | hata elle girişe düşer, sonraki belge yeni parçacıkla | motor: süre aşımı |
| Eşzamanlılık | Aynı belge iki kez okunur | sonuç saklanır, ikinci istek saklananı alır | ocr: saklanan sonuç |
| Test-canlı | Yapay örnekte iyi, gerçekte kötü | §5 yalnız yapay ölçümdür; gerçek faturalarla ölçüm şart | — |
| Kullanıcı | Öneriye körü körüne güven | şüpheli alan sarı; onay insanda | tarayıcı denemesi |

Test dosyaları: `motor:` → `app/test/okuma.test.ts`, `alanlar:` → `app/test/alanlar.test.ts`, `ocr:` → `app/test/ocr.test.ts`.

## 4. Sınırlar
Kiril harfli fatura, el yazısı, çok buruşuk veya solmuş fiş, birden çok faturanın tek fotoğrafta olması desteklenmez. Kalem listesi okunmaz; yalnız toplamlar ve oran dağılımı önerilir. HEIC desteklenmez.

## 5. Ölçüm (29.12.2026)
`app/olcum/` ile üretilen **tamamı yapay** 140 fatura; 10 düzen (Arnavutça, Türkçe, Sırpça, İngilizce, fiş), dört zorluk (temiz, tarama, foto, zor: gölge + bulanıklık + eğik + dalgalı kâğıt). Alanlar: satıcı, vergi no, fatura no, tarih, KDV'siz, KDV, toplam.

| Küme | Önceki okuma | Yeni motor |
|---|---|---|
| Geliştirme (60 belge, bakılarak yazıldı) | %53,8 | %99,8 |
| Sınav (80 belge, **ilk deneme**) | %27,1; sessiz yanlış 74 | **%97,1; sessiz yanlış 0** |
| Sınav, ilk denemenin hataları düzeltildikten sonra | — | %100 (artık bağımsız ölçüm değil) |

"Sessiz yanlış": yanlış değer sarı işaretlenmeden gelir. Süre: 4 çekirdekte ortalama 3,9 sn, en uzun 7,1 sn; tek çekirdekli eski bilgisayarda iki üç kat sürebilir. Bellek okuma sırasında yaklaşık 900 MB.

**Bu sonuç gerçek fatura başarısı değildir.** Örnekleri ve ayrıştırıcıyı aynı kişi yazdı. Gerçek başarı, en az 30-50 gerçek Kosova faturasıyla aynı araçla ölçülmeden söylenemez.
