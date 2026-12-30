"""22. tur: testin denetimi, şartlar tek tek. python denetim22.py [kur] (ARASTIRMA_70_40.md)"""
import sys; KUR='kur' in sys.argv; sys.argv=['x']; from kume19 import *; from numba import njit; from kume_olcum import ilk
from yalniz20 import sec as yer_sec; import eskiform15 as E15
TEMEL=dict(n=4,form=True,taze=True,atla=False,az=1.5,cok=8.,sinir=True,bek=4*SA,kac=True,asma=.0005,mal=1.,once=0,on=0.,geri=0.)
HAL={'temel':{}, 'a hedef 1,5R ötesindeki ilk kutu':dict(atla=True),'b en az R yok':dict(az=0.),'c taze şartı yok':dict(taze=False),'d en az 3 dilim':dict(n=3),'e en az 2 dilim':dict(n=2),'f formasyon şartı yok':dict(form=False),
 'h 20R sınırı':dict(cok=20.),'i stop sınırı yok':dict(sinir=False),'j emir 14 gün':dict(bek=14*G,kac=False),'k değince dolar':dict(asma=0.),'l maliyet sıfır':dict(mal=0.),'m önce hedef':dict(once=1),'n örnekteki paylar':dict(on=.0047,geri=.0043),'o örnek işlem (a+n)':dict(atla=True,on=.0047,geri=.0043)}
@njit(cache=True)
def kirik(t,c,B,Y,a,u):
    """uzak kenarın ötesindeki ilk 15m kapanışın bittiği an"""
    K=np.full(len(B),1<<62)
    for k in range(len(B)):
        if Y[k]==0: continue
        for i in range(np.searchsorted(t,B[k]),len(t)):
            if (c[i]<a[k]) if Y[k]>0 else (c[i]>u[k]): K[k]=t[i]+900000; break
    return K
@njit(cache=True)
def dol(t,h,l,i,e,r,y,bit,asma,kac):
    while i<len(t) and t[i]<bit:
        if (l[i]<=e*(1-asma)) if y>0 else (h[i]>=e*(1+asma)): return i
        if kac and ((h[i]>=e*(1+r)) if y>0 else (l[i]<=e*(1-r))): return -1
        i+=1
    return -1
@njit(cache=True)
def cik(t,h,l,c,i,e,r,y,tp,gun,once,ma):
    """once=1: aynı mumda hedef önce (dolum mumu dışında)"""
    j=i; T=t[i]+gun*86400000
    while j<len(t) and t[j]<T:
        a=y*((l[j] if y>0 else h[j])/e-1)/r; f=y*((h[j] if y>0 else l[j])/e-1)/r
        if once and j>i and f>=tp: return tp-ma/r,t[j]+300000
        if a<=-1: return -1-ma/r,t[j]+300000
        if j>i and f>=tp: return tp-ma/r,t[j]+300000
        j+=1
    if j>=len(t): return np.nan,t[-1]+300000
    return y*(c[j-1]/e-1)/r-ma/r,t[j-1]+300000
def uygun(dl,ad,p):
    if len(set(dl))<p['n']: return False
    return not p['form'] or (((dl>=8*SA)&(ad==3)).any() and ((dl<=4*SA)&((ad==2)|(ad==4))).any())
def isaretler(t,o,Y,B,D,KR,a,u,dl,ad,Dn=None):
    """Dn: öne konan emrin (on) kenarına ilk dokunuş; hedef kutuların tazeliği hep D ile"""
    A={h:x for h,x in HAL.items() if not x.get('on')}; I=_isaret(t,o,Y,B,D,D,KR,a,u,dl,ad,A)
    if Dn is not None: I|=_isaret(t,o,Y,B,Dn,D,KR,a,u,dl,ad,{h:x for h,x in HAL.items() if h not in A})
    return I
def _isaret(t,o,Y,B,D,DH,KR,a,u,dl,ad,HAL):
    """{hal: {(mum, yön): (giriş, stop oranı, hedef R, N)}}"""
    out={h:{} for h in HAL}; P={h:{**TEMEL,**x} for h,x in HAL.items()}; n=len(t); ucu=np.isin(ad,(2,3,4)); sure=60*G
    for k in np.flatnonzero((Y!=0)&(D<n)):
        i=D[k]; y=Y[k]; T=t[i]
        if T-B[k]>sure: continue
        yas=(B<=T)&(T-B<=sure); taz=yas&(D>=i); hed=yas&(DH>i); kes=(Y==y)&(a<=u[k])&(u>=a[k]); q0=taz&kes; q1=yas&kes&(KR>T)
        if len(set(dl[q1]))<2: continue
        gor={}
        for h,p in P.items():
            if p['form'] and not ucu[k]: continue
            anahtar=(p['taze'],p['form'])
            if anahtar not in gor: q=(q0 if p['taze'] else q1)&(ucu if p['form'] else True); gor[anahtar]=(dl[q],ad[q],a[q].min(),u[q].max())
            dq,aq,lo,hi=gor[anahtar]
            if not uygun(dq,aq,p): continue
            e=(u[k] if y>0 else a[k])*(1+y*p['on']); s=lo*.999 if y>0 else hi*1.001; s-=y*e*p['geri']; r=y*(e-s)
            if r<=0 or p['sinir'] and not .005<=r/e<=.12 or y*(o[i]-s)<=0: continue
            m=hed&(Y==-y)&((a>e) if y>0 else (u<e)); z=((a[m]-e) if y>0 else (e-u[m]))/r
            if p['atla']: z=z[z>=p['az']]
            hd=min(z.min(),p['cok']) if len(z) else p['cok']
            if hd<p['az']: continue
            w=out[h].get((i,y))
            if w is None or y*(e-w[0])>0: out[h][(i,y)]=(e,r/e,hd,len(set(dq)))
    return out
def hazir(s,yer):
    X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    if len(t)<90*96: return None
    for m in DL:
        A=g.topla(t,o,h,l,c,v,m); f=np.vstack([g.formlar(*A[1:5]),g.yutan(*A[1:5])]); F.append(np.c_[A[0][f[:,0].astype(int)]+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); F=F[np.argsort(F[:,0],kind='stable')]; al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); O=.0047; Dn=np.where(Y>0,ilk(t,h,l,c,B,Y,al,us*(1+O),60*G)[2],ilk(t,h,l,c,B,Y,al*(1-O),us,60*G)[2]); return t,o,Y,B,D,kirik(t,c,B,Y,al,us),al,us,F[:,4],F[:,5],Dn
def coin22(a):
    s,yer,b0,b1=a; H=hazir(s,yer); out=[]
    if H is None: return []
    t=H[0]; t5,o5,h5,l5,c5=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]
    for ad,I in isaretler(*H).items():
        p={**TEMEL,**HAL[ad]}
        for (i,y),(e,rs,hd,N) in sorted(I.items()):
            if not b0<=t[i]<b1: continue
            j=np.searchsorted(t5,t[i])
            j=dol(t5,h5,l5,j,e,rs,y,t[i]+p['bek'],p['asma'],p['kac'])
            if j<0: continue
            R,b=cik(t5,h5,l5,c5,j,e,rs,y,float(hd),14,p['once'],.0015*p['mal']); out.append((ad,s,int(t5[j]),y,e,rs,hd,N,R-(p['mal']*g.FONLAMA*(b-t5[j])/G/rs if y>0 else 0),b))
    return out
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin22,P,chunksize=2) for w in z],columns=['hal','coin','T','yon','giris','risk','hd','N','R','bitis']).to_pickle('/tmp/sv/f22.pkl')
    d=pd.read_pickle('/tmp/sv/f22.pkl'); d=d[d.coin.isin(g.liste())].assign(sira=lambda x:-x.N).reset_index(drop=True); from spot_vadeli_olc import oz
    x=d[d.hal=='temel']; f=pd.read_pickle('/tmp/sv/f21.pkl'); f=f[(f.kr=='F2')&f.coin.isin(g.liste())]; k=['coin','T','yon']; z=x.merge(f,on=k,suffixes=('','2')); print('temel = 21. tur F2:',len(x),len(f),len(z),'en büyük R farkı',np.nanmax(abs(z.R-z.R2)))
    for h in[*HAL,'g yer sınırı yok']:
        q=d[d.hal==('temel' if h[0]=='g' else h)]; q=yer_sec(q,10**9 if h[0]=='g' else 30); print(f'{h:34s}',*[f"| {n} {oz(v,m).split(' düşüş')[0]}" for n,a,b,m in(('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2027-01-01',35)) for v in[q[(q['T']>=ms(a))&(q['T']<ms(b))]]],f'| hedef {q.hd.median():.1f}R')
