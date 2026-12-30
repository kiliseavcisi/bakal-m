"""K24: canlı kutudan kutuya kodunu geçmişte 5 dakika 5 dakika oynatır, form21.py F2 kuralıyla karşılaştırır. python kume_denk.py <veri klasörü> <bas> <son> [coin ...]"""
import sys, time, logging, os; from pathlib import Path; from multiprocessing import Pool; KOK=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(KOK),str(KOK/'arastirma')]
if os.getenv('AYIKLA'): logging.basicConfig(level=10)
A=sys.argv[1:]; sys.argv=['x']; import kume19 as K; from form21 import coin21; import kagit, data, numpy as np, pandas as pd; from pattern import Candle
def bir(a):
    yer,s,b0,b1=a; kagit.DURUM=Path('/nonexistent/x'); kagit.Model=lambda y:type('M',(),{'adlar':[]})(); data._now_ms=lambda:b1; k=kagit.Kagit()
    d=pd.read_parquet(f'{yer}/5m/{s}.parquet')[list('tohlc')]; d=d[(d.t>=b0-125*K.G)&(d.t<b1+5*K.SA)]
    if len(d)<100*288 or d.t.iloc[0]>b0-100*K.G or (d.t.diff().dropna()!=300000).any(): return s,None,None,0
    M={ad:[Candle(int(x[0]),*map(float,x[1:])) for x in (d if ms==300000 else d.groupby(d.t//ms*ms).agg(t=('t','first'),o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'))).itertuples(index=False)] for ad,ms in(('5m',300000),('15m',900000),('1h',K.SA))}
    Z={ad:np.array([c.time for c in m]) for ad,m in M.items()}; N={'5m':130,'15m':1000,'1h':2900}; ms={'5m':300000,'15m':900000,'1h':K.SA}; sure=0
    for an in range(b0,b1+4*K.SA+900000,300000):
        m={ad:M[ad][max(0,(j:=int(np.searchsorted(Z[ad],an-ms[ad],'right')))-N[ad]):j] for ad in M}; z=time.perf_counter(); k.kume_bak(s,m,an); sure+=time.perf_counter()-z
    C=pd.DataFrame([(t,p['y'],p['e'],p['u'],p['hd'],p['T']) for t,_,_,p in k.kume_dolan],columns=['T','yon','giris','risk','hd','bar']); C=C[C.bar.between(b0,b1-1)]
    O=pd.DataFrame([x[2:7] for x in coin21((s,yer,b0,b1)) if x[0]=='F2'],columns=['T','yon','giris','risk','hd']); return s,O[O.hd>=1.5],C,sure
if __name__=='__main__':
    yer,b0,b1=A[0],K.ms(A[1]),K.ms(A[2]); L=A[3:] or [p.stem for p in sorted(Path(yer,'5m').glob('*.parquet'))]; top=[0]*4; sure=0
    with Pool(4) as q:
        for s,O,C,z in q.imap_unordered(bir,[(yer,s,b0,b1) for s in L]):
            if O is None: print(s,'verisi eksik'); continue
            m=O.merge(C,on=['T','yon'],how='outer',suffixes=('','2'),indicator=True); i=m._merge=='both'; ay=i&(abs(m.giris/m.giris2-1)<1e-9)&(abs(m.risk/m.risk2-1)<1e-6)&(abs(m.hd-m.hd2)<1e-6); top=[a+b for a,b in zip(top,(len(O),len(C),i.sum(),ay.sum()))]; sure+=z
            if len(L)<12 and not ay.all(): print(s,m[~ay].to_string())
    print(f"ölçüm {top[0]}, canlı {top[1]}, aynı an ve yön {top[2]}, giriş/stop/hedef de aynı {top[3]} | coin başına tarama {1000*sure/len(L)/((b1-b0)/300000):.1f} ms")
