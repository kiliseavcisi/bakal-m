// Unutulan büro parolası: yalnız bilgisayarın başında. YENI_PAROLA=... node scripts/parola-sifirla.mjs VERI_KLASORU
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { openDb } from '../src/db/db.ts';
import { resetPasswordLocally } from '../src/services/mfa.ts';

try {
  const p = join(process.argv[2] ?? '', 'muhasebe.db');
  if (!process.argv[2] || !existsSync(p)) throw new Error('Veri klasörü bulunamadı');
  const db = openDb(p);
  const email = resetPasswordLocally(db, process.env.YENI_PAROLA ?? '');
  db.close();
  console.log(`TAMAM: ${email} parolası değişti, iki adımlı giriş kapatıldı, oturumlar sonlandırıldı.`);
} catch (e) { console.error('HATA: ' + e.message); process.exit(1); }
