import sys; sys.argv=['x','2020']; from senaryo import *
def lim(X,i,T,e,st,y,k,tp,gu,pay,as_):
    t,o,h,l,c=X; L=e-y*k*abs(e-st); n=np.searchsorted(t,T+G); E=L*(1-y*as_); q=np.flatnonzero((l[i:n]<=E) if y>0 else (h[i:n]>=E))
    if not len(q): return np.nan,0
    j=i+q[0]; f=min(L,o[j]) if y>0 else max(L,o[j]); r=abs(f-st)
    if not y*(f-st)>0: return np.nan,0
    if (l[j]<=st if y>0 else h[j]>=st): return -1-g.MASRAF*f/r,t[j]+M5
    if j+1>=len(t): return np.nan,0
    return S(X,t[j]+M5,f,st,y,tp,gu,pay)[:2]
A=['temel','geri .25','geri .25 +%0,05','geri .25 +%0,05 TP1 yok','TP1 yok']
def c9(a):
    s,x=a; X=g.oku(s,g.VERI5)[:5]; t,o=X[0],X[1]; out=[]
    for ix,T,y,st,ic in zip(x.index,x['T'],x.yon,x.stop,x.ic):
        i=np.searchsorted(t,T)
        if i>=len(t) or t[i]-T>g.SAAT or not y*(o[i]-st)>0: continue
        e=o[i]; tp,gu=g.UZUN if ic>0 else (8.,g.SURE); p=g.TP1_PAY; O=[S(X,T,e,st,y,tp,gu,p)[:2],lim(X,i,T,e,st,y,.25,tp,gu,p,0),lim(X,i,T,e,st,y,.25,tp,gu,p,.0005),lim(X,i,T,e,st,y,.25,tp,gu,0.,.0005),S(X,T,e,st,y,tp,gu,0.)[:2]]; out.append((ix,O))
    return out
_,x,_=yukle(); x=x[x.kurgu!='genis']
with Pool(4) as p: D=dict(w for q in p.imap_unordered(c9,[(s,v) for s,v in x.groupby('coin')],chunksize=2) for w in q)
x=x.loc[[i for i in x.index if i in D]]; Z=np.array([D[i] for i in x.index]); W0=None
for k,ad in enumerate(A):
    v=g.sec(x.assign(R=Z[:,k,0],bitis=Z[:,k,1])); w=v.groupby(v['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print(f'\n{ad}: hepsi fark {f.sum()/48:+.1f}R/ay t{f.mean()/f.std()*len(f)**.5 if f.std()>0 else 0:+.1f}')
    for n,a,b in(('20-21','2020-01-01','2022-01-01'),('22-23','2022-01-01','2024-01-01')): u=f[(f.index>=ms(a)//(7*G))&(f.index<ms(b)//(7*G))]; print('  ',n,oz(v[(v['T']>=ms(a))&(v['T']<ms(b))],24),f'fark {u.sum()/24:+.1f}')
