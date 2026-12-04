# Türk Temalı Anlamlı Logo Çalışması

Bu klasör, Instagram'da paylaşılan Türk marka/kurum logoları karışımından (THY, İstanbul Metro, Kurukahveci, Paris
Trabzonlular Derneği, "Kulüp Rakı" hat yazısı ve benzerleri) çıkan tasarım yaklaşımını, kullanılan skill'i ve üç
özgün SVG çalışmasını içerir.

## 1. Kullanılan skill

**`logo-design`** (`.claude/skills/logo-design/`). Brief → araştırma → 8–12 kavram → üç güçlü yön → SVG (siyah önce)
→ test (16 px, tek renk, ayna/döndürme, squint, raf testi) → konsept sayfası → onaydan sonra tam kit.

Bu çalışmada yalnızca **Faz 1–6** (keşif, araştırma, kavramlar, SVG, test, konsept sayfası) uygulandı. Tam kit
(renk, lockup, mockup, favicon) bir yön seçildikten sonra yapılacak.

## 2. Gözlemler: Instagram'daki işaretler neden işe yarıyor?

Paylaşılan 18'lik kümeye bakınca tekrar eden ortak özellikler:

| Özellik | Örnek | Neden işe yarıyor |
|---|---|---|
| **Tek fikir** | Metro'da "M" + ok, THY'de kanat/hilal hareketi | Bir cümleyle anlatılabilir |
| **Harf ve sembol birleşimi** | Metro "M", "h" monogramı, "ı"/"k" kompozisyonları | Ad ile işaret birbirini taşır |
| **Kültürel kod** | Çini/örgü motifleri, lapa-çapa tarzı kalem işleri, hat yazısı, gemi çapası | Kimlik ve yer hissi taşır, Türkiye'de hemen okunur |
| **Sınırlı renk** | Kırmızı-beyaz (bayrak), lacivert, tek renk siyah | Tek renkte de çalışır, ayrıca bayrak çağrışımı |
| **Kolay kopyalanamayan form** | Kurukahveci'nin el-fincan illüstrasyonu, Kulüp Rakı'nın hat yazısı | Form özgünlüğü, sadece renk değil |
| **Doğrudan ürün çizimi değil** | Kurukahveci'de el ve fincan hikâyesi; THY'de uçak değil kanat | "Literal" olmadan ilişki kurar |

Bu gözlemler görsel incelemeye dayanıyor. Logoların sahiplerinin tasarım briefini bilmiyorum; bunları
"neden işe yaradığına dair yorum" olarak okuyun.

## 3. Ne çıkardık: üç özgün çalışma

Tümü `viewBox 0 0 256 256`, tek renk siyah, `<text>` yok, doldurulmuş yollar (strok yalnızca köprü dalgalarında).

| Klasör | Fikir | Dosya | Durum |
|---|---|---|---|
| `rumi/` | Rumi motifi: 8 yapraklı, merkezi noktalı geometrik rozet | `rumi/a-symbol.svg` | **Önerilen** |
| `lale/` | Lale: Osmanlı lale devrinin sadeleşmiş formu | `lale/a-symbol.svg` | Yaprağa yakın okunuyor |
| `kopru/` | Köprü kemeri ve Boğaz dalgaları | `kopru/a-symbol.svg` | Gün doğumu gibi de okunabiliyor |

### Test sonuçları (`svg_audit.py`, `render_png.py`, `concept_sheet.py`)

- Üçü de render edildi ve görsel olarak kontrol edildi (`*/renders/a-symbol.png`).
- Denetim puanları: rumi 99, köprü 97, lale 97 (heuristik).
- **Rumi:** büyük boyutta en net; 16 px'de yapraklar çok inceliyor, 32 px'den sonra okunuyor. Küçük boyut
  için ayrı, daha kalın bir versiyon gerekir.
- **Lale:** tepedeki iki uç ve V çentik tulip'i anlatıyor ama gövde yaprak/kalp çağrıştırabiliyor. Sap çok kısa
  (bir çizgi gibi duruyor); bir sonraki turda gövde oranı ve sap değiştirilmeli.
- **Köprü:** en açıklayıcı ama en "illüstrasyon" kokuyor; 16 px'de kemer ve dalgalar birleşiyor. Dalgalar
  strok olduğu için final dosyada çevrilmeli (`svg_audit` uyarısı).
- Üç çalışmada da `<title>` yok. Final dosyalarda eklenmeli.

### Konsept sayfası

`concepts.png` (üç kavram, 64/32/16 px, önerilen: Rumi). Gri tonda gösterildi; renk henüz seçilmedi.

## 4. Klasör yapısı

```
logo/turkish-marks/
├── README.md                 bu dosya
├── concepts.svg, concepts.png  üç kavramın özet sayfası
├── preview-rumi.html         Rumi için küçük boyut / test sayfası
├── rumi/a-symbol.svg         + renders/a-symbol.png
├── lale/a-symbol.svg         + renders/a-symbol.png
└── kopru/a-symbol.svg        + renders/a-symbol.png
```

## 5. Sonraki adımlar

1. Bir yön seçilsin (önerim: **Rumi**).
2. Rumi için 16 px kalın versiyon ve yaprak oranı düzeltmesi.
3. Renk, yatay/dikey lockup, favicon ve mockup'lar (`logo-design` Faz 7).
4. Ad ve kullanım alanı netleşince marka briefi (`references/discovery-brief.md`).

Marka ismi, sektör ve hedef kitle henüz verilmediği için bu çalışmalar genel "Türk kültürü" temalı örnekler olarak
kalıyor; kesin bir marka için briefi birlikte doldurmak gerekir.

## 6. Dikkat edilecekler

- Bu çalışmalar tasarım egzersizi. Ticari kullanımdan önce marka tescil araması yapılmalı; kültürel motiflerin
  (rumi, lale) kullanım hakları da kontrol edilmeli.
- Paylaşılan logolar yalnızca inceleme içindir; hiçbiri kopyalanmadı.
