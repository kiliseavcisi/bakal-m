// İş parçacığı: modeli açık tutar, her istekte sayfaları okur. Belge ya da metin günlüğe YAZILMAZ.
import { parentPort, workerData } from 'node:worker_threads';
import { Motor } from './motor.ts';
import type { RawImage } from './motor.ts';
let motor: Promise<Motor> | null = null;
parentPort?.on('message', (m: { id: number; pages: Array<Uint8Array | RawImage> }) => {
  void (async () => {
    try {
      const e = await (motor ??= Motor.open(workerData as string)); const out = [];
      for (const p of m.pages) out.push(await e.page(p instanceof Uint8Array ? Buffer.from(p) : p));
      parentPort?.postMessage({ id: m.id, out });
    } catch { parentPort?.postMessage({ id: m.id, err: true }); }
  })();
});
