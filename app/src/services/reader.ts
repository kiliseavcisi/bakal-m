// Arka plan okuma sırası (docs/GELISTIRME_V2.md §2I): tek iş, en çok 200 bekleyen; hata akışı bozmaz.
export class ReadQueue {
  private q: Array<() => Promise<unknown>> = [];
  private busy = false;
  readonly cap: number;
  constructor(cap = 200) { this.cap = cap; }
  get size(): number { return this.q.length + (this.busy ? 1 : 0); }
  add(job: () => Promise<unknown>): boolean {
    if (this.size >= this.cap) return false; // inceleme açılınca okunur
    this.q.push(job);
    void this.run();
    return true;
  }
  private async run(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    for (let j = this.q.shift(); j; j = this.q.shift()) {
      try { await j(); } catch { /* okunamadı: inceleme açılınca yeniden denenir, nedeni orada gösterilir */ }
    }
    this.busy = false;
  }
}
