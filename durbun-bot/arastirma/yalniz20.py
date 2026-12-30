"""20. tur: asıl model / kutudan kutuya / birlikte. python yalniz20.py (ARASTIRMA_70_40.md)"""
import sys; import numpy as np, pandas as pd
def sec(x,yer):
    """T sırasıyla; coinde bir, toplamda en çok `yer`. x: coin,T,bitis,R,sira"""
    ac={}; al=[]; x=x[x.R.notna()].sort_values(['T','sira','coin'],kind='stable')
    for i,s,T,b in zip(x.index,x.coin,x['T'],x.bitis):
        ac={k:v for k,v in ac.items() if v>T}
        if s not in ac and len(ac)<yer: ac[s]=b; al.append(i)
    return x.loc[al]
def main():
    sys.argv=['x','','v']; from spot_vadeli import g,ms; from spot_vadeli_olc import oz
    O,E=ms('2022-01-01'),ms('2024-01-01'); A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); V=pd.read_pickle('/tmp/sv/v/kurulum.pkl')
    A=g.sart(pd.concat([A[A['T']<O],V[V['T']>=O]],ignore_index=True)); K=pd.concat([pd.read_pickle('/tmp/sv/f19.pkl'),pd.read_pickle('/tmp/sv/f19s.pkl')],ignore_index=True).assign(R=lambda d:d.R0,bitis=lambda d:d.B0); K=K[(K.N>=3)&(K.hd>=1.5)]
    L=set(g.liste()); print('coin: model',A.coin.nunique(),'kutudan',K.coin.nunique(),'listede olmayan',sorted(set(K.coin)-L)[:9],'sonucu boş: model',A.R.isna().sum(),'kutudan',K.R.isna().sum()); K=K[K.coin.isin(L)]
    a=g.sec(A); K=K.assign(sira=-K.N); b=sec(K,30); b20=sec(K,20); H=pd.concat([A.assign(sira=-99,kol='m'),K.assign(kol='k')],ignore_index=True); c=sec(H,30); d=pd.concat([a,b20],ignore_index=True)
    D=(('20-21',0,O,24),('22-23',O,E,24),('24-26',E,1<<62,35),('hepsi',0,1<<62,83)); pd.to_pickle(dict(a=a,b=b,c=c,d=d),'/tmp/sv/s20.pkl')
    for ad,x in(('asıl model',a),('yalnız kutudan kutuya, 30 yer',b),('  20 yer',b20),('birlikte, ortak 30 yer',c),('ayrı yerler, toplam',d)):
        print(ad); [print('  ',n,oz(x[(x['T']>=p)&(x['T']<q)],m)) for n,p,q,m in D]
    y=pd.to_datetime
    print(pd.DataFrame({n:x.groupby(y(x['T'],unit='ms').dt.year).R.sum().round() for n,x in(('model',a),('kutudan',b),('birlikte',c),('ayrı',d))}).T.to_string()); print('kutudan long/short R',b.groupby([y(b['T'],unit='ms').dt.year,'yon']).R.sum().round().unstack().T.to_string())
    w=pd.DataFrame({n:x.groupby(x['T']//(7*86400000)).R.sum() for n,x in(('m',a),('k',b))}).fillna(0); print('haftalık bağıntı %.2f'%w.corr().iloc[0,1],'| birlikte içinde model payı',(c.kol=='m').mean().round(2))
if __name__=='__main__': main()
