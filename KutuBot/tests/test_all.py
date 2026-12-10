import os, sys, tempfile, unittest, json
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from live import stats, notifier, tgbot
from live.state import Store
from config import Settings
import secrets_store, hmac, hashlib


def tr(i, r, sym="BTCUSDT", tf="1h", d="long", ts=None, usdt=None):
    ts = ts or 1_700_000_000_000 + i * 86_400_000
    return dict(setup_id=f"s{i}", symbol=sym, box_tf=tf, direction=d, pattern="durbun", status="kapali",
                opened_at=ts - 3_600_000, closed_at=ts, r_result=r, net_usdt=usdt if usdt is not None else r * 10)


class StatsTest(unittest.TestCase):
    def test_summary(self):
        rows = [tr(0, 2), tr(1, -1), tr(2, -1), tr(3, 3)]
        s = stats.summary(rows)
        self.assertEqual(s["islem"], 4); self.assertEqual(s["toplam_R"], 3)
        self.assertEqual(s["kazanc_%"], 50.0); self.assertEqual(s["en_uzun_kayip"], 2)
        self.assertEqual(s["max_dd_R"], -2); self.assertEqual(s["profit_factor"], 2.5)

    def test_breakdown_period_csv(self):
        rows = [tr(0, 2, "A"), tr(1, -1, "B"), tr(2, 1, "A")]
        b = stats.breakdown(rows, "symbol")
        self.assertEqual(b[0]["anahtar"], "A"); self.assertEqual(b[0]["toplam_R"], 3)
        self.assertEqual(len(stats.by_period(rows, "gun")), 3)
        self.assertIn("setup_id", stats.to_csv(rows).splitlines()[0])
        self.assertEqual(stats.summary([])["islem"], 0)


class StoreTest(unittest.TestCase):
    def test_wallet_net(self):
        st = Store(os.path.join(tempfile.mkdtemp(), "t.db"))
        st.wallet_add(100, 1, 90); self.assertEqual(st.wallet_series()[0]["wallet"], 100)
        st.x("INSERT INTO trades(setup_id,symbol,status) VALUES('a','X','acik')")
        st.set_net("a", 1.5); self.assertEqual(st.all_trades()[0]["net_usdt"], 1.5)


class NotifierTest(unittest.TestCase):
    def test_routes(self):
        s = Settings(telegram_chat_id="1,2", tg_routes=json.dumps({"2": ["hata"]}), telegram_token="t", telegram_enabled=True)
        self.assertEqual(notifier.chat_ids(s), ["1", "2"])
        self.assertEqual(notifier.routes(s).get("2"), ["hata"])


class CommandsTest(unittest.TestCase):
    def test_auth(self):
        s = Settings(telegram_chat_id="1", telegram_token="t")
        c = tgbot.Commands(lambda: None, lambda: s)
        self.assertEqual(c.handle(9, "/durum"), "Yetkisiz sohbet.")
        self.assertIn("Komutlar", c.handle(1, "/yardim"))


class SecretsTest(unittest.TestCase):
    def test_roundtrip(self):
        self.assertEqual(secrets_store.decrypt(secrets_store.encrypt("abc")), "abc")

    def test_hmac_vector(self):  # Binance dokumani ornegi
        q = ("symbol=LTCBTC&side=BUY&type=LIMIT&timeInForce=GTC&quantity=1&price=0.1&recvWindow=5000&timestamp=1499827319559")
        k = "NhqPtmdSJYdKjVHjA7PZj4Mge3R5YNiP1e3UZjInClVN65XAbvqqM6A7H5fATj0j"
        self.assertEqual(hmac.new(k.encode(), q.encode(), hashlib.sha256).hexdigest(),
                         "c8db56825ae71d6d79447849e617115f4a920fa2acdcab2b053c4b2838bd6b71")


if __name__ == "__main__":
    unittest.main()
