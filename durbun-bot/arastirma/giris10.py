"""10. tur: giriş tarafı. 2020-23; AC=1 ile 2024-26 (yalnız donmuş kural için)."""
import os,sys; sys.path[:0]=['/tmp/ar2']; sys.argv=['x','2020']
from senaryo import *
@njit(cache=True)
def vaz(t,o,h,l,c,T,e,s,y,tp,gun,pay,mas,fon,sinir):
    """sinir ms içinde 0,25R görülmediyse sonraki açılışta çık; yoksa sim ile aynı."""
    r=abs(e-s); i=np.searchsorted(t,T); gor=False; ok=False
    while i<len(t):
        m=(mas+(fon*(t[i]+300000-T)/86400000 if y>0 else 0.))*e/r
        if not ok and t[i]>=T+sinir: return y*(o[i]-e)/r-m,t[i]+300000
        ka,al=(1-pay,pay) if gor else (1.,0.); ko,iy=(l[i],h[i]) if y>0 else (h[i],l[i]); st=e if gor else s
        if y*(ko-st)<=0: return (al if gor else y*(st-e)/r)-m,t[i]+300000
        if y*(iy-e)>=.25*r: ok=True
        if pay>0 and y*(iy-e)>=r: gor=True
        ka,al=(1-pay,pay) if gor else (1.,0.)
        if y*(iy-e)>=tp*r: return al+ka*tp-m,t[i]+300000
        if t[i]+300000>=T+gun*86400000: return al+ka*y*(c[i]-e)/r-m,t[i]+300000
        i+=1
    return np.nan,t[-1]+300000
def teyit(X,i,T,e,st,y,k,tp,gu,pay):
    t,o,h,l,c=X; L=e+y*k*abs(e-st); n=np.searchsorted(t,T+G); q=np.flatnonzero((h[i:n]>=L) if y>0 else (l[i:n]<=L)); w=np.flatnonzero((l[i:n]<=st) if y>0 else (h[i:n]>=st))
    if not len(q) or len(w) and w[0]<q[0]: return np.nan,0
    j=i+q[0]; f=max(L,o[j]) if y>0 else min(L,o[j]); r=abs(f-st)
    if len(w) and w[0]==q[0]: return -1-g.MASRAF*f/r,t[j]+M5
    if j+1>=len(t): return np.nan,0
    return S(X,t[j]+M5,f,st,y,tp,gu,pay)[:2]
def c10(a):
    s,x=a; X=g.oku(s,g.VERI5)[:5]; t,o=X[0],X[1]; out=[]
    for ix,T,y,st,ic in zip(x.index,x['T'],x.yon,x.stop,x.ic):
        i=np.searchsorted(t,T)
        if i>=len(t) or t[i]-T>g.SAAT or not y*(o[i]-st)>0: continue
        e=o[i]; O=[]
        for tp,gu,p in((*(g.UZUN if ic>0 else (8.,g.SURE)),g.TP1_PAY),(.5,14,0.)): O+=[S(X,T,e,st,y,tp,gu,p)[:2],teyit(X,i,T,e,st,y,.25,tp,gu,p),teyit(X,i,T,e,st,y,.5,tp,gu,p)]+[vaz(*X,T,e,st,y,tp,gu,p,g.MASRAF,g.FONLAMA,k*3600000) for k in(4,12,24)]
        out.append((ix,O))
    return out
def paylar(d,x):
    """(p: işlem yönündeki formasyon payı, ay: aynı yönde dilim, te: ters yönde dilim); son 24 saat."""
    SA=3600000; u=d.drop_duplicates(['coin','T','yon']); k=u['T'].to_numpy()//SA; b=k.min(); n=int(max(k.max(),x['T'].max()//SA)-b)+2; C=[np.r_[0,np.cumsum(np.bincount(k[u.yon.to_numpy()==w]-b,minlength=n))] for w in(1,-1)]; e=np.clip(x['T'].to_numpy()//SA-b,0,n); f=np.maximum(e-24,0); L,H=(q[e]-q[f] for q in C); p=np.where(L+H>=30,np.where(x.yon>0,L,H)/np.maximum(L+H,1),np.nan); ay=pd.Series(0,index=x.index); te=ay.copy(); D=dict(list(d[['coin','T','yon','ms']].sort_values('T').groupby('coin')))
    for c,v in x.groupby('coin'):
        q=D[c]; t,y,m=q['T'].to_numpy(),q.yon.to_numpy(),q.ms.to_numpy(); A=np.searchsorted(t,v['T'].to_numpy()-24*SA,'right'); Z=np.searchsorted(t,v['T'].to_numpy(),'right'); ay[v.index]=[len(np.unique(m[i:j][y[i:j]==w])) for i,j,w in zip(A,Z,v.yon)]; te[v.index]=[len(np.unique(m[i:j][y[i:j]==-w])) for i,j,w in zip(A,Z,v.yon)]
    return p,ay.to_numpy(),te.to_numpy()
if __name__=='__main__':
    d,x,_=yukle(); x=x[x.kurgu!='genis']
    with Pool(4) as p: D=dict(w for q in p.imap_unordered(c10,[(s,v) for s,v in x.groupby('coin')],chunksize=2) for w in q)
    x=x.loc[[i for i in x.index if i in D]]; Z=np.array([D[i] for i in x.index]); p,ay,te=paylar(d,x); m6,m7=p>=.5,(ay>=3)&(ay>te); print('piyasa şartı tutan %.2f, onay %.2f'%(m6.mean(),m7.mean()))
    pd.to_pickle((x,Z,p,ay,te),'/tmp/ar2/g10.pkl'); hep=np.ones(len(x),bool)
    for c,ad in((0,'kutu_13 çıkışı'),(6,'0,5R çıkışı')):
        W0=None; print('\n##',ad)
        for n,k,m in(('temel',0,hep),('G1 teyit .25',1,hep),('G2 teyit .5',2,hep),('G3 vazgeç 4s',3,hep),('G4 vazgeç 12s',4,hep),('G5 vazgeç 24s',5,hep),('G6 piyasa',0,m6),('G7 onay',0,m7),('G8 ikisi',0,m6&m7)):
            v=g.sec(x.assign(R=Z[:,c+k,0],bitis=Z[:,c+k,1])[m]); w=v.groupby(v['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); a,b=(v[v['T']<ms('2022-01-01')],v[v['T']>=ms('2022-01-01')]); fa,fb=(f[f.index<ms('2022-01-01')//(7*G)].sum()/24,f[f.index>=ms('2022-01-01')//(7*G)].sum()/24)
            print(f'{n:>14} | {oz(a,24)} | {oz(b,24)} | fark {fa:+.1f} / {fb:+.1f} t{f.mean()/f.std()*len(f)**.5 if f.std()>0 else 0:+.1f}')
