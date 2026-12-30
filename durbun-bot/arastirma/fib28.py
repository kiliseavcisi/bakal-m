"""28. tur: bacağın 0,618'ine limit emir, stop bacağın dibinin arkasında, bütün coinler. python fib28.py [kur] (ARASTIRMA_70_40.md)"""
from neden25 import *
TF28=[(15*DK,'15dk'),(30*DK,'30dk'),(45*DK,'45dk'),(SA,'1s'),(2*SA,'2s')]; W=3; CIK=('0.5R','1R','bacak ucu','uzantı 0,27','3R')
def pivotlar(h,l,w):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    n=len(h); D=np.zeros(n,bool); T=np.zeros(n,bool)
    if n>2*w: D[w:n-w]=l[w:n-w]<=sw(l,2*w+1).min(1); T[w:n-w]=h[w:n-w]>=sw(h,2*w+1).max(1)
    return np.flatnonzero(D),np.flatnonzero(T)
@njit(cache=True)
def tara28(t,o,h,l,c,Z,A,HI,UST,F,BOY,PAY,OMR,ASMA):
    """long gözüyle. Z: dibin onaylandığı an, A: dip, HI: o ana kadarki tepe, UST: dipten önceki son tepe. Satır: dip no, dolum mumu, giriş, stop oranı, bacak tepesi, tepe anı"""
    out=[]
    for k in range(len(Z)):
        i=np.searchsorted(t,Z[k]); a=A[k]; hi=HI[k]; th=Z[k]; son=Z[k]+OMR; kir=False
        while i<len(t) and t[i]<son:
            b=hi-a; e=hi-F*b
            if kir and b>=BOY*abs(e) and o[i]>e and l[i]<=e-ASMA*abs(e):
                s=a-PAY*b; out.append((k,i,e,(e-s)/abs(e),hi,th)); break
            if l[i]<a or (kir and l[i]<=e): break                 # dip kırıldı ya da seviye doldurmadan değdi: kurulum bitti
            if h[i]>hi: hi=h[i]; th=t[i]
            if c[i]>UST[k]: kir=True
            i+=1
    return out
def coin28(A_):
    s,yer,b0,b1=A_; X=g.oku(s,Path(yer)/'5m'); t=X[0]; D=[f.astype(float) for f in X[1:5]]
    if len(t)<90*288: return []
    r=np.random.default_rng(sum(map(ord,s))); out=[]; o,h,l,c=D; gor={}
    c4=c[::48]; em=pd.Series(c4).ewm(span=200,adjust=False).mean().to_numpy()
    for y in(1,-1):
        O,Hh,Ll,C=(o,h,l,c) if y>0 else (-o,-l,-h,-c)
        for ms_,ad in TF28:
            k5=t//ms_; bb=np.flatnonzero(np.r_[True,k5[1:]!=k5[:-1]]); bs=np.r_[bb[1:],len(t)]-1; hh=np.maximum.reduceat(Hh,bb); ll=np.minimum.reduceat(Ll,bb); ta=k5[bb]*ms_
            P,U=pivotlar(hh,ll,W); P=P[P+W<len(ta)-1]
            if len(P)<5 or len(U)<5: continue
            q=np.searchsorted(U,P-W)-1; P=P[q>=0]; q=q[q>=0]; ust=hh[U[q]]; HI=np.max([hh[P+z] for z in range(W+1)],0)       # dipten önce onaylanmış tepe
            for F in(.5,.618):
                for k,i,e,rs,hi,th in tara28(t,O,Hh,Ll,C,ta[P+W]+ms_,ll[P],HI,ust,F,.006,.05,3*G,.0005):
                    if not b0<=t[i]<b1 or not .003<=rs<=.12: continue
                    an=(F,y,i)
                    if an in gor: gor[an][8]+=1; continue
                    E=abs(e); a=ll[P[k]]; bac=(hi-a)/E; uc=(hi-e)/E/rs; jk=i+int(r.integers(-2016,2016)); w=[]; z4=min(len(em)-1,i//48-1)
                    for hd in(.5,1.,uc,uc+.27*bac/rs,3.):
                        for jj,p in((i,E),(jk,o[jk] if 0<jk<len(t) else np.nan)):
                            if not np.isfinite(p): w.append(np.nan); continue
                            R,b=cik(t,h,l,c,jj,p,rs,y,float(hd),20,0,.0015); w.append(R-(g.FONLAMA*(b-t[jj])/G/rs if y>0 else 0))
                    gor[an]=[s,F,y,int(t[i]),E,rs,ms_/SA,bac,1,(th-ta[P[k]])/SA,(t[i]-th)/SA,float(y*(E-em[z4])>0) if z4>200 else np.nan,uc,*w]
    return list(gor.values())
KOL=['coin','F','yon','T','e','rs','tf','boy','N','sure','yas','trend','uc']+[f'{a}{k}' for k in range(5) for a in 'RK']
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted((Path(k)/'5m').glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin28,P,chunksize=2) for w in z],columns=KOL).to_pickle('/tmp/sv/f28.pkl')
    d=pd.read_pickle('/tmp/sv/f28.pkl'); d=d[d.coin.isin(g.liste())]; d['dn']=np.where(d['T']<ms('2022-01-01'),'20-21',np.where(d['T']<ms('2024-01-01'),'22-23','24-26'))
    def yaz(n_,m,ks=range(5)):
        for k in ks:
            o=[]
            for dn,v in d[m].groupby('dn'):
                v=v[v[f'R{k}'].notna()]; R=v[f'R{k}']; f=(R-R.mean()).groupby(v['T']//(7*G)).sum(); o.append(f"{dn} n{len(v)} %{100*(R>0).mean():.0f} {R.mean():+.3f} (t{R.sum()/np.sqrt((f**2).sum()):+.1f}) rast {v[f'K{k}'].mean():+.3f}")
            print(f'{n_:34s} {CIK[k]:12s}',' | '.join(o))
    for F in(.618,.5): yaz(f'{F} hepsi',d.F==F)
    a=d.F==.618
    for n_,m in(('taze ≤6s',a&(d.yas<=6)),('≥3% bacak',a&(d.boy>=.03)),('≥3% + taze',a&(d.boy>=.03)&(d.yas<=6)),('2+ dilim',a&(d.N>=2)),('3+ dilim',a&(d.N>=3)),('trend yönünde',a&(d.trend==1)),('trende karşı',a&(d.trend==0)),('long',a&(d.yon>0)),('short',a&(d.yon<0)),('trend+≥3%+2 dilim',a&(d.trend==1)&(d.boy>=.03)&(d.N>=2))): yaz(n_,m,(0,2,3))
