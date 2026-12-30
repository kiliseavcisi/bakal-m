"""4. tur özellikleri: spot akışı. Yalnız kapanan saatler."""
from ortak import *; from multiprocessing import Pool
SP=['spq','spq7','sa4','sa24','sa168','da4','da24','da168','sf','sfd']
def sozel(s,yol='/tmp/sp/'):
    if not os.path.exists(f'{yol}{s}.parquet'): return None
    d=pd.read_parquet(f'{yol}{s}.parquet'); d=d[d.t<=SON].set_index(d.t//H); d=d.reindex(np.arange(d.index[0],d.index[-1]+1)); f={}
    for n in(4,24,168): f[f'sa{n}']=d.b.rolling(n,min_periods=max(n//2,3)).sum()/d.q.rolling(n,min_periods=max(n//2,3)).sum()-.5
    f['sq24']=np.log(d.q.rolling(24,min_periods=20).sum().clip(lower=1)); f['spc']=np.log(d.c.where(d.c>0)); x=pd.DataFrame(f); x['T']=x.index*H; x['coin']=s; return x
def fiyat(s):
    d=pd.read_parquet(V+s+'.parquet',columns=['t','c']); d=d[(d.t+M5)%H==0]; return pd.DataFrame({'T':d.t+M5,'fc':np.log(d.c)})
def bir(s):
    x=sozel(s)
    if x is None: return None
    x=x.merge(fiyat(s),on='T',how='left'); sf=(x.spc-x.fc); sf=sf.where(sf.abs()<.1); x['sf']=sf; x['sfd']=sf-sf.rolling(168,min_periods=80).mean(); return x[x['T']%(4*H)==0].drop(columns=['spc','fc'])
def panel():
    D=pd.read_parquet('/tmp/ar2/pan3.parquet'); D=D[[k for k in D.columns if k not in('do4','do24','do72','do168','oz','oiv','gl','glz','gld','tc','tcz','tcd','tp','tpz','tpd','tpgl','pr','pr24','prz','oih')]]
    with Pool(4) as p: Z=pd.concat([z for z in p.imap_unordered(bir,sorted(D.coin.unique()),chunksize=4) if z is not None])
    D=D.merge(Z,on=['coin','T'],how='left'); D['spq']=D.sq24-D.q24; D=D.sort_values(['T','coin'],kind='stable').reset_index(drop=True); D['spq7']=D.spq-D.groupby('coin').spq.transform(lambda v:v.rolling(42,min_periods=20).mean())
    for n in(4,24,168): D[f'da{n}']=D[f'sa{n}']-D[f'al{n}']
    D[SP]=D[SP].astype('float32'); return D.drop(columns='sq24')
if __name__=='__main__':
    a=sozel('ETHUSDT'); import tempfile; d=pd.read_parquet('/tmp/sp/ETHUSDT.parquet').reset_index(drop=True); k=len(d)//2; d.loc[d.index[k:],['c','q','b']]*=3; y=tempfile.mkdtemp()+'/'; d.to_parquet(y+'ETHUSDT.parquet'); b=sozel('ETHUSDT',y); t=d.t.iloc[k]; pd.testing.assert_frame_equal(a[a['T']<t],b[b['T']<t]); print('ileri bakış testi geçti')
    D=panel(); D.to_parquet('/tmp/ar2/pan4.parquet'); print(D.groupby(pd.to_datetime(D['T'],unit='ms').dt.year)[SP].apply(lambda v:v.notna().mean().round(2))); print(D[SP].describe(percentiles=[.01,.5,.99]).T.round(4))
