"""SQLite kalici durum. Guncellemede silinmez (%APPDATA%\\KutuBot)."""
import sqlite3, json, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades(
 id INTEGER PRIMARY KEY AUTOINCREMENT, setup_id TEXT UNIQUE, symbol TEXT, box_tf TEXT,
 confirm_tf TEXT, direction TEXT, pattern TEXT, entry REAL, stop REAL, stop0 REAL,
 qty REAL, leverage REAL, status TEXT, opened_at INTEGER, closed_at INTEGER,
 exit_price REAL, exit_reason TEXT, r_result REAL, ml_p REAL, meta TEXT);
CREATE TABLE IF NOT EXISTS orders(
 id INTEGER PRIMARY KEY AUTOINCREMENT, setup_id TEXT UNIQUE, symbol TEXT, direction TEXT,
 entry REAL, stop REAL, box_tf TEXT, created_at INTEGER, expires_at INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS real_orders(
 setup_id TEXT PRIMARY KEY, symbol TEXT, side TEXT, order_id INTEGER, stop_id INTEGER,
 qty REAL, status TEXT, created_at INTEGER);
CREATE TABLE IF NOT EXISTS equity(ts INTEGER, balance REAL, day_r REAL);
CREATE TABLE IF NOT EXISTS logs(ts INTEGER, level TEXT, msg TEXT);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA); self.db.commit()

    def q(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def x(self, sql, args=()):
        self.db.execute(sql, args); self.db.commit()

    def log(self, level, msg):
        self.x("INSERT INTO logs VALUES(?,?,?)", (int(time.time() * 1000), level, msg))

    def open_trades(self):
        return self.q("SELECT * FROM trades WHERE status='acik' ORDER BY opened_at DESC")

    def closed_trades(self, limit=200):
        return self.q("SELECT * FROM trades WHERE status='kapali' ORDER BY closed_at DESC LIMIT ?", (limit,))

    def pending(self):
        return self.q("SELECT * FROM orders WHERE status='bekliyor'")

    def has_order(self, setup_id):
        return bool(self.q("SELECT 1 FROM orders WHERE setup_id=?", (setup_id,)))

    def add_signal(self, o):
        self.add_order(o)
        self.x("UPDATE orders SET status='sinyal' WHERE setup_id=?", (o["setup_id"],))

    def add_order(self, o):
        self.x("""INSERT OR IGNORE INTO orders(setup_id,symbol,direction,entry,stop,box_tf,
                  created_at,expires_at,status) VALUES(?,?,?,?,?,?,?,?,'bekliyor')""",
               (o["setup_id"], o["symbol"], o["direction"], o["entry"], o["stop"],
                o["box_tf"], o["created_at"], o["expires_at"]))

    def fill_order(self, t):
        self.x("UPDATE orders SET status='doldu' WHERE setup_id=?", (t["setup_id"],))
        self.x("""INSERT OR IGNORE INTO trades(setup_id,symbol,box_tf,confirm_tf,direction,
                  pattern,entry,stop,stop0,qty,leverage,status,opened_at,meta)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,'acik',?,?)""",
               (t["setup_id"], t["symbol"], t["box_tf"], t["confirm_tf"], t["direction"],
                t["pattern"], t["entry"], t["stop"], t["stop"], t["qty"], t["leverage"],
                t["opened_at"], json.dumps(t.get("meta", {}), ensure_ascii=False)))

    def real_add(self, sid, symbol, side, order_id, qty):
        self.x("INSERT OR REPLACE INTO real_orders VALUES(?,?,?,?,NULL,?,'giris',?)",
               (sid, symbol, side, order_id, qty, int(time.time() * 1000)))

    def real_list(self, status):
        return self.q("SELECT * FROM real_orders WHERE status=?", (status,))

    def real_get(self, sid):
        r = self.q("SELECT * FROM real_orders WHERE setup_id=?", (sid,)); return r[0] if r else None

    def real_set(self, sid, **kw):
        for k, v in kw.items():
            self.x(f"UPDATE real_orders SET {k}=? WHERE setup_id=?", (v, sid))

    def update_stop(self, sid, stop):
        self.x("UPDATE trades SET stop=? WHERE setup_id=?", (stop, sid))

    def close_trade(self, sid, price, reason, r, ts):
        self.x("""UPDATE trades SET status='kapali',exit_price=?,exit_reason=?,r_result=?,
                  closed_at=? WHERE setup_id=?""", (price, reason, r, ts, sid))

    def day_r(self, since_ms):
        row = self.db.execute("SELECT COALESCE(SUM(r_result),0) s FROM trades WHERE closed_at>=?",
                              (since_ms,)).fetchone()
        return float(row["s"])
