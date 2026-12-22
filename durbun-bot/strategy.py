"""Dürbün → ChoCh → geri test → giriş stratejisinin ortak kuralları.

Hem backtest.py (geçmiş veri) hem canli_test.py (canlı kâğıt üstünde işlem)
aynı fonksiyonu kullanır; böylece iki testin sonuçları karşılaştırılabilir.

Kurallar (yükseliş; düşüş tam tersi):
  1) Üst TF'de dürbün tamamlanır (pattern.detect).
  2) En fazla expire_bars üst TF mumu içinde alt TF'de aynı yönde ChoCh.
     Bu sürede fiyat dürbün dibinin altında kapanırsa iptal.
  3) H = ChoCh seviyesi, L = ChoCh'u yapan mumun dibi (stop="choch_mumu",
     varsayılan) ya da ChoCh hareketini başlatan dip (stop="dip").
     Stop = L'nin %stop_buffer altı. Stop mesafesi > %max_risk ise işlem yok.
  4) En fazla retest_bars alt TF mumu içinde H'ye dokunuş (%touch_tol) ve
     mum L'nin üstünde kapanırsa giriş. Dokunmadan tp_r kadar kaçarsa: kaçtı.
  5) Giriş "kapanis" = geri test mumunun kapanışı, "limit" = H.
     Hedef = giriş + tp_r × risk (exit="hedef"), ya da hedef yok ve alt TF'de
     ters yönde yapı kırılımında çıkış (exit="choch").
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from pattern import Candle, Signal
from structure import StructureEvent


@dataclass
class Params:
    expire_bars: int = 6
    retest_bars: int = 20
    touch_tol: float = 0.002
    stop_buffer: float = 0.002
    max_risk: float = 0.05
    tp_r: float = 2.0
    fee: float = 0.001
    max_hold_bars: int = 30 * 96  # 15m'de 30 gün
    entry: str = "kapanis"  # ya da "limit"
    exit: str = "hedef"  # "hedef" = sabit tp_r; "choch" = ters yönde yapı kırılımında çık;
    #                      "boy" = hedef, girişten dürbün boyunun boy_kat katı
    boy_kat: float = 2.0
    yildiz: bool = False  # Sabah/Akşam Yıldızı filtresi (pattern.is_star)
    model: str = "choch"  # "choch" = alt TF ChoCh + geri test; "test" = dürbün gövde çizgisine test;
    #                       "hemen" = formasyon kapanınca sonraki mum açılışından giriş, ATR stop
    hacim: float = 0.0  # >0: 4. mum hacmi, önceki 20 mum ortalamasının en az bu katı
    seviye: bool = False  # dürbün iğneleri önemli bir seviyeye (PDL, PWL, WO...) değmeli
    seviye_tol: float = 0.005
    rsi: float = 0.0  # >0: yükselişte 4 mumdan birinin RSI'ı <= rsi, düşüşte >= 100-rsi
    kosu: bool = False  # kademeli: son 1/4 TP4'te kapanmaz, kaydırmalı stopla taşınır
    denge: float = -1.0  # >=0: alıcı/satıcı dengesi (CMF) filtresi; long için CMF > denge, short için < -denge
    mus_fib: float = 0.0       # >0 (ic/ic2): limit, onay bacağının (bölgedeki uç -> kırılım mumuna kadarki karşı uç)
    #                            bu Fibonacci geri çekilmesinde (Mustafa'nın "perfect entry"si: 0.5 / 0.618)
    mus_fib_stop: float = 0.0  # >0 (ic/ic2): stop, onay bacağının bu Fibonacci seviyesinin ötesinde (ör. 0.5)
    fib_ici: bool = False      # ic + mus_fib: limit seviyesi kutunun içinde değilse kırılım sayılmaz (H5)
    kirilim: str = "choch"     # ic/ic2 tetiği: choch | bos (uçtan sonraki pivot kırılır) | ikisi (H4b)
    fib: float = 0.0  # >0: giriş, onay hareketinin bu Fibonacci geri çekilmesinde (ör. 0.618); stop hareketin dibinde
    hedefler: tuple = (1.0, 2.0, 3.0)  # exit="mustafa": eşit parçalarla kapanan hedefler (R); TP1'de stop girişe
    hedef_be: bool = True   # manage_hedefler: ilk hedefte stop girişe çekilsin mi (rover: False)
    ilk_tp: float = 0.5    # exit="yarim": ilk kâr alma seviyesi (R)
    ilk_oran: float = 0.5  # exit="yarim": ilk TP'de kapanan oran; sonra stop girişe, kalan kaydırmalı
    kar_r: tuple = ()      # exit="yarim": kâr alma seviyeleri (R); her birinde ilk_oran kapanır. Boşsa (ilk_tp,)
    son_r: float = 0.0     # exit="yarim": genel hedef (R); gelince kalan pozisyon kapanır (0 = hedef yok, sadece kayan stop)
    kar_boy: tuple = ()    # exit="yarim": kâr seviyeleri formasyon (kutu) boyunun katları, örn. (1, 2); boyu yoksa kar_r
    iz_geri: float = 1.0   # exit="yarim": kayan stop en iyi R'nin bu kadar gerisinde (1: 1R'de giriş; 1.5: 1R'de -0.5R, 2R'de +0.5R)
    tp_adim: float = 0.2  # exit="kademeli": TP1..TP4 = 1..4 × tp_adim R (0.2 ≈ grubun %77 başarısı)
    kalite: bool = False  # T+B+P+H: coin trendi + BTC aynı yönde + ılımlı geri çekilme + hacim ≥ ortalama
    min_stop: float = 0.0  # >0 (Mehmet modeli): stop girişe bundan yakınsa kurulum atlanmaz, stop bu mesafeye genişletilir
    stop_atr: float = 1.5  # model="hemen": stop = giriş ± stop_atr × ATR(formasyon TF)
    stop_yeri: str = "atr"  # model="hemen": "atr" ya da "formasyon" (formasyonun dibi/tepesi ± stop_pay × ATR)
    stop_pay: float = 0.5   # stop_yeri="formasyon": formasyon ucunun ötesine bırakılan pay (ATR)
    stop_kapanis: int = 0   # >0: stop iğneyle değil, bu dakikalık mum KAPANIŞIYLA çalışır (15/60/240)
    acil_stop: float = 2.0  # stop_kapanis açıkken iğneyle çalışan acil stop (R)
    ltf_ms: int = 15 * 60_000  # pozisyonun izlendiği alt TF mum süresi
    rejim: float = 0.0  # >0: genel piyasa yönü filtresi (düşüş genişliği eşiği, ör. 0.6)
    rejim_ema: int = 200  # genişlik için coin başına EMA uzunluğu (formasyon zaman diliminde)
    trend: int = 0  # >0: üst TF'de bu uzunlukta EMA; long sadece fiyat EMA üstündeyken, short altındayken
    formasyon: str = "durbun"  # "durbun" ya da "nal" (at nalı kutusuna dönüş)
    nal_gun: int = 60  # at nalı kutusu kaç gün geçerli
    nal_mod: str = "kutu"  # "kutu" = fiyat kutuya dönünce ChoCh ara; "hemen" = dürbün gibi oluşur oluşmaz
    stop: str = "choch_mumu"  # "choch_mumu" = ChoCh'u yapan mumun dibi/tepesi;
    #                           "dip" = ChoCh hareketini başlatan dip/tepe (eski)
    lb: int = 5
    rb: int = 5


# Aşamalar
CHOCH_BEKLENIYOR = "choch_bekleniyor"
GERI_TEST_BEKLENIYOR = "geri_test_bekleniyor"
POZISYONDA = "pozisyonda"
# Bitişler
IPTAL = "iptal"  # dürbün ucu kırıldı
CHOCH_YOK = "choch_yok"  # süre doldu
RISK_BUYUK = "risk_buyuk"
GERI_TEST_YOK = "geri_test_yok"  # dokunmadan kaçtı ya da süre doldu
GERI_TEST_BOZULDU = "geri_test_bozuldu"
HEDEF, STOP, SURE, CHOCH_CIKIS = "HEDEF", "STOP", "SURE", "CHOCH_CIKIS"
KUTU_BEKLENIYOR = "kutu_bekleniyor"  # model="kutu": fiyatın formasyon kutusuna dönmesi bekleniyor
KUTU_YOK = "kutu_yok"  # süre içinde kutuya dönmedi
KUTU_DISI = "kutu_disi"  # confirme kutunun dışında geldi (Mustafa: confirme kutu içinde aranır)
ACTIVE = {KUTU_BEKLENIYOR, CHOCH_BEKLENIYOR, GERI_TEST_BEKLENIYOR, POZISYONDA}


@dataclass
class Setup:
    direction: str
    htf_step: int
    start: int  # dürbün tamamlanma anı (ms)
    invalid: float  # dürbün dibi/tepesi
    height: float = 0.0  # dürbün boyu: 4 mumun en yüksek iğnesi - en düşük iğnesi
    line: float = 0.0  # dürbün gövde çizgisi (pattern.Signal.line)
    stage: str = CHOCH_BEKLENIYOR
    choch: Optional[StructureEvent] = None
    H: float = 0.0
    L: float = 0.0
    stop: float = 0.0
    entry: float = 0.0
    entry_time: int = 0
    entry_index: int = -1
    target: float = 0.0
    exit_price: float = 0.0
    exit_time: int = 0
    r: float = 0.0
    extra: dict = field(default_factory=dict)

    @property
    def up(self) -> bool:
        return self.direction == "UP"


def new_setup(sig: Signal, htf_step: int) -> Setup:
    up = sig.direction == "UP"
    return Setup(
        direction=sig.direction, htf_step=htf_step,
        start=sig.candles[-1].time + htf_step,
        invalid=min(c.low for c in sig.candles) if up else max(c.high for c in sig.candles),
        height=max(c.high for c in sig.candles) - min(c.low for c in sig.candles),
        line=sig.line,
    )


def box_setup(direction: str, lo: float, hi: float, htf_step: int, touch_time: int) -> Setup:
    """At nalı kutusuna dönüldüğünde ChoCh beklemeye başlayan kurulum.
    Yükselişte kutunun dibi (lo), düşüşte tepesi (hi) altında/üstünde kapanış iptal ettirir."""
    up = direction == "UP"
    return Setup(direction=direction, htf_step=htf_step, start=touch_time,
                 invalid=lo if up else hi, height=hi - lo, line=hi if up else lo)


def market_entry(s: Setup, m15: Sequence[Candle], p: Params, atr_val: float) -> Setup:
    """model="hemen": formasyon tamamlanınca ilk alt TF mumunun açılışından giriş,
    stop = giriş ∓ stop_atr × ATR(formasyon zaman dilimi)."""
    times = [c.time for c in m15]
    n = bisect.bisect_left(times, s.start)
    if n >= len(m15):
        s.stage = GERI_TEST_BEKLENIYOR
        return s
    c = m15[n]
    s.entry = c.open
    if p.stop_yeri == "formasyon":
        # formasyon bozulmadıkça işlem geçerli: stop dürbünün dibinin/tepesinin biraz ötesinde
        st = s.invalid - p.stop_pay * atr_val if s.up else s.invalid + p.stop_pay * atr_val
        risk = (s.entry - st) if s.up else (st - s.entry)
    else:
        risk = p.stop_atr * atr_val
    if not risk or risk / s.entry > p.max_risk or risk / s.entry < 0.002:
        s.stage = RISK_BUYUK
        return s
    s.stop = s.entry - risk if s.up else s.entry + risk
    dist = p.boy_kat * s.height if p.exit == "boy" else p.tp_r * risk  # boy: hedef = formasyon boyunun katı
    s.target = s.entry + dist if s.up else s.entry - dist
    s.H, s.L = s.entry, s.stop
    s.entry_time, s.entry_index = c.time, n
    s.stage = POZISYONDA
    # giriş mumunun kendisinde stop/hedef: konservatif olarak stop önce
    return s


def advance_test_entry(s: Setup, m15: Sequence[Candle], p: Params, step_ms: int) -> Setup:
    """"Dürbün testi" modeli: alt TF'de fiyat dürbün gövde çizgisine geri gelince giriş.

    Yükseliş (düşüş tam tersi):
      - Stop = dürbün dibinin %stop_buffer altı.
      - Dokunuş: alt TF mumunun iğnesi çizgiye (%touch_tol) iner.
        entry="limit": çizgiden giriş.  entry="kapanis": dokunan mum çizginin
        üstünde kapanırsa (iğneyle test) kapanıştan giriş; altında kapanırsa beklenir.
      - Dokunmadan fiyat tp_r R yukarı kaçarsa ya da expire_bars üst TF mumu
        içinde test gelmezse: geri_test_yok. Dürbün dibinin altında kapanış: iptal.
    """
    up = s.up
    s.stage = GERI_TEST_BEKLENIYOR
    s.stop = s.invalid * (1 - p.stop_buffer) if up else s.invalid * (1 + p.stop_buffer)
    s.H, s.L = s.line, s.invalid
    if abs(s.line - s.stop) / s.line > p.max_risk:
        s.stage = RISK_BUYUK
        return s
    expires = s.start + p.expire_bars * s.htf_step
    times = [c.time for c in m15]
    for n in range(bisect.bisect_left(times, s.start), len(m15)):
        c = m15[n]
        if c.time >= expires:
            s.stage = GERI_TEST_YOK
            return s
        if (c.close < s.invalid) if up else (c.close > s.invalid):
            s.stage = IPTAL
            return s
        touched = c.low <= s.line * (1 + p.touch_tol) if up else c.high >= s.line * (1 - p.touch_tol)
        if not touched:
            runaway = (c.high >= s.line + p.tp_r * (s.line - s.stop)) if up else \
                      (c.low <= s.line - p.tp_r * (s.stop - s.line))
            if runaway:
                s.stage = GERI_TEST_YOK
                return s
            continue
        if p.entry == "kapanis":
            if (c.close < s.line) if up else (c.close > s.line):
                continue  # gövde çizginin altında kapandı: test sürüyor
            s.entry = c.close
        else:
            s.entry = s.line * (1 + p.touch_tol) if up else s.line * (1 - p.touch_tol)
        risk = (s.entry - s.stop) if up else (s.stop - s.entry)
        if risk <= 0 or risk / s.entry > p.max_risk:
            s.stage = RISK_BUYUK
            return s
        if p.exit == "boy":
            # hedef formasyona sabit: gövde çizgisi ± boy_kat × formasyon boyu (giriş yeri sadece R'yi değiştirir)
            s.target = s.line + p.boy_kat * s.height if up else s.line - p.boy_kat * s.height
        else:
            dist = p.tp_r * risk
            s.target = s.entry + dist if up else s.entry - dist
        s.entry_time, s.entry_index = c.time, n
        s.stage = POZISYONDA
        if p.entry == "limit" and ((c.low <= s.stop) if up else (c.high >= s.stop)):
            close_trade(s, STOP, s.stop, c.time, p)
        return s
    return s


def kutu_kenarlari(s: Setup) -> tuple:
    """Formasyon kutusu (alt, üst). Yükselişte en düşük iğne → gövde çizgisi; düşüşte tersi.
    Dürbün ve at nalı (nal_box) için aynı sonucu verir."""
    return (s.invalid, s.line) if s.up else (s.line, s.invalid)


def kutu_entry(s: Setup, m: Sequence[Candle], events: Sequence[StructureEvent], p: Params,
               bekle_mum: int = 12, choch_mum: int = 48, gecersiz_kat: float = 0.5,
               stop_pay: float = 0.001, stop_tipi: str = "kutu", ic_confirme: bool = False) -> Setup:
    """Kutu modeli (formasyon_kutu_test.py ile aynı kurallar):
      1. Formasyon kapanışından sonra en fazla bekle_mum üst-TF mumu içinde fiyat kutuya döner
         (yükselişte iğne kutunun üst kenarına iner).
      2. Dokunuştan sonra en fazla choch_mum alt-TF mumu içinde formasyon yönünde ChoCh.
         Bu arada fiyat kutunun gecersiz_kat × boy ötesine giderse iptal.
      3. Giriş ChoCh mumunun kapanışı. Stop = kutu dibi ile dokunuştan sonraki en dip iğnenin
         küçüğü (stop_tipi="kutu") ya da sadece o en dip iğne ("dip"), %stop_pay altı. Hedef = giriş ± boy_kat × formasyon boyu.
    events, m üzerinde structure_events ile hesaplanmış olmalı."""
    up = s.up
    alt, ust = kutu_kenarlari(s)
    s.extra["kutu"] = [alt, ust]
    s.stage = KUTU_BEKLENIYOR
    times = [c.time for c in m]
    i0 = bisect.bisect_left(times, s.start)
    son = s.start + bekle_mum * s.htf_step
    k = next((i for i in range(i0, len(m)) if m[i].time < son and
              ((m[i].low <= ust) if up else (m[i].high >= alt))), None)
    if k is None:
        if m and m[-1].time >= son - (m[1].time - m[0].time if len(m) > 1 else 0):
            s.stage = KUTU_YOK
        return s
    s.stage = CHOCH_BEKLENIYOR
    s.extra["dokunus"] = m[k].time
    gecersiz = (alt - gecersiz_kat * s.height) if up else (ust + gecersiz_kat * s.height)
    ch = next((e for e in events if k <= e.index <= k + choch_mum and e.kind == "CHOCH"
               and e.direction == s.direction), None)
    son_i = ch.index if ch else min(len(m) - 1, k + choch_mum)
    ekstrem = min(c.low for c in m[k:son_i + 1]) if up else max(c.high for c in m[k:son_i + 1])
    if (ekstrem < gecersiz) if up else (ekstrem > gecersiz):
        s.stage = IPTAL
        return s
    if ch is None:
        if len(m) - 1 > k + choch_mum:
            s.stage = CHOCH_YOK
        return s
    j = ch.index
    c = m[j]
    if ic_confirme:
        # Mustafa: confirme kutunun İÇİNDE aranır. Kırılan seviye kutunun içinde (±%10 kutu boyu) ve
        # ChoCh mumu kutunun içinde kapanmalı; ilk ChoCh kutu dışındaysa kurulum iptal.
        kh = ust - alt
        seviye_ic = alt - 0.1 * kh <= ch.level <= ust + 0.1 * kh
        kapanis_ic = (c.close <= ust) if up else (c.close >= alt)
        if not (seviye_ic and kapanis_ic):
            s.stage = KUTU_DISI
            return s
    s.choch = ch
    s.H = ch.level
    s.entry = c.close
    if stop_tipi == "dip":  # dokunuştan ChoCh'a kadarki en dip iğne (daha kısa stop)
        sv = ekstrem
    else:  # kutunun dibi ya da daha aşağı sarktıysa en dip iğne
        sv = min(alt, ekstrem) if up else max(ust, ekstrem)
    s.stop = (sv - stop_pay * c.close) if up else (sv + stop_pay * c.close)
    risk = (s.entry - s.stop) if up else (s.stop - s.entry)
    if risk <= 0 or risk / s.entry > p.max_risk:
        s.stage = RISK_BUYUK
        return s
    s.target = s.entry + p.boy_kat * s.height if up else s.entry - p.boy_kat * s.height
    s.entry_time, s.entry_index = c.time, j
    s.stage = POZISYONDA
    return s


def mtf_entry(s: Setup, m: Sequence[Candle], p: Params) -> Setup:
    """Çoklu zaman dilimi (MTF) modeli: giriş, tetik mumunun kapanışından sonraki ilk alt-TF
    mumunun açılışı. Stop kurulumda hesaplanmıştır (s.stop: son 4h mumlarının tepesi/dibi ötesi).
    Hedef bilgi amaçlı 2R; yönetim manage_kademeli ile (TP 0.5/1/1.5/2R)."""
    up = s.up
    times = [c.time for c in m]
    k = bisect.bisect_left(times, s.start)
    if k >= len(m):
        return s  # giriş mumu henüz kapanmadı/gelmedi
    c = m[k]
    s.entry = c.open
    risk = (s.entry - s.stop) if up else (s.stop - s.entry)
    if risk <= 0 or risk / s.entry > p.max_risk:
        s.stage = RISK_BUYUK
        return s
    s.target = s.entry + p.tp_r * risk if up else s.entry - p.tp_r * risk
    s.entry_time, s.entry_index = c.time, k
    s.stage = POZISYONDA
    return s


def cakisma_entry(s: Setup, m: Sequence[Candle], p: Params, dokunus_ms: int = 48 * 3_600_000,
                  aralik_mum: int = 96, tetik_mum: int = 96, test_mum: int = 24, giris: str = "aralik") -> Setup:
    """Mustafa modeli (çok zaman dilimli çakışma + kırılım), sistem_test/cakisma.py ile aynı kurallar.
    Kurulum: farklı TF'lerdeki aynı yönlü iki formasyonun kutuları kesişir -> bölge.
      s.start = ikinci formasyonun kapanışı; s.line = bölgenin yakın kenarı; s.invalid = uzak kenarı.
    1. 48 saat içinde fiyat bölgenin yakın kenarına değer (short: aşağıdan yukarı).
    2. Aralık seviyesi = dokunuştan önceki 96 mumun (24 saat) en düşük iğnesi (short) / en yüksek (long).
    3. Dokunuştan sonra 96 mum içinde 15m kapanış seviyenin ötesinde = tetik. Önce bölgenin uzak kenarı
       kapanışla kırılırsa iptal.
    4. Kırılan seviyeye limit emir (stop = bölgenin uzak kenarı %0.1 ötesi). 24 mum içinde dolmalı;
       dolmadan fiyat 1R kaçarsa iptal. Dolum mumunda stop görülürse STOP.
    Hedef bilgi amaçlı 3R; yönetim manage_hedefler ile (TP 1/2/3R).

    giris="kenar" (Mustafa'nın girişi, OP 0.07246/0.07405 örneği ve gruptaki "kapanış + pullback" planları):
    2-3. Fiyat bölgeye girer, bölge içindeki en uç iğne izlenir; 15m mum bölgenin YAKIN kenarının dışında
         kapanınca tetik (kırılım onayı). Önce uzak kenar kapanışla kırılırsa iptal.
    4.   Limit emir yakın kenara (pullback), stop bölge içindeki en uç iğnenin %0.1 ötesi (safe stop).
         Risk %0.3'ten küçükse tetik sayılmaz: fiyat bölgeye yeniden girip tekrar kırmalı."""
    if giris == "kenar":
        return _kenar_entry(s, m, p, dokunus_ms, tetik_mum, test_mum)
    if giris in ("ic", "ic2"):
        return _ic_entry(s, m, p, dokunus_ms, tetik_mum, test_mum, icerde=giris == "ic")
    up = s.up
    yakin, uzak = s.line, s.invalid
    s.extra["bolge"] = [min(yakin, uzak), max(yakin, uzak)]
    s.stage = KUTU_BEKLENIYOR
    times = [c.time for c in m]
    adim = (m[1].time - m[0].time) if len(m) > 1 else 900_000
    i0 = bisect.bisect_left(times, s.start)
    son = s.start + dokunus_ms
    k = next((i for i in range(i0, len(m)) if m[i].time < son and
              ((m[i].low <= yakin) if up else (m[i].high >= yakin))), None)
    if k is None:
        if m and m[-1].time + adim >= son:
            s.stage = KUTU_YOK
        return s
    if k < aralik_mum:
        s.stage = IPTAL
        return s
    s.extra["dokunus"] = m[k].time
    seviye = max(c.high for c in m[k - aralik_mum:k]) if up else min(c.low for c in m[k - aralik_mum:k])
    if (seviye <= yakin) if up else (seviye >= yakin):
        s.stage = IPTAL
        return s
    s.H = seviye
    s.stage = CHOCH_BEKLENIYOR  # tetik (aralık kırılımı) bekleniyor
    j = None
    for q in range(k, min(k + tetik_mum, len(m))):
        c = m[q]
        if (c.close < uzak) if up else (c.close > uzak):
            s.stage = IPTAL  # bölge kırıldı
            return s
        if (c.close > seviye) if up else (c.close < seviye):
            j = q
            break
    if j is None:
        if len(m) > k + tetik_mum:
            s.stage = CHOCH_YOK
        return s
    s.extra["tetik"] = m[j].time
    s.stop = uzak * (0.999 if up else 1.001)
    risk = (seviye - s.stop) if up else (s.stop - seviye)
    if risk < 0.003 * seviye or risk > p.max_risk * seviye:
        s.stage = RISK_BUYUK
        return s
    s.stop, risk = _genislet(p, seviye, s.stop, up)
    s.stage = GERI_TEST_BEKLENIYOR
    for q in range(j + 1, min(j + 1 + test_mum, len(m))):
        c = m[q]
        if (c.low <= seviye) if up else (c.high >= seviye):
            s.entry = seviye
            s.entry_time, s.entry_index = c.time, q
            s.target = seviye + p.tp_r * risk if up else seviye - p.tp_r * risk
            s.stage = POZISYONDA
            if (c.low <= s.stop) if up else (c.high >= s.stop):
                close_trade(s, STOP, s.stop, c.time, p)
            return s
        if (c.high >= seviye + risk) if up else (c.low <= seviye - risk):
            s.stage = GERI_TEST_YOK
            s.extra["iptal_neden"] = "kacti"   # dolmadan fiyat 1R kaçtı
            return s
    if len(m) > j + test_mum:
        s.stage = GERI_TEST_YOK
        s.extra["iptal_neden"] = "sure"        # test_mum içinde limite gelmedi
        s.extra["test_mum"] = test_mum
    return s


def denge_orani(m: Sequence[Candle], a: int, b: int) -> float | None:
    """m[a..b] mumlarında taker alış hacmi / toplam hacim. Taker bilinmiyorsa (-1) ya da hacim yoksa None."""
    v = t = 0.0
    for c in m[max(0, a):b + 1]:
        if c.taker < 0:
            return None
        v += c.volume
        t += c.taker
    return t / v if v > 0 else None


def supurme_entry(s: Setup, m: Sequence[Candle], p: Params, dokunus_ms: int = 120 * 3_600_000,
                  tetik_mum: int = 96, test_mum: int = 24, denge: float = 0.0, denge_mum: int = 1) -> Setup:
    """Likidite süpürme girişi (Mustafa'nın eşit dip/tepe mantığı).
      s.start = eşit seviyenin oluşumu; s.line = seviye (long: eşit diplerin alt ucu, short: tepelerin üst ucu).
    1. dokunus_ms içinde bir mum seviyenin ötesine iğne atar (süpürme). Yoksa KUTU_YOK.
    2. Süpürmenin ucu izlenir; tetik_mum içinde bir mum seviyenin berisinde kapanır (geri alma) = tetik.
       Geri alma yoksa CHOCH_YOK (gerçek kırılım: işlem yok).
    2b. denge > 0 ise (denge onayı: önce lehte bir kapanışla alıcı/satıcı dengesi görülür, giriş sonraki
       geri çekilmede): geri almadan sonra, kapanışı seviyenin berisinde olan ve son denge_mum mumda taker alış oranı
       long için >= denge, short için <= 1-denge olan ilk mum tetik olur. Taker verisi yoksa onay yok (işlem yok).
    3. Limit seviyeye (geri test), stop süpürme ucunun %0.1 ötesi. Risk %0.3'ten küçük / max_risk'ten büyükse
       RISK_BUYUK. Sonrası _geri_test (test_mum içinde dolmalı, dolmadan 1R kaçarsa iptal)."""
    up = s.up
    sev = s.line
    s.stage = KUTU_BEKLENIYOR
    s.extra["bolge"] = [min(sev, s.invalid), max(sev, s.invalid)]
    times = [c.time for c in m]
    adim = (m[1].time - m[0].time) if len(m) > 1 else 900_000
    i0 = bisect.bisect_left(times, s.start)
    son = s.start + dokunus_ms
    k = next((i for i in range(i0, len(m)) if m[i].time < son and
              ((m[i].low < sev) if up else (m[i].high > sev))), None)
    if k is None:
        if m and m[-1].time + adim >= son:
            s.stage = KUTU_YOK
        return s
    s.extra["dokunus"] = m[k].time
    s.H = sev
    s.extra["kirilan"] = sev
    s.stage = CHOCH_BEKLENIYOR
    uc = m[k].low if up else m[k].high
    j = None
    for q in range(k, min(k + tetik_mum, len(m))):
        c = m[q]
        uc = min(uc, c.low) if up else max(uc, c.high)
        if (c.close > sev) if up else (c.close < sev):
            j = q
            break
    if j is not None and denge > 0:
        s.extra["geri_alma"] = m[j].time
        jj = None
        for q in range(j, min(k + tetik_mum, len(m))):
            c = m[q]
            uc = min(uc, c.low) if up else max(uc, c.high)
            if not ((c.close > sev) if up else (c.close < sev)):
                continue
            o = denge_orani(m, q - denge_mum + 1, q)
            if o is not None and ((o >= denge) if up else (o <= 1 - denge)):
                jj = q
                s.extra["denge"] = round(o, 3)
                break
        j = jj
    if j is None:
        if len(m) >= k + tetik_mum:
            s.stage = CHOCH_YOK
        return s
    s.extra["tetik"] = m[j].time
    s.extra["uc"] = uc
    s.stop = uc * (0.999 if up else 1.001)
    risk = (sev - s.stop) if up else (s.stop - sev)
    if risk < 0.003 * sev or risk > p.max_risk * sev:
        s.stage = RISK_BUYUK
        return s
    s.stop, risk = _genislet(p, sev, s.stop, up)
    s.extra["genis"] = abs(s.stop - uc * (0.999 if up else 1.001)) > 1e-12
    s.height = max(s.height, risk)   # formasyon boyu = seviyeden süpürme ucuna (kademe 1x/2x boy = en az 1R/2R)
    return _geri_test(s, m, p, j, sev, risk, test_mum)


def guclu_mum(c: Sequence[Candle], i: int, govde: float = 2.0, hacim: float = 3.0, n: int = 20) -> str | None:
    """Güçlü 4h mumu (G2): c[i]'nin gövdesi önceki n mumun ortalama gövdesinin govde katından, hacmi ortalama
    hacmin hacim katından büyük ve kapanışı önceki n mumun en yükseğinin üstünde (UP) / en düşüğünün altında (DOWN).
    Yetersiz veri ya da ortalama 0 → None."""
    if i < n or i >= len(c):
        return None
    onc = c[i - n:i]
    g_ort = sum(abs(x.close - x.open) for x in onc) / n
    v_ort = sum(x.volume for x in onc) / n
    x = c[i]
    if g_ort <= 0 or v_ort <= 0 or abs(x.close - x.open) <= govde * g_ort or x.volume <= hacim * v_ort:
        return None
    if x.close > x.open and x.close > max(y.high for y in onc):
        return "UP"
    if x.close < x.open and x.close < min(y.low for y in onc):
        return "DOWN"
    return None


def ema_trend(kapanis: Sequence[float], n: int = 50, egim: int = 10) -> int | None:
    """Trend (G3/G4): son kapanış EMA(n)'in üstünde ve EMA egim mum öncesinden yüksek → +1; tersi → -1; yoksa 0.
    EMA ilk kapanıştan başlar; en az n+egim+1 kapanış yoksa None."""
    if len(kapanis) < n + egim + 1:
        return None
    a, e, es = 2 / (n + 1), kapanis[0], []
    for k in kapanis:
        e = e + a * (k - e)
        es.append(e)
    if kapanis[-1] > es[-1] and es[-1] > es[-1 - egim]:
        return 1
    if kapanis[-1] < es[-1] and es[-1] < es[-1 - egim]:
        return -1
    return 0


def guclu_entry(s: Setup, m: Sequence[Candle], p: Params, test_mum: int = 144) -> Setup:
    """Güçlü mum girişi (G5/G6). s.start = güçlü mumun kapanış anı, s.line = limit (mumun ortası), s.invalid = stop.
    Risk 0 / max_risk'ten büyük → RISK_BUYUK. Mumlar başlangıcı kapsamıyorsa doğrulanamaz → GERI_TEST_YOK.
    Sonrası _geri_test: test_mum içinde limite dokunuş = dolum, dolmadan 1R kaçarsa iptal."""
    up = s.up
    giris, s.stop = s.line, s.invalid
    risk = (giris - s.stop) if up else (s.stop - giris)
    s.H = giris
    s.extra["tetik"] = s.start
    s.extra["kirilan"] = giris
    if risk <= 0 or risk > p.max_risk * giris:
        s.stage = RISK_BUYUK
        return s
    if not m or m[0].time > s.start:
        s.stage = GERI_TEST_YOK
        s.extra["iptal_neden"] = "veri"   # başlangıçtan sonrası eksiksiz görülemiyor: güvenli tarafta kal
        return s
    j = bisect.bisect_left([c.time for c in m], s.start) - 1
    return _geri_test(s, m, p, j, giris, risk, test_mum)


def rover_genislik(kapanislar: dict, min_coin: int = 50, ema: int = 200):
    """Piyasa genişliği: son 1h kapanışı EMA(ema) altında olan coinlerin oranı. kapanislar = {coin: [kapanış...]}.
    ema'dan az mumu olan coin sayılmaz; geçerli coin < min_coin → None (fail-closed)."""
    alt = say = 0
    a = 2 / (ema + 1)
    for cs in kapanislar.values():
        if not cs or len(cs) < ema:
            continue
        e = sum(cs[:ema]) / ema
        for x in cs[ema:]:
            e += a * (x - e)
        if e <= 0:
            continue
        say += 1
        alt += cs[-1] < e
    return (alt / say) if say >= min_coin else None


def rover_rejim(gen, ust: float = 0.6, alt: float = 0.4):
    """Genişlikten yön: ≥ ust → "DOWN" (sadece short), ≤ alt → "UP" (sadece long), arası / None → None."""
    if gen is None:
        return None
    return "DOWN" if gen >= ust else "UP" if gen <= alt else None


def atr14(c: Sequence[Candle], i: int, n: int = 14):
    """i. mumdaki ATR (son n gerçek aralığın basit ortalaması). Yetersiz veri → None."""
    if i < n or i >= len(c):
        return None
    tr = [max(c[k].high, c[k - 1].close) - min(c[k].low, c[k - 1].close) for k in range(i - n + 1, i + 1)]
    v = sum(tr) / n
    return v if v > 0 else None


def rover_tetik(c: Sequence[Candle], i: int, up: bool, atr_k: float = 1.0) -> bool:
    """15m momentum tetiği (i. mum kapanmış olmalı): short için kapanış < EMA20, kapanış < önceki 12 mumun en
    düşüğü ve son 3 mumda düşüş ≥ atr_k × ATR14; long ayna. < 30 mum / ATR yok → False."""
    if i < 30 or i >= len(c):
        return False
    atr = atr14(c, i)
    if atr is None:
        return False
    e, a = c[0].close, 2 / 21
    for k in range(1, i + 1):
        e += a * (c[k].close - e)
    x = c[i].close
    if up:
        return x > e and x > max(q.high for q in c[i - 12:i]) and x - c[i - 3].close >= atr_k * atr
    return x < e and x < min(q.low for q in c[i - 12:i]) and x - c[i - 3].close <= -atr_k * atr


def rover_kutu(forms, t: int, fiyat: float, yon: str, tfs=("30m", "1h", "2h", "4h"), saat: float = 72):
    """t anında geçerli kutu: son `saat` içinde kapanmış, aynı yönlü, tfs'deki formasyon kutusu ve fiyat içinde.
    forms öğeleri (kapanış_ms, tf, yön, alt, üst, ...). Bulunan kutu (tf, alt, üst) ya da None."""
    for f in forms:
        ms, tf, d, lo, hi = f[:5]
        if tf in tfs and d == yon and ms <= t <= ms + saat * 3_600_000 and lo <= fiyat <= hi:
            return tf, lo, hi
    return None


def kutu_hacmi(c: Sequence[Candle], i: int) -> float | None:
    """H2: c[i] ile biten 4 mumluk formasyonun ort. hacmi / önceki 20 mumun ort. hacmi. Hesaplanamıyorsa None."""
    if i < 23 or i >= len(c):
        return None
    once = sum(x.volume for x in c[i - 23:i - 3]) / 20
    oran = sum(x.volume for x in c[i - 3:i + 1]) / 4 / once if once > 0 else float("nan")
    return oran if math.isfinite(oran) else None


def _genislet(p: Params, seviye: float, stop: float, up: bool) -> tuple[float, float]:
    """Stop min_stop'tan darsa girişten min_stop uzağa genişletilir (JTO 0.212 / %0.48 örneği). (stop, risk) döner."""
    risk = (seviye - stop) if up else (stop - seviye)
    if p.min_stop > 0 and risk < p.min_stop * seviye:
        risk = p.min_stop * 1.0001 * seviye
        stop = seviye - risk if up else seviye + risk
    return stop, risk


def _geri_test(s: Setup, m: Sequence[Candle], p: Params, j: int, seviye: float, risk: float, test_mum: int) -> Setup:
    """Tetikten sonra kırılan seviyeye limit: test_mum içinde dolmalı, dolmadan 1R kaçarsa iptal."""
    up = s.up
    s.stage = GERI_TEST_BEKLENIYOR
    for q in range(j + 1, min(j + 1 + test_mum, len(m))):
        c = m[q]
        if (c.low <= seviye) if up else (c.high >= seviye):
            s.entry = seviye
            s.entry_time, s.entry_index = c.time, q
            s.target = seviye + p.tp_r * risk if up else seviye - p.tp_r * risk
            s.stage = POZISYONDA
            if (c.low <= s.stop) if up else (c.high >= s.stop):
                close_trade(s, STOP, s.stop, c.time, p)
            return s
        if (c.high >= seviye + risk) if up else (c.low <= seviye - risk):
            s.stage = GERI_TEST_YOK
            s.extra["iptal_neden"] = "kacti"   # dolmadan fiyat 1R kaçtı
            return s
    if len(m) > j + test_mum:
        s.stage = GERI_TEST_YOK
        s.extra["iptal_neden"] = "sure"        # test_mum içinde limite gelmedi
        s.extra["test_mum"] = test_mum
    return s


def _kenar_entry(s: Setup, m: Sequence[Candle], p: Params, dokunus_ms: int, tetik_mum: int,
                 test_mum: int) -> Setup:
    """cakisma_entry(giris="kenar"): Mustafa'nın girişi (yakın kenar kırılımı + pullback, stop bölge içi uç)."""
    up = s.up
    yakin, uzak = s.line, s.invalid
    s.extra["bolge"] = [min(yakin, uzak), max(yakin, uzak)]
    s.stage = KUTU_BEKLENIYOR
    times = [c.time for c in m]
    adim = (m[1].time - m[0].time) if len(m) > 1 else 900_000
    i0 = bisect.bisect_left(times, s.start)
    son = s.start + dokunus_ms
    k = next((i for i in range(i0, len(m)) if m[i].time < son and
              ((m[i].low <= yakin) if up else (m[i].high >= yakin))), None)
    if k is None:
        if m and m[-1].time + adim >= son:
            s.stage = KUTU_YOK
        return s
    s.extra["dokunus"] = m[k].time
    s.H = yakin
    s.stage = CHOCH_BEKLENIYOR
    uc = m[k].low if up else m[k].high
    icerde = False
    for q in range(k, min(k + tetik_mum, len(m))):
        c = m[q]
        if (c.close < uzak) if up else (c.close > uzak):
            s.stage = IPTAL  # bölge kapanışla kırıldı
            return s
        if (c.low <= yakin) if up else (c.high >= yakin):
            icerde = True
            uc = min(uc, c.low) if up else max(uc, c.high)
        if icerde and ((c.close > yakin) if up else (c.close < yakin)):
            stop = uc * (0.999 if up else 1.001)
            risk = (yakin - stop) if up else (stop - yakin)
            if risk > p.max_risk * yakin:
                s.stage = RISK_BUYUK
                return s
            if risk >= 0.003 * yakin:
                s.extra["genis"] = int(_genislet(p, yakin, stop, up)[0] != stop)
                stop, risk = _genislet(p, yakin, stop, up)
                s.extra["tetik"] = c.time
                s.extra["uc"] = uc
                s.stop = stop
                return _geri_test(s, m, p, q, yakin, risk, test_mum)
            icerde = False  # çok kısa stop: fiyat bölgeye yeniden girip tekrar kırmalı
    if len(m) > k + tetik_mum:
        s.stage = CHOCH_YOK
    return s


def _ic_entry(s: Setup, m: Sequence[Candle], p: Params, dokunus_ms: int, tetik_mum: int,
              test_mum: int, pivot: int = 2, icerde: bool = True) -> Setup:
    """cakisma_entry(giris="ic"): kırılım kutunun İÇİNDE (Mustafa'nın tarifi). Fiyat bölgeye girer, bölgedeki uç
    (short: tepe) izlenir; uçtan önceki son pivot dip (2+2 mum, bölgenin içinde) 15m kapanışla kırılınca (ChoCh)
    o seviyeye pullback limiti, stop uç ±%0.1. Uzak kenar kapanışla kırılırsa iptal.
    icerde=False (giris="ic2"): kırılan pivot bölgenin dışında da olabilir (fiyatı bölgeye iten son tepe/dip)."""
    up = s.up
    yakin, uzak = s.line, s.invalid
    s.extra["bolge"] = [min(yakin, uzak), max(yakin, uzak)]
    s.stage = KUTU_BEKLENIYOR
    times = [c.time for c in m]
    adim = (m[1].time - m[0].time) if len(m) > 1 else 900_000
    i0 = bisect.bisect_left(times, s.start)
    son = s.start + dokunus_ms
    k = next((i for i in range(i0, len(m)) if m[i].time < son and
              ((m[i].low <= yakin) if up else (m[i].high >= yakin))), None)
    if k is None:
        if m and m[-1].time + adim >= son:
            s.stage = KUTU_YOK
        return s
    s.extra["dokunus"] = m[k].time
    s.H = yakin
    s.stage = CHOCH_BEKLENIYOR
    uc, iuc = (m[k].low, k) if up else (m[k].high, k)
    for q in range(k, min(k + tetik_mum, len(m))):
        c = m[q]
        if (c.close < uzak) if up else (c.close > uzak):
            s.stage = IPTAL
            return s
        if (c.low < uc) if up else (c.high > uc):
            uc, iuc = (c.low if up else c.high), q
        piv = None
        for pp in range(iuc - 1, k + pivot - 1, -1):
            if pp + pivot > q:
                continue
            w = m[pp - pivot:pp + pivot + 1]
            if (m[pp].high >= max(x.high for x in w)) if up else (m[pp].low <= min(x.low for x in w)):
                piv = m[pp].high if up else m[pp].low
                break
        def gecerli(x):   # ic: kırılan seviye bölgenin içinde ve kapanışla kırılmış
            return not (icerde and ((x > yakin) if up else (x < yakin))) and ((c.close > x) if up else (c.close < x))
        tur = "ChoCh" if p.kirilim != "bos" and piv is not None and gecerli(piv) else None
        if tur is None and p.kirilim != "choch":
            # BOS: uçtan SONRA oluşan son pivot ilk kez kapanışla kırılır (önceki kapanış berisinde)
            for pp in range(q - pivot, max(iuc, pivot - 1), -1):
                w = m[pp - pivot:pp + pivot + 1]
                if (m[pp].high >= max(x.high for x in w)) if up else (m[pp].low <= min(x.low for x in w)):
                    x = m[pp].high if up else m[pp].low
                    if gecerli(x) and ((m[q - 1].close <= x) if up else (m[q - 1].close >= x)):
                        piv, tur = x, "BOS"
                    break
        if tur:
            stop = uc * (0.999 if up else 1.001)
            if p.mus_fib > 0 or p.mus_fib_stop > 0:
                # onay bacağı: fib 1 = bölgedeki uç, fib 0 = kırılım mumuna kadarki karşı uç
                bas = max(x.high for x in m[iuc:q + 1]) if up else min(x.low for x in m[iuc:q + 1])
                fseviye = (lambda f: bas - f * (bas - uc)) if up else (lambda f: bas + f * (uc - bas))
                if p.mus_fib > 0:
                    fg = fseviye(p.mus_fib)
                    if p.fib_ici and not min(yakin, uzak) <= fg <= max(yakin, uzak):
                        continue   # H5: giriş kutunun dışında kalıyor, yeni kırılım beklenir
                    s.extra["kirilan"] = piv
                    piv = fg
                    s.extra["fib"] = p.mus_fib
                if p.mus_fib_stop > 0:
                    fs = fseviye(p.mus_fib_stop) * (0.999 if up else 1.001)
                    if (fs >= piv) if up else (fs <= piv):
                        continue
                    stop = fs
            risk = (piv - stop) if up else (stop - piv)
            if risk > p.max_risk * piv:
                s.stage = RISK_BUYUK
                return s
            if risk >= 0.003 * piv:
                s.extra["genis"] = int(_genislet(p, piv, stop, up)[0] != stop)
                stop, risk = _genislet(p, piv, stop, up)
                s.H = piv
                s.extra["tetik"] = c.time
                s.extra["kirilim"] = tur
                s.extra["uc"] = uc
                rg = m[iuc].high - m[iuc].low   # H4c: dönüş mumu doji mi
                s.extra["uc_doji"] = bool(rg > 0 and abs(m[iuc].close - m[iuc].open) <= 0.1 * rg)
                ort = [x.volume for x in m[max(0, q - 20):q]]
                if ort and sum(ort) > 0:  # uç (likiditenin alındığı) mumun hacmi / kırılımdan önceki 20 mum ortalaması
                    s.extra["uc_hacim"] = round(m[iuc].volume / (sum(ort) / len(ort)), 3)
                s.stop = stop
                return _geri_test(s, m, p, q, piv, risk, test_mum)
    if len(m) > k + tetik_mum:
        s.stage = CHOCH_YOK
    return s


def advance_to_entry(s: Setup, m15: Sequence[Candle], events: Sequence[StructureEvent],
                     p: Params, step_ms: int) -> Setup:
    """Kurulumu giriş anına kadar ilerletir (ya da bitirir/bekletir).

    m15: kapanmış alt TF mumları; events: bu mumlar üzerinde structure_events.
    Veri yetmezse kurulum bekleme aşamasında kalır.
    """
    up = s.up
    last_time = m15[-1].time if m15 else 0
    times = [c.time for c in m15]
    expires = s.start + p.expire_bars * s.htf_step

    # 2) ChoCh
    ev = None
    for e in events:
        if e.time < s.start or e.kind != "CHOCH":
            continue
        if e.time >= expires:
            break
        if e.direction == s.direction:
            ev = e
            break
    a = bisect.bisect_left(times, s.start)
    stop_at = ev.index if ev else len(m15)
    for x in range(a, stop_at):
        if (m15[x].close < s.invalid) if up else (m15[x].close > s.invalid):
            s.stage = IPTAL
            return s
    if ev is None:
        s.stage = CHOCH_YOK if last_time + step_ms >= expires else CHOCH_BEKLENIYOR
        return s
    s.choch = ev

    # 3) seviyeler
    s.H = ev.level
    if p.stop == "choch_mumu":
        cc = m15[ev.index]  # ChoCh'u yapan (kırılım) mumu
        s.L = cc.low if up else cc.high
    else:
        seg = m15[ev.pivot_index:ev.index + 1]
        s.L = min(c.low for c in seg) if up else max(c.high for c in seg)
    s.stop = s.L * (1 - p.stop_buffer) if up else s.L * (1 + p.stop_buffer)
    if abs(s.H - s.stop) / s.H > p.max_risk:
        s.stage = RISK_BUYUK
        return s

    # 4a) Mustafa modeli: "ilk çekilmede" Fibonacci seviyesinden limit giriş, stop alıcıların altı
    if p.fib > 0:
        seg = m15[ev.pivot_index:ev.index + 1]
        s.L = min(c.low for c in seg) if up else max(c.high for c in seg)
        s.stop = s.L * (1 - p.stop_buffer) if up else s.L * (1 + p.stop_buffer)
        ext = m15[ev.index].high if up else m15[ev.index].low  # onay hareketinin ucu (sonra güncellenir)
        end = ev.index + 1 + p.retest_bars
        for n in range(ev.index + 1, min(end, len(m15))):
            c = m15[n]
            lvl = ext - p.fib * (ext - s.L) if up else ext + p.fib * (s.L - ext)
            s.H = lvl
            if (c.low <= lvl) if up else (c.high >= lvl):
                s.entry = lvl
                risk = (s.entry - s.stop) if up else (s.stop - s.entry)
                if risk <= 0 or risk / s.entry > p.max_risk:
                    s.stage = RISK_BUYUK
                    return s
                s.target = s.entry + p.tp_r * risk if up else s.entry - p.tp_r * risk
                s.entry_time, s.entry_index = c.time, n
                s.stage = POZISYONDA
                if (c.low <= s.stop) if up else (c.high >= s.stop):
                    close_trade(s, STOP, s.stop, c.time, p)
                return s
            ext = max(ext, c.high) if up else min(ext, c.low)  # yeni tepe: seviye bir sonraki mumda güncellenir
        s.stage = GERI_TEST_YOK if len(m15) >= end else GERI_TEST_BEKLENIYOR
        return s

    # 4) geri test
    end = ev.index + 1 + p.retest_bars
    for n in range(ev.index + 1, min(end, len(m15))):
        c = m15[n]
        touched = c.low <= s.H * (1 + p.touch_tol) if up else c.high >= s.H * (1 - p.touch_tol)
        if not touched:
            runaway = (c.high >= s.H + p.tp_r * (s.H - s.stop)) if up else \
                      (c.low <= s.H - p.tp_r * (s.stop - s.H))
            if runaway:
                s.stage = GERI_TEST_YOK
                return s
            continue
        if p.entry == "kapanis":
            if (c.close <= s.L) if up else (c.close >= s.L):
                s.stage = GERI_TEST_BOZULDU
                return s
            s.entry = c.close
        else:
            # limit emir dokunuş fiyatına (H ± tolerans) konur; dokunan mumda dolar.
            # Mum sonradan nasıl kapanırsa kapansın işlem açılmıştır (atlanmaz).
            s.entry = s.H * (1 + p.touch_tol) if up else s.H * (1 - p.touch_tol)
        risk = (s.entry - s.stop) if up else (s.stop - s.entry)
        if risk <= 0 or risk / s.entry > p.max_risk:
            s.stage = RISK_BUYUK
            return s
        dist = p.boy_kat * s.height if p.exit == "boy" else p.tp_r * risk
        s.target = s.entry + dist if up else s.entry - dist
        s.entry_time, s.entry_index = c.time, n
        s.stage = POZISYONDA
        # limit girişte dokunuş mumunda stop görülmüşse anında stop
        if p.entry == "limit" and ((c.low <= s.stop) if up else (c.high >= s.stop)):
            close_trade(s, STOP, s.stop, c.time, p)
        return s
    s.stage = GERI_TEST_YOK if len(m15) >= end else GERI_TEST_BEKLENIYOR
    return s


def close_trade(s: Setup, result: str, price: float, t: int, p: Params) -> None:
    risk = (s.entry - s.stop) if s.up else (s.stop - s.entry)
    move = (price - s.entry) if s.up else (s.entry - price)
    s.stage, s.exit_price, s.exit_time = result, price, t
    s.r = (move - p.fee * s.entry) / risk


def manage_position(s: Setup, candles: Sequence[Candle], p: Params) -> Setup:
    """Pozisyondaki kurulumu verilen (girişten SONRAKİ) mumlarla ilerletir.
    Aynı mumda hem stop hem hedef varsa STOP sayılır."""
    for c in candles:
        if s.stage != POZISYONDA:
            break
        if (c.low <= s.stop) if s.up else (c.high >= s.stop):
            close_trade(s, STOP, s.stop, c.time, p)
        elif (c.high >= s.target) if s.up else (c.low <= s.target):
            close_trade(s, HEDEF, s.target, c.time, p)
    return s


def manage_choch_exit(s: Setup, candles: Sequence[Candle], opposite_times: set, p: Params) -> Setup:
    """Hedefsiz çıkış: stop yerinde kalır; alt TF'de ters yönde ChoCh/BOS
    oluşan mumun kapanışında işlemden çıkılır."""
    for c in candles:
        if s.stage != POZISYONDA:
            break
        if (c.low <= s.stop) if s.up else (c.high >= s.stop):
            close_trade(s, STOP, s.stop, c.time, p)
        elif c.time in opposite_times:
            close_trade(s, CHOCH_CIKIS, c.close, c.time, p)
    return s


def manage_trail(s: Setup, candles: Sequence[Candle], p: Params) -> Setup:
    """Kaydırmalı stop (gruptaki ORION botunun kuralı): hedef yok; fiyat +1R gidince
    stop girişe, sonra her +1R'de stop 1R kâra kaydırılır. Aynı mumda önce stop."""
    risk = abs(s.entry - s.stop)
    lvl = lambda r: s.entry + r * risk if s.up else s.entry - r * risk
    # durum s.extra'da: canlıda mumlar parça parça gelse de stop kaldığı yerden devam eder
    trail, best = s.extra.get("trail", -1.0), s.extra.get("best", 0)
    per = p.stop_kapanis * 60_000
    for c in candles:
        if s.stage != POZISYONDA:
            break
        if per:
            # acil stop: iğne bile olsa -acil_stop R'de çık
            if (c.low <= lvl(-p.acil_stop)) if s.up else (c.high >= lvl(-p.acil_stop)):
                close_trade(s, STOP, lvl(-p.acil_stop), c.time, p)
                break
            # asıl stop: sadece seçilen zaman diliminin mum kapanışında kontrol edilir
            # (alt TF mumu ilgili periyodun son mumuysa, kapanışı o periyodun kapanışıdır)
            if (c.time + p.ltf_ms) % per == 0 and ((c.close <= lvl(trail)) if s.up else (c.close >= lvl(trail))):
                close_trade(s, STOP if trail < 0 else "KAYDIRMA", c.close, c.time, p)
                break
        elif (c.low <= lvl(trail)) if s.up else (c.high >= lvl(trail)):
            close_trade(s, STOP if trail < 0 else "KAYDIRMA", lvl(trail), c.time, p)
            break
        while (c.high >= lvl(best + 1)) if s.up else (c.low <= lvl(best + 1)):
            best += 1
            trail = best - 1
    s.extra["trail"], s.extra["best"] = trail, best
    return s


def manage_kademeli(s: Setup, candles: Sequence[Candle], p: Params) -> list:
    """Grubun yönetimi: TP1..TP4 = tp_adim × 1..4 R, her hedefte pozisyonun 1/4'ü kapanır,
    TP2 gelince kalan stop girişe çekilir. Aynı mumda stop önce sayılır.
    Durum s.extra'da tutulur (canlıda mum mum devam edebilsin diye).
    Bu çağrıda yeni ulaşılan TP numaralarını döndürür."""
    risk = abs(s.entry - s.stop)
    lvl = lambda r: s.entry + r * risk if s.up else s.entry - r * risk
    ex = s.extra
    ex.setdefault("tp", 0)          # ulaşılan en yüksek TP
    ex.setdefault("kar", 0.0)       # kapanan parçaların toplam R'si
    ex.setdefault("best", 0)        # koşucu: lehte ulaşılan en yüksek tam R
    new = []
    for c in candles:
        if s.stage != POZISYONDA:
            break
        stop_r = 0.0 if ex["tp"] >= 2 else -1.0
        if p.kosu and ex["tp"] >= 3:
            stop_r = max(stop_r, ex["best"] - 1.0)  # her +1R'de stop 1R kaydırılır
        if (c.low <= lvl(stop_r)) if s.up else (c.high >= lvl(stop_r)):
            rest = (4 - ex["tp"]) / 4
            total = ex["kar"] + rest * stop_r
            label = STOP if ex["tp"] == 0 else f"TP{ex['tp']}"
            if p.kosu and ex["tp"] >= 3 and ex["best"] >= 1:
                label = f"TP3+{ex['best']}R"
            _close_r(s, label, lvl(stop_r), c.time, total, p)
            break
        top = 3 if p.kosu else 4
        while ex["tp"] < top and ((c.high >= lvl(p.tp_adim * (ex["tp"] + 1))) if s.up
                                  else (c.low <= lvl(p.tp_adim * (ex["tp"] + 1)))):
            ex["tp"] += 1
            ex["kar"] += 0.25 * p.tp_adim * ex["tp"]
            new.append(ex["tp"])
        if p.kosu:
            while (c.high >= lvl(ex["best"] + 1)) if s.up else (c.low <= lvl(ex["best"] + 1)):
                ex["best"] += 1
            if ex["tp"] >= 3 and ex["best"] >= 4 * p.tp_adim and 4 not in new and ex.get("tp4_bildirildi") is None:
                ex["tp4_bildirildi"] = True
                new.append(4)  # bildirim için: TP4 seviyesi geçildi, koşucu devam ediyor
        elif ex["tp"] == 4:
            _close_r(s, "TP4", lvl(4 * p.tp_adim), c.time, ex["kar"], p)
    return new


def kar_seviyeleri(s, p: Params, giris: float | None = None) -> list:
    """Kısmi kâr seviyeleri (R). kar_boy verilmişse formasyon (kutu) boyunun katları: 1x boy, 2x boy...
    (en az 0.3R, artan sırada). Boy bilinmiyorsa (0) ya da risk 0 ise güvenli varsayılan kar_r (1R, 2R)."""
    giris = giris if giris is not None else (s.entry or getattr(s, "H", 0.0))
    risk = abs(giris - s.stop)
    boy = float(getattr(s, "height", 0.0) or 0.0)
    if p.kar_boy and boy > 0 and risk > 0:
        out = []
        for k in p.kar_boy:
            x = max(k * boy / risk, 0.3, (out[-1] + 0.01) if out else 0.0)
            out.append(round(x, 4))
        return out
    return list(p.kar_r) or [p.ilk_tp]


def manage_yarim(s: Setup, candles: Sequence[Candle], p: Params) -> list:
    """Kademeli kâr + kayan stop: p.kar_r (boşsa (ilk_tp,)) seviyelerinin her birinde pozisyonun ilk_oran'ı
    kapanır; ilk seviyede stop girişe çekilir. Bütün pozisyonda R-basamak kayan stop sürer (+1R'de giriş,
    her +1R'de 1R). Aynı mumda stop önce sayılır. Durum s.extra'da (kn, kar, best, trail): canlıda mumlar
    parça parça gelse de kaldığı yerden devam eder. Bu çağrıda yeni ulaşılan seviye numaralarını döndürür."""
    risk = abs(s.entry - s.stop)
    lvl = lambda r: s.entry + r * risk if s.up else s.entry - r * risk
    gecti = lambda c, r: (c.high >= lvl(r)) if s.up else (c.low <= lvl(r))
    ex = s.extra
    if "kar_seviye" not in ex:   # işlem boyunca sabit (yeniden başlatmada aynı)
        eski = ex.get("kn", 0) or ex.get("best", 0) or ex.get("tp1")   # sürüm öncesi açılmış işlem: eski seviyeler
        ex["kar_seviye"] = (list(p.kar_r) or [p.ilk_tp]) if eski else kar_seviyeleri(s, p)
    hs = ex["kar_seviye"]
    n = int(ex.get("kn", 1 if ex.get("tp1") else 0))   # eski durum dosyası: tp1=True -> 1 seviye alınmış
    kar, best, trail = ex.get("kar", 0.0), ex.get("best", 0), ex.get("trail", -1.0)
    olaylar = []
    for c in candles:
        if s.stage != POZISYONDA:
            break
        if (c.low <= lvl(trail)) if s.up else (c.high >= lvl(trail)):
            total = kar + (1 - n * p.ilk_oran) * trail
            _close_r(s, f"TP{n}" if n else STOP, lvl(trail), c.time, total, p)
            break
        while n < len(hs) and gecti(c, hs[n]):
            kar += p.ilk_oran * hs[n]
            n += 1
            olaylar.append(n)
        if p.son_r and gecti(c, p.son_r):   # genel hedef: kalanın tamamı kapanır (önündeki seviyeler sayıldı)
            _close_r(s, HEDEF, lvl(p.son_r), c.time, kar + (1 - n * p.ilk_oran) * p.son_r, p)
            break
        while gecti(c, best + 1):
            best += 1
            trail = max(trail, best - p.iz_geri)
    ex.update(kn=n, tp1=n > 0, kar=kar, best=best, trail=trail)
    return olaylar


def kalan_kapat(s: Setup, result: str, price: float, t: int, p: Params) -> None:
    """Süre doldu vb.: pozisyonun kalan kısmını price'tan kapat; manage_yarim'in aldığı kısmi kârlar sayılır."""
    risk = abs(s.entry - s.stop)
    move = ((price - s.entry) if s.up else (s.entry - price)) / risk
    n = int(s.extra.get("kn", 0))
    _close_r(s, result, price, t, s.extra.get("kar", 0.0) + (1 - n * p.ilk_oran) * move, p)


def manage_hedefler(s: Setup, candles: Sequence[Candle], p: Params) -> list:
    """Mustafa'nın yönetimi: p.hedefler (R) seviyelerinde eşit parçalar kapanır,
    ilk hedef gelince ("1R verdiği zaman entry atacağım") stop girişe çekilir.
    Aynı mumda stop önce sayılır. Yeni ulaşılan hedef numaralarını döndürür."""
    risk = abs(s.entry - s.stop)
    lvl = lambda r: s.entry + r * risk if s.up else s.entry - r * risk
    hs = list(p.hedefler)
    part = 1.0 / len(hs)
    ex = s.extra
    ex.setdefault("tp", 0)
    ex.setdefault("kar", 0.0)
    new = []
    for c in candles:
        if s.stage != POZISYONDA:
            break
        stop_r = 0.0 if (p.hedef_be and ex["tp"] >= 1) else -1.0
        if (c.low <= lvl(stop_r)) if s.up else (c.high >= lvl(stop_r)):
            total = ex["kar"] + (len(hs) - ex["tp"]) * part * stop_r
            _close_r(s, STOP if ex["tp"] == 0 else f"TP{ex['tp']}", lvl(stop_r), c.time, total, p)
            break
        while ex["tp"] < len(hs) and ((c.high >= lvl(hs[ex["tp"]])) if s.up else (c.low <= lvl(hs[ex["tp"]]))):
            ex["kar"] += part * hs[ex["tp"]]
            ex["tp"] += 1
            new.append(ex["tp"])
        if ex["tp"] == len(hs):
            _close_r(s, f"TP{ex['tp']}", lvl(hs[-1]), c.time, ex["kar"], p)
    return new


# ---------------------------------------------------------------- Draco modu (ALGORITMA.md D1-D8)
def ema_uzaklik(m: Sequence[Candle], simdi: int, step: int, n: int, en_az: int):
    """Son KAPANMIŞ mumun kapanışı EMA(n)'den ne kadar uzakta (oran, + üstünde). < en_az mum / bayat veri (son mum
    2 periyottan eski) / bozuk fiyat → None (fail-closed)."""
    c = [x for x in m if x.time + step <= simdi]
    if len(c) < en_az or simdi - (c[-1].time + step) > 2 * step:
        return None
    e, a = c[0].close, 2 / (n + 1)
    for x in c[1:]:
        e += a * (x.close - e)
    return c[-1].close / e - 1 if e > 0 and c[-1].close > 0 else None


def sanal_sonuclar(m: Sequence[Candle], simdi: int, up: bool, stop: float = 0.12, hedef: float = 0.35) -> list:
    """D3b ısısı için bir coinin sanal işlemleri: 1h mumlarda her 4 saatte bir (UTC) açılıştan giriş, son 14 günde girilip
    son 7 günde kapananların R'leri. Aynı mumda stop önce sayılır; sonuçlanmayan işlem sayılmaz."""
    saat = 3_600_000
    q = simdi // saat * saat
    c = [x for x in m if x.time + saat <= q]
    out, d = [], 1 if up else -1
    for i, x in enumerate(c):
        if x.time // saat % 4 or x.time <= q - 336 * saat or x.open <= 0:
            continue
        s, h = x.open * (1 - d * stop), x.open * (1 + d * stop * hedef)
        for y in c[i:]:
            r = (-1.0 if ((y.low <= s) if up else (y.high >= s)) else
                 hedef if ((y.high >= h) if up else (y.low <= h)) else None)
            if r is not None:
                if y.time + saat > q - 168 * saat:
                    out.append(r)
                break
    return out


def piyasa_isisi(mumlar: dict, simdi: int, up: bool, en_az: int = 500):
    """Bütün coinlerin sanal işlemlerinin ortalama R'si. Yüksek = o yönde herkes kazandı, hareket kaçmış. < en_az → None."""
    r = [x for m in mumlar.values() for x in sanal_sonuclar(m, simdi, up)]
    return sum(r) / len(r) if len(r) >= en_az else None


def draco_yer(acik, symbol: str, up: bool, en_cok: int = 25, ayni: int = 2, fark: int = 7) -> str:
    """D4: yeni işleme yer var mı. acik = [(coin, up)]. Yer varsa "", yoksa neden."""
    if len(acik) >= en_cok:
        return f"açık işlem sınırı ({en_cok})"
    if sum(a == (symbol, up) for a in acik) >= ayni:
        return f"aynı coin ve yönde {ayni} açık işlem"
    net = sum(1 if u else -1 for _, u in acik) + (1 if up else -1)
    if abs(net) > fark:
        return f"yön dengesi (long-short farkı {net:+d}, sınır {fark})"
    return ""


def draco_stop(giris: float, H: float, uc: float, en_az: float, en_cok: float):
    """D6: stop mesafesi (oran) = max(en_az, 1.05 x kırılımın doğal stop mesafesi |H-uc|/H). > en_cok / bozuk → None."""
    if not (giris > 0 and H > 0 and uc > 0):
        return None
    r = max(en_az, 1.05 * abs(H - uc) / H)
    return r if r <= en_cok else None


def _close_r(s: Setup, result: str, price: float, t: int, total_r: float, p: Params) -> None:
    risk = abs(s.entry - s.stop)
    s.stage, s.exit_price, s.exit_time = result, price, t
    s.r = total_r - p.fee * s.entry / risk


def mfe_r(s: Setup, candles: Sequence[Candle]) -> float:
    """Girişten sonra, stop olana kadar fiyatın lehte gittiği en uzak mesafe (R)."""
    risk = abs(s.entry - s.stop)
    best = 0.0
    for c in candles:
        if (c.low <= s.stop) if s.up else (c.high >= s.stop):
            break
        best = max(best, ((c.high - s.entry) if s.up else (s.entry - c.low)) / risk)
    return best


def risk_pct(s: Setup) -> float:
    return 100 * abs(s.entry - s.stop) / s.entry if s.entry else 0.0


def chunk_after(m15: List[Candle], t: int) -> List[Candle]:
    """t zamanından sonra açılan mumlar."""
    i = bisect.bisect_right([c.time for c in m15], t)
    return m15[i:]
