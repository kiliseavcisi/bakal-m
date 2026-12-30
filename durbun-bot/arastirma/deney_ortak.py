from ortak import *
t=np.arange(3000)*M5+M5*0; b=np.full(3000,100.); z=(np.zeros(0,np.int64),np.zeros(1))
def k(o=b,h=b,l=b,c=b,Y=1,lim=0.,mas=0.,f=z,st=.1,he=.05,su=G): return oyna(t,o,h,l,c,*f,np.array([M5*10]),np.array([Y]),np.array([lim]),H,np.array([st]),np.array([he]),np.array([su]),mas,ms('2100-01-01'))
h=b.copy();h[15]=106; l=b.copy(); l[15]=89
assert np.isclose(k(h=h)[0][0],.5); assert np.isclose(k(h=h,l=l)[0][0],-1)               # aynı mumda önce stop
assert np.isnan(k(lim=99.)[0][0]); l=b.copy(); l[12]=98.98; assert np.isnan(k(l=l,lim=99.)[0][0]); l[12]=98.9; assert k(l=l,lim=99.)[2][0]==M5*12   # 5bp geçmeden dolmaz
h=b.copy();h[12]=120; assert k(h=h,l=l,lim=99.)[0][0]<.2                                # dolduğu mumda hedef sayılmaz
assert np.isclose(k(mas=.0015)[0][0],-.015); f=(np.array([M5*20]),np.array([0,.01])); assert np.isclose(k(f=f)[0][0],-.1) and np.isclose(k(f=f,Y=-1)[0][0],.1)
o=b.copy(); o[14:]=80; l=o.copy(); assert k(o=o,l=l)[0][0]<-1.9                          # boşlukta stop, açılıştan
print('testler geçti')
