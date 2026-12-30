"""8b. tur: formasyonun toplam USDT hacmi (kutu başı → giriş). AC=1 sınav."""
from cikis import *
def topla(t,q,T,bas):
    """[bas, T) içinde başlayan ve T'den önce kapanan mumların USDT toplamı"""
    C=np.r_[0,np.cumsum(q)]; return C[np.searchsorted(t,T-(t[1]-t[0]),'right')]-C[np.searchsorted(t,bas,'left')]
def fh(a):
    s,x=a; X=g.oku(s,g.VERI5); t,q=X[0],X[4]*X[5]; return [(i,topla(t,q,T,T-ys)) for i,T,ys in zip(x.index,x['T'],x.yas)]
if __name__=='__main__':
    x=pd.read_pickle('/tmp/ar2/igne%s.pkl'%('_ac' if AC else ''))
    with Pool(4) as p: x['top']=pd.Series(dict(w for q in p.map(fh,[(s,v) for s,v in x.groupby('coin')],chunksize=2) for w in q))
    x['saat']=x.top/(x.yas/3600000); x['oran']=x.saat/(x.hac/24); x=x[np.isfinite(x.oran)&(x.top>0)]; e=g.sec(x); P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]+([('24-26','2024-01-01','2026-12-01',35)] if AC else []); pay=lambda v,m:(v,m)
    w0=e.groupby(e['T']//(7*G)).R.sum(); il=e[e['T']<ms('2022-01-01')]
    for n,a,b,m in P: print('temel',n,oz(e[(e['T']>=ms(a))&(e['T']<ms(b))],m))
    for k in('top','saat','oran'):
        s=il[k].quantile([.25,.5,.75]).to_numpy(); print(f'\n== {k} sınırlar',[f'{q:,.2f}' for q in s])
        for n,a,b,m in P: v=e[(e['T']>=ms(a))&(e['T']<ms(b))]; print(n); print(v.groupby(np.searchsorted(s,v[k])+1).agg(n=('R','size'),isabet=('R',lambda r:(r>0).mean()),stop=('k5',lambda q:q.notna().mean()),igne60=('k60','mean'),R=('R','mean'),toplam=('R','sum')).round(3).T.to_string())
        v=g.sec(x[x[k]>=s[1]]); w=v.groupby(v['T']//(7*G)).R.sum(); f=w.sub(w0,fill_value=0)
        for n,a,b,m in P: u=f[(f.index>=ms(a)//(7*G))&(f.index<ms(b)//(7*G))]; print('  üst yarı',n,oz(v[(v['T']>=ms(a))&(v['T']<ms(b))],m),'fark %+.1f t%+.1f'%(u.sum()/m,u.mean()/u.std()*len(u)**.5))
