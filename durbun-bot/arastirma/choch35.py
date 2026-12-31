"""35. tur: emir beklerken 15m ChoCh ters dönerse emri silmek doğru mu? 0,618 dolumları, dolum anındaki ChoCh yönüne göre. python choch35.py [kur] (ARASTIRMA_70_40.md)"""
from fib32 import *
if __name__=='__main__':
    if KUR:
        d=pd.read_pickle('/tmp/sv/f31.pkl'); d=d[(d.F==.618)&(d.rs>=.005)&(d.boy>=.015)&(d.H4>=2.5)&(d.y15!=1)]; print('ters',len(d))
        J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isle32,J,chunksize=2)).to_pickle('/tmp/sv/f35.pkl')
    a=pd.read_pickle('/tmp/sv/f32.pkl'); a=a[(a.H4>=2.5)&(a.boy>=.015)&(a.y15==1)]; b=pd.read_pickle('/tmp/sv/f35.pkl')
    for yn,my in(('ikisi',0),('long',1),('short',-1)):
        for ad,v in(('ChoCh aynı yönde (bot bekler)',a),('ChoCh ters döndü (bot siler)',b)):
            v=v[(v.yon==my)|(my==0)]
            for dn,m in(('2020-21',v['T']<O22),('2022-23',(v['T']>=O22)&(v['T']<O24)),('2024-26',v['T']>=O24)):
                w=v[m]; w=w[w.A.notna()]; ay=(w['T'].max()-w['T'].min())/(30.4*G)
                print(f"{yn:6s}{ad:32s}{dn} n {len(w):6d} ayda {len(w)/ay:4.0f} isabet %{100*(w.A>0).mean():.0f} net {w.A.mean():+.3f} (t {tt(w,'A'):+.1f}) rast {w.KA.mean():+.3f} | bacak ucu {w.R2.mean():+.3f}")
