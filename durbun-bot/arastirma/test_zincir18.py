import numpy as np,pandas as pd,zincir18 as Z
S=Z.SA
def f(rows): d=pd.DataFrame(rows,columns=['coin','yon','T','B0','R0','dk']); return Z.ekle(d,d.dk)[Z.KUR].values.tolist()
def test_kapanmamis_sonuc_bilinmez():
    assert f([('a',1,0,10*S,1.,S),('a',1,5*S,20*S,1.,S)])[1][:2]==[False,False]
    assert f([('a',1,0,5*S,1.,S),('a',1,5*S,20*S,1.,S)])[1][:2]==[True,False]
    assert f([('a',1,0,5*S,-1.,S),('a',1,5*S,20*S,1.,S),('a',-1,6*S,20*S,1.,S),('b',1,6*S,20*S,1.,S)])==[[False]*4,[False,True,False,False],[False]*4,[False]*4]
def test_bos_ve_eski_sayilmaz(): assert f([('a',1,0,S,np.nan,S),('a',1,5*S,20*S,1.,S)])[1][:2]==[False]*2 and f([('a',1,0,S,1.,S),('a',1,200*S,220*S,1.,S)])[1][:2]==[False]*2
def test_zincir():
    k=S//2; assert f([('a',1,0,9*S,1.,4*S),('a',1,5*S,20*S,1.,k)])[1][2]
    assert not f([('a',1,0,4*S,1.,4*S),('a',1,5*S,20*S,1.,k)])[1][2]      # büyük işlem kapanmış
    assert not f([('a',1,5*S,9*S,1.,4*S),('a',1,5*S,20*S,1.,k)])[1][2]    # aynı an
    assert f([('a',1,0,99*S,1.,12*S),('a',1,60*S,90*S,1.,2*S)])[1][2:]==[False,True]
