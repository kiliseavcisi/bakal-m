import sys; sys.path.insert(0,'/tmp/ar2'); import numpy as np,pandas as pd,giris10 as N
def _m(k): x=np.array(k,float); return (np.arange(len(x),dtype=np.int64)*300000,*x.T)
D=(100,100.1,99.9,100)
def test_teyit():
    N.g.MASRAF=N.g.FONLAMA=0.
    r,b=N.teyit(_m([D]*3+[(100,120,99.9,101)]+[D]*3),0,0,100.,99.,1,.25,8.,14,0.); assert r!=r      # dolduğu mumdaki 120 sayılmaz
    q=N.teyit(_m([D,(100,100,98.9,99),(99,101,99,101)]+[D]*3),0,0,100.,99.,1,.25,8.,14,0.); assert q[0]!=q[0] and q[1]==0      # önce stop: işlem yok
    assert N.teyit(_m([D,(100,101,98.9,99)]+[D]*3),0,0,100.,99.,1,.25,8.,14,0.)[0]==-1
def test_vazgec():
    X=_m([D]*12+[(100.05,109,100,108)]*3); r,b=N.vaz(*X,0,100.,99.,1,8.,14,0.,0.,0.,3600000); assert abs(r-.05)<1e-9 and b==13*300000
    X=_m([D]*11+[(100,100.3,99.9,100)]+[(100,109,100,108)]*3); assert N.vaz(*X,0,100.,99.,1,8.,14,0.,0.,0.,3600000)[0]==8
def test_pay_gelecegi_gormez():
    r=np.random.default_rng(0); n=4000; d=pd.DataFrame({'coin':r.integers(0,9,n).astype(str),'T':np.sort(r.integers(0,40*86400000//300000,n))*300000,'yon':r.choice([-1,1],n),'ms':r.integers(1,9,n)}); x=d.sample(200,random_state=1); T=20*86400000
    a=N.paylar(d,x); x2=x[x['T']<=T]; b=N.paylar(d[d['T']<=T],x2); m=(x['T']<=T).to_numpy(); assert all(np.array_equal(p[m],q,equal_nan=True) for p,q in zip(a,b)) and m.sum()>50
