#!/usr/bin/env bash
# Dürbün botunu bir Linux sunucuya (Oracle Cloud, Hetzner vb., Ubuntu) kurar ve 7/24 çalıştırır.
# Kullanım (sunucuda):
#   bash <(curl -fsSL https://raw.githubusercontent.com/kiliseavcisi/bakal-m/ccr-d745af46-qu42aj/durbun-bot/sunucu/kurulum.sh)
# Tekrar çalıştırmak güvenlidir: kodu günceller, .env'e dokunmaz, servisleri yeniden başlatır.
set -euo pipefail

DAL="${DAL:-ccr-d745af46-qu42aj}"
DIZIN="${DIZIN:-$HOME/bakal-m}"
MODELLER="${MODELLER:-sade}"
KULLANICI="$(id -un)"
BOT="$DIZIN/durbun-bot"

echo "==> 1/5 Gerekli paketler kuruluyor (python, git)..."
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-venv python3-pip git tzdata >/dev/null
sudo timedatectl set-timezone Europe/Istanbul 2>/dev/null || true

echo "==> 2/5 Bot dosyaları indiriliyor..."
if [ -d "$DIZIN/.git" ]; then
  git -C "$DIZIN" fetch -q origin "$DAL"
  git -C "$DIZIN" checkout -q "$DAL"
  git -C "$DIZIN" reset -q --hard "origin/$DAL"
else
  git clone -q -b "$DAL" https://github.com/kiliseavcisi/bakal-m "$DIZIN"
fi

echo "==> 3/5 Python ortamı hazırlanıyor..."
python3 -m venv "$BOT/.venv"
"$BOT/.venv/bin/pip" install -q --upgrade pip
"$BOT/.venv/bin/pip" install -q -r "$BOT/requirements.txt"

echo "==> 4/5 Telegram ayarı..."
if [ ! -f "$BOT/.env" ]; then
  (cd "$BOT" && "$BOT/.venv/bin/python" kurulum.py)
fi
if [ ! -f "$BOT/.env" ]; then
  echo "HATA: .env oluşmadı. Komutu tekrar çalıştır."; exit 1
fi

echo "==> 5/5 Servisler kuruluyor (sunucu yeniden açılsa da kendiliğinden çalışır)..."
sudo tee /etc/systemd/system/durbun@.service >/dev/null <<UNIT
[Unit]
Description=Durbun bot (%i)
After=network-online.target
Wants=network-online.target

[Service]
User=$KULLANICI
WorkingDirectory=$BOT
Environment=PYTHONUNBUFFERED=1
ExecStart=$BOT/.venv/bin/python sade.py
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
UNIT

# kısa komutlar
sudo tee /usr/local/bin/bot-durum >/dev/null <<SH
#!/usr/bin/env bash
for m in $MODELLER; do printf "%-8s " "\$m"; systemctl is-active durbun@\$m; done
SH
sudo tee /usr/local/bin/bot-rapor >/dev/null <<SH
#!/usr/bin/env bash
cd "$BOT"
for m in $MODELLER; do .venv/bin/python sade.py --rapor; done
SH
sudo tee /usr/local/bin/bot-log >/dev/null <<SH
#!/usr/bin/env bash
# kullanım: bot-log   (çıkmak için Ctrl+C)
journalctl -u "durbun@\${1:-sade}" -n 50 -f
SH
sudo tee /usr/local/bin/bot-guncelle >/dev/null <<SH
#!/usr/bin/env bash
bash <(curl -fsSL https://raw.githubusercontent.com/kiliseavcisi/bakal-m/$DAL/durbun-bot/sunucu/kurulum.sh)
SH
sudo tee /usr/local/bin/bot-durdur >/dev/null <<SH
#!/usr/bin/env bash
for m in $MODELLER; do sudo systemctl stop durbun@\$m; done; bot-durum
SH
sudo chmod +x /usr/local/bin/bot-durum /usr/local/bin/bot-rapor /usr/local/bin/bot-log /usr/local/bin/bot-guncelle /usr/local/bin/bot-durdur

sudo systemctl daemon-reload
# eski sürümün servisleri aynı Telegram botunu kullanır: kapat
for m in mustafa kalite kutu mtf; do sudo systemctl disable -q --now "durbun@$m" 2>/dev/null || true; done
for m in $MODELLER; do
  sudo systemctl enable -q "durbun@$m"
  sudo systemctl restart "durbun@$m"
done
sleep 3
echo
echo "================ KURULUM TAMAM ================"
bot-durum
echo
echo "Telegram'a 'Bot başladı' mesajı gelmeli."
echo "Kısa komutlar:"
echo "  bot-durum      -> bot çalışıyor mu"
echo "  bot-rapor      -> sonuçlar"
echo "  bot-log        -> canlı kayıt (Ctrl+C ile çık)"
echo "  bot-guncelle   -> yeni sürümü indir ve yeniden başlat"
echo "  bot-durdur     -> hepsini durdur"
echo "Ayarlar: nano $BOT/.env  (değiştirdikten sonra: bot-guncelle)"
