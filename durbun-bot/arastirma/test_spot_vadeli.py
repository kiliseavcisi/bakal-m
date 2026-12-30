import pandas as pd,spot_vadeli as S
def test_birebir():
    a=pd.DataFrame({'coin':'a','yon':1,'T':[0,1800000]}); b=pd.DataFrame({'coin':'a','yon':1,'T':[1700000]},index=[7]); assert S.esle(a,b)==[(1,7)]
    b['yon']=-1; assert S.esle(a,b)==[]
