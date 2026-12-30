"""5. tur: formasyon girişi + sıralama puanı süzgeci. YIL dönemi: AC=1 ise 2024-26."""
from ortak import *; from multiprocessing import Pool
CI=(('formasyon stopu, 0,5R',None,.5,14),('%12 stop, 0,5R',.12,.5,14),('3 oynaklık, 0,35R',3.,.35,10)); YIL=(2024,2025,2026) if AC else (2022,2023)
import sys; KAY=sys.argv[1] if len(sys.argv)>1 else '/tmp/veri/kurulumlar.pkl'; CIK=sys.argv[2] if len(sys.argv)>2 else 'form'
def vad(s): return next((x for x in(s,'1000'+s,'1000000'+s) if os.path.exists(V+x+'.parquet')),None)
def yukle():
    d=pd.read_pickle(KAY); d=d[(d['T']>=ms(f'{YIL[0]}-01-01'))&(d['T']<min(SON,ms(f'{YIL[-1]+1}-01-01')))]; n0=d.coin.nunique()
    d=d.sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T','yon']); d['coin']=d.coin.map({s:vad(s) for s in d.coin.unique()}); d=d[d.coin.notna()]
    p=pd.read_pickle('/tmp/ar2/tah%s.pkl'%('_ac' if AC else '')); p['coin']=p.coin.astype(str); p['s']=p.p.groupby(p['T']).rank(pct=True); p=p[['coin','T','s','s24']].rename(columns={'T':'Tp'}); p['Tp']=p.Tp.astype('int64')
    d=pd.merge_asof(d.sort_values('T'),p.sort_values('Tp'),left_on='T',right_on='Tp',by='coin',tolerance=4*H); d=d[d.s.notna()]; assert (d.Tp<=d['T']).all(); d['puan_']=np.where(d.yon>0,d.s,1-d.s); d['risk']=d.risk.astype(float); print('coin',n0,'->',d.coin.nunique(),'giriş',len(d),flush=True); return d.reset_index(drop=True)
def oy(a):
    s,x=a; t,o,h,l,c,q,b,ft,fc=oku(s); n=len(x); out=[]
    for i,(ad,st,he,g) in enumerate(CI):
        u=x.risk.to_numpy(float) if st is None else np.full(n,st) if st<1 else st*x.s24.to_numpy(float); u=np.clip(u,.01,.45)
        R,B,E=oyna(t,o,h,l,c,ft,fc,x['T'].to_numpy(np.int64)+M5,x.yon.to_numpy(np.int64),np.zeros(n),H,u,u*he,np.full(n,g*G),MAS,SON-5*M5); out.append(pd.DataFrame({'i':x.index,'c':i,'E':E,'B':B,'R':R}))
    return pd.concat(out)
if __name__=='__main__':
    d=yukle()
    with Pool(4) as p: Z=pd.concat(p.imap_unordered(oy,list(d.groupby('coin')),chunksize=2))
    Z=Z.join(d[['coin','yon','kurgu','tf','puan_','hacim']],on='i').rename(columns={'yon':'y'}); Z.to_pickle('/tmp/ar2/'+CIK+'%s.pkl'%('_ac' if AC else ''))
    for c,(ad,*_) in enumerate(CI):
        for f,m in(('hepsi',Z.puan_>-1),('puan>=0,5',Z.puan_>=.5),('puan>=0,8',Z.puan_>=.8),('puan>=0,9',Z.puan_>=.9),('kontrol puan<=0,2',Z.puan_<=.2)):
            x=sec(Z[(Z.c==c)&m]); print(f'\n{ad} | {f}',oz(x,12*len(YIL)),*[f'\n    {y} '+oz(v:=x[(x.E>=ms(f"{y}-01-01"))&(x.E<ms(f"{y+1}-01-01"))],12)+' | L '+oz(v[v.y>0],12)+' | S '+oz(v[v.y<0],12) for y in YIL])
