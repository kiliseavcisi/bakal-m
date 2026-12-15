#!/usr/bin/env bash
# Gereksinimleri kurar ve doğrular: Node >=22.18, npm bağımlılıkları, Tesseract (eng+sqi+tur), pdftoppm (PDF için).
# Kullanım: bash kur.sh        (Debian/Ubuntu: apt için sudo ister; macOS: Homebrew)
set -euo pipefail
cd "$(dirname "$0")"

need_node() { node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=18)?0:1)' 2>/dev/null; }
if ! need_node; then
  echo "HATA: Node.js >= 22.18 gerekli (şu an: $(node -v 2>/dev/null || echo yok)). https://nodejs.org adresinden veya nvm ile kurun, sonra tekrar çalıştırın." >&2
  exit 1
fi

if ! command -v tesseract >/dev/null 2>&1 || ! command -v pdftoppm >/dev/null 2>&1; then
  echo "OCR araçları kuruluyor…"
  if command -v apt-get >/dev/null 2>&1; then
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO apt-get update -qq
    $SUDO apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-sqi tesseract-ocr-tur poppler-utils
  elif command -v brew >/dev/null 2>&1; then
    brew install tesseract tesseract-lang poppler
  else
    echo "UYARI: Paket yöneticisi bulunamadı. tesseract (eng, sqi, tur) ve poppler-utils'i elle kurun. OCR olmadan program yine çalışır (elle giriş)." >&2
  fi
fi

npm ci

echo; echo "── Doğrulama ──"
node -v
if command -v tesseract >/dev/null 2>&1; then
  L="$(tesseract --list-langs 2>&1)"
  for l in eng sqi tur; do echo "$L" | grep -qx "$l" && echo "tesseract dil $l: var" || echo "tesseract dil $l: EKSİK (OCR kalitesi düşer)"; done
else echo "tesseract: YOK (OCR elle girişe düşer)"; fi
command -v pdftoppm >/dev/null 2>&1 && echo "pdftoppm: var" || echo "pdftoppm: YOK (PDF OCR çalışmaz)"
npm test 2>&1 | grep -E "ℹ (pass|fail)"
echo; echo "Hazır. Çalıştırma:  DEMO_SEED=1 DEMO_PASSWORD='en-az-12-karakter' npm start"
