# "Muhasebe uygulaması: algoritma, hata kataloğu ve yol haritası (Kosova)" listesinin incelemesi

Kaynak: kullanıcının 14 Aralık 2026 tarihli 13 sayfalık listesi. Bu belge listeyi mevcut proje (docs/ + Demo V1.1) ile karşılaştırır.
Durum: ✅ projede var · ➕ eksik, eklenecek · ⚠️ çelişki, karar gerekir · ❓ doğrulanmamış bilgi.

## 1. Çelişkiler (karar gerekir)
| # | Listede | Projede | Öneri |
|---|---|---|---|
| Ç1 | İlk sürüm yalnız **alış** faturası; satışlar mevcut programlardan akar, defter yok denecek kadar ("alış defteri" dışa aktarılır) | Yol B: kendi defterimiz tek doğru kaynak (eski programın yetki sorunları nedeniyle, kullanıcı seçti) | Demo bunu **alış defteri + açılış mizanı** ile zaten karşılıyor. Kapsamı "yalnız alış" olarak yazılı hale getirmek gerekir (satış/POS/bordro/banka K4+). Kullanıcı onayı lazım. |
| Ç2 | Beyan **yarı otomatik**: değerler hazırlanır, gönderim kullanıcıda | Kullanıcının ilk vizyonu: muhasebeci onayından sonra devlete otomatik aktarım | Listenin gerekçesi doğru (halka açık API bulunamadı). Karar: V1'de gönderim yok, hazır beyan verisi + elle yükleme. |
| Ç3 | Durum makinesi: Onaylı → **Deftere işlendi** ayrı adımlar | Demo: onay + deftere işleme **tek atomik işlem** (arada yarım durum yok) | Demo yaklaşımı daha güvenli; liste bununla uyumlu hale getirilir. |
| Ç4 | KDV kayıtları **6 yıl** saklanır (PwC) | Önceki araştırmada 5/6/10 çelişkili, hiçbiri doğrulanmadı | Liste de "doğrulanacak" diyor; avukat/ATK onayı gelene kadar silme politikası kapalı (hiçbir şey silinmiyor). |

## 2. Doğrulanmamış bilgiler (listenin kendi uyarısı: "sayfalar tam okunmadı")
Eşik 30.000/50.000 €, gecikme cezası %5 (en fazla %25), 2.000 € nakit sınırı, 9 Temmuz 2026 EDI "Fiskalizasyon Talebi", 10 Mart 2026 defter duyurusu, B2B e-fatura zorunlu değil, Odoo Kosova modülü, Pantheon durumu. Hiçbiri koda **sabitlenmedi**; KDV oranları sürümlü yer tutucu olarak kaldı. Kapatma yolu: K0 görüşmeleri + ATK/muhasebeci yazılı teyidi.

## 3. Listede olup projede EKSİK olanlar (V2_NOTLAR'a işlendi)
1. **KDV indirilebilirliği varsayılanı:** liste "indirilebilir KDV yok, şüpheli havuz; muhasebeci açıkça seçerse uygulanır" diyor. Demo ise onaylanan faturanın tüm KDV'sini indirilebilir (1810) yazıyor → **[K] düzeltilecek**.
2. **İçerik mükerrer (NUI+tutar+tarih):** demo yalnız numarasız faturada uyarıyor. OCR numarayı yanlış okursa sert anahtar atlanır → numaralı faturada da "aynı satıcı+tarih+toplam" yumuşak uyarısı eklenecek. [K]
3. **Dayanıma kontrolü:** her çıkarılan değer ham metinde geçmeli. Kural tabanlı ayrıştırıcıda doğal olarak sağlanıyor (türetilen net "hesaplandı" işaretli); LLM eklenince zorunlu test.
4. **Kalite kontrol (bulanık/küçük) ve belge türü sınıflandırma** (fatura değil, çok sayfalı, tek görselde birden çok fatura). OCR boş dönünce mesaj var; kalite eşiği ve sınıflandırma yok.
5. **Elle makbuz akışı:** fotoğraf zorunlu, tür etiketi "elle makbuz", varsayılan KDV indirimi kapalı, olağan dışı tutar uyarıları (büyük/yuvarlak/aynı gün tekrar). Yok.
6. **Para birimi alanı** (EUR dışı → inceleme). Demo yalnız EUR varsayıyor, alan yok.
7. **Kalıcı OCR kuyruğu / "OCR bekliyor" durumu**, sağlayıcı kota (429) ve kapanma senaryosu, yedek sağlayıcı. Demo: bellek içi tek iş + zaman aşımı; yeniden başlatmada kuyruk yok.
8. **Eşzamanlı düzenleme sürüm numarası** (iki muhasebeci aynı belge). Demo: belge başına tek fatura benzersiz indeksi korur ama kullanıcıya çakışma sorulmaz.
9. **İstek tekrarı / çift gönderim anahtarı (idempotency)** ve yarıda kesilen yüklemenin devamı (mobil V2).
10. **Dönem kapanış raporu + ayın 20'si uyarısı**, KDV beyan taslağı.
11. **Gün ışığı saati/cihaz saati testleri** (sunucu saati esas: demo böyle; ay sonu gece yarısı testleri eklenecek).
12. **Backtest planı, K0 görüşme formu (Ek A), anonim veri şablonu (Ek B), hukuk kontrol listesi (Ek C):** projede yok, **değerli**; pilot öncesi kullanılacak (bu belgenin sonuna ek referans).

## 4. Listede olup projede VAR olanlar
Hash ile belge mükerrerliği, kuruş tamsayı + sabit yuvarlama, "1.234,56 / 1,234.56" belirsizlik reddi, UTF-8/windows-1250 uyarısı, Europe/Belgrade tarih + sunucu zamanı, KDV oranı sürümlü tablo, kiracı ayrımı, denetim kaydı (hash zinciri), onaysız kayıt deftere girmez, ters kayıt, sırlar repoda yok, şüphede kayıt yapma, Excel/CSV içe aktarma (önizleme zorunlu, hatalı satırda tamamı reddedilir — listeden daha katı), muhasebeci onayı, OCR yalnız öneri.

## 5. Listeden alınan ölçütler (backtest, pilot öncesi)
Alan doğruluğu (tarih/no/NUI/tutar) · KDV farkı hedefi 0,00 € · "emin ama yanlış" oranı ≈ 0 · incelemeye düşen oran · belge başına elle giriş süresi. Kabul kuralı: "emin ama yanlış" ve KDV farkı hedefi tutmazsa yayın yok. **Not:** Demo'daki OCR bu ölçütlerle henüz ölçülmedi (yalnız 2 sentetik örnek).

## 6. Sıradaki somut işler (öneri sırası)
1. [K] KDV indirilebilirliği: varsayılan "şüpheli", muhasebeci seçince indirilebilir (defter hesabı 1810 yalnız o zaman).
2. [K] İçerik mükerrer yumuşak uyarısı (numaralı faturada da).
3. Ç1–Ç4 kararlarının kullanıcıdan alınması, docs'a işlenmesi.
4. K0: 2 büro görüşmesi (Ek A), 3–5 anonim gerçek fatura → OCR doğruluk ölçümü.

## 7. Karar kaydı ("Senin haritanla devam", 15 Aralık 2026)
Kullanıcı, önerilen yol haritasıyla devam etmeyi seçti. Buna göre:
- **Ç1:** V1 kapsamı = alış faturası + açılış mizanı + alış/KDV defteri. Satış/POS/bordro/banka K4+.
- **Ç2:** V1'de devlete gönderim yok; hazır beyan verisi + elle yükleme. Otomatik gönderim ancak ATK erişimi doğrulanınca.
- **Ç3:** Onay + deftere işleme tek atomik işlem (değişmedi).
- **Ç4:** Saklama süresi doğrulanana kadar hiçbir kayıt silinmez.
- **Uygulandı (Demo V1.2):** §3 madde 1 (KDV indirilebilirliği: varsayılan şüpheli → 1820; açık seçimle 1810; KDV defteri ayrı toplam) ve madde 2 (numaralı faturada içerik mükerrer: `SIMILAR_INVOICE`, bilinçli onay şartı). Spec §3C, testler: 53 geçti.
- **Sıradaki:** K0 (2 büro görüşmesi, anonim gerçek fatura ile OCR ölçümü), ardından §3 madde 4–11.
- **Saklama kararı (15 Aralık 2026):** "Hiç silinmesin; netleştirme V2'de." Uygulama: iş kaydı/belge/fiş/denetim silinmez (SQL tetikleyicileri + kaynak kodda `DELETE FROM`/`unlink` yasağı testi `test/retention.test.ts`). Yalnız (a) başarısız yüklemede henüz kaydı olmayan yetim dosya ve (b) OCR geçici dizini temizlenir; kaydı olan dosya asla silinmez. Firma "içe aktarmayı geri al" yalnız işaretleme (`deleted_at`) yapar ve hareketi olan firmada reddedilir. V2'de kapatılacak: yasal saklama süreleri, silme/anonimleştirme politikası, kişisel veri silme talepleri (çatışma: yasal saklama ↔ silme hakkı).
