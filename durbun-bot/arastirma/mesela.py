"""Grafikteki işlem: hacimli kutu (botun formasyonları) -> yönünde çıkış kapanışı -> kutunun ortasına limit -> stop kutunun 1 boy dışı -> hedef 1/2/3 boy öte."""
import os,sys; os.environ['AC']='1'; sys.path.insert(0,'/home/user/bakal-m/durbun-bot')
from ortak import *; import gecmis_test as g; from multiprocessing import Pool
TF={'5m':M5,'15m':3*M5,'1h':H,'4h':4*H,'1d':G}
@njit
def cikis(t,c,ta,son,y,lo,hi):
    i=np.searchsorted(t,ta)
    while i<len(t) and t[i]<son:
        if y>0 and c[i]>hi or y<0 and c[i]<lo: return t[i]+300000
        if y>0 and c[i]<lo or y<0 and c[i]>hi: return 0
        i+=1
    return 0
def bir(s):
    X=oku(s)
    if X is None: return None
    t,o,h,l,c,q,b,ft,fc=X; out=[]; q24=pd.Series(q).rolling(288).sum().to_numpy()
    for tf,ms in TF.items():
        U=g.topla(t,o,h,l,c,q,ms) if ms>M5 else (t,o,h,l,c,q); U=tuple(x[:-1] for x in U)
        if len(U[0])<30: continue
        ort=pd.Series(U[5]).rolling(20,min_periods=8).mean().shift(1).to_numpy(); F=g.formlar(*U[1:5]); F=F[(F[:,1]!=2)&(F[:,4]>F[:,3])]; i=F[:,0].astype(int); v=np.maximum(U[5][i],U[5][i-1])/ort[i]; F=F[v>1.5]; i=F[:,0].astype(int)
        ta=U[0][i]+ms; y=F[:,2].astype(np.int64); lo,hi=F[:,3],F[:,4]; T=np.array([cikis(t,c,a,a+16*ms,yy,x,z) for a,yy,x,z in zip(ta,y,lo,hi)],np.int64) if len(ta) else np.zeros(0,np.int64)
        j=np.clip(np.searchsorted(t,T)-1,0,len(t)-1); bo=hi-lo; mid=(lo+hi)/2; st=1.5*bo/mid; ok=(T>0)&(q24[j]>=5e6)&(st>.001)&(st<.4)
        if not ok.any(): continue
        T,y,mid,st,sn=T[ok],y[ok],mid[ok],st[ok],(ta+16*ms)[ok]
        for n in(1,2,3):
            for om in np.unique(sn-T)[:0]: pass
            R=np.full(len(T),np.nan); B=np.zeros(len(T),np.int64); E=B.copy()
            for a in range(len(T)):                                   # limitin ömrü kutununki kadar
                r=oyna(t,o,h,l,c,ft,fc,T[a:a+1],y[a:a+1],mid[a:a+1],int(sn[a]-T[a]),st[a:a+1],st[a:a+1]*(n+.5)/1.5,np.full(1,14*G),.0011,SON-5*M5); R[a],B[a],E[a]=r[0][0],r[1][0],r[2][0]
            out.append(pd.DataFrame({'tf':tf,'n':n,'coin':s,'E':E,'B':B,'R':R,'y':y,'st':st}))
    return pd.concat(out) if out else None
if __name__=='__main__':
    C=coinler() if len(sys.argv)<2 else sys.argv[1].split(',')
    with Pool(4) as p: Z=pd.concat([z for z in p.imap_unordered(bir,C,chunksize=2) if z is not None])
    Z=Z[Z.R.notna()]; Z.to_pickle('/tmp/ar2/mesela.pkl')
    for kim,A in(('BTC',Z[Z.coin=='BTCUSDT']),('hepsi',Z)):
        for tf in TF:
            for n in(1,2,3):
                x=A[(A.tf==tf)&(A.n==n)]
                if len(x)<30: continue
                x=sec(x); print(f"{kim:5s} {tf:3s} hedef +{n} kutu, stop ort %{100*x.st.median():.2f}, maliyetsiz {(x.R+.0011/x.st).mean():+.3f}R",' || '.join(f"{a} {oz(x[(x.E>=ms(b))&(x.E<ms(c_))],m)}" for a,b,c_,m in(('20-23','2020-01-01','2024-01-01',48),('24-26','2024-01-01','2027-01-01',36))),flush=True)
