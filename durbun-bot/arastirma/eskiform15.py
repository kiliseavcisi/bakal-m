"""15. tur: eski/FORMUL.md formasyon modeli vadelide. python eskiform15.py [olc]  (ARASTIRMA_70_40.md)"""
import sys, warnings; from pathlib import Path; from multiprocessing import Pool
import numpy as np, pandas as pd; from numba import njit
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pattern import Candle, detect, doji_kutulari
DK=60_000; SA=60*DK; GUN=24*SA; M5=5*DK; MAL=.0015; ASMA=.0005
TF={'5m':M5,'15m':15*DK,'30m':30*DK,'1h':SA,'2h':2*SA,'4h':4*SA,'6h':6*SA,'12h':12*SA,'1d':GUN}
KTF={**{k:v for k,v in TF.items() if v>=30*DK},'1w':7*GUN}; ms=lambda s:int(pd.Timestamp(s,tz='UTC').value//10**6)

def topla(X,ad):
    """5m -> ad mumları; eksik 5m'li dilim atılır (hafta pazartesi başlar)"""
    t=X[0]; k=(t-4*GUN)//ad*ad+4*GUN if ad==7*GUN else t//ad*ad
    b=np.flatnonzero(np.r_[True,k[1:]!=k[:-1]]); n=np.diff(np.r_[b,len(t)]); s=np.r_[b[1:],len(t)]-1
    Y=[k[b],X[1][b],np.maximum.reduceat(X[2],b),np.minimum.reduceat(X[3],b),X[4][s],np.add.reduceat(X[5],b),np.add.reduceat(X[6],b)]
    m=n>=ad//M5*.98; return [y[m] for y in Y]
@njit(cache=True)
def ilk_test(t,h,l,t0,a,u,son):
    """kutuya oluşumdan sonra ilk giren mumun zamanı (yoksa çok büyük)"""
    out=np.full(len(t0),1<<62)
    for i in range(len(t0)):
        j=np.searchsorted(t,t0[i])
        while j<len(t) and t[j]<t0[i]+son:
            if l[j]<=u[i] and h[j]>=a[i]: out[i]=t[j]; break
            j+=1
    return out
def mumlar(Y): return [Candle(int(a),*map(float,b)) for a,*b in zip(*Y[:6])]
@njit(cache=True)
def _esit(t,A,s,ad,tol=.001,pv=2,ara=50):
    """pattern.esit_seviyeler'in tek yönü; s=1 dipler, -1 tepeler (A işaretiyle çevrilir)"""
    n=len(A); P=np.zeros(n,np.bool_); O=[(0.,0.,0.,0.)]
    for i in range(pv,n-pv): P[i]=s*A[i]<=(s*A[i-pv:i+pv+1]).min()
    for i in range(pv,n-pv):
        if not P[i]: continue
        for j in range(i+3,min(i+ara+1,n-pv)):
            if not P[j] or abs(A[j]-A[i])>tol*A[i]: continue
            if (s*A[i+1:j]).min()<min(s*A[i],s*A[j]): continue
            lo,hi=min(A[i],A[j]),max(A[i],A[j])
            if hi-lo<tol*lo: lo,hi=lo-tol*lo/2,hi+tol*lo/2
            O.append((float(t[j+pv]+ad),float(s),lo,hi)); break
    return O[1:]
def esit_seviyeler(Y,ad): return [(a,'UP' if b>0 else 'DOWN',c,d) for a,b,c,d in _esit(Y[0],Y[3],1,ad)+_esit(Y[0],Y[2],-1,ad)]
def kutular(Y,cs,ad,fn):
    """fn'in kutuları + ilk test anı; t0'a göre sıralı dizi (t0,yön,alt,üst,ilk test)"""
    K=fn(cs,ad)
    if not K: return np.zeros((5,0))
    a=np.array([(k[0],1 if k[1]=='UP' else -1,k[2],k[3]) for k in K],float).T; a=a[:,np.argsort(a[0],kind='stable')]
    return np.vstack([a,ilk_test(Y[0],Y[2],Y[3],a[0].astype(np.int64),a[2],a[3],33*GUN)])
def taze(K,ad,y,lo,hi,dok,ltf):
    """pattern._taze_say ile aynı sayı: kapanmış mum = açılış + ad <= dokunuş - ltf"""
    i,j=np.searchsorted(K[0],dok-32*GUN),np.searchsorted(K[0],dok,side='right'); k=K[:,i:j]
    return int(((k[1]==y)&(np.maximum(k[2],lo)<np.minimum(k[3],hi))&(k[4]+ad>dok-ltf)).sum())
def yapi(Y,pv=3):
    """pattern.yapi_yonu'nun her mum kapanışındaki değeri"""
    h,l,c=Y[2:5]; ph=pl=np.nan; s=0; out=np.zeros(len(c),int)
    for i in range(len(c)):
        k=i-pv
        if k-pv>=0:
            if h[k]>=h[k-pv:k+pv+1].max(): ph=h[k]
            if l[k]<=l[k-pv:k+pv+1].min(): pl=l[k]
        if c[i]>ph: s,ph=1,np.nan
        elif c[i]<pl: s,pl=-1,np.nan
        out[i]=s
    return out
def bosalt(Y,k=1.25,haf=60):
    """pattern.bosaltilmis_bolge'nin her günkü değeri"""
    t,o,h,l,c=Y[:5]; out=np.zeros(len(t),int); B=[]
    for i in range(1,len(t)):
        for lo,hi,d,j in reversed(B):
            if i-j<=haf and l[i]<=hi and h[i]>=lo: out[i]=d; break
        if i>=14:
            a=(h[i-14:i]-l[i-14:i]).mean(); b=c[i]-o[i]
            if a>0 and abs(b)>k*a: B.append((min(l[i-1],o[i]),max(h[i-1],o[i]),1 if b>0 else -1,i))
    if len(out)<16: out[:]=0
    else: out[:15]=0
    return out
def kirilim(Y,k,y,yakin,uzak,ad):
    """strategy._ic_entry (ChoCh): (tetik mumu, giriş, stop) ya da None"""
    q,e,r=_kir(Y[0],Y[2],Y[3],Y[4],k,y,yakin,uzak,ad); return (q,e,r) if q>=0 else None
@njit(cache=True)
def _kir(t,h,l,c,k,y,yakin,uzak,ad):
    HATA=(-1,0.,0.); E,F=(l,h) if y>0 else (h,l); iu=k
    for q in range(k,min(k+96*SA//ad,len(t))):
        if y*(c[q]-uzak)<0: return HATA
        if y*(E[q]-E[iu])<0: iu=q
        piv=np.nan
        for p in range(iu-1,k+1,-1):
            if p+2>q: continue
            if y*F[p]>=(y*F[p-2:p+3]).max(): piv=F[p]; break
        if np.isnan(piv) or y*(piv-yakin)>0 or y*(c[q]-piv)<=0: continue
        bas=y*(y*F[iu:q+1]).max(); e=bas-.618*(bas-E[iu]); st=E[iu]*(1-y*.001); r=y*(e-st)/e
        if r>.12: return HATA
        if r<.003: continue
        return q,e,max(r,.01)
    return HATA
@njit(cache=True)
def dolum(t,h,l,i,e,r,y,bit):
    """limit, %0,05 aşınca dolar; dolmadan 1R kaçarsa -1"""
    while i<len(t) and t[i]<bit:
        if (l[i]<=e*(1-ASMA)) if y>0 else (h[i]>=e*(1+ASMA)): return i
        if (h[i]>=e*(1+r)) if y>0 else (l[i]<=e*(1-r)): return -1
        i+=1
    return -1
@njit(cache=True)
def cikis(t,h,l,c,i,e,r,y,tp,gun,giris):
    """tp>0: sabit hedef; tp=0: iz süren (her tam R'de bir basamak). giris: dolum mumunda yalnız stop sayılır. (R, bitiş)"""
    st=-1.; m=0.; j=i; T=t[i]+gun*GUN; ma=MAL/r
    while j<len(t) and t[j]<T:
        a=y*((l[j] if y>0 else h[j])/e-1)/r; f=y*((h[j] if y>0 else l[j])/e-1)/r
        if a<=st: return st-ma,t[j]+M5
        if not(giris and j==i):
            if tp>0 and f>=tp: return tp-ma,t[j]+M5
            m=max(m,f)
            if tp==0 and m>=1: st=max(st,np.floor(m)-1.)
        j+=1
    if j>=len(t): return np.nan,t[-1]+M5
    return y*(c[j-1]/e-1)/r-ma,t[j-1]+M5
def coin(a):
    p,don=a; d=pd.read_parquet(p); d=d[(d.t<ms('2022-01-01'))] if don=='s' else d
    if len(d)<60*288: return []
    X=[d.t.to_numpy().astype(np.int64)]+[d[k].to_numpy(float) for k in('o','h','l','c','v','b')]
    Y={k:topla(X,v) for k,v in {**TF,'1w':7*GUN}.items()}; Y['5m']=X; C={k:mumlar(v) for k,v in Y.items()}
    D={k:kutular(Y[k],C[k],TF[k],doji_kutulari) for k in TF}; S={k:kutular(Y[k],Y[k],TF[k],esit_seviyeler) for k in TF}
    bz,yp=bosalt(Y['1d']),yapi(Y['4h']); out={}; r=np.random.default_rng(abs(sum(map(ord,p.stem)))); hv={}
    for k in('15m','1h','4h'):
        n=GUN//TF[k]; A=Y[k]; f=lambda x:pd.Series(x).rolling(n).sum().to_numpy(); hv[k]=(f(A[5]),f(A[6]),n)
    for kt,ad in KTF.items():
        w=C[kt]; on='15m' if ad<=4*SA else '1h' if ad<=GUN else '4h'; oa=TF[on]; O=Y[on]
        for i in range(3,len(w)):
            sg=detect(w[i-3:i+1])
            if not sg or w[i].time-w[i-3].time!=3*ad: continue
            y=1 if sg.direction=='UP' else -1; uc=min(q.low for q in sg.candles) if y>0 else max(q.high for q in sg.candles); ln=sg.line; T0=w[i].time+ad
            a=np.searchsorted(O[0],T0); b=np.searchsorted(O[0],T0+10*GUN); m=(O[3][a:b]<=ln) if y>0 else (O[2][a:b]>=ln)
            if not m.any(): continue
            k=a+int(m.argmax()); dok=int(O[0][k]); z=kirilim(O,k,y,ln,uc,oa)
            if z is None: continue
            q,e,rs=z; te=int(O[0][q])+oa; lo,hi=min(ln,uc),max(ln,uc)
            g=np.searchsorted(Y['1d'][0],dok-GUN,side='right')-1; s4=np.searchsorted(Y['4h'][0],dok-4*SA,side='right')-1
            yol=(bz[g] if g>=0 else 0) or (yp[s4] if s4>=0 else 0)
            V,B,n=hv[on]
            if q<n or not V[q-1]>0: continue
            hac=O[5][q]>=1.5*V[q-1]/n and 2*B[q]-V[q]>0 if y>0 else O[5][q]>=1.5*V[q-1]/n and 2*B[q]-V[q]<0
            j=dolum(X[0],X[2],X[3],np.searchsorted(X[0],te),e,rs,y,te+6*SA)
            if j<0: continue
            dj=taze(D['5m'],M5,y,lo,hi,dok,oa); es=sum(taze(S[x],TF[x],y,lo,hi,dok,oa) for x in TF)
            kat=(yol==y,bool(hac),dj>0,es>=2); eski=out.get((y,te))
            if eski and sum(eski[7:11])>=sum(kat): continue
            iz,b1=cikis(X[0],X[2],X[3],X[4],j,e,rs,y,0.,10,True); hf,b2=cikis(X[0],X[2],X[3],X[4],j,e,rs,y,.5,14,True)
            jk=j+int(r.integers(288,2016)); kz=kh=np.nan
            if jk<len(X[0]): kz=cikis(X[0],X[2],X[3],X[4],jk,X[1][jk],rs,y,0.,10,False)[0]; kh=cikis(X[0],X[2],X[3],X[4],jk,X[1][jk],rs,y,.5,14,False)[0]
            out[(y,te)]=(p.stem,int(X[0][j]),y,kt,rs,e,te,*kat,iz,b1,hf,b2,kz,kh)
    return [x for x in out.values() if don=='s' or x[1]>=ms('2022-01-01')]
KOL=['coin','T','yon','tf','risk','giris','tetik','yol','hacim','doji','esit','iz','b_iz','h5','b_h5','k_iz','k_h5']
def tek(q,b):
    son={}; al=[]
    for i,s,T,z in zip(q.index,q.coin,q['T'],q[b]):
        if son.get(s,0)<=T: al.append(i); son[s]=z
    return q.loc[al]
def ct(q,k):
    w=(q[k]-q[k].mean()).groupby(q['T']//(7*GUN)).sum(); return q[k].sum()/np.sqrt((w**2).sum()) if len(q)>9 else np.nan
if __name__=='__main__':
    is_=[(p,'s') for p in sorted(Path('/tmp/veri/5m').glob('*.parquet'))]+[(p,'v') for p in sorted(Path('/tmp/sv/v/5m').glob('*.parquet'))]
    if 'olc' not in sys.argv:
        with Pool(4) as pl: d=pd.DataFrame([x for q in pl.imap_unordered(coin,is_,chunksize=2) for x in q],columns=KOL).sort_values(['T','coin'],kind='stable').reset_index(drop=True)
        d.to_pickle('/tmp/sv/f15.pkl')
    d=pd.read_pickle('/tmp/sv/f15.pkl'); d['dn']=np.where(d['T']<ms('2022-01-01'),'20-21',np.where(d['T']<ms('2025-01-01'),'22-24','25-26')); AY={'20-21':24,'22-24':36,'25-26':23}
    KT=[('kutu + kırılım',[]),('+ yol',['yol']),('+ hacim/denge',['yol','hacim']),('+ doji',['yol','hacim','doji']),('tam model',['yol','hacim','doji','esit'])]
    for ad,f in KT:
        x=d[d[f].all(axis=1)] if f else d
        for k,b in(('iz','b_iz'),('h5','b_h5')):
            q=tek(x[x[k].notna()],b); s=f'{ad:15s} {k:3s}'
            for dn,z in q.groupby('dn'): s+=f' | {dn} n{len(z):6d} %{100*(z[k]>0).mean():.1f} {z[k].mean():+.3f} (rast {z["k_"+k].mean():+.3f}) {z[k].sum()/AY[dn]:+.1f}R/ay'
            z=q[q.dn!='25-26']; print(s,f'| 20-24 t{ct(z,k):+.2f} fark t{ct(z.assign(F=z[k]-z["k_"+k]).dropna(),"F"):+.2f}')
