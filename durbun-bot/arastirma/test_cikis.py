import numpy as np,cikis as C
t=np.arange(40)*300000; TM=np.array([1],np.int64)
def kos(fiy,k,TA,y=1,ms0=10):
    f=np.array(fiy+[fiy[-1]]*(40-len(fiy)),float); return C.sim(t,f,f+.01,f-.01,f,0,10.,9.,y,8.,14,.25,0.,0.,k,True,np.array(TA,np.int64),TM[:len(TA)],ms0,np.zeros(2))
def test_cikis_bos_sonrasi():
    p=[10,10.2,10.3,10.4,10.5,10.6]; R,B=kos(p,1,[600000])                 # BoS kapanışı 10. dk; 10. dk'da açılan mumun ERTESİ
    assert B-300000==900000 and abs(R-.4)<1e-9
def test_oncesi_ve_aynisi_sayilmaz():
    assert np.isnan(kos([10.]*5,1,[0])[0]) and np.isnan(kos([10.]*5,1,[600000],ms0=1)[0])     # giriş anındaki ve küçük olmayan dilim
def test_kar_zarar_ayrimi():
    assert np.isnan(kos([10,9.8,9.7,9.6],4,[300000])[0]) and abs(kos([10,9.8,9.7,9.6],5,[300000])[0]+.3)<1e-9
    assert np.isnan(kos([10,10.2,10.3],5,[300000])[0])
def test_stop_once():
    assert abs(kos([10,9.9,8.9,8.9],1,[600000])[0]+1)<1e-9
def test_stop_girise():
    assert abs(kos([10,10.3,10.3,10.3,9.9],6,[300000])[0])<1e-9
