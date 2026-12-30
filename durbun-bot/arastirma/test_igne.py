import numpy as np, igne as I
def test_gunluk_gelecegi_gormez():
    n=96*60; r=np.random.default_rng(0); t=np.arange(n)*900000; c=100+r.normal(0,1,n).cumsum()*.01; o=c-.01; h=c+.1; l=o-.1; v=np.ones(n); a=I.gunluk(t,o,h,l,c,v); v2=v.copy(); v2[96*40:]=999; h2=h.copy(); h2[96*40:]+=5; b=I.gunluk(t,o,h2,l,c,v2); assert np.allclose(a.loc[:40],b.loc[:40],equal_nan=True) and not np.allclose(a.loc[41:],b.loc[41:])
def _m(k): x=np.array(k,float); return (np.arange(len(x),dtype=np.int64)*300000,*x.T)
def test_kapanis_stopu():
    d=[(100,100.5,99.5,100)]*24; ig=list(d); ig[3]=(100,100.5,98,100)         # iğne: 1h kapanışı içeride
    ig[20]=(100,109,100,108); R,_=I.ks(*_m(ig),0,100.,99.,1,8.,14,0.,0.,0.,3.); assert R==8
    ka=list(d); ka[11]=(100,100,98.4,98.5); ka[12]=(98.4,98.6,98.3,98.5); R,b=I.ks(*_m(ka),0,100.,99.,1,8.,14,0.,0.,0.,3.); assert abs(R+1.6)<1e-9 and b==13*300000
    se=list(d); se[5]=(100,100,97,100); assert I.ks(*_m(se),0,100.,99.,1,8.,14,0.,0.,0.,2.)[0]==-2
