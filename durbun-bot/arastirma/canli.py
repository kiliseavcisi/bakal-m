"""Son işlemler: Binance resmî arşivi (vadeli 5m, 2026-12-29 sonuna kadar), botun gerçek elemeleri."""
import sys,os,io,zipfile,time; os.environ['GECMIS_VERI']='/tmp/canli'; sys.path[:0]=['/home/user/bakal-m/durbun-bot']
import numpy as np,pandas as pd,requests,threading,gecmis_test as g; from concurrent.futures import ThreadPoolExecutor; from pathlib import Path
B='https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um/daily/'; L=threading.local(); ms=lambda s:pd.Timestamp(s).value//10**6; BAS=ms('2026-01-01')
def al(k):
    for d in range(6):
        try:
            if not hasattr(L,'s'): L.s=requests.Session()
            r=L.s.get(B+k,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); z=zipfile.ZipFile(io.BytesIO(r.content)); return pd.read_csv(z.open(z.namelist()[0]),header=None,low_memory=False)
        except requests.RequestException: time.sleep(.5+2*d)
    raise RuntimeError(k)
def kl(s,gun,tf='5m'):
    d=al(f'klines/{s}/{tf}/{s}-{tf}-{gun}.zip')
    if d is None: return None
    d=d[pd.to_numeric(d[0],errors='coerce').notna()].astype(float); return pd.DataFrame({'t':d[0].astype('int64'),'o':d[1],'h':d[2],'l':d[3],'c':d[4],'q':d[7],'b':d[10]})
def bir(s):
    d=pd.read_parquet(f'/tmp/vf/{s}.parquet'); d=d[d.t>=BAS]
    if not len(d): return s,0
    son=pd.Timestamp(d.t.iloc[-1],unit='ms').normalize(); ek=[kl(s,f'{x:%Y-%m-%d}') for x in pd.date_range(son,'2026-12-29')]
    if any(x is None for x in ek): return s,0
    d=pd.concat([d,*ek]).drop_duplicates('t').sort_values('t'); d=d[(d[list('ohlc')]>0).all(axis=1)]
    if d.t.iloc[-1]!=ms('2026-12-29 23:55'): return s,0
    v=d.q/d.c; d=pd.DataFrame({'t':d.t.astype('int64'),'o':d.o,'h':d.h,'l':d.l,'c':d.c,'v':v,'b':d.b/d.c}); d.to_parquet(g.VERI5/f'{s}.parquet')
    q=d.groupby(d.t//900000*900000).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),b=('b','sum')).reset_index(); q.to_parquet(g.VERI/f'{s}.parquet'); return s,len(d)
if __name__=='__main__':
    F={p.stem for p in Path('/tmp/vf').glob('*.parquet')}; hi=set(pd.read_pickle('/tmp/ar2/hisse.pkl').index); C=[next((k+s for k in('','1000','1000000') if k+s in F),None) for s in Path('/tmp/veri/liste.txt').read_text().split()]; C=[c for c in C if c and c not in hi]
    with ThreadPoolExecutor(16) as h: R=list(h.map(bir,C))
    ok=[s for s,n in R if n]; print('coin',len(ok),'verisi eksik',[s for s,n in R if not n]); Path('/tmp/canli/liste.txt').write_text(' '.join(ok))
    d=g.kurulumlar(); d=d[d['T']>=ms('2026-12-01')]; d.to_pickle('/tmp/canli/kur.pkl'); x=g.sart(d); x.to_pickle('/tmp/canli/aday.pkl'); print('Aralık giriş',len(d),'elemeden geçen',len(x)); pd.set_option('display.width',250); x=x.assign(an=pd.to_datetime(x['T'],unit='ms')); print(x.sort_values('T')[['an','coin','kurgu','tf','ad','yon','hacim','giris','stop','risk','ic','puan','pay','R','bitis']].tail(25).to_string())
