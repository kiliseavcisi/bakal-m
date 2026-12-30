import re,sys,threading,time,io,zipfile,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np,pandas as pd,requests
sys.path.insert(0,'/home/user/bakal-m/durbun-bot')
from data import STABLES,hisse_mi
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; V=Path('/tmp/vf'); L=threading.local()
def al(u,**p):
    for d in range(7):
        try:
            if not hasattr(L,'s'): L.s=requests.Session()
            r=L.s.get(u,params=p,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); return r.content
        except requests.RequestException: time.sleep(1+2*d)
    raise RuntimeError(u)
def lst(pre,delim='/'):
    o,m=[],''
    while True:
        x=al(B,prefix=pre,marker=m,**({'delimiter':delim} if delim else {})).decode()
        k=re.findall(r'<Prefix>([^<]+)</Prefix>',x)[1:] if delim else re.findall(r'<Key>([^<]+zip)</Key>',x); o+=k
        if 'IsTruncated>true' not in x: return o
        n=re.findall(r'<NextMarker>([^<]+)</NextMarker>',x); m=n[0] if n else re.findall(r'<Key>([^<]+)</Key>',x)[-1]
def oku(b):
    z=zipfile.ZipFile(io.BytesIO(b)); d=pd.read_csv(z.open(z.namelist()[0]),header=None,low_memory=False)
    return d.iloc[1:] if not str(d.iloc[0,0]).isdigit() else d
P='data/futures/um/monthly/klines/'
def isle(s):
    if (V/f'{s}.parquet').exists(): return s,0
    try:
        ks=lst(f'{P}{s}/5m/',None); gun=[f'data/futures/um/daily/klines/{s}/5m/{s}-5m-2026-12-{g:02d}.zip' for g in range(1,29)] if ks and '2026-11' in ks[-1] else []
        bs=list(h2.map(lambda k:al(f'{B}/{k}'),ks+gun)); ds=[oku(b)[[0,1,2,3,4,7,10]].astype(float) for b in bs if b]
        if not ds: return s,-1
        d=pd.concat(ds); d.columns=list('tohlcqb'); d['t']=d.t.astype('int64'); d=d.drop_duplicates('t').sort_values('t').reset_index(drop=True)
        d[list('ohlcqb')]=d[list('ohlcqb')].astype('float32' if False else 'float64')
        fs=[oku(b) for b in h2.map(lambda k:al(f'{B}/{k}'),lst(f'data/futures/um/monthly/fundingRate/{s}/',None)) if b]
        if fs: f=pd.concat(fs)[[0,2]].astype(float); f.columns=['t','f']; f['t']=f.t.astype('int64'); f.sort_values('t').to_parquet(V/f'{s}.fon')
        d.to_parquet(V/f'{s}.tmp'); os.replace(V/f'{s}.tmp',V/f'{s}.parquet'); return s,len(d)
    except Exception as e: return s,repr(e)[:80]
S=[x[len(P):-1] for x in lst(P) if x.endswith('USDT/')]
S=[s for s in S if s[:-4] not in STABLES and not hisse_mi(s[:-4])]
z=int(sys.argv[1]); S=S[z::4]; print(len(S),'coin',flush=True); h2=ThreadPoolExecutor(24); ek=[]
with ThreadPoolExecutor(3) as h:
    for n,(s,r) in enumerate(h.map(isle,S)):
        if isinstance(r,str) or r<0: ek.append((s,r))
        if n%50==0: print(n,s,r,time.strftime('%X'),flush=True)
print('BITTI eksik',ek,flush=True)
