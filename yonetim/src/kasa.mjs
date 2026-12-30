// Tek şifreli dosya: gizli imza anahtarı ve bütün kayıtlar (docs/ABONELIK_YONETIMI_V10.md §2 A, C, J, N).
import { createCipheriv, createDecipheriv, createHash, randomBytes, scryptSync } from 'node:crypto';
import { closeSync, copyFileSync, existsSync, fsyncSync, mkdirSync, openSync, readFileSync, readdirSync, realpathSync, renameSync, rmSync, writeSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';

export class Hata extends Error { constructor(code, message) { super(message); this.code = code; } }
export const FILE = 'kasa.dfty';
const KEEP = 30;
const ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const sha = (b) => createHash('sha256').update(b).digest('hex');

export function newRecovery() { return [...randomBytes(28)].map((b) => ABC[b % 32]).join('').replace(/(.{4})(?=.)/g, '$1-'); }
const normRecovery = (s) => String(s).toUpperCase().replace(/[^0-9A-Z]/g, '').replace(/O/g, '0').replace(/[IL]/g, '1');
const seal = (key, plain, aad) => { const iv = randomBytes(12); const c = createCipheriv('aes-256-gcm', key, iv); c.setAAD(Buffer.from(aad)); const ct = Buffer.concat([c.update(plain), c.final()]); return { iv: iv.toString('base64'), tag: c.getAuthTag().toString('base64'), ct: ct.toString('base64') }; };
const open = (key, s, aad) => { const d = createDecipheriv('aes-256-gcm', key, Buffer.from(s.iv, 'base64'), { authTagLength: 16 }); d.setAAD(Buffer.from(aad)); d.setAuthTag(Buffer.from(s.tag, 'base64')); return Buffer.concat([d.update(Buffer.from(s.ct, 'base64')), d.final()]); };

/** Klasör ya da üstlerinden biri git deposuysa true: depo herkese açık. */
const inRepo = (d) => existsSync(join(d, '.git')) || (dirname(d) !== d && inRepo(dirname(d)));

export class Kasa {
  /** `n`: scrypt maliyeti; yalnız testler düşürür. */
  constructor(dir, { n = 2 ** 17 } = {}) { this.dir = dir; this.n = n; this.path = join(dir, FILE); this.copies = join(dir, 'kopyalar'); this.key = null; this.head = null; this.seen = ''; }
  exists() { return existsSync(this.path); }
  hasCopies() { return existsSync(this.copies) && readdirSync(this.copies).some((f) => f.endsWith('.dfty')); }
  #kdf(secret, salt, n) { return scryptSync(secret.normalize('NFC'), Buffer.from(salt, 'base64'), 32, { N: n, r: 8, p: 1, maxmem: 256 * n * 8 }); }
  #wrap(secret, aad) { const salt = randomBytes(16).toString('base64'); return { salt, n: this.n, ...seal(this.#kdf(secret, salt, this.n), this.key, aad) }; }

  create(password, data) {
    if (this.exists()) throw new Hata('VAR', 'Kayıt dosyası zaten var; üzerine yazılmadı');
    mkdirSync(this.dir, { recursive: true, mode: 0o700 });
    this.key = randomBytes(32); const code = newRecovery();
    this.head = { pw: this.#wrap(password, 'pw'), rc: this.#wrap(normRecovery(code), 'rc') };
    try { this.save(data); } catch (e) { this.close(); throw e; }
    return code;
  }
  /** Dosyayı çözer; kasanın durumunu değiştirmez. `how`: 'pw' | 'rc' */
  #read(path, secret, how) {
    let raw, j;
    try { raw = readFileSync(path); } catch { throw new Hata('OKUNAMADI', 'Kayıt dosyası okunamadı'); }
    try { j = JSON.parse(raw.toString('utf8')); if (j.app !== 'defteri-yonetim' || j.v !== 1 || !j.pw || !j.rc || !j.body) throw 0; for (const w of [j.pw, j.rc]) if (!Number.isInteger(w.n) || w.n < 2 || w.n > 2 ** 20) throw 0; } catch { throw new Hata('BOZUK', 'Kayıt dosyası bozuk. Yedekten açın; bu dosyaya dokunulmadı.'); }
    let key; try { key = open(this.#kdf(how === 'rc' ? normRecovery(secret) : secret, j[how].salt, j[how].n), j[how], how); } catch { throw new Hata('YANLIS', how === 'rc' ? 'Kurtarma kodu yanlış' : 'Parola yanlış'); }
    let data; try { data = JSON.parse(open(key, j.body, 'body').toString('utf8')); } catch { throw new Hata('BOZUK', 'Kayıt dosyası bozuk. Yedekten açın; bu dosyaya dokunulmadı.'); }
    return { key, head: { pw: j.pw, rc: j.rc }, data, seen: sha(raw) };
  }
  open(secret, how = 'pw') { const r = this.#read(this.path, secret, how); this.key = r.key; this.head = r.head; this.seen = r.seen; return r.data; }
  close() { this.key?.fill(0); this.key = null; this.head = null; this.seen = ''; }

  /** Geçici dosya → diske boşalt → eskiyi kopyalar/ içine al → yerine koy. Dosya son okumadan beri değişmişse yazmaz. */
  save(data) {
    if (!this.key) throw new Hata('KILITLI', 'Program kilitli');
    if (this.seen && (!this.exists() || sha(readFileSync(this.path)) !== this.seen)) throw new Hata('DEGISMIS', 'Kayıt dosyası başka bir yerde değişmiş. Kaydedilmedi; programı kilitleyip yeniden açın.');
    if (!this.seen && this.exists()) throw new Hata('VAR', 'Kayıt dosyası zaten var; üzerine yazılmadı');
    const text = JSON.stringify({ app: 'defteri-yonetim', v: 1, savedAt: new Date().toISOString(), ...this.head, body: seal(this.key, Buffer.from(JSON.stringify(data)), 'body') });
    const tmp = `${this.path}.yeni`;
    try {
      const fd = openSync(tmp, 'w', 0o600); try { writeSync(fd, text); fsyncSync(fd); } finally { closeSync(fd); }
      if (this.exists()) this.#keepOld();
      renameSync(tmp, this.path);
    } catch (e) { rmSync(tmp, { force: true, recursive: true }); throw new Hata('YAZILAMADI', `Kayıt yazılamadı (${e.code ?? 'bilinmeyen'}). Diskte yer olduğundan emin olun; değişiklik yapılmadı.`); }
    this.seen = sha(text);
  }
  #keepOld() {
    mkdirSync(this.copies, { recursive: true, mode: 0o700 });
    copyFileSync(this.path, join(this.copies, `kasa-${new Date().toISOString().replace(/[:.]/g, '-')}.dfty`));
    const all = readdirSync(this.copies).filter((f) => f.endsWith('.dfty')).sort(); for (const f of all.slice(0, -KEEP)) rmSync(join(this.copies, f), { force: true });
  }
  /** Sarmaları yeniler (parola ya da kurtarma kodu değişimi); yazılamazsa eskisi geçerli kalır. */
  rewrap(data, { password, recovery = false }) {
    const old = this.head; let code = null; this.head = { ...old };
    if (password) this.head.pw = this.#wrap(password, 'pw');
    if (recovery) { code = newRecovery(); this.head.rc = this.#wrap(normRecovery(code), 'rc'); }
    try { this.save(data); } catch (e) { this.head = old; throw e; }
    return code;
  }
  checkPassword(p) { try { open(this.#kdf(p, this.head.pw.salt, this.head.pw.n), this.head.pw, 'pw').fill(0); return true; } catch { return false; } }

  checkBackupDir(dir) {
    if (!dir || !existsSync(dir)) throw new Hata('YEDEK', 'Yedek klasörü bulunamadı');
    const real = realpathSync(dir); const own = existsSync(this.dir) ? realpathSync(this.dir) : resolve(this.dir);
    if (real === own || real.startsWith(own + sep)) throw new Hata('YEDEK', 'Programın kendi klasörü yedek olamaz; USB bellek gibi ayrı bir yer seçin');
    if (inRepo(real)) throw new Hata('YEDEK', 'Bu klasör bir git deposunun içinde; yedek oraya yazılmaz');
    return real;
  }
  /** Güncel dosyayı günün adıyla kopyalar ve geri okuyup karşılaştırır. */
  backup(dir, day) {
    const real = this.checkBackupDir(dir); const to = join(real, `defteri-yonetim-${day}.dfty`);
    try { const tmp = `${to}.yeni`; copyFileSync(this.path, tmp); if (sha(readFileSync(tmp)) !== this.seen) throw new Error('eşleşmiyor'); renameSync(tmp, to); } catch { throw new Hata('YEDEK', 'Yedek yazılamadı. Bellek takılı mı, yer var mı?'); }
    return to;
  }
  /** Önce yedeğin açıldığı denenir; var olan dosya silinmez, kopyalar/ içine alınır. */
  restore(from, secret, how) {
    const r = this.#read(from, secret, how); mkdirSync(this.dir, { recursive: true, mode: 0o700 });
    const tmp = `${this.path}.yeni`;
    try { copyFileSync(from, tmp); if (sha(readFileSync(tmp)) !== r.seen) throw new Error('eşleşmiyor'); if (this.exists()) this.#keepOld(); renameSync(tmp, this.path); } catch (e) { rmSync(tmp, { force: true, recursive: true }); throw new Hata('YAZILAMADI', `Yedek yerine konamadı (${e.code ?? e.message})`); }
    this.key = r.key; this.head = r.head; this.seen = r.seen; return r.data;
  }
}
