"""30. tur: 0,618 tarifi büyük dilimlerde. python fib30.py [kur] (ARASTIRMA_70_40.md)"""
from fib28 import *
OL=((SA,'1s',.025,20),(4*SA,'4s',.015,20),(12*SA,'12s',.015,60),(G,'1g',.015,90)); O22,O24=ms('2022-01-01'),ms('2024-01-01')
@njit(cache=True)
def cik30(t,h,l,c,i,e,r,y,tp,gun):
    """hedef limit (%0,05 aşma), stop/süre piyasa. (R net, bitiş); fonlama hariç"""
    j=i; T=t[i]+gun*86400000; hf=e*(1+y*tp*r); st=e*(1-y*r)
    while j<len(t) and t[j]<T:
        if (l[j]<=st) if y>0 else (h[j]>=st): return -1-.0012/r,t[j]+300000
        if j>i and ((h[j]>=hf*1.0005) if y>0 else (l[j]<=hf*.9995)): return tp-.0005/r,t[j]+300000
        j+=1
    if j>=len(t): return np.nan,t[-1]
    return y*(c[j-1]/e-1)/r-.0012/r,t[j-1]+300000
def coin30(A_):
    s,yer,b0,b1=A_; X=g.oku(s,Path(yer)/'5m'); t=X[0]; o,h,l,c,v=[f.astype(float) for f in X[1:6]]; out=[]
    if len(t)<90*288: return out
    r=np.random.default_rng(sum(map(ord,s)))
    for y in(1,-1):
        O,Hh,Ll,C=(o,h,l,c) if y>0 else (-o,-l,-h,-c)
        for ms_,ad,enaz,gun in OL:
            k5=t//ms_; bb=np.flatnonzero(np.r_[True,k5[1:]!=k5[:-1]]); hh=np.maximum.reduceat(Hh,bb); ll=np.minimum.reduceat(Ll,bb); vv=np.add.reduceat(v,bb); ta=k5[bb]*ms_; n30=30*G//ms_
            nor=pd.Series(vv).rolling(n30,min_periods=n30//2).mean().shift(1).to_numpy(); P,U=pivotlar(hh,ll,W); P=P[P+W<len(ta)-1]
            if len(P)<2 or len(U)<2: continue
            q=np.searchsorted(U,P-W)-1; P=P[q>=0]; q=q[q>=0]
            if not len(P): continue
            HI=np.max([hh[P+z] for z in range(W+1)],0)
            for k,i,e,rs,hi,th in tara28(t,O,Hh,Ll,C,ta[P+W]+ms_,ll[P],HI,hh[U[q]],.618,.006,.05,max(3*G,30*ms_),.0005):
                if not b0<=t[i]<b1 or not enaz<=rs<=.40: continue
                E=abs(e); uc=(hi-e)/E/rs; bac=(hi-ll[P[k]])/E; p=P[k]; hac=max(vv[p],vv[p+1])/nor[p] if nor[p]>0 else np.nan; jk=i+int(r.integers(-30*288,30*288)); w=[]
                for hd in(uc,uc+.27*bac/rs):
                    for jj,pr in((i,E),(jk,o[jk] if 0<jk<len(t) else np.nan)):
                        if not np.isfinite(pr): w.append(np.nan); continue
                        R,b=cik30(t,h,l,c,jj,pr,rs,y,float(hd),gun); w.append(R-(g.FONLAMA*(b-t[jj])/G/rs if y>0 else 0))
                out.append((s,ad,y,int(t[i]),E,rs,bac,hac,*w))
    return out
def tt(v,R): r=v[R]; f=(r-r.mean()).groupby(v['T']//(7*G)).sum(); return r.sum()/max(1e-9,np.sqrt((f**2).sum()))
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted((Path(k)/'5m').glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin30,P,chunksize=2) for w in z],columns='coin olcek yon T e rs boy hac R0 K0 R1 K1'.split()).to_pickle('/tmp/sv/f30.pkl')
    d=pd.read_pickle('/tmp/sv/f30.pkl'); d=d[d.coin.isin(g.liste())]; e=d[d['T']<O24]; S=[]; print('açık kalan %',round(100*d.R1.isna().mean(),2)); print(e.groupby('olcek').rs.describe()[['count','50%']])
    for ol in('1s','4s','12s','1g'):
        for hn,hm in(('hacimsiz',e.e>0),('dip ≥2,5x',e.hac>=2.5)):
            for yn,ym in(('ikisi',e.e>0),('long',e.yon>0),('short',e.yon<0)):
                for k,kn in enumerate(('tepe','uzantı')):
                    v=e[(e.olcek==ol)&hm&ym&e[f'R{k}'].notna()]; a,b=v[v['T']<O22][f'R{k}'],v[v['T']>=O22][f'R{k}']
                    S.append((ol,hn,yn,kn,len(v),100*(v[f'R{k}']>0).mean(),a.mean(),b.mean(),v[f'R{k}'].mean(),v[f'K{k}'].mean(),tt(v,f'R{k}') if len(v) else 0))
    S=pd.DataFrame(S,columns='ölçek hacim yön hedef n isabet r2021 r2223 ort rast t'.split()); print(S.round(3).to_string()); ok=S[(S.r2021>0)&(S.r2223>0)&(S.t>=3)&(S.n>=100)]; print('geçen',len(ok)); print(ok.round(3).to_string())
