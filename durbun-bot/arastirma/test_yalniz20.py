import numpy as np, pandas as pd; from yalniz20 import sec
def test_ortak_yer():
    x=pd.DataFrame([('A',0,10,1.,0),('A',5,12,1.,0),('B',0,10,1.,1),('C',1,9,1.,0),('D',10,20,1.,0),('E',10,20,np.nan,0)],columns=['coin','T','bitis','R','sira'])
    assert sec(x,2).coin.tolist()==['A','B','D'] and sec(x,9).coin.tolist()==['A','B','C','D']
