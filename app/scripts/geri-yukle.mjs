// Yedekten geri yükleme. Kurtarma kodu yalnız ortam değişkeniyle verilir (komut geçmişine düşmesin).
// KURTARMA_KODU=... node scripts/geri-yukle.mjs YEDEK_KLASORU HEDEF_KLASOR [yedek-....manifest]
// KURTARMA_KODU=... node scripts/geri-yukle.mjs YEDEK_KLASORU --yalniz-dogrula
import { listBackups, parseRecoveryCode, restoreBackup, verifyBackup } from '../src/services/backup.ts';

const [dir, target, pick] = process.argv.slice(2);
try {
  if (!dir || !target) throw new Error('Kullanım: geri-yukle.mjs YEDEK_KLASORU HEDEF_KLASOR [yedek adı]');
  const key = parseRecoveryCode(process.env.KURTARMA_KODU ?? '');
  const name = pick ?? listBackups(dir).at(-1);
  if (!name) throw new Error('Bu klasörde tamamlanmış yedek bulunamadı');
  if (target === '--yalniz-dogrula') console.log(`TAMAM: ${name} sağlam (${verifyBackup(dir, name, key).docs} belge)`);
  else { const m = restoreBackup(dir, name, key, target); console.log(`TAMAM: ${name} geri yüklendi (${m.docs.length} belge, tarih ${m.createdAt})`); }
} catch (e) { console.error('HATA: ' + e.message); process.exit(1); }
