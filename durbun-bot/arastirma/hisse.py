import os; os.environ['AC']='1'
from ortak import *; from multiprocessing import Pool
def bir(s):
    d=pd.read_parquet(V+s+'.parquet',columns=['t','h','l','c','q']); d=d[d.t>=ms('2025-06-01')]
    if len(d)<14*288: return s,np.nan,np.nan
    z=pd.to_datetime(d.t,unit='ms'); hs=(z.dt.dayofweek>=5)&~((z.dt.dayofweek==6)&(z.dt.hour>=22)); a=((d.h-d.l)/d.c); return s,a[hs].mean()/a[~hs].mean(),d.q[hs].mean()/d.q[~hs].mean()
if __name__=='__main__':
    with Pool(4) as p: H_=pd.DataFrame(p.map(bir,coinler(),chunksize=8),columns=['s','oyn','hac']).set_index('s')
    print(H_.oyn.describe().round(2).to_dict()); print(np.histogram(H_.oyn.dropna(),bins=np.arange(0,1.6,.1)))
    k=H_[(H_.oyn<.55)&(H_.hac<.5)].sort_values('oyn'); print(len(k),k.round(2).oyn.to_dict()); sinir=H_[(H_.oyn>=.5)&(H_.oyn<.7)]; print('sınırda',sinir.round(2).oyn.to_dict()); k.to_pickle('/tmp/ar2/hisse.pkl')
    Z=pd.concat([pd.read_pickle('/tmp/ar2/son.pkl').query('E<%d'%ms('2024-01-01')),pd.read_pickle('/tmp/ar2/son_ac.pkl')]); Z=Z[(Z.gec==0)&(Z.q<=.1+1e-9)&(Z.y<0)]
    for ad,A in(('hepsi',Z),('hissesiz',Z[~Z.coin.isin(k.index)]),('yalnız hisse',Z[Z.coin.isin(k.index)])):
        x=sec(A); x=x[x.E<ms('2026-12-01')]; print(ad,oz(x)); print('   ',' | '.join(f"{y}: n{len(v)} %{100*(v.R>0).mean():.0f} {v.R.sum():+.0f}R" for y,v in x.groupby(pd.to_datetime(x.E,unit='ms').dt.year)))
