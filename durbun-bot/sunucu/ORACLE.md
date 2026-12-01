# Oracle Cloud'a kurulum (ücretsiz, 7/24)

Bot, Oracle'ın "Always Free" (sonsuza kadar ücretsiz) sunucusunda dört modeliyle birlikte kesintisiz çalışır.

## 1. Hesap aç (bir kez)

1. https://www.oracle.com/cloud/free/ → **Start for free**.
2. **Home Region (ana bölge) olarak `Germany Central (Frankfurt)` ya da `Netherlands Northwest (Amsterdam)` seç.** Bu sonradan değiştirilemez. ABD bölgesi seçme: Binance ABD'deki sunuculara veri vermiyor.
3. Kart bilgisi istenir (doğrulama için küçük bir provizyon çekilip iade edilir). "Always Free" kaynakları ücretsizdir; hesabı "Pay As You Go"ya yükseltmezsen para çekilmez.

## 2. Sunucuyu oluştur

1. Oracle panelinde: **Menü (☰) → Compute → Instances → Create instance**.
2. **Name:** `durbun-bot`.
3. **Image:** `Change image` → **Canonical Ubuntu 22.04** (ya da 24.04).
4. **Shape:** `Change shape` →
   - tercihen **Ampere → VM.Standard.A1.Flex**: 1 OCPU, 6 GB RAM (ücretsiz). "Out of capacity" hatası verirse bir süre sonra tekrar dene ya da
   - **Specialty and previous generation → VM.Standard.E2.1.Micro** (ücretsiz, 1 GB RAM; bot için yeterli).
5. **Add SSH keys:** `Generate a key pair for me` → **Save private key** düğmesine bas. İnen dosya (ör. `ssh-key-2026-12-01.key`) sunucuya girmenin anahtarıdır; kaybetme, kimseyle paylaşma.
6. **Create**. Birkaç dakika sonra durum **RUNNING** olur. Sayfadaki **Public IP address** değerini not et (ör. `141.147.x.x`).

## 3. Sunucuya bağlan (Windows)

1. İnen anahtar dosyasını `C:\Users\ACER\.ssh\` klasörüne taşı (klasör yoksa oluştur) ve adını `oracle.key` yap.
2. **Başlat → "PowerShell"** aç ve anahtarın izinlerini düzelt (bir kez):
   ```powershell
   icacls $env:USERPROFILE\.ssh\oracle.key /inheritance:r /grant:r "$($env:USERNAME):(R)"
   ```
3. Bağlan (IP'yi kendi IP'nle değiştir):
   ```powershell
   ssh -i $env:USERPROFILE\.ssh\oracle.key ubuntu@141.147.x.x
   ```
   İlk bağlantıda "Are you sure you want to continue connecting" sorusuna `yes` yaz.

## 4. Botu kur (tek komut)

Sunucuya bağlıyken bunu yapıştırıp Enter'a bas:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/kiliseavcisi/bakal-m/ccr-d745af46-qu42aj/durbun-bot/sunucu/kurulum.sh)
```

- Betik Python'u kurar, botu indirir, Telegram token'ını sorar (bilgisayardaki kurulumla aynı: token'ı yapıştır, Telegram'da bota /start yaz, Enter).
- Dört modeli (mustafa, kalite, kutu, mtf) servis olarak başlatır. Sunucu yeniden açılsa ya da bot hata verse kendiliğinden yeniden çalışır.
- Telegram'a her model için "🧪 Canlı kâğıt üstünde test başladı" mesajı gelir.

**Önemli:** Aynı Telegram botunu bilgisayardaki pencereler de kullanıyorsa, sunucu çalışınca bilgisayardaki pencereleri kapat; yoksa her mesaj iki kez gelir.

## 5. Günlük kullanım (sunucuya bağlanıp)

| Komut | Ne yapar |
|---|---|
| `bot-durum` | modeller çalışıyor mu (`active` = çalışıyor) |
| `bot-rapor` | dört modelin sonuçları |
| `bot-log mustafa` | Mustafa modelinin canlı kaydı (çıkmak için Ctrl+C) |
| `bot-guncelle` | yeni sürümü indir ve yeniden başlat |
| `bot-durdur` | hepsini durdur (tekrar başlatmak: `bot-guncelle`) |
| `nano ~/bakal-m/durbun-bot/.env` | ayarları değiştir (Ctrl+O kaydet, Ctrl+X çık; sonra `bot-guncelle`) |

Sadece bazı modelleri çalıştırmak için: `MODELLER="mustafa kalite" bot-guncelle` yerine kurulum komutunun başına `MODELLER="mustafa kalite"` yaz.

## Sorun giderme

- **Telegram'a mesaj gelmiyor:** `bot-log mustafa` ile kayda bak. `Binance` / `vadeli` hatası varsa sunucunun bölgesi ABD olabilir (yeni hesap gerekir).
- **"Out of capacity":** A1 sunucular bazı saatlerde dolu olur; E2.1.Micro seç ya da birkaç saat sonra dene.
- **Oracle "idle" (boşta) uyarısı:** Always Free sunucular uzun süre neredeyse hiç işlemci kullanmazsa geri alınabiliyor. Bot sürekli çalıştığı için genelde sorun olmaz; uyarı e-postası gelirse haber ver.
