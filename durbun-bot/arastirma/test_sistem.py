import sys; sys.argv=['x','yok']; import numpy as np,pandas as pd,sistem as S
def test_uyarlama_gelecegi_gormez():
    r=np.random.default_rng(1); n=3000; T=np.sort(r.integers(0,400*S.G,n))+1; Z=pd.DataFrame({'i':range(n),'c':r.integers(0,3,n),'coin':r.integers(0,40,n).astype(str),'T':T,'E':T+300000,'B':T+300000+r.integers(1,5*S.G,n),'R':r.normal(.05,1,n),'y':r.choice([-1,1],n),'buyuk':r.random(n)>.5})
    a=S.uyarla(Z).set_index('i').ort.sort_index(); kes=200*S.G; Y=Z.copy(); Y.loc[Y.B>kes,'R']=-9.; b=S.uyarla(Y).set_index('i').ort.sort_index(); k=Z['T'][Z['T']<=kes].index
    assert len(a)>50 and a[a.index.isin(k)].equals(b[b.index.isin(k)])
