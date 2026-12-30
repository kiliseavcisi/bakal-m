"""28. tur B: 0,618 girişi kutu ve boşlukla çakışınca; kutu_13 girişleri 0,618'e denk gelince (ARASTIRMA_70_40.md)"""
from fib28 import *; import kume
def kutular(s,yer):
    X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    for m,kay in DLM:
        Q=(t,o,h,l,c,v) if m==15*DK else g.topla(t-kay,o,h,l,c,v,m); z=kay if m!=15*DK else 0
        if len(Q[0])<6: continue
        f=np.vstack([g.formlar(*Q[1:5]),g.yutan(*Q[1:5])]); F.append(np.c_[Q[0][f[:,0].astype(int)]+z+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); q=np.argsort(B,kind='stable'); q=q[us[q]>al[q]]
    return t,Y[q],B[q],D[q],al[q],us[q],F[q,4].astype(np.int64)
@njit(cache=True)
def cakis(t,Y,B,D,a,u,dl,T,E,y_):
    """her giriş için: e'yi içine alan, dolumdan önce bilinen taze aynı yön kutuların (dilim sayısı, en büyük dilim)"""
    n=np.zeros(len(T),np.int64); b=np.zeros(len(T),np.int64)
    for k in range(len(T)):
        x0,x1=np.searchsorted(B,T[k]-60*86400000),np.searchsorted(B,T[k]+1); i=np.searchsorted(t,T[k],side='right')-1; mask=0
        for q in range(x0,x1):
            if Y[q]==y_[k] and D[q]>=i and a[q]<=E[k]*1.0005 and u[q]>=E[k]*.9995 and not(dl[q]<3600000 and T[k]-B[q]>10*86400000):
                b[k]=max(b[k],dl[q])
                for w in range(15):
                    if DLA[w]==dl[q]: mask|=1<<w
        for w in range(15): n[k]+=mask>>w&1
    return n,b
@njit(cache=True)
def bosluklar(t,h,l,T,E,y_):
    """girişe %0,1 yakın, bacakta oluşmuş 15dk-1s boşluğunun uzak kenarı var mı (t/h/l o dilimin mumları, T'den önce kapanmış)"""
    r=np.zeros(len(T),np.bool_); ms_=t[1]-t[0]
    for k in range(len(T)):
        i=np.searchsorted(t,T[k]-ms_,side='right')-1
        for j in range(i,max(2,i-60),-1):
            if (h[j-2]<l[j] and y_[k]>0 and abs(h[j-2]/E[k]-1)<.001) or (l[j-2]>h[j] and y_[k]<0 and abs(l[j-2]/E[k]-1)<.001): r[k]=True; break
    return r
def fibyak(d5,T,e,y):
    x=d5[(d5[:,0]<T)&(d5[:,0]>=T-10*G)]; 
    if len(x)<300: return np.nan,np.nan
    x=x.copy()
    if y<0: x[:,1:5]=-x[:,[1,3,2,4]]
    en=9.; fr=np.nan
    for m_ in(15*DK,30*DK,SA,2*SA):
        m=kume.topla(x,m_,T); h,l=m[:,2],m[:,3]
        if len(m)<12: continue
        P,_=pivotlar(h,l,3)
        for i in P[-4:]:
            j=i+int(np.argmax(h[i:])); a,t_=l[i],h[j]
            if j>i and l[i:].min()>=a and (t_-a)/e>=.006:
                f=(t_-y*e)/(t_-a); z=min(abs(f-.618),abs(f-.5))*(t_-a)/e
                if abs(f-.618)*(t_-a)/e<en: en=abs(f-.618)*(t_-a)/e
                if m_==SA: fr=f
    return en,fr
def isle(A):
    s,yer,v,k13=A; t,Y,B,D,a,u,dl=kutular(s,yer); T,E,y=v['T'].to_numpy(np.int64),v.e.to_numpy(float),v.yon.to_numpy(np.int64); n,b=cakis(t,Y,B,D,a,u,dl,T,E,y)
    X=g.oku(s,Path(yer)); q=[f.astype(float) for f in X[1:6]]; bo=np.zeros(len(v),bool)
    for m_ in(15*DK,30*DK,SA):
        Q=(X[0],*q) if m_==15*DK else g.topla(X[0],*q,m_); bo|=bosluklar(Q[0],Q[2],Q[3],T,E,y)
    v=v.assign(kn=n,kb=b/SA,bo=bo); W=[]
    if len(k13):
        z=g.oku(s,Path(yer)/'5m'); d5=np.c_[z[0].astype(float),z[1],z[2],z[3],z[4]]
        bs=np.searchsorted(d5[:,0],k13['T'].to_numpy()); W=[fibyak(d5[max(0,i-2900):i],TT_,e,yy) for i,TT_,e,yy in zip(bs,k13['T'],k13.giris,k13.yon)]
        k13=k13.assign(fy=[w[0] for w in W],fr=[w[1] for w in W])
    return v,k13
if __name__=='__main__':
    O=ms('2022-01-01'); A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); V=pd.read_pickle('/tmp/sv/v/kurulum.pkl'); E=g.sec(g.sart(pd.concat([A[A['T']<O],V[V['T']>=O]],ignore_index=True))); print(E.columns.tolist(),len(E))
    if KUR:
        d=pd.read_pickle('/tmp/sv/f28.pkl'); d=d[d.coin.isin(g.liste())&(d.boy>=.015)&(d.F==.618)]; J=[]
        for yer,m,me in(('/tmp/veri',d['T']<O,E['T']<O),('/tmp/sv/v',d['T']>=O,E['T']>=O)):
            ge=dict(list(E[me].groupby('coin'))); J+=[(s,yer,v,ge.get(s,E.iloc[:0])) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: Z=q.map(isle,J,chunksize=2)
        pd.concat([z[0] for z in Z]).to_pickle('/tmp/sv/f28b.pkl'); pd.concat([z[1] for z in Z if len(z[1])]).to_pickle('/tmp/sv/f28k.pkl')
    don=lambda T:np.where(T<O,'20-21',np.where(T<ms('2024-01-01'),'22-23','24-26'))
    def sat(v,R,K=None):
        r=v[R]; f=(r-r.mean()).groupby(v['T']//(7*G)).sum(); return f"n{len(v):6d} %{100*(r>0).mean():.0f} {r.mean():+.3f} (t{r.sum()/np.sqrt((f**2).sum()):+.1f})"+(f" rast {v[K].mean():+.3f}" if K else '')
    d=pd.read_pickle('/tmp/sv/f28b.pkl'); d['dn']=don(d['T'])
    for n_,m in(('bacak ≥1,5%',d.kn>=0),('+ boşluk',d.bo),('+ kutu 1s+',d.kb>=1),('+ kutu 4s+',d.kb>=4),('+ 3 dilim kutu',d.kn>=3),('+ 5 dilim kutu',d.kn>=5),('+ boşluk + 3 dilim',d.bo&(d.kn>=3)),('+ boşluk+3 dilim+trend',d.bo&(d.kn>=3)&(d.trend==1)),('+12s kutu+boşluk',d.bo&(d.kb>=12)),('kutusuz',d.kn==0)):
        for k in(0,2,3): print(f'{n_:26s}{CIK[k]:11s}',' | '.join(f'{dn} '+sat(v[v[f"R{k}"].notna()],f'R{k}',f'K{k}') for dn,v in d[m].groupby('dn')))
    k=pd.read_pickle('/tmp/sv/f28k.pkl'); k['dn']=don(k['T'])
    print('kutu_13 girişleri'); 
    for n_,m in(('hepsi',k['T']>0),('0,618e ≤%0,1',k.fy<=.001),('0,618e ≤%0,2',k.fy<=.002),('uzak >%0,5',k.fy>.005),('1s bacakta f<.3',k.fr<.3),('f .3-.5',k.fr.between(.3,.5)),('f .5-.7',k.fr.between(.5,.7)),('f .7-1',k.fr.between(.7,1)),('bacak yok',k.fr.isna())): print(f'{n_:20s}',' | '.join(f'{dn} '+sat(v,'R') for dn,v in k[m].groupby('dn')))
