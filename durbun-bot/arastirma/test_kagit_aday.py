import numpy as np,pandas as pd,kagit_aday as K
def test_gun_secimi():
    f=lambda *a:{str(i):{'yok':x} for i,x in enumerate(a)}
    assert K.gun_sec(f([],[],['a']))==('1',set()); assert K.gun_sec(f(['a'],['a'],['a','b']))==('1',{'a'}); assert K.gun_sec(f(['b'],['a'],['c']))[0] is None
def test_isaret():
    d=pd.DataFrame({'coin':['1000PEPEUSDT','AUSDT','AUSDT'],'yon':[1,1,-1],'T':[0,0,0]}); L=[dict(coin='PEPEUSDT',yon=1,sinyal=600000),dict(coin='AUSDT',yon=1,sinyal=9000000),dict(coin='BUSDT',yon=1,sinyal=0)]
    a,b=K.isaretle(d,L); assert a.isaret.tolist()==['canlı','sonradan','sonradan'] and [z['coin'] for z in b]==['AUSDT','BUSDT']
def test_acik_islem_yer_tutar():
    import gecmis_test as g
    d=pd.DataFrame({'coin':['A','A'],'T':[0,10**9],'R0':[np.nan,1.],'B0':[5.,2e9],'kurgu':'ana','hacim':1.,'pay':.1}); x=K.kol(d,'R0','B0',g.sec); assert len(x)==1 and x.R.isna().all()
def test_degisen():
    e=pd.DataFrame({'kol':'t','coin':['A','B','C'],'yon':1,'T':[1,2,3],'R':[1.,2.,np.nan]}); y=e.assign(R=[1.,3.,5.]); assert K.degisen(e,e)==0 and K.degisen(e,y)==1 and K.degisen(e,y.iloc[1:])==2
def test_emir_yolu_yok():
    s=open(K.__file__).read(); assert not any(w in s for w in('import cuzdan','from cuzdan','apiKey','/order','import sade'))
