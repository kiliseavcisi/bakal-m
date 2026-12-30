"""Z23: canlı kural (fib.py bacaklar, hacim_kati) ile ölçümün (fib28/fib29) 0,618 dolumları aynı mumlarda aynı mı. python fib_denk.py COIN... (FIB_YONTEMI.md)"""
import sys; from pathlib import Path; sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, fib
D=300_000; GUN_=86_400_000; f=pd.read_pickle('/tmp/sv/f29.pkl'); BAS=pd.Timestamp('2026-10-01').value//10**6; BIT=BAS+12*GUN_
for s in sys.argv[1:]:
    d=pd.read_parquet(f'/tmp/sv/v/5m/{s}.parquet',columns=list('tohlcv')); d=d[(d.t>=BAS-9*GUN_)&(d.t<BIT)]; a=d[list('tohlc')].to_numpy(float); sa=d.assign(k=d.t//3600000*3600000).groupby('k').v.sum().reset_index().to_numpy(float)
    C={}
    for i in range(int(np.searchsorted(a[:,0],BAS)),len(a)):
        for y in(1,-1):
            for z in fib.bacaklar(a[max(0,i-2200):i],y,int(a[i,0])):
                o,h,l=a[i,1:4]
                if y*(o-z['e'])>0 and y*((l if y>0 else h)-z['e']*(1-y*.0005))<=0: C[y,int(a[i,0]),round(z['e'],8)]=fib.hacim_kati(sa[:],z['td'],int(a[i,0]))
    v=f[(f.coin==s)&(f['T']>=BAS)&(f['T']<BIT)&(f.rs>=.005)&(f.rs<=.12)]; O={(int(y),int(t),round(e,8)):h for y,t,e,h in zip(v.yon,v['T'],v.e,v.H4)}
    A={k[:2] for k in C}; B={k[:2] for k in O}; or_=[k for k in O if k in C and C[k] is not None]
    print(s,'canlı',len(A),'ölçüm',len(B),'ortak',len(A&B),'aynı fiyat',len(set(C)&set(O)),'| hacim ≥2,5 aynı karar %',round(100*np.mean([(C[k]>=2.5)==(O[k]>=2.5) for k in or_]),1),'| yalnız canlı',sorted(A-B)[:3],'yalnız ölçüm',sorted(B-A)[:3])
