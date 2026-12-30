import numpy as np, eskiform15 as E
from pattern import Candle, taze_dojiler, taze_esitler, esit_seviyeler, yapi_yonu, bosaltilmis_bolge
def seri(n,ad,s=1):
    r=np.random.default_rng(s); c=100*np.exp(np.cumsum(r.normal(0,.004,n))); o=np.r_[100,c[:-1]]; h=np.maximum(o,c)*(1+abs(r.normal(0,.002,n))); l=np.minimum(o,c)*(1-abs(r.normal(0,.002,n)))
    return [np.arange(n,dtype=np.int64)*ad,o,h,l,c,r.uniform(1,2,n),np.ones(n)]
def test_tazelik_canli_kodla_ayni():
    ad=15*E.DK; Y=seri(900,ad); C=E.mumlar(Y); D=E.kutular(Y,C,ad,E.doji_kutulari); S=E.kutular(Y,Y,ad,E.esit_seviyeler); assert sorted(E.esit_seviyeler(Y,ad))==sorted(esit_seviyeler(C,ad)); top=0
    for i in range(300,900,37):
        dok=int(Y[0][i]); p=Y[4][i]; g=[c for c in C if c.time<=dok+0]
        for y in(1,-1):
            lo,hi=p*.97,p*1.03; ya='UP' if y>0 else 'DOWN'; a=E.taze(D,ad,y,lo,hi,dok,ad); b=E.taze(S,ad,y,lo,hi,dok,ad); top+=a+b
            assert a==taze_dojiler(C,ad,ya,lo,hi,dok,ad,en_eski=dok-32*E.GUN) and b==taze_esitler(C,ad,ya,lo,hi,dok,ad,en_eski=dok-32*E.GUN)
    assert top>0
def test_yol_canli_kodla_ayni_ve_gelecege_bakmaz():
    Y=seri(300,E.GUN,3); Y[4]=Y[4].copy(); C=E.mumlar(Y); a,b=E.yapi(Y),E.bosalt(Y)
    for i in range(20,300,7): assert a[i]==yapi_yonu(C[:i+1]) and b[i]==bosaltilmis_bolge(C[:i+1])
    assert set(b)>{0} or set(a)>{0}
def test_cikis_stop_once_ve_iz():
    t=np.arange(6,dtype=np.int64)*E.M5; c=np.full(6,100.)
    R=lambda h,l,tp:round(E.cikis(t,np.array(h,float),np.array(l,float),c,0,100.,.01,1,tp,10,True)[0]+E.MAL/.01,6)
    assert R([100,102,100,100,100,100],[100,98,100,100,100,100],.5)==-1        # aynı mumda ikisi: stop
    assert R([102,100,100,100,100,100],[100,98.9,99,99,99,99],.5)==-1          # dolum mumunun tepesi hedef sayılmaz
    assert R([100,101.5,101,100,100,100],[100,99.9,99.9,99,99,99],0.)==0       # 1R sonrası stop girişte, ancak sonraki mumda
    assert R([100,102.5,101.5,100,100,100],[100,100,100.9,99,99,99],0.)==1
def test_dolum_asma_ve_kacma():
    t=np.arange(3,dtype=np.int64)*E.M5; f=lambda h,l:E.dolum(t,np.array(h,float),np.array(l,float),0,100.,.01,1,E.SA)
    assert f([100.5]*3,[100,100,99.9])==2 and f([101.1]*3,[100.1,99,99])==-1
def test_eksik_mumlu_dilim_atilir():
    Y=seri(36,E.M5); X=[np.delete(y,15) for y in Y]; assert len(E.topla(Y,E.SA)[0])==3 and list(E.topla(X,E.SA)[0])==[0,2*E.SA]
def test_kirilim_canli_kodla_ayni():
    import sys; sys.path.insert(0,str(E.Path(E.__file__).resolve().parent.parent/'eski')); from strategy import Params,_ic_entry,box_setup; top=0
    ad=15*E.DK; Y=seri(1500,ad,5); C=E.mumlar(Y); P=Params(mus_fib=.618,kirilim='choch',max_risk=.12,fib_ici=False)
    for i in range(50,1300,25):
        for y in(1,-1):
            p=Y[4][i]; ln,uc=p*(1-y*.002),p*(1-y*.03); s=box_setup('UP' if y>0 else 'DOWN',min(ln,uc),max(ln,uc),ad,int(Y[0][i])); s.start=int(Y[0][i])
            m=(Y[3][i:]<=ln) if y>0 else (Y[2][i:]>=ln)
            if not m.any() or m.argmax()>100: continue
            z=E.kirilim(Y,i+int(m.argmax()),y,ln,uc,ad); s=_ic_entry(s,C,P,200*ad,96*4,24)
            if z: top+=1; assert s.extra['tetik']==Y[0][z[0]] and abs(s.H-z[1])<1e-6
            else: assert 'tetik' not in s.extra
    assert top>5
