import numpy as np, formhacim as F
def test_giristen_sonrasi_girmez():
    t=np.arange(100,dtype=np.int64)*300000; q=np.ones(100); T=t[50]; a=F.topla(t,q,T,t[40]); assert a==10
    q[50:]=999; assert F.topla(t,q,T,t[40])==10
