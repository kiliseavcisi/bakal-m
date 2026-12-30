import numpy as np, erken17 as E
def R(h,l,a=.5,p=.25,r=.02,mas=0.):
    n=len(h); t=np.arange(n,dtype=np.int64)*300000; c=np.full(n,100.); return round(E.sim(t,c,np.array(h,float),np.array(l,float),c,0,0,100.,r,1,a,p,8.,14,mas,0.)[0],6)
def test_ayni_mumda_stop_once(): assert R([101.5,100],[98,100])==-1
def test_pay_sonra_giriste_stop(): assert R([101.1,100.5,100],[99,100,100])==.125
def test_uzun_hedef(): assert R([101.1,116],[99,100.5])==.125+.75*8
def test_maliyet_payi_yutabilir(): assert R([100.6,100],[99.5,100],r=.01,mas=.0015)<0
