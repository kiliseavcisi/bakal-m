#!/usr/bin/env bash
# Gereksinimleri kurar ve doğrular: Node >=22.18, npm bağımlılıkları, okuma modelleri.
# Kullanım: bash kur.sh
set -euo pipefail
cd "$(dirname "$0")"

need_node() { node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=18)?0:1)' 2>/dev/null; }
if ! need_node; then
  echo "HATA: Node.js >= 22.18 gerekli (şu an: $(node -v 2>/dev/null || echo yok)). https://nodejs.org adresinden veya nvm ile kurun, sonra tekrar çalıştırın." >&2
  exit 1
fi

npm ci
npm run model   # okuma modelleri (31 MB, SHA-256 doğrulanır)

echo; echo "── Doğrulama ──"
node -v
npm test 2>&1 | grep -E "ℹ (pass|fail)"
echo; echo "Hazır. Çalıştırma:  DEMO_SEED=1 DEMO_PASSWORD='en-az-12-karakter' npm start"
