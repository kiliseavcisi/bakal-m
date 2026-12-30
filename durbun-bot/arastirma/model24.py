"""24. tur: beklenen kutu, yapıyı kıran hareketin başladığı yer mi? python model24.py [kur] (ARASTIRMA_70_40.md)"""
import model23 as M; from model23 import *
@njit(cache=True)
def kokler(h,l,c,pv):
    """her mumun kapanışında, son kırılımı başlatan dip (yukarı kırılım) ya da tepe (aşağı): son belirgin dipten kırılıma kadarki en uç"""
    n=len(c); K=np.full(n,np.nan); kok=np.nan; tp=np.inf; tb=-np.inf; it=0; ib=0
    for j in range(n):
        k=j-pv
        if k>=pv:
            if h[k]>=h[k-pv:k].max() and h[k]>h[k+1:j+1].max(): tp=h[k]; it=k
            if l[k]<=l[k-pv:k].min() and l[k]<l[k+1:j+1].min(): tb=l[k]; ib=k
        if c[j]>tp: kok=l[ib:j+1].min(); tp=np.inf
        elif c[j]<tb: kok=h[it:j+1].max(); tb=-np.inf
        K[j]=kok
    return K
_yapilar,_isaret=M.yapilar,M.isaret23; M.HAL23={'F2 15m/9':(True,0)}; SON={}
def yapilar24(t,h,l,c): SON['K']=np.r_[np.nan,kokler(h.astype(float),l.astype(float),c.astype(float),9)[:-1]]; return _yapilar(t,h,l,c)
def kokte(e,rs,y,kok):
    dip=e*(1-y*rs)/(1-y*.001); return y*(kok-dip*(1-y*.001))>=0 and y*(e-kok)>=0
def isaret24(t,o,*a):
    I=_isaret(t,o,*a)['F2 15m/9']; K=SON['K']; var={k:v for k,v in I.items() if kokte(v[0],v[1],k[1],K[k[0]])}
    return {'ChoCh':I,'ChoCh + kök':var,'ChoCh, kök değil':{k:v for k,v in I.items() if k not in var}}
M.yapilar,M.isaret23=yapilar24,isaret24
if __name__=='__main__':
    from spot_vadeli_olc import oz; D3=(('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2027-01-01',35))
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(M.coin23,P,chunksize=2) for w in z],columns=['hal','coin','T','yon','giris','risk','hd','N','R','bitis','K','_']).to_pickle('/tmp/sv/f24.pkl')
    d=pd.read_pickle('/tmp/sv/f24.pkl'); d=d[d.coin.isin(g.liste())].assign(sira=lambda x:-x.N).reset_index(drop=True)
    for h in d.hal.unique():
        q=yer_sec(d[d.hal==h],30); print(h,f'hedef {q.hd.median():.1f}R stop %{100*q.risk.median():.1f}')
        for n,a,b,m in D3: v=q[(q['T']>=ms(a))&(q['T']<ms(b))]; f=(v.R-v.R.mean()).groupby(v['T']//(7*G)).sum(); print('  ',n,oz(v,m),f't{v.R.sum()/np.sqrt((f**2).sum()):+.2f} rast {v.K.mean():+.3f} L{v.R[v.yon>0].sum()/m:+.1f} S{v.R[v.yon<0].sum()/m:+.1f}')
