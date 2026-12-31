"""İşlem grafiği: üst dilim mumları, kutu, giriş, stop ve hedef çizgisi (PNG)."""
from __future__ import annotations

import io
from datetime import datetime

AD = {"durbun": "dürbün", "nal": "at nalı", "engulf": "engulf", "doji+engulf": "doji+engulf"}
AD |= {f"{k} {f}": f"{a} {v}" for k, a in (("kirik", "kırılan"), ("geri", "geri dönüşlü")) for f, v in AD.items()}


def ciz(rec: dict, c, ust_ms: int, tz) -> bytes | None:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    if len(c) < 5:
        return None
    s, (lo, hi) = rec["setup"], rec["kutu"]
    n = len(c)
    i = next((k for k, x in enumerate(c) if x.time == rec["form_t"]), n - 1)
    i0 = max(0, i - (1 if "engulf" in rec["formasyon"] else 3))
    fig = Figure(figsize=(9, 6), facecolor="#fcfcfb")
    ax = fig.add_axes([0.03, 0.09, 0.80, 0.82])
    ax.set_facecolor("#fcfcfb")
    for k, x in enumerate(c):
        r = "#12876f" if x.close >= x.open else "#d03b3b"
        ax.plot([k, k], [x.low, x.high], color=r, lw=1.3, zorder=3)
        ax.bar(k, max(x.body_top - x.body_bottom, (hi - lo) * 0.01), bottom=x.body_bottom, width=0.62, color=r, zorder=4)
    ax.fill_between([i0 - 0.5, n + 7], lo, hi, color="#2a78d6", alpha=0.15, lw=0, zorder=1)
    ax.axvspan(i0 - 0.5, i + 0.5, color="#2a78d6", alpha=0.08, lw=0, zorder=0)
    cizgi = [("Emir" if s.get("stage") == "geri_test_bekleniyor" else "Giriş", s["H"], "#0b0b0b"), ("Stop", s["stop"], "#d03b3b")] + \
        [(f"TP{k + 1}" if len(s["extra"]["tps"]) > 1 else "Hedef", x, "#12876f") for k, x in enumerate(s["extra"]["tps"])]
    ys = [x.low for x in c] + [x.high for x in c] + [v for _, v, _ in cizgi]
    alt, ust = min(ys), max(ys)
    pay = (ust - alt) * 0.04
    ax.set_ylim(alt - pay, ust + pay)
    ax.set_xlim(-1, n + 7)
    onceki = None
    for ad, v, r in sorted(cizgi, key=lambda q: q[1]):
        ax.plot([i, n + 7], [v, v], color=r, lw=1.6, ls="-" if ad in ("Giriş", "Emir", "Stop") else "--", zorder=5)
        y = v if onceki is None else max(v, onceki + pay * 1.1)     # yazılar üst üste binmesin
        onceki = y
        ax.annotate(f"{ad}  {v:.5g}", (n + 7, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=11,
                    color=r, annotation_clip=False)
    if rec.get("fib"):                                              # emirli yol: Fibonacci'nin 0'ı ve 1'i
        a, u = rec["fib"]
        for f in (0, 0.25, 0.5, 0.75, 1):
            ax.plot([i0 - 0.5, n + 7], [a + f * (u - a)] * 2, color="#8a8780", lw=0.8, ls=":", zorder=2)
            if f in (0, 0.5, 1):
                ax.annotate(f"{f:g}".replace(".", ","), (i0 - 0.5, a + f * (u - a)), xytext=(-4, 0), textcoords="offset points", ha="right", va="center", fontsize=9, color="#52514e", zorder=6, bbox={"fc": "#fcfcfb", "ec": "none", "pad": 1})
    yer = list(range(0, n, max(1, n // 6)))
    ax.set_xticks(yer)
    ax.set_xticklabels([datetime.fromtimestamp(c[k].time / 1000, tz).strftime("%d.%m\n%H:%M") for k in yer], fontsize=9, color="#52514e")
    ax.set_yticks([])
    for b in ax.spines.values():
        b.set_visible(False)
    ax.set_title(f"{rec['symbol']} · {rec['htf']} {AD[rec['formasyon']]} · {'LONG' if s['direction'] == 'UP' else 'SHORT'}", loc="left", fontsize=14, color="#0b0b0b")
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=130)
    return b.getvalue()
