#!/usr/bin/env bash
# Uygulamanın demo kopyasını hazırlar: hazirla.sh UYGULAMA_KLASORU KOPYA. Aslına dokunmaz. 43b3e9e öncesi sürümde örnek adı ve talep metnini de değiştirir; yenisinde bunlar hazır.
set -euo pipefail
[ -e "$2" ] && { echo "Hedef zaten var: $2"; exit 1; }
cp -r "$1" "$2"
sed -i 's/^Kafana Београд;810123457;po;Mitrovicë/Kafe Lulja;810123457;po;Pejë/' "$2/samples/musteriler.csv"
sed -i "s/'Aralık enerji faturaları', 'Lütfen Aralık ayına ait elektrik ve su faturalarının fotoğrafını yükleyin.'/'Faturat e energjisë, dhjetor', 'Ju lutem dërgoni fotografitë e faturave të rrymës dhe ujit për dhjetor.'/" "$2/src/seed.ts"
grep -q 'Kafe Lulja' "$2/samples/musteriler.csv" && grep -q 'Faturat e energjisë' "$2/src/seed.ts" || { echo 'Örnek veri değiştirilemedi'; exit 1; }
