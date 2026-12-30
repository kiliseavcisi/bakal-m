import sys; sys.path.insert(0,'/tmp/ar2'); from canli import *; G=86400000
x,R,B,V=pd.read_pickle('/tmp/ar2/sen_canli.pkl'); V=V.copy(); V['an']=pd.to_datetime(V['T'],unit='ms'); V=V[V.an<'2026-12-29 23:50']
def f(a):
    s,T,y,gi,st=a; d=kl(s,f'{pd.Timestamp(T,unit="ms"):%Y-%m-%d}','1m')
    if d is None: return [np.nan]*3
    q=d.set_index('t').o; r=abs(gi-st); return [y*(q.get(T+k*60000,np.nan)-gi)/r for k in(1,3,5)]
with ThreadPoolExecutor(16) as h: K=np.array(list(h.map(f,zip(V.coin,V['T'],V.yon,V.giris,V.stop))))
for j,k in enumerate((1,3,5)): q=K[:,j]; q=q[~np.isnan(q)]; print(f'{k} dk sonra: n{len(q)} ortalama aleyhte {q.mean():+.3f}R, ortanca mutlak {np.median(abs(q)):.3f}R, 0,25R dışına çıkan %{100*(abs(q)>.25).mean():.0f}')
V[['k1','k3','k5']]=K; yer=pd.Series(range(len(x)),index=x.index); pd.set_option('display.width',260); print(V.sort_values('T').tail(8)[['an','coin','kurgu','tf','ad','geri','yon','hacim','giris','stop','risk','puan','ot','en','k1','k3','k5','R']].to_string())
V.to_pickle('/tmp/ar2/songiris.pkl')
