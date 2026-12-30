"""25. tur: kutu_13 ile ETH kurgusu birlikte (ARASTIRMA_70_40.md)"""
import sys,os; sys.argv=['x']
from kume19 import *; from yalniz20 import sec as ysec
A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); V=pd.read_pickle('/tmp/sv/v/kurulum.pkl'); O=ms('2022-01-01'); A=pd.concat([A[A['T']<O],V[V['T']>=O]],ignore_index=True); E=g.sec(g.sart(A)); print(E.columns.tolist(),len(E))
d=pd.read_pickle('/tmp/sv/f25b.pkl'); q=d[(d.S>=12*SA)&(d.guc>=2)&(d.hac>=2)&(d.pay>=.54)&(d.kok>0)]; q=ysec(q,10)
bit=[c for c in E.columns if c in('bitis','B','son')]; print(bit)
a=E.assign(R=E.R,k='eski')[['coin','T',bit[0],'R','k']].rename(columns={bit[0]:'b'}); e=q.assign(R=q.net,b=q.bitis,k='eth')[['coin','T','b','R','k']]; Z=pd.concat([a,e]).sort_values('T',kind='stable'); ac={}; al=[]
for i,(c,T,b) in enumerate(zip(Z.coin,Z['T'],Z.b)):
    if ac.get(c,0)<=T: ac[c]=b; al.append(i)
K=Z.iloc[al]; AY=(('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2027-01-01',35))
def yaz(n,x):
    o=[]
    for ad,p,s,m in AY:
        v=x[(x['T']>=ms(p))&(x['T']<ms(s))]; r=v.sort_values('b').R.cumsum(); o.append(f"{ad} {v.R.sum()/m:+.1f}R/ay %{100*(v.R>0).mean():.0f} n{len(v)/m:.0f}/ay düşüş {(r.cummax()-r).max():.0f}")
    print(n,' | '.join(o))
yaz('eski',a); yaz('eth',e); yaz('karma',K); print(K.k.value_counts())
