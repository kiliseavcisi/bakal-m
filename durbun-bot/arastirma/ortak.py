"""Ortak: veri, tek işlem benzetimi, özet. Mühür: AC=1 yoksa 2024+ hiç okunmaz."""
import os,glob,numpy as np,pandas as pd
from numba import njit
V='/tmp/vf/'; G=86400000; H=3600000; M5=300000; ms=lambda s:pd.Timestamp(s).value//10**6
AC=os.environ.get('AC')=='1'; SON=ms('2026-12-29') if AC else ms('2024-01-01'); MAS=.0015
def coinler(): return sorted(os.path.basename(p)[:-8] for p in glob.glob(V+'*.parquet'))
def oku(s):
    d=pd.read_parquet(V+s+'.parquet'); d=d[d.t<SON]; d=d[(d[list('ohlc')]>0).all(axis=1)]
    if len(d)<2000: return None
    try: f=pd.read_parquet(V+s+'.fon'); f=f[f.t<SON]; ft,fc=f.t.to_numpy(np.int64),np.r_[0.,np.cumsum(f.f.to_numpy(float))]
    except FileNotFoundError: ft,fc=np.zeros(0,np.int64),np.zeros(1)
    return (d.t.to_numpy(np.int64),*(d[k].to_numpy(float) for k in 'ohlcqb'),ft,fc)
@njit
def oyna(t,o,h,l,c,ft,fc,T,Y,LIM,OM,ST,HE,SURE,mas,kes):
    """T: emir anı; LIM 0 = açılıştan, değilse limit (OM ms geçerli). ST/HE giriş fiyatına oran. Döner: R, bitiş, giriş zamanı."""
    n=len(T); R=np.full(n,np.nan); B=np.zeros(n,np.int64); E=np.zeros(n,np.int64)
    for a in range(n):
        i=np.searchsorted(t,T[a]); y=Y[a]
        if i>=len(t) or t[i]-T[a]>600000: continue
        lim=LIM[a]>0
        if lim:
            L=LIM[a]; dol=False
            while i<len(t) and t[i]<T[a]+OM:
                if y>0 and l[i]<=L*(1-.0005) or y<0 and h[i]>=L*(1+.0005): dol=True; break
                i+=1
            if not dol: continue
            e=min(L,o[i]) if y>0 else max(L,o[i])
        else: e=o[i]
        s=e*(1-y*ST[a]); p=e*(1+y*HE[a]); b=t[i]; k=i
        while True:
            if y*((l[k] if y>0 else h[k])-s)<=0: x=min(s,o[k]) if (y>0 and k>i) else max(s,o[k]) if (y<0 and k>i) else s; break
            if (k>i or not lim) and y*((h[k] if y>0 else l[k])-p)>=0: x=p; break
            if k+1>=len(t) or t[k]+M5>=b+SURE[a]: 
                x=c[k]
                if k+1>=len(t) and t[k]+M5>=kes: x=np.nan      # dönem sınırı: sonuç bilinmiyor
                break
            k+=1
        f=fc[np.searchsorted(ft,t[k],'right')]-fc[np.searchsorted(ft,b,'right')]
        R[a]=(y*(x/e-1)-mas-y*f)/ST[a]; B[a]=t[k]+M5; E[a]=b
    return R,B,E
@njit
def tek_(co,E,B,n,cap):
    bos=np.zeros(n,np.int64); out=np.zeros(len(E),np.bool_); acik=np.zeros(0,np.int64)
    for i in range(len(E)):
        if bos[co[i]]>E[i]: continue
        if (bos>E[i]).sum()>=cap: continue
        out[i]=True; bos[co[i]]=B[i]
    return out
def sec(x,cap=9999):
    x=x[x.R.notna()].sort_values(['E','coin'],kind='stable'); co=x.coin.astype('category').cat.codes.to_numpy(np.int64)
    return x[tek_(co,x.E.to_numpy(),x.B.to_numpy(),int(co.max())+1 if len(co) else 1,cap)]
def oz(q,ay=None):
    if len(q)<30: return f'n{len(q)}'
    r=q.R; ay=ay or max((q.E.max()-q.E.min())/G/30.44,1); s=(r-r.mean()).groupby(q.E//(7*G)).sum(); e=np.r_[0,q.sort_values('B').R.cumsum()]
    return f"ayda {len(q)/ay:5.0f} %{100*(r>0).mean():4.1f} {r.mean():+.3f}R ayda {r.sum()/ay:+6.1f}R t{r.sum()/np.sqrt((s**2).sum()):+5.1f} dd {(np.maximum.accumulate(e)-e).max():4.0f}R"
def donem(q): return ' || '.join(f"{a} {oz(q[(q.E>=ms(b))&(q.E<ms(c))],m)}" for a,b,c,m in ([('20-22','2020-01-01','2023-01-01',36),('23','2023-01-01','2024-01-01',12)]+([('24-26','2024-01-01','2027-01-01',36)] if AC else [])))
