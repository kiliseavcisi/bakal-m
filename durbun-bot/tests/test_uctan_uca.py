"""Katalog 50: main ve tur gerçekten çalıştırılır (sahte borsa, sahte veri, sahte Telegram). Parçaların bota bağlı olduğunu sınar."""
import json
import logging

import pytest

import cuzdan
import data
import sade
from test_cuzdan import SahteBorsa
from test_sade import Tg, kurulum, mum


class Dur(BaseException):
    pass


@pytest.fixture
def sahne(tmp_path, monkeypatch):
    """calistir(tur_sonu) → main'i döndürür; tur_sonu(n) her turdan sonra çağrılır, Dur fırlatınca program biter."""
    c, m, simdi = kurulum()
    saat = [simdi / 1000 + 3]
    b, tg = SahteBorsa(), Tg()
    b._bilgi["AAAUSDT"] = dict(b._bilgi["ETHUSDT"])
    mumlar = []                                                        # takip için 1m mumlar
    for ad, v in (("TELEGRAM_BOT_TOKEN", "1:GIZLI"), ("TELEGRAM_CHAT_ID", "1"), ("CUZDAN_MOD", "demo"), ("CUZDAN_RISK", "1"),
                  ("GRAFIK", "0")):
        monkeypatch.setenv(ad, v)
    for ad in ("TOP_N", "KASA", "CUZDAN_TOPLAM", "CUZDAN_ACIK", "CUZDAN_YER", "CUZDAN_EN_COK", "CUZDAN_GUNLUK_ZARAR", "CUZDAN_KALDIRAC", "WEB_URL"):
        monkeypatch.delenv(ad, raising=False)
    monkeypatch.setattr(sade, "load_env", lambda: None)
    for ad, dosya in (("HERE", ""), ("DURUM", "canli_state_sade.json"), ("ISLEM", "canli_islemler_sade.csv"), ("LOG", "log.txt")):
        monkeypatch.setattr(sade, ad, tmp_path / dosya)
    monkeypatch.setattr(cuzdan, "ACIL_DOSYA", tmp_path / "acil.json")
    monkeypatch.setattr(cuzdan, "DOLUM_DOSYA", tmp_path / "canli_dolum_sade.csv")
    monkeypatch.setattr(cuzdan, "anahtar_oku", lambda m: ("k" * 20, "s" * 20))
    monkeypatch.setattr(cuzdan, "Borsa", lambda *a, **k: b)
    monkeypatch.setattr(sade, "Telegram", lambda *a: tg)
    sarili = []
    monkeypatch.setattr(sade, "Postaci", lambda t: sarili.append(t) or t)      # sırası test_telegram'da; burada mesajlar anında görülsün
    tg.tanitim_ayarla = lambda: None
    monkeypatch.setattr(sade.sys, "argv", ["sade.py"])
    import kagit
    monkeypatch.setattr(kagit, "DURUM", tmp_path / "canli_kagit.json")
    monkeypatch.setattr(kagit, "ISLEM", tmp_path / "canli_kagit_islemler.csv")
    monkeypatch.setattr(kagit.Kagit, "calis", lambda self: None)       # ağ işi yok; kendi testleri test_kagit'te
    monkeypatch.setattr(sade.time, "time", lambda: saat[0])
    monkeypatch.setattr(sade.Bot, "ele", lambda self, s, k: k.update(pay=0.5) or "")
    monkeypatch.setattr(data, "saat_esitle", lambda: 0)
    monkeypatch.setattr(data, "_SAAT", [0])
    monkeypatch.setattr(data, "_SAAT_KONTROL", [0.0, None])
    monkeypatch.setattr(data, "son_fiyat", lambda s: 104.6)
    monkeypatch.setattr(data, "binance_universe", lambda *a: ["AAAUSDT"])
    monkeypatch.setattr(data, "binance_ticks", lambda: {})
    monkeypatch.setattr(data, "fetch_artimli", lambda sym, tf, n, taze=None: {"1d": c, "1h": m}.get(tf, [])[-n:])
    monkeypatch.setattr(data, "fetch_beri", lambda sym, tf, bas: list(mumlar))
    kok = logging.getLogger()
    eski, seviye = [], kok.level

    def calistir(tur_sonu):
        n = [0]

        def uyku(sn):
            if sn < 3:
                return
            n[0] += 1
            assert n[0] < 30, "beklenen sonuç gelmedi"
            saat[0] += 60
            tur_sonu(n[0])
        monkeypatch.setattr(sade.time, "sleep", uyku)
        if sade._KILIT[0]:
            sade._KILIT[0].close()                                     # önceki "program" kapandı
        eski[:] = eski or kok.handlers[:]
        kok.handlers[:] = []                                           # main kendi log dosyasını kursun
        try:
            with pytest.raises(Dur):
                sade.main()
            assert sarili.pop() is tg                                  # 131: bot Telegram'ı doğrudan beklemez
        finally:
            for h in kok.handlers:
                h.close()
            kok.handlers[:], kok.level = eski, seviye
    calistir.__dict__.update(b=b, tg=tg, saat=saat, mumlar=mumlar, yol=tmp_path)
    yield calistir
    if sade._KILIT[0]:
        sade._KILIT[0].close()
        sade._KILIT[0] = None


def durum(s):
    return json.loads((s.yol / "canli_state_sade.json").read_text(encoding="utf-8"))


def stoplar(b):
    return [a["tetik"] for a in b.algolar.values() if a["durum"] == "NEW"]


def dakika(s, *f):
    """Son dakikaya bir 1m mum: (açılış, tepe, dip, kapanış)."""
    s.mumlar.append(mum(int(s.saat[0] // 60 - 1) * 60_000, *f))


def test_emirden_kapanisa(sahne):
    b = sahne.b

    def tur(n):
        if n == 1:                                                     # tarama: emir ve stop borsada
            assert [e["fiyat"] for e in b.emirler.values()] == [104.91] and len(stoplar(b)) == 1
            assert len(durum(sahne)["setups"]) == 1 and durum(sahne)["borsa_belirsiz"] == {}
            b.doldur(1)
            sahne.saat[0] += 60
            dakika(sahne, 104.6, 105, 104, 104.5)
        elif n == 2:                                                   # doldu: TP1 ve son hedef, stop yerinde
            assert sum(e["adet"] for e in b.emirler.values() if e["reduce"]) == b.emirler[1]["adet"] and len(stoplar(b)) == 1
            dakika(sahne, 101, 101.2, 90, 91)                          # kâğıt stop oldu, borsada pozisyon duruyor
        elif n == 3:
            assert b.poz["AAAUSDT"] == 0 and stoplar(b) == [] and durum(sahne)["borsa"] == {}
            assert [r["sonuc"] for r in sade.islemler()] == ["STOP"]
            q, t = str(b.emirler[1]["adet"]), int((sahne.saat[0] - 120) * 1000)
            b.islem = [{"id": i, "time": t + i, "side": s, "qty": q, "price": p, "commission": "0", "commissionAsset": "USDT"}
                       for i, (s, p) in enumerate((("BUY", "104.7"), ("SELL", "99.5")))]
        elif n == 6:                                                   # B9: gerçek dolum kâğıttaki kayıtla aynı anahtarla yazıldı
            (d,) = cuzdan.dolumlar()
            assert d["key"] == sade.islemler()[0]["key"] and float(d["borsa_r"]) < -1 and durum(sahne)["borsa_dolum"] == []
            raise Dur
    sahne(tur)


def test_kapanip_acilma(sahne):
    """Emir verildi, bot kapandı, emir bot kapalıyken doldu, bot açıldı: pozisyon hep stopluydu, hedef açılışta kondu."""
    b = sahne.b

    def ilk(n):
        raise Dur
    sahne(ilk)
    b.doldur(1)
    assert len(stoplar(b)) == 1                                        # bot kapalı, stop borsada
    sahne.saat[0] += 3 * 3600
    dakika(sahne, 104.6, 105, 104, 104.5)

    def tekrar(n):
        assert sum(e["reduce"] for e in b.emirler.values()) == 2 and len(stoplar(b)) == 1
        assert any("çalışmadı" in m for m in sahne.tg.s)
        raise Dur
    sahne(tekrar)
    assert sum(not e["reduce"] for e in b.emirler.values()) == 1       # ikinci emir yok


def test_ikinci_bot_baslamaz(sahne, monkeypatch):
    monkeypatch.setattr(sade, "tek_bot", lambda: False)
    with pytest.raises(SystemExit) as e:
        sade.main()
    assert "zaten çalışıyor" in str(e.value)


def test_kural_degisince_acilis(sahne):
    """24: açılışta eski kuralın dolmamış emri (borsadakiyle birlikte) silinir, sonuç dosyası arşivlenir."""
    def ilk(n):
        raise Dur
    sahne(ilk)
    st = durum(sahne)
    for r in st["setups"].values():
        r["kurgu"], r["setup"]["stage"] = "eski", sade.EMIR
    (sahne.yol / "canli_state_sade.json").write_text(json.dumps(st), encoding="utf-8")
    sade.ISLEM.write_text("a,b\n1,2\n", encoding="utf-8")
    sahne(ilk)
    assert sahne.b.emirler[1]["status"] == "CANCELED" and stoplar(sahne.b) == []
    assert list(sahne.yol.glob("canli_islemler_sade_eski_*.csv")) and any("Kural değişti" in m for m in sahne.tg.s)


def test_borsa_kapatma_baglantilari(sahne, monkeypatch):
    """21 ve 22: veri kesilince ve 14 gün dolunca borsadaki pozisyon da kapanır."""
    b = sahne.b
    monkeypatch.setattr(sade, "VERISIZ_TUR", 2)

    def tur(n):
        if n == 1:
            b.doldur(1)
        elif n == 5:
            assert b.poz["AAAUSDT"] == 0 and durum(sahne)["borsa"] == {} and any("veri gelmiyor" in m for m in sahne.tg.s)
            raise Dur
    sahne(tur)


def test_sure_dolunca_borsa_kapanir(sahne, monkeypatch):
    b = sahne.b
    monkeypatch.setattr(sade, "HEDEF", (8.0, 1 / 1440))

    def tur(n):
        if n == 1:
            b.doldur(1)
            sahne.saat[0] += 60
            dakika(sahne, 104.6, 105, 104, 104.5)
        elif n == 2:
            assert b.poz["AAAUSDT"] == 0 and [r["sonuc"] for r in sade.islemler()] == ["SÜRE"]
            assert any("süre doldu" in m for m in sahne.tg.s)
            raise Dur
    sahne(tur)


def test_tur_hatasi_programi_durdurmaz_token_gizli(sahne, monkeypatch):
    """9 ve 4: tur içinde beklenmeyen hata log'a tokensız yazılır, program sürer."""
    asil, k = sade.Bot.takip, [0]

    def bozuk(self):
        k[0] += 1
        if k[0] == 1:
            raise RuntimeError("https://api.telegram.org/bot1:GIZLI/x")
        return asil(self)
    monkeypatch.setattr(sade.Bot, "takip", bozuk)

    def tur(n):
        if n == 2:
            raise Dur
    sahne(tur)
    log = (sahne.yol / "log.txt").read_text(encoding="utf-8")
    assert "Tur hatası" in log and "Traceback" in log and "GIZLI" not in log and len(sahne.b.emirler) == 1


def test_uzun_taramada_borsa_izlenir(sahne, monkeypatch):
    """Tarama uzarsa her 20 coinde bir cüzdan turu yapılır."""
    monkeypatch.setattr(data, "binance_universe", lambda *a: ["AAAUSDT"] + [f"C{i}USDT" for i in range(45)])
    sayi, asil = [0], cuzdan.Uygulayici.tick

    def tick(self, setups, tarama=False):
        sayi[0] += 1
        return asil(self, setups, tarama)
    monkeypatch.setattr(cuzdan.Uygulayici, "tick", tick)

    def tur(n):
        assert sayi[0] == 4                                            # 3 parça + tur sonu
        raise Dur
    sahne(tur)


def test_dolmayan_emir_suresi_bitince(sahne):
    """B7, 60: borsa emri 15 dakikada dolmazsa emir ve stop silinir; kâğıttaki işlem sürer."""
    b = sahne.b

    def tur(n):
        if n == 1:
            sahne.saat[0] += 15 * 60
        elif n == 2:
            assert b.emirler[1]["status"] == "CANCELED" and stoplar(b) == [] and len(durum(sahne)["setups"]) == 1
            assert sum("15 dakikada dolmadı" in m for m in sahne.tg.s) == 1
            raise Dur
    sahne(tur)


def test_yasak_acilista_beklenir(sahne, monkeypatch):
    """51: bot yasaklıyken kapanıp açıldı: süre dosyadan okunur, sahibine söylenir."""
    (sahne.yol / "canli_yasak.json").write_text(json.dumps({"bitis": sahne.saat[0] + 1200}), encoding="utf-8")
    monkeypatch.setattr(data, "_FREN", [0.0])
    monkeypatch.setattr(data, "_YASAK", [0.0])

    def tur(n):
        assert data.yasak_kalan() > 1000 and any("20 dakika daha bekletiyor" in m for m in sahne.tg.s)
        raise Dur
    sahne(tur)


def test_sahip_kuyrugu_her_turda(sahne):
    """39: bekleyen uyarılar her turda yeniden denenir."""
    say = [0]
    sahne.tg.sahip_kuyrugu = lambda: say.__setitem__(0, say[0] + 1)

    def tur(n):
        if n == 2:
            assert say[0] == 2
            raise Dur
    sahne(tur)
