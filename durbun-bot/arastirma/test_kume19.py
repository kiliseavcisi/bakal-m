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
