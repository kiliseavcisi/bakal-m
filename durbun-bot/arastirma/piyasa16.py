"""16. tur: long teşhisi ve piyasa hali. python piyasa16.py (ARASTIRMA_70_40.md)"""
import sys; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
G=86_400_000
def gunluk(p):
    d=pd.read_parquet(p,columns=['t','c']); return d.groupby(d.t.astype('int64')//G).c.last().rename(p.stem)
def hal(C):
    """günlük kapanış tablosu -> gün başına P1,P2 (1 yukarı, -1 aşağı, 0 belirsiz), bir gün kaydırılmış"""
    E=C.ewm(span=200,adjust=False).mean().where(C.notna().cumsum()>=200); u=(C>E).where(E.notna()&C.notna())
    b=u['BTCUSDT'].map({True:1,False:-1}).fillna(0); n=u.notna().sum(axis=1); g=u.astype(float).mean(axis=1)
    p2=pd.Series(np.where(n<20,0,np.where(g>.5,1,-1)),C.index); return pd.DataFrame({'P1':b,'P2':p2}).shift(1).fillna(0).astype(int)
def main():
    sys.argv=['x','','v']; from spot_vadeli import g
    from spot_vadeli_olc import oz
    with ThreadPoolExecutor(4) as ex: C=pd.concat(ex.map(gunluk,sorted(Path('/tmp/veri/5m').glob('*.parquet'))),axis=1).sort_index()
    y=pd.to_datetime(C.index*G,unit='ms').year; print('ortanca coin getirisi %',{int(k):round(100*(q.ffill().iloc[-1]/q.bfill().iloc[0]-1)[q.notna().sum()>300].median(),0) for k,q in C.groupby(y) if k<2024})
    d=pd.read_pickle('/tmp/sv/f14.pkl'); d=d[d.dn!='c'].drop_duplicates(['coin','T','yon']); d['yil']=pd.to_datetime(d['T'],unit='ms').dt.year
    print(d.groupby(['yon','yil']).agg(n=('R0','size'),R=('R0','mean'),rast=('K0','mean'),is5=('R5',lambda r:100*(r>0).mean()),rast5=('K5',lambda r:100*(r[r.notna()]>0).mean())).round(3).to_string())
    H=hal(C); k=(d['T']//G).to_numpy(); d['P1']=H.P1.reindex(k).fillna(0).to_numpy(); d['P2']=H.P2.reindex(k).fillna(0).to_numpy(); d['P3']=np.where(d.P1==d.P2,d.P1,0)
    hf=lambda q:q.groupby(q['T']//(7*G)).R.sum(); t=lambda w:w.mean()/w.std()*np.sqrt(len(w))
    for R,b in(('R0','B0'),('R5','B5')):
        x=d[d[R].notna()].assign(R=lambda q:q[R],bitis=lambda q:q[b]); T0=None
        for ad in('hepsi','P1','P2','P3'):
            q=g.sec(x if ad=='hepsi' else x[x[ad]==x.yon]); w=hf(q); T0=w if ad=='hepsi' else T0; f=w.sub(T0,fill_value=0)
            print(R,ad,'| 20-21',oz(q[q.dn=='a'],24),'| 22-23',oz(q[q.dn=='b'],24),f'| t{t(w.reindex(T0.index,fill_value=0)):+.2f} fark t{t(f) if ad!="hepsi" else 0:+.2f}',{int(v):round(z.R.sum()/12,1) for v,z in q[q.yon>0].groupby('yil')},'long R/ay')
if __name__=='__main__': main()
