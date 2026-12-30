"""Fikir 1: aşırı düşüş/yükseliş iğnesini limit emirle al. Fikir 2: yeni listelenen coinde short."""
from ortak import *
from multiprocessing import Pool
WK=[(d,s,h) for d in(4,6,8,12) for s in(1.,2.) for h in(.5,1.)]        # d: saatlik oynaklık katı uzaklık; stop=d*s, hedef=stop*h
YL=[(g,s,h,u) for g in(1,3,7,14,30) for s in(.3,.5) for h in(.5,1.) for u in(14,30)]
def bir(s):
    X=oku(s); 
    if X is None: return s,None,None,None
    t,o,h,l,c,q,b,ft,fc=X; kes=SON-5*M5
    sa=pd.DataFrame({'k':t//H,'c':c,'q':q}).groupby('k').agg(c=('c','last'),q=('q','sum')); r=np.log(sa.c).diff()
    sig=np.sqrt((r**2).rolling(72,min_periods=48).mean()).to_numpy(); q24=sa.q.rolling(24).sum().to_numpy(); T=(sa.index.to_numpy()+1)*H; C=sa.c.to_numpy()
    ok=(q24>=5e6)&(sig>.001); W=[]
    for i,(d,st,he) in enumerate(WK):
        for y in(1,-1):
            u=np.clip(d*sig,.01,.45); m=ok&(st*u<.45)
            R,B,E=oyna(t,o,h,l,c,ft,fc,T[m],np.full(m.sum(),y),C[m]*(1-y*u[m]),H,st*u[m],st*u[m]*he,np.full(m.sum(),3*G),MAS,kes); g=~np.isnan(R)
            W.append(pd.DataFrame({'k':i,'y':y,'coin':s,'E':E[g],'B':B[g],'R':R[g]}))
    Y=[]
    if t[0]>ms('2020-03-01'):
        for i,(g,st,he,u) in enumerate(YL):
            a=np.array([t[0]//H*H+g*G]); R,B,E=oyna(t,o,h,l,c,ft,fc,a,np.array([-1]),np.zeros(1),H,np.array([st]),np.array([st*he]),np.array([u*G]),MAS,kes)
            if not np.isnan(R[0]): Y.append((i,s,E[0],B[0],R[0]))
    return s,pd.concat(W),pd.DataFrame(Y,columns=['k','coin','E','B','R']),(t[0],t[-1])
if __name__=='__main__':
    with Pool(4) as p: Z=[z for z in p.imap_unordered(bir,coinler(),chunksize=4) if z[1] is not None]
    print(len(Z),'coin')
    W=pd.concat(z[1] for z in Z); Y=pd.concat([z[2] for z in Z if len(z[2])]); W.to_pickle('/tmp/ar2/wick%s.pkl'%('_ac' if AC else ''))
    for i,k in enumerate(WK):
        for y in(1,-1): print('iğne',k,'long ' if y>0 else 'short',donem(sec(W[(W.k==i)&(W.y==y)])))
    for i,k in enumerate(YL): print('yeni liste short',k,donem(sec(Y[Y.k==i])))
