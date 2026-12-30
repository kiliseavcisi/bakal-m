import numpy as np, kume19 as K
S=K.SA; t=np.arange(40,dtype=np.int64)*900000
def kur(D,B,Y=(1,1,1),al=(95.,96.,97.),us=(100.,101.,102.),o=None):
    return K.girisler(t,np.full(40,103.) if o is None else o,np.array(Y),np.array(B)*900000,np.array(D),np.array(al),np.array(us),np.array([2,4,6])*S)
def test_uc_taze_kutu(): z=kur([22,21,20],[0,0,0]); assert len(z)==1 and z[0][0]==20 and z[0][2]==102 and z[0][5]==3 and abs(z[0][3]-(102-95*.999)/102)<1e-9 and z[0][4]==8
def test_sonradan_olusan_ya_da_degilmis_sayilmaz(): assert kur([22,21,20],[21,0,0])==[] and all(z[0]<20 for z in kur([10,21,20],[0,0,0]))
def test_stop_otesinde_acilis(): assert kur([22,21,20],[0,0,0],o=np.full(40,90.))==[]
def test_ilk_dokunus_ve_doji():
    h=np.full(40,105.); l=np.full(40,103.); c=np.full(40,104.); l[7]=99
    Y,B,D=K.ilk(t,h,l,c,np.array([0,0],dtype=np.int64),np.array([1,0]),np.array([95.,95.]),np.array([100.,100.]),K.G); assert D.tolist()==[7,7] and Y.tolist()==[1,1] and B.tolist()==[0,900000]
def test_formasyon_suzgeci():
    from kume_olcum import benzer
    al=np.array([95.,96.,97.,97.5,120.]); us=np.array([100.,101.,102.,101.5,125.]); Y=np.array([1,1,1,1,-1]); B=np.zeros(5,np.int64); D=np.array([22,21,20,21,39]); dl=np.array([12,8,4,2,24])*S; o=np.full(40,103.)
    f=lambda ad,**k: K.girisler(t,o,Y,B,D,al,us,dl,np.array(ad),(2,3,4),**k)
    z=f([3,3,2,4,0],sart=benzer); assert len(z)==1 and z[0][5]==4 and abs(z[0][2]+z[0][4]*z[0][3]*z[0][2]-120)<1e-6      # hedef dürbün kutusu: süzülmez
    assert f([0,3,2,4,0],sart=benzer)==[] and len(f([0,3,2,4,0]))==1 and f([0,0,2,4,0])==[] and f([2,2,2,4,0],sart=benzer)==[]
