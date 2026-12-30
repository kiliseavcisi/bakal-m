// SATICI İÇİN, bir kez: abonelik imza anahtarı üretir (docs/ABONELIK_V7.md §2A). Gizli anahtar depoya ve müşteriye VERİLMEZ.
// ANAHTAR_PAROLASI=... node scripts/abonelik-anahtar.mjs KLASOR
import { generateKeyPairSync } from 'node:crypto';
import { existsSync, realpathSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

/** Klasör ya da üstlerinden biri git deposuysa true: depo herkese açık. */
const inRepo = (d) => existsSync(join(d, '.git')) || (dirname(d) !== d && inRepo(dirname(d)));
try {
  const dir = process.argv[2]; const pass = process.env.ANAHTAR_PAROLASI ?? '';
  if (!dir || !existsSync(dir)) throw new Error('Kullanım: abonelik-anahtar.mjs KLASOR (var olan bir klasör)');
  if (inRepo(realpathSync(dir))) throw new Error('Bu klasör bir git deposunun içinde; gizli anahtar oraya yazılmaz');
  if (pass.length < 12) throw new Error('ANAHTAR_PAROLASI en az 12 karakter olmalı');
  const { publicKey, privateKey } = generateKeyPairSync('ed25519');
  const file = join(dir, 'defteri-abonelik-gizli.pem');
  writeFileSync(file, privateKey.export({ type: 'pkcs8', format: 'pem', cipher: 'aes-256-cbc', passphrase: pass }), { mode: 0o600, flag: 'wx' }); // varsa üzerine yazmaz
  console.log(`TAMAM: ${file}\nAçık anahtar (app/src/core/abonelik-ayar.ts, PUBLIC_KEYS): ${publicKey.export({ format: 'jwk' }).x}\nDosyayı ve parolayı ayrı yerlerde saklayın. Kaybolursa yeni abonelik kodu üretilemez.`);
} catch (e) { console.error('HATA: ' + (e.code === 'EEXIST' ? 'Bu klasörde anahtar zaten var; üzerine yazılmadı' : e.message)); process.exit(1); }
