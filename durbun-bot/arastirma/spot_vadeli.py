"""13. tur: spot / vadeli karşılaştırma. python spot_vadeli.py <hazirla|olc>"""
import os,sys; KIP=sys.argv[1] if len(sys.argv)>1 else ''; os.environ['GECMIS_VERI']='/tmp/sv/'+(sys.argv[2] if len(sys.argv)>2 else 'v'); sys.path.insert(0,'/home/user/bakal-m/durbun-bot')
import gecmis_test as g,numpy as np,pandas as pd; from pathlib import Path; from multiprocessing import Pool
ms=lambda s:pd.Timestamp(s).value//10**6; G=86400000; BAS,SON=ms('2021-05-01'),ms('2026-12-01'); OL=ms('2022-01-01'); Kk=Path('/tmp/sv')
def kat(s):
    for k,n in(('',1.),('1000',1e3),('1000000',1e6)):
        if os.path.exists(f'/tmp/vf/{k}{s}.parquet'): return k+s,n
    return None,1.
def yazdir(d,yer,s):
    (yer/'5m').mkdir(parents=True,exist_ok=True); d.to_parquet(yer/'5m'/f'{s}.parquet'); d.groupby(d.t//900000*900000).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),b=('b','sum')).reset_index().to_parquet(yer/f'{s}.parquet')
def hazir(s):
    f,n=kat(s)
    if not f or not os.path.exists(f'/tmp/veri/5m/{s}.parquet'): return s,'dosya yok',None
    a=pd.read_parquet(f'/tmp/veri/5m/{s}.parquet'); b=pd.read_parquet(f'/tmp/vf/{f}.parquet'); a,b=[x[(x.t>=BAS)&(x.t<SON)&(x[list('ohlc')]>0).all(axis=1)] for x in(a,b)]
    if len(a)<288*60 or len(b)<288*60: return s,'veri az',None
    q=b.q/b.c; b=pd.DataFrame({'t':b.t.astype('int64'),**{k:b[k]/n for k in 'ohlc'},'v':q*n,'b':b.b/b.c*n}); t0,t1=max(a.t.min(),b.t.min()),min(a.t.max(),b.t.max()); a,b=[x[(x.t>=t0)&(x.t<=t1)] for x in(a,b)]
    a=a.copy(); 
    if 'b' not in a:
        z=pd.read_parquet(f'/tmp/veri/{s}.parquet',columns=['t','v','b']); r=(z.b/z.v.where(z.v>0)).fillna(.5); r.index=z.t; a['b']=a.v*pd.Series(a.t//900000*900000).map(r).fillna(.5).to_numpy()      # 15m içindeki pay
    k=a.merge(b,on='t',suffixes=('','2')); o=(k.c2/k.c).median()
    if not .98<o<1.02: return s,f'ölçek {o:.3f}',None
    yazdir(a[list('tohlcvb')],Kk/'s',s); yazdir(b,Kk/'v',s); r=k.c
    return s,'tamam',dict(asagi_s=((k[['o','c']].min(axis=1)-k.l)/r).mean(),asagi_v=((k[['o2','c2']].min(axis=1)-k.l2)/r).mean(),dip=((k.l-k.l2)/r).abs().median(),dip99=((k.l-k.l2)/r).abs().quantile(.99),son=((k.c-k.c2)/r).abs().median())
def esle(a,b,pay=3600000):
    """a ve b'de aynı coin ve yönde, en yakın anlı birebir eşler: (a dizini, b dizini)."""
    out=[]; B={k:v.sort_values('T') for k,v in b.groupby(['coin','yon'])}
    for k,x in a.sort_values('T').groupby(['coin','yon']):
        if k not in B: continue
        z=B[k]; t=z['T'].to_numpy(); q=sorted((abs(T-t[j]),i,j) for i,T in zip(x.index,x['T']) for j in range(np.searchsorted(t,T-pay),np.searchsorted(t,T+pay,'right'))); gi,gj=set(),set()
        for _,i,j in q:
            if i not in gi and j not in gj: gi.add(i); gj.add(j); out.append((i,z.index[j]))
    return out
if __name__=='__main__' and KIP=='hazirla':
    L=Path('/tmp/veri/liste.txt').read_text().split()
    with Pool(4) as p: Q=p.map(hazir,L,chunksize=2)
    ok=[s for s,d,_ in Q if d=='tamam']; [(Kk/k/'liste.txt').write_text(' '.join(ok)) for k in 'sv']; print(len(ok),'ortak coin; çıkan:',{d:sum(x[1]==d for x in Q) for d in {x[1] for x in Q}}); print((100*pd.DataFrame([x for _,_,x in Q if x])).describe().loc[['mean','50%']].round(4).to_string())
if __name__=='__main__' and KIP=='kur':
    d=g.kurulumlar(); d=d[d['T']>=OL].reset_index(drop=True); d.to_pickle(g.VERI/'kurulum.pkl'); print(g.VERI,len(d),d.coin.nunique())
