# Bobin (küme) formasyonu – test sonucu

**Tanım (kaynak: Price Action TR / TradingView "Bobbin Detector"):** fiyat aynı bölgede bir yukarı bir aşağı
giderek kümelenir, çoğu zaman hacimli güçlü bir mumla çözülür; iğneler önemsizdir. Kaynakta sayısal kural YOKTUR.
**Uygulama (varsayım):** 5–10 mum, komşu renk değişimi ≥ %60, küme gövde yüksekliği ≤ 4×ATR; sonraki mum
kümenin dışına, gövdesi ≥1.5× ortalama ve hacmi ≥1.5× ortalama ile kapanır → yön = çıkış yönü; kutu = küme gövdeleri;
sonrası Dürbün ile aynı (test → CHoCH → hacim filtresi → Fib 0.618).

**Veri/yöntem:** 10 coin, Binance SPOT, 2022→bugün; öğrenme 2022-23, doğrulama 2024+. Parametreler testten ÖNCE
seçildi (ayarlanmadı); 4 komşu ayar sağlamlık için denendi.

## 4h kutu (1h CHoCH)
| Seri | Dönem | İşlem | Kazanç | Ort R | Toplam R | PF |
|---|---|---|---|---|---|---|
| Dürbün+At nalı | 22-23 / 24+ | 19 / 27 | %58 / %44 | +0.95 / +0.03 | +18.0 / +0.7 | 3.77 / 1.05 |
| Bobin (varsayılan) | 22-23 / 24+ | 22 / 44 | %55 / %52 | +0.18 / +0.18 | +4.0 / +8.1 | 1.38 / 1.41 |
| Bobin gevşek | 22-23 / 24+ | 47 / 88 | %51 / %43 | +0.27 / +0.04 | +12.5 / +3.6 | 1.56 / 1.08 |
| Bobin kısa | 22-23 / 24+ | 20 / 37 | %45 / %32 | +0.02 / −0.14 | +0.4 / −5.2 | 1.04 / 0.77 |
| Bobin sıkı | 22-23 / 24+ | 1 / 2 | – | – | – | – |

1d kutu: tüm serilerde birkaç işlem (anlamsız). 1h/15m kutu test edilmedi.

## Karar
Varsayılan ayar iki dönemde de pozitif (PF ~1.4, ort +0.18R) ama: örneklem küçük (66 işlem), komşu ayarlar
tutarsız (kısa ayar negatif), spot veri, tek zaman dilimi. **Kanıt zayıf → `BOBIN_ENABLED=false` (kapalı) bırakıldı;**
arayüzde "DENEYSEL" olarak açılabilir. Önce SADECE SİNYAL modunda izleyin.
Not: Dürbün+At nalı tabanı 2024+ döneminde neredeyse sıfır (+0.7R/27 işlem) — asıl strateji de kanıtlanmış değil.
