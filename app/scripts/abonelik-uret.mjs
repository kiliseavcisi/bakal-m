// SATICI İÇİN, her ödemede: büroya gönderilecek abonelik kodunu üretir (docs/ABONELIK_V7.md §2C).
// ANAHTAR_PAROLASI=... node scripts/abonelik-uret.mjs --anahtar DOSYA --musteri DFT-XXXX-XXXX-XXXX --baslangic YYYY-AA-GG [--yil 1 | --son-gun YYYY-AA-GG]
import { createPrivateKey, randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { lastDayOf, parseOfficeNo, signLicence } from '../src/core/abonelik.ts';
import { isValidDate, todayLocalDate } from '../src/core/dates.ts';

try {
  const { values: a } = parseArgs({ options: { anahtar: { type: 'string' }, musteri: { type: 'string' }, baslangic: { type: 'string' }, yil: { type: 'string' }, 'son-gun': { type: 'string' } } });
  if (!a.anahtar || !a.musteri || !a.baslangic) throw new Error('Kullanım: abonelik-uret.mjs --anahtar DOSYA --musteri DFT-... --baslangic YYYY-AA-GG [--yil 1 | --son-gun YYYY-AA-GG]');
  const office = parseOfficeNo(a.musteri); if (!office) throw new Error('Müşteri numarası hatalı; bürodan yeniden isteyin');
  if (!isValidDate(a.baslangic)) throw new Error('Başlangıç tarihi geçersiz');
  if (a.yil && a['son-gun']) throw new Error('Yıl ve son gün birlikte verilmez');
  const years = Number(a.yil ?? 1); if (!Number.isInteger(years) || years < 1 || years > 3) throw new Error('Yıl 1, 2 ya da 3 olmalı');
  const until = a['son-gun'] ?? lastDayOf(a.baslangic, years); const issued = todayLocalDate();
  if (until < issued) throw new Error('Son gün geçmişte kalıyor');
  let key; try { key = createPrivateKey({ key: readFileSync(a.anahtar), passphrase: process.env.ANAHTAR_PAROLASI ?? '' }); } catch { throw new Error('Gizli anahtar açılamadı: dosya ya da parola yanlış'); }
  const code = signLicence(key, { v: 1, id: randomBytes(8).toString('hex'), office, from: a.baslangic, until, issued });
  console.log(`Müşteri: ${office}\nBaşlangıç: ${a.baslangic}\nSon gün (dahil): ${until}\n\n${code}`);
} catch (e) { console.error('HATA: ' + e.message); process.exit(1); }
