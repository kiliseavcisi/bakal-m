import sys; sys.path.insert(0,'/tmp/ar2'); import numpy as np,secim11 as S
def test_esik_gelecegi_gormez():
    r=np.random.default_rng(0); T=np.sort(r.integers(0,90*S.G//300000,8000))*300000; p=r.normal(size=8000); a=S.ust(T,p,.2); k=T<=60*S.G; p2=p.copy(); p2[~k]=9; b=S.ust(T,p2,.2); assert (a[k]==b[k]).all() and .17<a[4000:].mean()<.23 and not a[:300].any()
