import pandas as pd, sys
D = pd.read_csv(sys.argv[1], usecols=["coin","yon","tb","ta","tfa","tfler","tetik","giris_t","yil","m123","cf"])
D = D[D.coin != "BTC"] if "yeni" in sys.argv[1] else D
def live(g):
    g = g.sort_values(["tetik", "tb"]); son = -1; kul = set(); out = []
    for r in g.itertuples():
        if r.tb <= son or (r.tfa, r.ta) in kul: continue
        out.append(r.Index); son = r.tetik; kul.add((r.tfa, r.ta))
    return out
def bt(g):
    g = g.sort_values(["ta", "tfa", "tb"]); son = -1; out = []; bitti = set()
    for r in g.itertuples():
        if (r.tfa, r.ta) in bitti: continue
        if r.tb <= son: continue
        out.append(r.Index); son = r.tetik; bitti.add((r.tfa, r.ta))
    return out
for ad, f in (("canlı kuralı (ilk tetiklenen kazanır)", live), ("eski geri test kuralı", bt)):
    idx = [i for _, g in D.groupby("coin") for i in f(g)]
    x = D.loc[idx]
    print(f"{ad:38s} n={len(x):6d} m123 {x.m123.mean():+.3f} (2020-23 {x[x.yil<=2023].m123.mean():+.3f} / 2024-26 {x[x.yil>=2024].m123.mean():+.3f}) "
          f"SHORT {x[x.yon<0].m123.mean():+.3f} LONG {x[x.yon>0].m123.mean():+.3f} toplam {x.m123.sum():+.0f}R")
