import sys,os; sys.path.insert(0,'/tmp/oran'); sys.path.insert(0,'/home/user/bakal-m/durbun-bot'); os.environ['GECMIS_VERI']='/tmp/veri'; os.environ['AC']='1'; sys.argv=['x']
from ortak import *; import gecmis_test as g,gen; from multiprocessing import Pool
F=pd.concat([pd.read_pickle(f'/tmp/ar2/{f}.pkl') for f in('form','formV','formA_ac')]); F=F[(F.c==2)&(F.puan_>=.8)&(F.y<0)]
L=set(open('/tmp/veri/liste.txt').read().split()); L|={'1000'+x for x in L}|{'1000000'+x for x in L}
Sh={'bütün coinler':sec(F),'bot listesi':sec(F[F.coin.isin(L)]),'bot listesi, 40 açık':sec(F[F.coin.isin(L)],40),'bütün coinler, 60 açık':sec(F,60)}
d0=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); k=g.sec(g.sart(d0)).rename(columns={'T':'E','bitis':'B','yon':'y'})[['coin','E','B','R','y']]
d=d0[(d0.e200>0)&(d0.btc4>0)&(d0.gen>=.6)&(d0.e50>=.04)&(d0.ed<=.2)&(d0.isi<.22)].sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T','yon']).reset_index(drop=True)
gen.KA=np.array([(.12,.5)]); R=np.full(len(d),np.nan); B=np.zeros(len(d),np.int64)
with Pool(4) as p:
    for i,r,b in p.imap_unordered(gen.bir,[(s,v.index.to_numpy(),v['T'].to_numpy(np.int64),v.yon.to_numpy(np.int64)) for s,v in d.groupby('coin')]): R[i]=r[:,0]; B[i]=b[:,0]
w=pd.DataFrame({'coin':d.coin,'E':d['T'],'B':B,'R':R,'y':d.yon}); W=sec(w[w.B>0],20)
def gos(ad,x):
    x=x[(x.E>=ms('2022-01-01'))&(x.E<ms('2026-12-01'))]; print(f'== {ad}:',oz(x,59)); print('   ',' | '.join(f"{y}: %{100*(v.R>0).mean():.0f} {v.R.sum()/(11 if y==2026 else 12):+.1f}R" for y,v in x.groupby(pd.to_datetime(x.E,unit='ms').dt.year))); m=x.groupby(pd.to_datetime(x.B,unit='ms').dt.to_period('M')).R.sum(); print('    40R+ ay %d/%d zararlı %d en kötü %.0fR'%((m>=40).sum(),len(m),(m<0).sum(),m.min()))
for n,x in Sh.items(): gos('formasyonlu short, '+n,x)
gos('kutu_13',k); gos('geniş',W)
for n,x in Sh.items(): gos('üçü birlikte, short '+n,pd.concat([k,W,x]))
