"""Dürbün mum formasyonu tespiti.

Kurallar (paylaşılan görsellerden):

YÜKSELİŞ (dipte oluşur)
  1) Sıra ve renk: KIRMIZI, KIRMIZI, YEŞİL, YEŞİL.
  2) 2. ve 3. mumun gövdeleri, 1. ve 4. mumun gövdelerini YUKARI doğru ihlal
     edemez. Çizgi = min(1. mum gövde üstü, 4. mum gövde üstü).
  3) İğneler aşağı doğru taşabilir; mum boyu önemli değildir.

DÜŞÜŞ (tepede oluşur) — yükselişin tam tersi
  1) Sıra ve renk: YEŞİL, YEŞİL, KIRMIZI, KIRMIZI.
  2) 2. ve 3. mumun gövdeleri, 1. ve 4. mumun gövdelerini AŞAĞI doğru ihlal
     edemez. Çizgi = max(1. mum gövde altı, 4. mum gövde altı).
  3) İğneler yukarı doğru taşabilir.

`strict_wicks=True` verilirse ortadaki mumların iğnelerinin de çizgiyi
ihlal etmemesi şartı aranır (daha az ama daha temiz sinyal).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(frozen=True, slots=True)      # slots: yüz binlerce mum hafızada durur
class Candle:
    time: int  # açılış zamanı, ms (epoch)
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    taker: float = -1.0  # taker alış hacmi (Binance kline alan 9); -1 = bilinmiyor

    @property
    def green(self) -> bool:
        return self.close > self.open

    @property
    def red(self) -> bool:
        return self.close < self.open

    @property
    def body_top(self) -> float:
        return max(self.open, self.close)

    @property
    def body_bottom(self) -> float:
        return min(self.open, self.close)


@dataclass(frozen=True)
class Signal:
    direction: str  # "UP" veya "DOWN"
    line: float  # ihlal edilmemesi gereken gövde çizgisi
    candles: tuple  # 4 mum


def detect(candles: Sequence[Candle], strict_wicks: bool = False) -> Optional[Signal]:
    """Son 4 (kapanmış) mumda dürbün formasyonu var mı bakar."""
    if len(candles) < 4:
        return None
    c1, c2, c3, c4 = candles[-4:]

    # Yükseliş: K K Y Y
    if c1.red and c2.red and c3.green and c4.green:
        line = min(c1.body_top, c4.body_top)
        ok = c2.body_top <= line and c3.body_top <= line
        if strict_wicks:
            ok = ok and c2.high <= line and c3.high <= line
        if ok:
            return Signal("UP", line, (c1, c2, c3, c4))

    # Düşüş: Y Y K K
    if c1.green and c2.green and c3.red and c4.red:
        line = max(c1.body_bottom, c4.body_bottom)
        ok = c2.body_bottom >= line and c3.body_bottom >= line
        if strict_wicks:
            ok = ok and c2.low >= line and c3.low >= line
        if ok:
            return Signal("DOWN", line, (c1, c2, c3, c4))

    return None


def is_star(history: Sequence[Candle], sig: Signal, trend_bars: int = 10,
            long_mult: float = 1.0, small_ratio: float = 0.5) -> bool:
    """Sabah / Akşam Yıldızı şartları (dürbüne ek filtre).

    history: dürbünün 4 mumu dahil, öncesindeki mumlarla birlikte (en az
    trend_bars + 4 mum). Şartlar (yükseliş; düşüş tam tersi):
      1) Önceki trend: 1. mumun kapanışı, trend_bars mum öncesinin kapanışından düşük.
      2) 1. mum uzun: gövdesi, önceki trend_bars mumun ortalama gövdesinin
         long_mult katından büyük. 2. ve 3. mum küçük: gövdeleri 1. mumun
         small_ratio katından küçük.
      3) 4. mum, 1. mum gövdesinin ortasının üstünde kapanır.
    """
    if len(history) < trend_bars + 4:
        return False
    c1, c2, c3, c4 = sig.candles
    prev = history[-(trend_bars + 4):-4]
    body = lambda c: abs(c.close - c.open)
    b1 = body(c1)
    avg = sum(body(c) for c in prev) / len(prev)
    if b1 <= 0 or b1 < long_mult * avg:
        return False
    if body(c2) > small_ratio * b1 or body(c3) > small_ratio * b1:
        return False
    mid = (c1.open + c1.close) / 2
    if sig.direction == "UP":
        return c1.close < prev[0].close and c4.close > mid
    return c1.close > prev[0].close and c4.close < mid


def detect_nal(candles: Sequence[Candle], tanim: str = "tv") -> Optional[Signal]:
    """At nalı (HorseShoe) formasyonu, son 4 mum.

    tanim="kb" (KutuBot tanımı): renkler K-Y-K-Y (yükseliş) / Y-K-Y-K (düşüş); her mumun gövdesi
      menzilinin en az %15'i (doji yok); 4. mumun gövdesi 3. mumun gövdesini yutar. İğneler önemsiz.
    tanim="tv" (aşağıdaki eski tanım):

    TradingView "HorseShoe - At Nalı" (coinsspor) göstergesinin açıklamasına göre:
      - Yükseliş: KIRMIZI, YEŞİL, KIRMIZI, YEŞİL.  Düşüş: YEŞİL, KIRMIZI, YEŞİL, KIRMIZI.
      - 1. ve 4. mumun gövdesi ortadaki iki mumun gövdesinden uzun.
      - 4. mumun gövdesi 1. mumdan uzun (eşit ya da 1. uzunsa at nalı değil).
    Signal.line: kutunun giriş tarafı (yükselişte üst, düşüşte alt sınır).
    """
    if len(candles) < 4:
        return None
    c1, c2, c3, c4 = candles[-4:]
    body = lambda c: abs(c.close - c.open)
    if tanim == "kb":
        for c in (c1, c2, c3, c4):
            if c.high <= c.low or body(c) / (c.high - c.low) < 0.15:
                return None
        if c4.body_top < c3.body_top or c4.body_bottom > c3.body_bottom:
            return None
        if c1.red and c2.green and c3.red and c4.green:
            return Signal("UP", max(c2.body_top, c3.body_top), (c1, c2, c3, c4))
        if c1.green and c2.red and c3.green and c4.red:
            return Signal("DOWN", min(c2.body_bottom, c3.body_bottom), (c1, c2, c3, c4))
        return None
    b1, b2, b3, b4 = map(body, (c1, c2, c3, c4))
    if not (b1 > max(b2, b3) and b4 > max(b2, b3) and b4 > b1):
        return None
    if c1.red and c2.green and c3.red and c4.green:
        return Signal("UP", max(c2.body_top, c3.body_top), (c1, c2, c3, c4))
    if c1.green and c2.red and c3.green and c4.red:
        return Signal("DOWN", min(c2.body_bottom, c3.body_bottom), (c1, c2, c3, c4))
    return None


def nal_box(sig: Signal) -> tuple:
    """At nalı kutusu (alt, üst).
    Yükselişte: 4 mumun en düşük iğnesi → ortadaki mumların gövde üstü.
    Düşüşte:   ortadaki mumların gövde altı → 4 mumun en yüksek iğnesi."""
    if sig.direction == "UP":
        return min(c.low for c in sig.candles), sig.line
    return sig.line, max(c.high for c in sig.candles)


def doji_kutulari(candles: Sequence[Candle], tf_ms: int, oran: float = 0.1, ileri: int = 12) -> list:
    """Doji kutuları: gövde <= oran * menzil olan mum; kutu = iğneden iğneye (alt, üst).
    Yön: sonraki `ileri` mumda ilk kapanış kutunun üstündeyse "UP" (geri dönüşte long bölgesi),
    altındaysa "DOWN". Oluşum zamanı = o kırılım mumunun kapanışı.
    Dönüş: [(oluşum_ms, yön, alt, üst), ...]"""
    return [x[:4] for x in doji_formasyonlari(candles, tf_ms, oran, ileri)]


def doji_formasyonlari(candles: Sequence[Candle], tf_ms: int, oran: float = 0.1, ileri: int = 12) -> list:
    """doji_kutulari + doji mumunun hacmi: [(oluşum_ms, yön, alt, üst, hacim_oranı), ...]. hacim_oranı = doji mumu /
    önceki 20 mum ortalaması; hesaplanamıyorsa None (H1b)."""
    out = []
    for i, c in enumerate(candles):
        rg = c.high - c.low
        if rg <= 0 or abs(c.close - c.open) > oran * rg:
            continue
        for k in range(i + 1, min(i + 1 + ileri, len(candles))):
            q = candles[k]
            if q.close > c.high or q.close < c.low:
                ort = sum(x.volume for x in candles[i - 20:i]) / 20 if i >= 20 else 0
                h = c.volume / ort if ort > 0 else None
                out.append((q.time + tf_ms, "UP" if q.close > c.high else "DOWN", c.low, c.high,
                            h if h is not None and 0 <= h < float("inf") else None))
                break
    return out


def nal_seviyeleri(candles: Sequence[Candle], tf_ms: int, tol: float = 0.001, ileri: int = 12) -> list:
    """At nalı seviyesi: renkleri sırayla
    değişen 4 mum (K-Y-K-Y ya da Y-K-Y-K), gövdeleri aynı fiyatta üst üste biniyor (gövde kesişimindeki
    boşluk en fazla tol * fiyat; iğneler sayılmaz). Seviye bandı = gövde kesişimi (en az %0.1 genişlik).
    Yön: sonraki `ileri` mumda bandın dışına ilk kapanış (üstüne: "UP" = geri dönüşte long desteği).
    Dönüş: [(oluşum_ms, yön, alt, üst), ...] (oluşum = kırılım mumunun kapanışı)."""
    out = []
    for j in range(3, len(candles)):
        w = candles[j - 3:j + 1]
        renk = [c.green for c in w], [c.red for c in w]
        if not ((renk[1][0] and renk[0][1] and renk[1][2] and renk[0][3])
                or (renk[0][0] and renk[1][1] and renk[0][2] and renk[1][3])):
            continue
        u, a = max(c.body_bottom for c in w), min(c.body_top for c in w)
        if u - a > tol * w[-1].close:
            continue
        lo, hi = min(u, a), max(u, a)
        m = (lo + hi) / 2
        lo, hi = min(lo, m * 0.9995), max(hi, m * 1.0005)
        for c in candles[j + 1:j + 1 + ileri]:
            if c.close > hi or c.close < lo:
                out.append((c.time + tf_ms, "UP" if c.close > hi else "DOWN", lo, hi))
                break
    return out


def esit_seviyeler(candles: Sequence[Candle], tf_ms: int, tol: float = 0.001, pv: int = 2, ara: int = 50) -> list:
    """Eşit dipler ("UP": geri dönüşte long) / eşit tepeler ("DOWN"): iki pivot (pv+pv mum) arasındaki fark
    en fazla tol * fiyat, aralarında 3..ara mum ve aradaki fiyat ikisinin de dışına çıkmamış. Bunlar
    likidite (stop) havuzudur. Kutu = iki seviyenin aralığı (en az tol genişliğinde).
    Oluşum = ikinci pivotun onay mumunun kapanışı. Dönüş: [(oluşum_ms, yön, alt, üst), ...]"""
    n = len(candles)
    H = [c.high for c in candles]
    L = [c.low for c in candles]
    pl = [i for i in range(pv, n - pv) if L[i] <= min(L[i - pv:i + pv + 1])]
    ph = [i for i in range(pv, n - pv) if H[i] >= max(H[i - pv:i + pv + 1])]
    out = []
    for piv, A, yon in ((pl, L, "UP"), (ph, H, "DOWN")):
        for a_i, i in enumerate(piv):
            for j in piv[a_i + 1:]:
                if j - i > ara:
                    break
                if j - i < 3 or abs(A[j] - A[i]) > tol * A[i]:
                    continue
                ara_ = A[i + 1:j]
                if (yon == "UP" and min(ara_) < min(A[i], A[j])) or (yon == "DOWN" and max(ara_) > max(A[i], A[j])):
                    continue
                lo, hi = min(A[i], A[j]), max(A[i], A[j])
                if hi - lo < tol * lo:
                    lo, hi = lo - tol * lo / 2, hi + tol * lo / 2
                out.append((candles[j + pv].time + tf_ms, yon, lo, hi))
                break
    return out


def _taze_say(kutular, candles, tf_ms, yon, lo, hi, dokunus, ltf_ms, en_eski) -> int:
    n = 0
    for t0, d, a, u in kutular:
        if d != yon or t0 > dokunus or t0 < en_eski or not max(a, lo) < min(u, hi):
            continue
        if any(c.time >= t0 and c.time + tf_ms <= dokunus - ltf_ms and c.low <= u and c.high >= a
               for c in candles):
            continue
        n += 1
    return n


def taze_nallar(candles: Sequence[Candle], tf_ms: int, yon: str, lo: float, hi: float, dokunus: int,
                ltf_ms: int, en_eski: int = 0) -> int:
    """Bölgeyle kesişen, aynı yönlü, dokunuşa kadar test edilmemiş at nalı seviyesi sayısı (taze_dojiler gibi)."""
    return _taze_say(nal_seviyeleri(candles, tf_ms), candles, tf_ms, yon, lo, hi, dokunus, ltf_ms, en_eski)


def taze_dojiler(candles: Sequence[Candle], tf_ms: int, yon: str, lo: float, hi: float, dokunus: int,
                 ltf_ms: int, oran: float = 0.1, en_eski: int = 0) -> int:
    """Bölgeyle (lo, hi) kesişen, aynı yönlü ve bölgeye dokunulduğu ana kadar hiç test edilmemiş (taze)
    doji kutusu sayısı. Taze: oluşumundan sonra, dokunuştan bir onay mumu öncesine kadar kapanmış
    mumların hiçbiri kutuya girmemiş."""
    return _taze_say(doji_kutulari(candles, tf_ms, oran), candles, tf_ms, yon, lo, hi, dokunus, ltf_ms, en_eski)


# --------------------------------------------------------------------------------------------------
# Bias (yol): coinin büyük zaman dilimindeki yönü.
# 1) Günlük boşaltılmış bölge: günlük mum gövdesi önceki 14 günün ortalama mum boyunun k katından büyükse
#    (güçlü hareket) hareketin çıktığı bölge = önceki günün iğneden iğneye aralığı + güçlü mumun açılışı.
#    Fiyat sonraki `hafiza` gün içinde bu bölgeye geri dönerse bias o hareketin yönüdür (aşağı hareketin
#    çıktığı bölgeye dönüş = short bias). Birden çok bölge varsa en yenisi geçerli.
# 2) Bölge yoksa 4h piyasa yapısı: pivot (pv+pv mum) tepe kapanışla kırıldıysa yukarı, dip kırıldıysa aşağı.
# Geri test (80 coin, 2025-2026, dürbün + doji + hacim + denge): EMA50 4h trendi 622 işlem +0.175R
# (yeni 40 coin +0.109R); boşaltılmış bölge, yoksa 4h yapı 673 işlem +0.244R (yeni 40 coin +0.189R);
# sadece boşaltılmış bölge yönünde 306 işlem +0.385R (yeni 40 coin +0.322R).
# --------------------------------------------------------------------------------------------------
def bosaltilmis_bolge(gunluk: Sequence[Candle], k: float = 1.25, hafiza: int = 60) -> int:
    """Son (kapanmış) günlük mumun dokunduğu en yeni boşaltılmış bölgenin yönü: +1 / -1, yoksa 0."""
    n = len(gunluk)
    if n < 16:
        return 0
    boy = [c.high - c.low for c in gunluk]
    bolgeler = []
    son = 0
    for i in range(1, n):
        c = gunluk[i]
        son = 0
        for lo, hi, d, j in reversed(bolgeler):
            if i - j <= hafiza and c.low <= hi and c.high >= lo:
                son = d
                break
        if i >= 14:
            atr = sum(boy[i - 14:i]) / 14
            b = c.close - c.open
            if atr > 0 and abs(b) > k * atr:
                p = gunluk[i - 1]
                bolgeler.append((min(p.low, c.open), max(p.high, c.open), 1 if b > 0 else -1, i))
    return son


def yapi_yonu(mumlar: Sequence[Candle], pv: int = 3) -> int:
    """Piyasa yapısı: son kırılan pivotun yönü (+1 tepe kapanışla kırıldı, -1 dip kırıldı, 0 henüz yok)."""
    ph = pl = None
    s = 0
    for i in range(len(mumlar)):
        k = i - pv
        if k - pv >= 0:
            pencere = mumlar[k - pv:k + pv + 1]
            if mumlar[k].high >= max(c.high for c in pencere):
                ph = mumlar[k].high
            if mumlar[k].low <= min(c.low for c in pencere):
                pl = mumlar[k].low
        c = mumlar[i].close
        if ph is not None and c > ph:
            s, ph = 1, None
        elif pl is not None and c < pl:
            s, pl = -1, None
    return s


def taze_esitler(candles: Sequence[Candle], tf_ms: int, yon: str, lo: float, hi: float, dokunus: int,
                 ltf_ms: int, en_eski: int = 0) -> int:
    """Bölgeyle kesişen, aynı yönlü, dokunuşa kadar test edilmemiş eşit tepe/dip (likidite) sayısı."""
    return _taze_say(esit_seviyeler(candles, tf_ms), candles, tf_ms, yon, lo, hi, dokunus, ltf_ms, en_eski)
