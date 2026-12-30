"""9. tur: 'başka olsaydı' senaryoları. python senaryo.py <2020|canli>  (AC=1: 2020 kipinde 2024-26)"""
import sys; KIP=sys.argv[1] if len(sys.argv)>1 else '2020'
from igne import *
BOS=np.zeros(0,np.int64); SN=['temel','giriş 0,25R geri','giriş 0,5R geri','giriş 1sa geç','stop 0,5x','stop 1,5x','stop 2x','stop 3x','stop 60dk kapanış','çıkış 0,5R','çıkış 1R','çıkış 2R','çıkış 4R','TP1 yok','TP1 %50']
def S(X,T,e,st,y,tp,gu,pay): ek=np.zeros(2); r,b=sim(*X,T,e,st,y,tp,gu,pay,g.MASRAF,g.FONLAMA,0,True,BOS,BOS,0,ek); return r,b,ek
def geri(X,i,T,e,st,y,k,tp,gu,pay):
    t,o,h,l,c=X; L=e-y*k*abs(e-st); n=np.searchsorted(t,T+G); q=np.flatnonzero((l[i:n]<=L) if y>0 else (h[i:n]>=L))
    if not len(q): return np.nan,0
    j=i+q[0]; f=min(L,o[j]) if y>0 else max(L,o[j]); r=abs(f-st)
    if not y*(f-st)>0: return np.nan,0
    if (l[j]<=st if y>0 else h[j]>=st): return -1-g.MASRAF*f/r,t[j]+M5
    if j+1>=len(t): return np.nan,t[j]+M5
    a,b,_=S(X,t[j]+M5,f,st,y,tp,gu,pay); return a,b
def hep(X,T,y,st,ic):
    t,o,h,l,c=X; i=np.searchsorted(t,T)
    if i>=len(t) or t[i]-T>g.SAAT or not y*(o[i]-st)>0: return None
    e=o[i]; r=abs(e-st); tp,gu=g.UZUN if ic>0 else (8.,g.SURE); P=g.TP1_PAY; a=S(X,T,e,st,y,tp,gu,P); O=[a[:2],geri(X,i,T,e,st,y,.25,tp,gu,P),geri(X,i,T,e,st,y,.5,tp,gu,P)]
    j=np.searchsorted(t,T+3600000); O.append(S(X,t[j],o[j],st,y,tp,gu,P)[:2] if i<j<len(t) and y*(o[j]-st)>.2*r and not ((l[i:j].min()<=st) if y>0 else (h[i:j].max()>=st)) else (np.nan,0))
    O+=[S(X,T,e,e-y*k*r,y,tp,gu,P)[:2] for k in(.5,1.5,2.,3.)]; O.append(ks(*X,T,e,st,y,tp,gu,P,g.MASRAF,g.FONLAMA,2.)); O+=[S(X,T,e,st,y,k,gu,0.)[:2] for k in(.5,1.,2.,4.)]; O+=[S(X,T,e,st,y,tp,gu,0.)[:2],S(X,T,e,st,y,tp,gu,.5)[:2]]
    ot=''; en,s=a[2]
    if a[0]==a[0] and s==0:
        k=np.searchsorted(t,a[1]); z=min(k+864,len(t)); p=np.flatnonzero((h[k:z]>=e+r) if y>0 else (l[k:z]<=e-r)); q=np.flatnonzero((l[k:z]<=st-r) if y>0 else (h[k:z]>=st+r)); p,q=p[0] if len(p) else 1<<30,q[0] if len(q) else 1<<30; ot='belirsiz' if p==q else 'stop dar' if p<q else 'giriş yanlış'
    elif a[0]==a[0] and s==1: ot='çıkış yanlış' if en>=2 else 'girişte kapandı'
    elif a[0]==a[0]: ot='hedef/süre'
    else: ot='açık'
    return [x[0] for x in O],[x[1] for x in O],ot,en
def cn(a):
    s,x=a; X=g.oku(s,g.VERI5)[:5]; return [(i,hep(X,T,y,st,ic)) for i,T,y,st,ic in zip(x.index,x['T'],x.yon,x.stop,x.ic)]
def kos(x):
    with Pool(4) as p: D=dict(w for q in p.imap_unordered(cn,[(s,v) for s,v in x.groupby('coin')],chunksize=2) for w in q if w[1])
    x=x.loc[[i for i in x.index if i in D]].copy(); return x,np.array([D[i][0] for i in x.index]),np.array([D[i][1] for i in x.index]),[D[i][2] for i in x.index],[D[i][3] for i in x.index]
if __name__=='__main__':
    if KIP=='canli': g.VERI=g.Path('/tmp/canli'); g.VERI5=g.VERI/'5m'; x=pd.read_pickle('/tmp/canli/aday.pkl'); P=[('Aralık','2026-12-01','2026-12-30',1)]
    else: _,x,_=yukle(); P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]+([('24-26','2024-01-01','2026-12-01',35)] if AC else [])
    x=x[x.kurgu!='genis']; x,R,B,ot,en=kos(x); x['ot'],x['en']=ot,en; acik=np.isnan(R)&(B>0); W0=None
    for k,ad in enumerate(SN):
        z=x.assign(R=np.where(acik[:,k],0.,R[:,k]),bitis=B[:,k],ac=acik[:,k]); v=g.sec(z); 
        if k==0: V=v; print(v.groupby([pd.cut(v['T'],[ms(P[0][1])]+[ms(p[2]) for p in P],labels=[p[0] for p in P]),'ot'],observed=True).size().unstack(0).to_string())
        w=v.groupby(v['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print(f'{ad:>18}',end=' ')
        for n,a,b,m in P:
            q=v[(v['T']>=ms(a))&(v['T']<ms(b))&~v.ac]; u=f[(f.index>=ms(a)//(7*G))&(f.index<=(ms(b)-1)//(7*G))]; print(f'| {n} {len(q)/m:4.0f}/ay %{100*(q.R>0).mean():.0f} {q.R.sum()/m:+6.1f}R fark {u.sum()/m:+6.1f} t{u.mean()/u.std()*len(u)**.5 if u.std()>0 else 0:+.1f}',end=' ')
        print()
    pd.to_pickle((x,R,B,V),f'/tmp/ar2/sen_{KIP}.pkl')
