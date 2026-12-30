"""3. tur: yeni özellikler (açık pozisyon, oran, prim) saatlik tablo + denetim. Yalnız geçmişe bakar."""
from ortak import *; import sys; from multiprocessing import Pool
Mv='/tmp/me/'
def ozel(s):
    ps=sorted(glob.glob(f'{Mv}{s}_20*.parquet'))
    if not ps: return None
    d=pd.concat([pd.read_parquet(p) for p in ps]).drop_duplicates('t',keep='last').sort_values('t')
    d=d[d.t<SON]; assert ((d.z<=d.t-300000)&(d.z>d.t-H-300000)).all(),s
    d=d.set_index(d.t//H); d=d.reindex(np.arange(d.index[0],d.index[-1]+1)); f={}
    for k in('oi','oiv','tc','tp','gl'): d[k]=d[k].where(d[k]>0)
    o=np.log(d.oi.ffill(limit=2)); a=o.diff(); a=a.where(a.abs()<np.log(5)); L=a.fillna(0).cumsum().where(o.notna())
    for n in(4,24,72,168): f[f'do{n}']=L-L.shift(n)
    f['oz']=(L-L.rolling(720,min_periods=300).mean())/L.rolling(720,min_periods=300).std()
    f['oiv']=np.log(d.oiv)
    for k in('gl','tc','tp'):
        x=np.log(d[k]); f[k]=x; f[k+'z']=(x-x.rolling(720,min_periods=300).mean())/x.rolling(720,min_periods=300).std(); f[k+'d']=x-x.shift(24)
    f['tpgl']=f['tp']-f['gl']; f['pr']=d.pr; f['pr24']=d.pr.rolling(24,min_periods=12).mean(); f['prz']=(d.pr-d.pr.rolling(720,min_periods=300).mean())/d.pr.rolling(720,min_periods=300).std()
    x=pd.DataFrame(f).astype('float32'); x['T']=x.index*H; x['coin']=s; return x
YE=['do4','do24','do72','do168','oz','oiv','gl','glz','gld','tc','tcz','tcd','tp','tpz','tpd','tpgl','pr','pr24','prz']
def tablo(C,adim=4):
    def al(z): return None if z is None else z[z['T']%(adim*H)==0]
    with Pool(4) as p: Z=[al(z) for z in p.imap_unordered(ozel,C,chunksize=4)]
    return pd.concat([z for z in Z if z is not None],ignore_index=True)
if __name__=='__main__':
    D=pd.read_parquet('/tmp/ar2/pan.parquet'); D['coin']=D.coin.astype(str); D=D[~D.coin.isin(pd.read_pickle('/tmp/ar2/hisse.pkl').index)]
    Z=tablo(sorted(D.coin.unique())); D=D.merge(Z,on=['coin','T'],how='left'); D['oih']=D.oiv-D.q24; D.sort_values(['T','coin'],kind='stable').reset_index(drop=True).to_parquet('/tmp/ar2/pan3.parquet')
    y=pd.to_datetime(D['T'],unit='ms').dt.to_period('Q'); print(D[D['T']>=ms('2021-12-01')].groupby(y)[['do24','glz','tcz','tpz','prz']].apply(lambda v:v.notna().mean().round(2))); print(D[YE].describe(percentiles=[.01,.5,.99]).T.round(3))
