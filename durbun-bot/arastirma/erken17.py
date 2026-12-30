"""17. tur: erken pay. python erken17.py [sinav a p] (ARASTIRMA_70_40.md)"""
import sys; from multiprocessing import Pool; from pathlib import Path
import numpy as np, pandas as pd; from numba import njit
SV=sys.argv[1:]; sys.argv=['x','','v']; from spot_vadeli import g
G=86_400_000; HAL=[(1.,.25),(.35,.25),(.35,.5),(.5,.25),(.5,.5)]
@njit
def sim(t,o,h,l,c,i,T,e,r,y,a,p,tp,gun,mas,fon):
    """r: stopun giriş fiyatına oranı. (R, bitiş)"""
    gor=False; s=e*(1-y*r); d=e*r
    while i<len(t):
        m=(mas+(fon*(t[i]+300000-T)/G if y>0 else 0.))/r; al,ka=(p*a,1-p) if gor else (0.,1.)
        ko,iy=(l[i],h[i]) if y>0 else (h[i],l[i])
        if y*(ko-(e if gor else s))<=0: return al+(0. if gor else y*(s-e)/d)-m,t[i]+300000
        if y*(iy-e)>=a*d: gor=True; al,ka=p*a,1-p
        if y*(iy-e)>=tp*d: return al+ka*tp-m,t[i]+300000
        if t[i]+300000>=T+gun*G: return al+ka*y*(c[i]-e)/d-m,t[i]+300000
        i+=1
    return np.nan,t[-1]+300000
def coin(a):
    s,x,yer=a; X=g.oku(s,Path(yer))[:5]; t,o=X[0],X[1]; out=[]
    for ix,T,y,r,ic in zip(x.index,x['T'],x.yon,x.risk,x.ic):
        i=np.searchsorted(t,T)
        if i>=len(t) or t[i]-T>g.SAAT: continue
        tp,gu=g.UZUN if ic>0 else (8.,g.SURE); out.append((ix,*[w for a_,p_ in HAL for w in sim(*X,i,T,o[i],r,y,a_,p_,float(tp),gu,g.MASRAF,g.FONLAMA)]))
    return out
def main():
    from spot_vadeli_olc import oz
    d=pd.read_pickle('/tmp/sv/f14.pkl'); d=d[d.dn=='c'] if SV else d[d.dn!='c']; u=d.drop_duplicates(['coin','T','yon','risk','ic'])
    P=[(s,v,'/tmp/veri/5m' if a else '/tmp/sv/v/5m') for (s,a),v in u.groupby(['coin',u.dn=='a'])]
    with Pool(4) as q: D=pd.DataFrame([w for z in q.imap_unordered(coin,P,chunksize=4) for w in z],columns=['i']+[k+str(j) for j in range(len(HAL)) for k in('E','F')]).set_index('i')
    d=d.merge(u.join(D)[['coin','T','yon','risk','ic',*D.columns]],on=['coin','T','yon','risk','ic']).sort_values('T',kind='stable').reset_index(drop=True); z=d[d.R0.notna()&d.E0.notna()]; print('kutu_13 ile en büyük fark',abs(z.E0-z.R0).max())
    for j,(a,p) in enumerate(HAL):
        if SV and j and (a,p)!=(float(SV[1]),float(SV[2])): continue
        q=g.sec(d[d[f'E{j}'].notna()].assign(R=lambda x:x[f'E{j}'],bitis=lambda x:x[f'F{j}'])); w=(q.R-q.R.mean()).groupby(q['T']//(7*G)).sum(); r=q.R
        print(f'{a}R %{p*100:.0f}',*[f'| {n} {oz(q[q.dn==n],m)}' for n,m in(('a',24),('b',24),('c',35)) if (q.dn==n).any()],f'| t{r.sum()/np.sqrt((w**2).sum()):+.2f} kazanan ort {r[r>0].mean():.2f} ortanca {r[r>0].median():.2f}')
        if SV: print(q.groupby(pd.to_datetime(q['T'],unit='ms').dt.year).R.agg(['size','sum',lambda v:(v>0).mean()]).round(3).to_string())
if __name__=='__main__': main()
