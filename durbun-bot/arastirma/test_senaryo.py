import numpy as np, senaryo as N
def _m(k): x=np.array(k,float); return (np.arange(len(x),dtype=np.int64)*300000,*x.T)
def test_limit():
    N.g.MASRAF=0.; N.g.FONLAMA=0.
    d=[(100,100.4,99.9,100)]*5+[(100,109,99.6,100)]+[(100,100.4,99.9,100)]*5
    r,b=N.geri(_m(d),0,0,100.,99.,1,.25,8.,14,0.); assert r!=r                         # dolduğu mumdaki 109 kâr sayılmaz, işlem açık
    r,b=N.geri(_m(d+[(100,109,99.9,108)]),0,0,100.,99.,1,.25,8.,14,0.); assert abs(r-8)<1e-9 and b==12*300000
    r,b=N.geri(_m([(100,101,99.9,100)]*400),0,0,100.,99.,1,.25,8.,14,0.); assert r!=r and b==0      # dolmadı
    r,b=N.geri(_m([(100,101,98.5,100)]*9),0,0,100.,99.,1,.25,8.,14,0.); assert r==-1
