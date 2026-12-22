# Urime — Tasarım Kararları

Durum: hediye platformu konseptine geçildi (01.12.2026). Geçici logo korunuyor.

## İsim
- **Urime** (02.12.2026'da "Kose"nin yerini aldı). Arnavutçada "tebrikler"; her hediye vesilesinde söylenen kelime.
- "Kose" bırakıldı: Arnavutçada "kosë" tırpan, Sırpçada "kose" saç, Türkçede "köse" sakalsız erkek anlamına geliyor.
- Yazımı: logoda küçük harf "urime", metin içinde "Urime".
- Repo klasörü bilerek `kose/` olarak kaldı: Netlify otomatik yayını bu klasöre bağlı. Klasör adı değişirse Netlify ayarı da güncellenmeli.
- Açık: alan adı (urime.com / .shop / .al), Kosova'da marka tescili, sosyal medya kullanıcı adları.

## Dil
- Ana dil: Arnavutça (sq)
- Ek diller: İngilizce (en), Türkçe (tr), Sırpça (sr — Latin/Kiril kararı açık)
- Para birimi: EUR, biçim `49,90 €`

## Renk (hediye dünyası — 01.12.2026'da C yönünün yerini aldı)
Referans: `arastirma/referans/` görselleri (bordo kurdele, şampanya, altın tepsi, mermer).

| Token | Değer | Kullanım |
|---|---|---|
| `--brand` | `#6e1a2a` | Bordo. **Yalnızca aksiyon:** ana buton, link, seçili durum, üst bant |
| `--ink` | `#2a1d20` | Metin |
| `--white` | `#fffdf9` | Sayfa zemini (sıcak beyaz) |
| `--ice` / `--ice-2` | `#f5ece1` / `#fbf7f1` | Şampanya yüzeyler, tepsi önizleme zemini |
| `--gold` / `--gold-t` / `--gold-l` | `#a8812f` / `#76561a` / `#e3c98e` | Altın detay · altın **metin** (kontrastlı) · açık altın rozet |
| `--line` | `#ebe1d6` | Çizgiler |

Kurdele renkleri (ürün verisi, admin'den yönetilir): bordo `#6e1a2a`, şampanya `#d9bf93`, pudra `#d9a3a6`, fildişi `#efe6d6`.

### Anlamsal renkler
| Anlam | Token | Değer |
|---|---|---|
| Kazanç, bedava, doğrulandı | `--ok` | `#1f7a4d` |
| Hata | `--err` | `#b42318` |
| Uyarı / durum | metin `#7a4300`, zemin `#fff4e0` | — |
| Favori | `--heart` | `#c2255c` |

## Yazı tipi
- Başlık: Playfair Display (500–700)
- Metin: Onest (400–600)
- Etiket / kart el yazısı: Great Vibes
- Üçü de latin-ext ve kiril alt kümeleriyle yükleniyor.

## Logo
- **Tepsi-çiçek simgesi + "urime" yazısı** (02.12.2026). Altı yapraklı çiçek = üstten bakılan bölmeli tepsi; tepedeki yaprak altın.
- Dosyalar ve kurallar: `kose/tasarim/logo/` (`KULLANIM.md`).
- Sitede: header ve footer'da simge + yazı; favicon `kose/prototip/favicon.svg`. Sepet ikonları ayrı bir çanta ikonu kullanır (logoyla karışmasın).

Referans pano: `kose/tasarim/yon-tahtasi.html`
