import sys; sys.path.insert(0,'/tmp/ar2'); import numpy as np,pandas as pd,denge12 as D
def test_denge():
    x=pd.DataFrame({'coin':list('abcd'),'E':[1,2,3,4],'B':[9,9,9,9],'y':[1,1,-1,1],'R':1.}); assert list(D.denge(x,1).coin)==['a','c','d']      # b ikinci long olurdu; c'den sonra yer açılır
    x.loc[1,'E']=9; assert 'b' in list(D.denge(x.sort_values('E'),9).coin)
def test_masraf():
    u=np.array([.1,.1]); r=D.masraf(np.array([.35,-1.]),u,True); assert np.allclose(r,[.35-.004,-1-.0095]) and np.allclose(D.masraf(np.array([.35]),u[:1],False),.335)
