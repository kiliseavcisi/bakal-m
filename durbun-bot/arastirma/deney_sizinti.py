"""Gelecekteki mumlar bozulunca özellikler değişmemeli."""
import f3; from ortak import *
import ortak
f3.basla(); BT0=f3.BT.copy(); ok0=ortak.oku; K=ms('2023-06-01')
for s in('SOLUSDT','LINAUSDT','ETHUSDT'):
    A=f3.bir(s)
    def bozuk(x):
        X=list(ok0(x)); m=X[0]>=K; rg=np.random.default_rng(0)
        for i in range(1,7): X[i]=X[i].copy(); X[i][m]*=rg.uniform(.3,3)
        f=X[7]>=K; X[8]=X[8].copy(); X[8][1:][f]+=5; return tuple(X)
    f3.oku=bozuk; f3.BT=BT0.copy(); f3.BT[f3.BT.index*H>=K]+=1.; B=f3.bir(s); f3.oku=ok0; f3.BT=BT0
    oz_=[k for k in A.columns if k not in('coin','y') and k[:2] not in('RL','RS','BL','BS')]; a,b=(z[z['T']<=K].set_index('T') for z in(A,B)); oz_.remove('T')
    assert a.index.equals(b.index) and len(a)>500; assert np.allclose(a[oz_].fillna(-9).replace([np.inf,-np.inf],-8),b[oz_].fillna(-9).replace([np.inf,-np.inf],-8)); 
    c=B[B['T']>K+5*G].set_index('T'); assert not np.allclose(c.r24.head(50),A.set_index('T').r24.reindex(c.index).head(50))   # test gerçekten bozuyor
print('sızıntı yok')
