// Her işletim sisteminde (Windows dahil) tek komutla demo: npm run demo
// Yerel deneme içindir: parola verilmezse sabit demo parolası kullanılır ve ekrana yazılır. Barındırmada DEMO_PASSWORD verin.
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const [major, minor] = process.versions.node.split('.').map(Number);
if (major < 22 || (major === 22 && minor < 18)) {
  console.error(`HATA: Node.js >= 22.18 gerekli (şu an ${process.versions.node}). https://nodejs.org adresinden güncelleyin.`);
  process.exit(1);
}
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const env = { ...process.env };
env.DEMO_SEED ??= '1';
const given = Boolean(env.DEMO_PASSWORD);
env.DEMO_PASSWORD ??= 'demo-parola-2026';
env.PORT ??= '3000';
if (spawnSync(process.execPath, [join(root, 'scripts', 'model-indir.mjs')], { stdio: ['ignore', 'inherit', 'ignore'] }).status !== 0) console.log('Okuma modelleri indirilemedi; belgeler elle girilecek.');
console.log(`\nDemo başlıyor → http://127.0.0.1:${env.PORT}/   (telefon ekranı: /m)`);
console.log(`Giriş: muhasebeci@demo.local  /  parola: ${given ? '(DEMO_PASSWORD)' : env.DEMO_PASSWORD}`);
console.log('Veriyi sıfırlamak için "data" klasörünü silin. Durdurmak: Ctrl+C\n');
const child = spawn(process.execPath, [join(root, 'src', 'server.ts')], { cwd: root, env, stdio: 'inherit' });
child.on('exit', (code) => process.exit(code ?? 0));
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => child.kill(s));
