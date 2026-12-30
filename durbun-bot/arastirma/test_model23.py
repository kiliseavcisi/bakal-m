import numpy as np, sys; sys.argv=['x']; import model23 as M
S=M.SA
def test_yapi_gelecek():
    r=np.random.default_rng(0); c=100*np.exp(np.cumsum(r.normal(0,.01,800))); h,l=c*1.003,c*.997; t=np.arange(800,dtype=np.int64)*900000; A=M.yapilar(t,h,l,c); k=500; h2,l2,c2=h.copy(),l.copy(),c.copy(); h2[k:]*=3; l2[k:]*=3; c2[k:]*=3
    for (y,z),(y2,z2) in zip(A,M.yapilar(t,h2,l2,c2)): assert (y[:k+1]==y2[:k+1]).all() and (z[:k+1]==z2[:k+1]).all() and (z<=t).all() and set(y)=={0,1,-1}
def kur(Bh,yon=1,kt=10*S):
    t=np.arange(200,dtype=np.int64)*900000; Y=np.array([1,1,1,1,-1,-1]); B=np.array([8,8,8,9,Bh,2],dtype=np.int64)*S; D=np.array([100,101,102,101,199,199]); a=np.array([95.,96.,97.,97.5,104.,120.]); u=np.array([100.,101.,102.,101.5,106.,125.]); dl=np.array([12,8,4,2,2,24])*S; ad=np.array([3,3,2,4,2,0]); W=[(np.full(200,yon),np.full(200,kt))]*2
    a2=a; return {h:list(v.values()) for h,v in M.isaret23(t,np.full(200,103.),Y,B,D,a2,u,dl,ad,W).items()}
def test_hedef_emir_aninda():
    f=lambda v:v[0][0]*(1+v[0][1]*v[0][2]); z=kur(20); assert abs(f(z['F2 15m/9'])-120)<1e-6 and abs(f(z['F2 ChoChsuz'])-104)<1e-6      # 20. saatte oluşan 104 kutusu emirden sonra
    assert abs(f(kur(9)['F2 15m/9'])-104)<1e-6
def test_choch_sarti(): assert kur(20,-1)['F2 15m/9']==[] and kur(20,1,-13*S)['F2 1h/3']==[] and len(kur(20,-1)['F2 ChoChsuz'])==1
def test_kirilma():
    t=np.arange(9,dtype=np.int64)*900000; c=np.array([5.,5,5,3,5,5,9,5,5]); K=M.kirik(t,c,np.zeros(3,np.int64),np.array([1,-1,0]),np.array([4.,1,1]),np.array([6.,8,8])); assert K[0]==4*900000 and K[1]==7*900000 and K[2]>1e17
def test_cikis_bagimsiz():
    r=np.random.default_rng(1)
    for _ in range(300):
        n=5000; c=100*np.exp(np.cumsum(r.normal(0,.004,n))); o=np.r_[100,c[:-1]]; h=np.maximum(o,c)*1.001; l=np.minimum(o,c)*.999; t=np.arange(n,dtype=np.int64)*300000; y=int(r.choice([1,-1])); rs=r.uniform(.01,.08); hd=r.uniform(.3,8); e=l[10]*1.0001 if y>0 else h[10]*.9999
        stop=e-y*e*rs; hedef=e+y*e*rs*hd; son=None
        for j in range(10,10+14*288):
            if (l[j]<=stop) if y>0 else (h[j]>=stop): son=(stop,j); break
            if j>10 and ((h[j]>=hedef) if y>0 else (l[j]<=hedef)): son=(hedef,j); break
        son=son or (c[10+14*288-1],10+14*288-1); R=(y*(son[0]-e)/e-.0015)/rs; q=M.cik(t,h,l,c,10,e,rs,y,hd,14,0,.0015); assert abs(q[0]-R)<1e-9 and q[1]==(son[1]+1)*300000
