"""3. tur verisi: Binance arşivi 'metrics' (açık pozisyon, long/short oranları) saatlik + premiumIndex 1h.
Saat h satırı = damgası (h-60dk, h-5dk] içindeki son kayıt: canlıda h anında kesin bilinen değer. python indir3.py <bas> <son> <parça/4>"""
import sys,io,zipfile,time,threading,os,numpy as np,pandas as pd,requests
from concurrent.futures import ThreadPoolExecutor
B='https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um/'; L=threading.local(); G=86400000; H=3600000; V='/tmp/me/'
def al(k):
    for d in range(7):
        try:
            if not hasattr(L,'s'): L.s=requests.Session()
            r=L.s.get(B+k,timeout=30)
            if r.status_code==404: return None
            r.raise_for_status(); return r.content
        except requests.RequestException: time.sleep(.5+2*d)
    raise RuntimeError(k)
def ac(b,**k): z=zipfile.ZipFile(io.BytesIO(b)); return pd.read_csv(z.open(z.namelist()[0]),**k)
AD={'sum_open_interest':'oi','sum_open_interest_value':'oiv','count_toptrader_long_short_ratio':'tc','sum_toptrader_long_short_ratio':'tp','count_long_short_ratio':'gl','sum_taker_long_short_vol_ratio':'tk'}
def gun(a):
    s,g=a; b=al(f'daily/metrics/{s}/{s}-metrics-{pd.Timestamp(g*G,unit="ms"):%Y-%m-%d}.zip')
    if b is None: return None
    d=ac(b); t=pd.to_datetime(d.create_time).astype('datetime64[ms]').astype('int64'); d=d[list(AD)].rename(columns=AD).apply(pd.to_numeric,errors='coerce'); d['t']=((t+300000+H-1)//H)*H; d['z']=t
    return d.sort_values('z').groupby('t',as_index=False).last()
def ay(a):
    s,m=a; b=al(f'monthly/premiumIndexKlines/{s}/1h/{s}-1h-{m}.zip')
    if b is None: return None
    d=ac(b,header=None,low_memory=False); d=d[pd.to_numeric(d[0],errors='coerce').notna()]; return pd.DataFrame({'t':d[0].astype('int64')+H,'pr':d[4].astype(float)})
def coin(a):
    s,gs=a; y=f'{V}{s}_{sys.argv[1][:4]}'
    if os.path.exists(y+'.parquet'): return 0
    ds=[x for x in h2.map(gun,[(s,g) for g in gs]) if x is not None]; ps=[x for x in h2.map(ay,[(s,m) for m in sorted({f'{pd.Timestamp(g*G,unit="ms"):%Y-%m}' for g in gs})]) if x is not None]
    if not ds: return -1
    d=pd.concat(ds).groupby('t',as_index=False).last()
    d=d.merge(pd.concat(ps).drop_duplicates('t'),on='t',how='left') if ps else d.assign(pr=np.nan)
    d.sort_values('t').to_parquet(y+'.tmp'); os.replace(y+'.tmp',y+'.parquet'); return len(ds)
if __name__=='__main__':
    ms=lambda s:pd.Timestamp(s).value//10**6; b,e=ms(sys.argv[1]),ms(sys.argv[2]); p=pd.read_parquet('/tmp/ar2/pan_ac.parquet',columns=['coin','T']); p=p[(p['T']>=b)&(p['T']<e)]; his=set(pd.read_pickle('/tmp/ar2/hisse.pkl').index)
    I=[]
    for s,x in p.groupby('coin',observed=True):
        if s in his: continue
        g=np.unique(x['T']//G); g=np.unique((g[:,None]-np.arange(0,32)).ravel()); I.append((s,[int(k) for k in g if k*G>=max(ms('2021-12-01'),b-31*G)]))
    z=int(sys.argv[3]); I=I[z::4]; n=sum(len(x[1]) for x in I); print(len(I),'coin',n,'gün',flush=True); h2=ThreadPoolExecutor(40); t0=time.time(); y=0; ek=[]
    with ThreadPoolExecutor(3) as h:
        for j,((s,g),r) in enumerate(zip(I,h.map(coin,I))):
            y+=len(g); ek+=[s]*(r<0)
            if j%15==0: print(j,s,r,'%.0f%% %.0f gün/sn'%(100*y/n,y/(time.time()-t0)),flush=True)
    print('BITTI eksik',ek,flush=True)
