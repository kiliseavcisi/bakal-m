import numpy as np,pandas as pd,piyasa16 as P
def tab(n=300,m=30): return pd.DataFrame(np.exp(np.cumsum(np.random.default_rng(1).normal(0,.03,(n,m)),0)),columns=['BTCUSDT']+[f'c{i}' for i in range(m-1)])
def test_bugunku_kapanis_bugunku_hali_degistirmez():
    C=tab(); a=P.hal(C); D=C.copy(); D.iloc[-1]*=np.r_[.01,np.full(29,100)]; b=P.hal(D); assert a.equals(b)
    D=C.copy(); D.iloc[-2]=1e6; assert P.hal(D).iloc[-1].tolist()==[1,1]
def test_az_coin_ve_kisa_gecmis_belirsiz():
    assert (P.hal(tab(m=10)).P2==0).all() and (P.hal(tab(n=199))==0).all().all()
