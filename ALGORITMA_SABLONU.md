# <Proje adı> — Algoritma ve Hata Kataloğu

> Kod yazmadan önce doldurulur. Kod değiştikçe güncellenir.

## 1. Amaç ve ölçüt
- Ne yapacak (tek cümle):
- Başarı ölçütü (sayı ile; ör. "ort. R ≥ +0.5, stop ≤ %40"):
- Kapsam dışı:

## 2. Girdiler / çıktılar
| Girdi | Kaynak | Biçim | Yoksa / bozuksa |
|---|---|---|---|

| Çıktı | Hedef | Biçim |
|---|---|---|

## 3. Algoritma (adım adım)
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | | | | |

## 4. Hata kataloğu
Durum: ✅ önlem + test var · ⚠️ önlem var, test yok · ❌ EKSİK

| # | Kategori | Hata | Belirti | Önlem (dosya/fonksiyon) | Test | Durum |
|---|---|---|---|---|---|---|

Kontrol listesi (her proje için tek tek düşün):
- [ ] Veri: eksik, boş, geç, yinelenen, sıra dışı, kapanmamış kayıt
- [ ] Ağ: zaman aşımı, bağlantı kopması, yeniden deneme fırtınası
- [ ] Dış servis limitleri: hız sınırı, ban, kota, API sürüm değişikliği
- [ ] Zaman: saat farkı, saat dilimi, gün/ay sınırı
- [ ] Ayar: eksik/yanlış değer, eski ayar dosyası, göç (migration) tekrar çalışması
- [ ] Sırlar: token/anahtar dosyaya veya repoya sızması
- [ ] Yeniden başlatma: yarım kalan iş, durum dosyası bozulması, çift işlem
- [ ] Eşzamanlılık: iki pencere/iki süreç aynı işi yapması
- [ ] Sayısal: yuvarlama, hassasiyet, sıfıra bölme, NaN
- [ ] Test ↔ canlı farkı: geleceği görme, kayma, komisyon, dolmayan emir
- [ ] Kullanıcı hatası: yanlış dosyanın üstüne yazma, yanlış mod
- [ ] Gözlem: hata olduğunda kullanıcı nasıl haberdar olur

## 5. Güvenli taraf kuralları (fail-closed)
-

## 6. Test planı
| Test | Neyi doğrular | Komut |
|---|---|---|
