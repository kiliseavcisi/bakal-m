"""Kurulum grafiği (ALGORITMA.md C1-C6): formasyon, kırılım, giriş, stop, hedefler ve stopun izi tek resimde.

veri() kurulum kaydını çizim sözlüğüne çevirir, ciz() resmi, aciklama() resmin altındaki yazıyı üretir.
Ağ ya da bot durumu kullanmaz. matplotlib yoksa `VAR` False olur, ciz() None döner."""
from __future__ import annotations

import html
import io
import logging

from pattern import detect, detect_nal, doji_formasyonlari, esit_seviyeler, nal_box, nal_seviyeleri

log = logging.getLogger("grafik")
try:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle
    VAR = True
except Exception as _e:  # noqa: BLE001
    VAR = False
    log.warning("grafik kapalı: matplotlib yok (%s)", _e)

ZEMIN, YAZI, SOLUK, IZGARA = "#131722", "#e6e9f0", "#8f96a8", "#232a3b"
YES, KIR, MAVI, TURUNCU, SARI, MOR = "#26a69a", "#ef5350", "#5b9cf6", "#ff9f43", "#ffd54f", "#b388ff"
AD = {"durbun": "dürbün", "nal": "at nalı", "doji": "doji", "esit": "eşit seviye", "nalsev": "at nalı seviyesi"}
EK_RENK = {"doji": SARI, "esit": MOR, "nal": "#4dd0e1", "durbun": "#90a4ae", "nalsev": "#f48fb1"}
KURAL = {("durbun", True): "2 kırmızı + 2 yeşil mum, ortadaki ikisi 1. ve 4. mumun gövde üstünü aşmıyor",
         ("durbun", False): "2 yeşil + 2 kırmızı mum, ortadaki ikisi 1. ve 4. mumun gövde altına inmiyor",
         ("nal", True): "kırmızı-yeşil-kırmızı-yeşil, 4. mum 3. mumu yutuyor",
         ("nal", False): "yeşil-kırmızı-yeşil-kırmızı, 4. mum 3. mumu yutuyor",
         ("doji", True): "gövdesi boyunun en çok %10'u; sonra kutunun üstünde ilk kapanış geldi",
         ("doji", False): "gövdesi boyunun en çok %10'u; sonra kutunun altında ilk kapanış geldi"}
SIRA = ("durbun", "nal", "doji", "esit", "nalsev")


def ek_formasyonlar(mumlar: dict, tf_ms: dict, up: bool, lo: float, hi: float, dokunus: int, ltf_ms: int,
                    ayar: dict, kendi=None) -> list:
    """Kutuyla kesişen, aynı yönlü, fiyat kutuya gelmeden doğmuş ve o ana kadar test edilmemiş bütün formasyonlar:
    [(ad, tf, alt, üst, doğum_ms)]. mumlar: {tf: mum listesi}; ayar: {"doji": oran, "nal": tanım, "strict": bool,
    "formasyon_tfs": [...], "doji_tfs": [...], "esit_tfs": [...], "nal_tfs": [...]}; kendi: (ad, tf, doğum) atlanır."""
    yon, out = ("UP" if up else "DOWN"), []
    for tf, c in mumlar.items():
        step, bul = tf_ms[tf], []
        if tf in ayar["formasyon_tfs"]:
            for i in range(3, len(c)):
                w = c[i - 3:i + 1]
                g = detect(w, strict_wicks=ayar.get("strict", False))
                if g:
                    bul.append(("durbun", w[-1].time + step, g.direction, *((min(q.low for q in w), g.line)
                                if g.direction == "UP" else (g.line, max(q.high for q in w)))))
                g = detect_nal(w, tanim=ayar.get("nal", "kb"))
                if g:
                    bul.append(("nal", w[-1].time + step, g.direction, *nal_box(g)))
        if tf in ayar["doji_tfs"] or tf in ayar["formasyon_tfs"]:
            bul += [("doji", *z[:4]) for z in doji_formasyonlari(c, step, ayar.get("doji") or 0.1)]
        if tf in ayar["esit_tfs"]:
            bul += [("esit", *z) for z in esit_seviyeler(c, step)]
        if tf in ayar["nal_tfs"]:
            bul += [("nalsev", *z) for z in nal_seviyeleri(c, step)]
        for ad, t0, d, a, u in bul:
            if d != yon or t0 > dokunus or not max(a, lo) < min(u, hi) or (ad, tf, t0) == kendi:
                continue
            if any(q.time >= t0 and q.time + step <= dokunus - ltf_ms and q.low <= u and q.high >= a for q in c):
                continue
            out.append((ad, tf, a, u, t0))
    return sorted(out, key=lambda z: (SIRA.index(z[0]), -tf_ms[z[1]], z[4]))


def veri(rec: dict, s, p, mum: list, htf: list, ekler: list, eksik: list, tf_ms: dict, saat, hane: int,
         seviyeler: list, gun: float = 10) -> dict | None:
    """Kurulum kaydı → ciz()/aciklama() sözlüğü. Eksik temel alan (kutu, kırılım) varsa None."""
    ex, giris = s.extra, (s.entry or s.H)
    risk = abs(giris - s.stop)
    if not (ex.get("bolge") and ex.get("tetik") and giris and risk > 0) or rec["htf"] not in tf_ms:
        return None
    kademe = p.exit == "yarim"
    hedef = [(r, f"TP{k}") for k, r in enumerate(seviyeler, 1)] + ([(p.son_r, "HEDEF")] if kademe and p.son_r else [])
    v = {"sembol": rec["symbol"], "up": s.up, "giris": giris, "risk": risk, "saat": saat, "hane": hane,
         "kutu": tuple(ex["bolge"]), "tf": rec["htf"], "ad": rec.get("formasyon", "durbun"), "ltf": rec["ltf"],
         "kirilim": ex.get("kirilim"), "fib": ex.get("fib") or 0, "htf": htf, "mum": mum, "dogum": s.start,
         "tf_ms": tf_ms[rec["htf"]], "ltf_ms": tf_ms[rec["ltf"]], "tetik": ex["tetik"], "dokunus": ex.get("dokunus", ex["tetik"]),
         "uc": ex.get("uc"), "uc_doji": bool(ex.get("uc_doji")), "genis": bool(ex.get("genis")), "kirilan": ex.get("kirilan"),
         "hedefler": hedef, "oran": p.ilk_oran, "gun": gun, "min_stop": p.min_stop, "ekler": ekler, "eksik": eksik,
         "iz_geri": p.iz_geri if kademe else None,
         "iz": [(k, k - p.iz_geri) for k in range(1, int(p.son_r or 5)) if k - p.iz_geri > -1] if kademe else [],
         "rec": {k: rec.get(k) for k in ("kutu_hacim", "hacim", "denge", "bias", "doji", "esit", "nal_seviye")}}
    if s.exit_time:
        v["sonuc"] = {"durum": s.stage, "r": s.r, "cikis": s.exit_price, "cikis_ms": s.exit_time, "giris_ms": s.entry_time,
                      "kn": int(ex.get("kn", 0)), "best": int(ex.get("best", 0)), "trail": ex.get("trail", -1.0)}
    return v


def aciklama(v: dict, sinir: int = 1024) -> str:
    """Resmin altındaki yazı: ne buldu, neden girdi, yol, iz. En fazla `sinir` karakter (Telegram resim yazısı)."""
    up, r_, f = v["up"], v["rec"], (lambda x: f"{x:.{v['hane']}f}")
    sev = lambda r: f(v["giris"] + (1 if up else -1) * r * v["risk"])   # noqa: E731
    son = v.get("sonuc")
    yon = "üstünde" if up else "altında"
    bas = f"🔎 <b>{html.escape(v['sembol'])} {'LONG' if up else 'SHORT'}</b>" + (f" · {son['r']:+.2f}R" if son else "")
    ne = [f"Kutu: {v['tf']} {AD[v['ad']]} ({KURAL[(v['ad'], up)]})"]
    if r_["kutu_hacim"]:
        ne.append(f"Kutu hacmi ortalamanın {r_['kutu_hacim']:.1f} katı")
    if v["kirilan"]:
        ne.append(f"{v['ltf']} {v['kirilim'] or 'kırılım'}: kutunun içinde {f(v['kirilan'])} {yon} kapanış"
                  + (f", hacim {r_['hacim']:g}x" if r_["hacim"] else ""))
    ne.append("Dönüş mumu " + ("doji" if v["uc_doji"] else "doji değil"))
    if r_["denge"] is not None:
        ne.append(f"24 saatlik alıcı/satıcı dengesi {r_['denge']:+.2f}")
    if r_["bias"] and r_["bias"][0]:
        ne.append(f"15m yapı {'yukarı' if r_['bias'][0] > 0 else 'aşağı'}")
    grup: dict = {}
    for ad, tf, *_ in v["ekler"]:
        grup.setdefault(ad, {}).setdefault(tf, 0)
        grup[ad][tf] += 1
    ek = [f"{AD[ad] if ad != 'esit' else 'eşit ' + ('dip' if up else 'tepe')}: "
          + ", ".join(tf + (f"×{n}" if n > 1 else "") for tf, n in d.items()) for ad, d in grup.items()] or ["yok"]
    if v["eksik"]:
        ek.append("bakılamayan zaman dilimi: " + ", ".join(v["eksik"]))
    if son:
        yol = [f"{son['kn']} hedef alındı, fiyat en iyi {son['best']}R basamağına ulaştı",
               ("Stop ilk yerinde kaldı" if son["trail"] <= -1 else f"Stop {son['trail']:+g}R'ye kaymıştı")
               + f", çıkış {f(son['cikis'])}" + (" (genel hedef)" if son["durum"] == "HEDEF" else "")]
    else:
        n = len(v["hedefler"])
        yol = [f"Limit {f(v['giris'])}, stop {f(v['giris'] - (v['risk'] if up else -v['risk']))}"
               + (f" (%{100 * v['min_stop']:g}'e genişletildi)" if v["genis"] else f" (dönüş ucunun {'altı' if up else 'üstü'})")]
        yol += [f"{ad} {sev(r)} ({r:.1f}R): " + (f"%{100 * v['oran']:.0f} kapat" if k < n else "kalanı kapat")
                for k, (r, ad) in enumerate(v["hedefler"], 1)]
    iz = " · ".join(f"{k}R'de {st:+g}R" for k, st in v["iz"])
    blok = lambda b, x: f"\n\n<b>{b}</b>\n" + "\n".join("• " + z for z in x)   # noqa: E731
    metin = lambda n_, e_: (bas + blok("Neden girdi", n_) + blok("Kutuda test edilmemiş diğer formasyonlar", e_)   # noqa: E731
                            + blok("Ne oldu" if son else "Yol", yol) + (f"\n\n<b>Stopun izi</b>\n{iz}" if iz and not son else ""))
    t = metin(ne, ek)
    while len(t) > sinir and len(ek) > 1:      # sığmıyorsa en az önemliden başlayarak kısalt (etiket bölünmez)
        ek = ek[:-2] + ["…"] if len(ek) > 2 else ["…"]
        t = metin(ne, ek)
    while len(t) > sinir and len(ne) > 1:
        ne = ne[:-1]
        t = metin(ne, ek)
    return t if len(t) <= sinir else bas


def iz_basamaklari(mumlar, giris: float, risk: float, up: bool, iz_geri: float) -> list:
    """Stopun gerçek yolu: [(mum_sırası, R), ...] — strategy.manage_yarim ile aynı kural (ilk stop −1R)."""
    out, best, tr = [(0, -1.0)], 0, -1.0
    for i, c in enumerate(mumlar):
        x = ((c.high - giris) if up else (giris - c.low)) / risk if risk > 0 else 0
        while x >= best + 1:
            best += 1
            tr = max(tr, best - iz_geri)
        if tr != out[-1][1]:
            out.append((i, tr))
    return out


def formasyon_yeri(htf, ad: str, dogum: int, tf_ms: int, lo: float, hi: float):
    """Formasyon mumlarının (ilk, son) sırası; bulunamazsa None."""
    if ad == "doji":
        r = [i for i, c in enumerate(htf) if c.low == lo and c.high == hi and c.time < dogum
             and abs(c.close - c.open) <= 0.1 * (c.high - c.low) * 1.0001]
        return (r[-1], r[-1]) if r else None
    r = next((i for i, c in enumerate(htf) if c.time + tf_ms == dogum), None)
    return (r - 3, r) if r is not None and r >= 3 else None


def _mum(ax, ms, x0=0, soluk=None):
    ince = (max(c.high for c in ms) - min(c.low for c in ms)) * 0.003   # düz mum da çizgi olarak görünsün
    for i, c in enumerate(ms):
        r = YES if c.close >= c.open else KIR
        a = 1.0 if soluk is None or not soluk(i) else 0.45
        ax.plot([x0 + i] * 2, [c.low, c.high], color=r, lw=0.9, alpha=a, zorder=3)
        h = max(abs(c.close - c.open), ince)
        ax.add_patch(Rectangle((x0 + i - 0.33, min(c.open, c.close)), 0.66, h, color=r, alpha=a, lw=0, zorder=3))


def _eksen(ax, ms, saat, n=6):
    ax.set_facecolor(ZEMIN)
    ax.grid(color=IZGARA, lw=0.6)
    ax.tick_params(colors=SOLUK, labelsize=9, length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.yaxis.tick_right()
    adim = max(1, len(ms) // n)
    yer = list(range(0, len(ms), adim))
    ax.set_xticks(yer)
    ax.set_xticklabels([saat(ms[i].time) for i in yer])


def _ayir(yler, bosluk):
    """Üst üste binen etiketleri aralar; sırayı korur."""
    s = sorted(range(len(yler)), key=lambda i: yler[i])
    out = list(yler)
    for a, b in zip(s, s[1:]):
        out[b] = max(out[b], out[a] + bosluk)
    kay = sum(out[i] - yler[i] for i in s) / max(1, len(s))
    return [y - kay for y in out]


def ciz(v: dict) -> bytes | None:
    """veri() sözlüğünden PNG (telefonda okunacak dikey boy). Çizilemiyorsa None."""
    if not VAR or len(v.get("mum") or []) < 5 or not v["risk"] > 0:
        return None
    ms = v["mum"]
    sira = {c.time: i for i, c in enumerate(ms)}
    q0, t0 = sira.get(v["tetik"]), sira.get(v["dokunus"], 0)
    if q0 is None:
        return None
    up, d, giris, risk, saat = v["up"], (1 if v["up"] else -1), v["giris"], v["risk"], v["saat"]
    fy = lambda x: f"{x:.{v['hane']}f}"   # noqa: E731
    lv = lambda r: giris + d * r * risk   # noqa: E731
    lo, hi = v["kutu"]
    son = v.get("sonuc")
    fig = Figure(figsize=(10, 12.5), facecolor=ZEMIN)
    FigureCanvasAgg(fig)
    fig.text(0.03, 0.972, v["sembol"], color=YAZI, fontsize=22, weight="bold", va="center")
    fig.text(0.97, 0.972, (f"{son['durum']}  {son['r']:+.2f}R" if son else "LONG" if up else "SHORT"),
             color=YES if (son["r"] > 0 if son else up) else KIR, fontsize=20, weight="bold", ha="right", va="center")
    fig.text(0.03, 0.944, f"{'LONG' if up else 'SHORT'} · {v['tf']} {AD[v['ad']]} kutusu → {v['ltf']} {v['kirilim'] or 'kırılım'} → fib {v['fib']:g} girişi",
             color=SOLUK, fontsize=13, va="center")
    # ---------------------------------------------------------- 1) kutunun kendi zaman dilimi
    ax = fig.add_axes([0.03, 0.685, 0.86, 0.215])
    av = fig.add_axes([0.03, 0.615, 0.86, 0.06])
    yer = formasyon_yeri(v["htf"], v["ad"], v["dogum"], v["tf_ms"], lo, hi) if v["htf"] else None
    ax.set_title(f"1. Kutu nereden geldi ({v['tf']}) · mavi alan kutu", color=YAZI, fontsize=13, loc="left")
    if yer:
        a = max(0, yer[0] - 22)
        hs = [c for c in v["htf"][a:yer[1] + 21]]
        f0, f1 = yer[0] - a, yer[1] - a
        _mum(ax, hs, soluk=lambda i: not f0 <= i <= f1)
        ax.add_patch(Rectangle((f0 - 0.5, lo), len(hs) - f0 + 0.5, hi - lo, color=MAVI, alpha=0.2, lw=0, zorder=1))
        boy = max(c.high for c in hs) - min(c.low for c in hs) or lo * 0.01
        for n, i in enumerate(range(f0, f1 + 1), 1):
            ax.text(i, hs[i].high + boy * 0.03, "doji" if v["ad"] == "doji" else str(n), color=SARI, fontsize=12, weight="bold", ha="center")
        ax.set_ylim(min(c.low for c in hs) - boy * 0.05, max(c.high for c in hs) + boy * 0.13)
        _eksen(ax, hs, saat, 5)
        ax.tick_params(labelbottom=False)
        av.bar(range(len(hs)), [c.volume for c in hs], width=0.66, color=[SARI if f0 <= i <= f1 else "#4a5368" for i in range(len(hs))])
        if f0 >= 20:
            ort = sum(c.volume for c in hs[f0 - 20:f0]) / 20
            av.plot([f0 - 20.4, f1 + 0.5], [ort, ort], color=YAZI, lw=1.2, ls="--")
        kh = v["rec"].get("kutu_hacim")
        av.text(0.0, 1.0, "hacim" + (f" · sarı mumlar önceki 20 mumun {kh:.1f} katı" if kh else ""), color=SOLUK, fontsize=10.5, va="top", transform=av.transAxes)
        _eksen(av, hs, saat, 5)
        av.set_yticks([])
        av.set_ylim(0, max(c.volume for c in hs) * 1.45 or 1)
        for q in (ax, av):
            q.set_xlim(-1, len(hs))
    else:
        for q in (ax, av):
            q.set_axis_off()
        ax.text(0.5, 0.5, "Formasyon mumları çekilen pencerede yok", color=SOLUK, ha="center", transform=ax.transAxes)
    # ---------------------------------------------------------- 2) onay zaman dilimi
    ax = fig.add_axes([0.03, 0.045, 0.86, 0.515])
    a = max(0, min(t0, q0) - 12, q0 - 90)
    if son:
        z = next((i for i, c in enumerate(ms) if c.time + v["ltf_ms"] > son["cikis_ms"]), len(ms) - 1)
        b = min(len(ms), max(z, q0) + 6, a + 420)
    else:
        b = q0 + 1
    gs = ms[a:b]
    q, tt = q0 - a, max(0, t0 - a)
    genis = len(gs) + (0 if son else max(24, int(len(gs) * 0.7)))
    _mum(ax, gs)
    enr = max([r for r, _ in v["hedefler"]] + [1])
    if son:   # görünür aralık gerçek yola göre
        enr = min(enr, max([1.0] + [d * ((c.high if up else c.low) - giris) / risk for c in gs[q:]]) + 0.5)
    ys = [lv(-1), lv(enr)] + [c.low for c in gs] + [c.high for c in gs]
    y0, y1 = min(ys), max(ys)
    fark = y1 - y0
    ax.set_ylim(y0 - fark * (0.14 if up else 0.05), y1 + fark * (0.05 if up else 0.14))
    sol = genis * 0.2                       # sol şerit: kutudaki diğer formasyonların adı ve yeri
    ax.set_xlim(-sol, genis * 1.27)
    _eksen(ax, gs, saat, 4)
    ax.set_title(f"2. Kırılım, giriş ve {'gerçekte izlediği yol' if son else 'beklenen yol'} ({v['ltf']})", color=YAZI, fontsize=13, loc="left")
    ax.add_patch(Rectangle((-1, lo), genis + 1, hi - lo, color=MAVI, alpha=0.14, lw=0, zorder=1))
    if v["ekler"]:
        tur: dict = {}
        for ad, tf, elo, ehi, _t in v["ekler"]:
            ax.add_patch(Rectangle((-sol, elo), sol * 0.16, ehi - elo, color=EK_RENK.get(ad, SOLUK), alpha=0.55, lw=0, zorder=2))
            tur.setdefault((ad, tf), []).append((min(max(elo, y0), y1) + min(max(ehi, y0), y1)) / 2)
        sec = sorted(((k, min(ys_, key=lambda y: abs(y - giris)), len(ys_)) for k, ys_ in tur.items()), key=lambda z: abs(z[1] - giris))[:10]
        for ((ad, tf), _y, n), ey in zip(sec, _ayir([z[1] for z in sec], fark * 0.027)):
            ad_ = "eşit " + ("dip" if up else "tepe") if ad == "esit" else "at nalı sv." if ad == "nalsev" else AD[ad]
            ax.text(-sol * 0.8, ey, f"{tf} {ad_}" + (f" ×{n}" if n > 1 else ""), color=EK_RENK.get(ad, SOLUK), fontsize=9.5, va="center", zorder=7)
    uci = next((i for i in range(tt, q + 1) if (gs[i].low if up else gs[i].high) == v["uc"]), None)

    def not_(i, y, s, renk, alt):
        ax.annotate(s, (i, y), (i, y + (-1 if alt else 1) * fark * 0.06), color=renk, fontsize=11, weight="bold", ha="center",
                    va="top" if alt else "bottom", arrowprops=dict(arrowstyle="-", color=renk, lw=0.9), zorder=8, annotation_clip=True)
    if t0 >= a and uci is not None and uci - tt >= 5:
        not_(tt, gs[tt].high if up else gs[tt].low, "kutuya\ngirdi", SOLUK, not up)
    if uci is not None:
        not_(uci, v["uc"], "dönüş" + (" (doji)" if v["uc_doji"] else ""), SARI, up)
    if v["kirilan"]:
        p0 = next((i for i in range(q - 1, -1, -1) if (gs[i].high if up else gs[i].low) == v["kirilan"]), max(0, q - 5))
        ax.plot([p0, q + 1], [v["kirilan"]] * 2, color=TURUNCU, lw=2, zorder=6)
        not_(q, gs[q].high if up else gs[q].low, v["kirilim"] or "kırılım", TURUNCU, not up)
        if uci is not None and v["fib"]:
            bas = max(c.high for c in gs[uci:q + 1]) if up else min(c.low for c in gs[uci:q + 1])
            ax.plot([uci, q], [v["uc"], bas], color=MOR, lw=1.3, ls="--", zorder=4)
            for f_, y in ((0, bas), (1, v["uc"])):
                ax.plot([uci, q + 0.5], [y, y], color=MOR, lw=0.8, ls=":", zorder=4)
                ax.text(uci - 0.6, y, f"fib {f_}", color=MOR, fontsize=9.5, va="center", ha="right", zorder=7, clip_on=True)
    ax.add_patch(Rectangle((q, min(lv(-1), giris)), genis - q, risk, color=KIR, alpha=0.12, lw=0, zorder=1))
    ax.add_patch(Rectangle((q, min(giris, lv(enr))), genis - q, abs(lv(enr) - giris), color=YES, alpha=0.07, lw=0, zorder=1))
    cizgi = [(giris, f"GİRİŞ {fy(giris)}", YAZI), (lv(-1), f"STOP {fy(lv(-1))}", KIR)]
    cizgi += [(lv(r), f"{ad} {fy(lv(r))} ({r:.1f}R)", YES) for r, ad in v["hedefler"] if r <= enr]
    for (y, s, renk), ey in zip(cizgi, _ayir([z[0] for z in cizgi], fark * 0.034)):
        ax.plot([q, genis], [y, y], color=renk, lw=1.3, zorder=5)
        ax.text(genis * 1.012, ey, s, color=renk, fontsize=11, weight="bold", va="center", zorder=7)
    iz = v["iz_geri"] is not None
    if son:
        gi = next((i for i, c in enumerate(gs) if c.time + v["ltf_ms"] > son["giris_ms"]), q)
        ci = next((i for i, c in enumerate(gs) if c.time + v["ltf_ms"] > son["cikis_ms"]), len(gs) - 1)
        if iz:
            xs, yy = [gi], [lv(-1)]
            for i, r in iz_basamaklari(gs[gi + 1:ci], giris, risk, up, v["iz_geri"])[1:]:
                xs += [gi + 1 + i] * 2
                yy += [yy[-1], lv(r)]
            ax.plot(xs + [max(ci, gi + 1)], yy + [yy[-1]], color=TURUNCU, lw=2.4, zorder=6)
        ax.plot([gi], [giris], "o", color=YAZI, ms=9, mec=ZEMIN, mew=1.5, zorder=9)
        ax.plot([ci], [son["cikis"]], "X", color=YES if son["r"] > 0 else KIR, ms=14, mec=ZEMIN, mew=1.5, zorder=9)
    else:
        x0, x1 = q + 2, genis - 1
        kx = lambda r: x0 + (x1 - x0) * r / enr   # noqa: E731
        ax.annotate("", (x1, lv(enr)), (x0, giris), arrowprops=dict(arrowstyle="-|>", color=YES, lw=1.6, ls="--"), zorder=6)
        ax.plot([kx(r) for r, _ in v["hedefler"]], [lv(r) for r, _ in v["hedefler"]], "o", color=YES, ms=8, mec=ZEMIN, mew=1.5, zorder=7)
        if iz:
            xs, yy = [x0], [lv(-1)]
            for r, st in v["iz"]:
                xs += [kx(r)] * 2
                yy += [yy[-1], lv(st)]
            ax.plot(xs + [x1], yy + [yy[-1]], color=TURUNCU, lw=2.4, zorder=6)
    if iz:
        fig.text(0.97, 0.012, "turuncu basamak: stopun izi", color=TURUNCU, fontsize=11, ha="right", va="center")
    fig.text(0.03, 0.012, f"mavi alan: {v['tf']} {AD[v['ad']]} kutusu · solda: kutudaki diğer formasyonlar", color=SOLUK, fontsize=11, va="center")
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=160, facecolor=ZEMIN)
    return out.getvalue()
