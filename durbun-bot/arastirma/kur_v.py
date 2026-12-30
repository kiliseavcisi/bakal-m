"""Vadeli mumlardan formasyon girişleri (gecmis_test.coin aynen). python kur_v.py <klasör> <bas> <son> <yeni|hepsi>"""
import sys,os; Y,BA_,SO,NE=sys.argv[1:5]; os.environ['GECMIS_VERI']=Y; sys.path.insert(0,'/home/user/bakal-m/durbun-bot')
import gecmis_test as g,numpy as np,pandas as pd,time; from pathlib import Path; from multiprocessing import Pool
ms=lambda s:pd.Timestamp(s).value//10**6; G=86400000
def hazir(s):
    d=pd.read_parquet(f'/tmp/vf/{s}.parquet'); d=d[(d.t>=ms(BA_)-240*G)&(d.t<ms(SO))&(d[list('ohlc')]>0).all(axis=1)]
    if len(d)<288*40: return 0
    d=pd.DataFrame({'t':d.t.astype('int64'),'o':d.o,'h':d.h,'l':d.l,'c':d.c,'v':d.q/d.c,'b':d.b/d.c}); d.to_parquet(g.VERI5/f'{s}.parquet')
    k=d.t//900000*900000; q=d.groupby(k).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),b=('b','sum')).reset_index(); q.to_parquet(g.VERI/f'{s}.parquet'); return len(d)
def bir(s):
    try:
        if not hazir(s): return None
        x=g.coin(s); x=x[(x['T']>=ms(BA_))&(x['T']<ms(SO))]
        for y in(g.VERI,g.VERI5): os.remove(y/f'{s}.parquet')
        return x[['coin','kurgu','tf','ad','yon','T','hacim','giris','dip','stop','risk','e200','geri']]
    except Exception as e: return (s,repr(e))
if __name__=='__main__':
    g.VERI.mkdir(exist_ok=True); g.VERI5.mkdir(exist_ok=True); ac='_ac' if ms(SO)>ms('2024-01-02') else ''
    P=pd.read_pickle(f'/tmp/ar2/tah{ac}.pkl'); C=set(P.coin.astype(str).unique()); L=set((Path('/tmp/veri/liste.txt')).read_text().split()); L|={'1000'+x for x in L}|{'1000000'+x for x in L}
    if NE=='yeni': C-=L
    C-=set(pd.read_pickle('/tmp/ar2/hisse.pkl').index); C=sorted(C); print(len(C),'coin',flush=True); t0=time.time(); Z=[]; h=[]
    with Pool(4) as p:
        for i,x in enumerate(p.imap_unordered(bir,C)):
            (h if isinstance(x,tuple) else Z).append(x)
            if i%20==0: print(i,round(time.time()-t0),'sn',flush=True)
    d=pd.concat([z for z in Z if z is not None and len(z)],ignore_index=True); d.to_pickle(f'{Y}/kurulum.pkl'); print('BITTI',d.shape,d.coin.nunique(),'hata',h)
