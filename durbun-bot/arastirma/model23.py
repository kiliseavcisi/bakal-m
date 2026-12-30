"""23. tur: ChoCh -> limit -> karşı kutu. python model23.py [kur] (ARASTIRMA_70_40.md)"""
import sys; KUR='kur' in sys.argv; from denetim22 import *
YAKIN=.0045; HAL23={'F2 ChoChsuz':(True,None),'F2 15m/9':(True,0),'F2 1h/3':(True,1),'G ChoCh 15m/9':(False,0),'G ChoCh 1h/3':(False,1)}
@njit(cache=True)
def yapi(h,l,c,pv):
    """her mumun kapanışında son kırılım: (yön, kırılan mum)"""
    n=len(c); Y=np.zeros(n,np.int64); J=np.full(n,-1); y=0; j0=-1; tp=np.inf; tb=-np.inf
    for j in range(n):
        k=j-pv
        if k>=pv:
            if h[k]>=h[k-pv:k].max() and h[k]>h[k+1:j+1].max(): tp=h[k]
            if l[k]<=l[k-pv:k].min() and l[k]<l[k+1:j+1].min(): tb=l[k]
        if c[j]>tp: y,j0,tp=1,j,np.inf
        elif c[j]<tb: y,j0,tb=-1,j,-np.inf
        Y[j]=y; J[j]=j0
    return Y,J
def yapilar(t,h,l,c):
    """her 15m mumun AÇILIŞINDA bilinen (yön, kırılımın kapandığı an): [15m/9, 1h/3]"""
    out=[]
    for adim,pv in((900000,9),(SA,3)):
        A=(t,h,h,l,c) if adim==900000 else g.topla(t,c,h,l,c,c,adim)[:5]; Y,J=yapi(*[np.asarray(z,float) for z in A[2:5]],pv); q=np.searchsorted(A[0]+adim,t,'right')-1
        out.append((np.where(q>=0,Y[np.maximum(q,0)],0),np.where((q>=0)&(J[np.maximum(q,0)]>=0),A[0][np.maximum(J[np.maximum(q,0)],0)]+adim,0)))
    return out
def isaret23(t,o,Y,B,D,a,u,dl,ad,W):
    out={h:{} for h in HAL23}; n=len(t); ucu=np.isin(ad,(2,3,4)); sure=60*G
    for k in np.flatnonzero((Y!=0)&(D<n)):
        i=D[k]; y=Y[k]; T=t[i]
        if T-B[k]>sure: continue
        taz=(B<=T)&(T-B<=sure)&(D>=i); q0=taz&(Y==y)&(a<=u[k])&(u>=a[k])
        if len(set(dl[q0]))<3: continue
        kar=taz&(D>i)&(Y==-y)
        for h,(form,w) in HAL23.items():
            if form and not ucu[k]: continue
            q=np.flatnonzero(q0&(ucu if form else True)); p=dict(n=4 if form else 3,form=form)
            if not uygun(dl[q],ad[q],p): continue
            q=q[np.argsort(B[q],kind='stable')]; P=T
            if w is not None:
                if W[w][0][i]!=y or W[w][1][i]<(B[q]-dl[q]).min(): continue
                P=max(W[w][1][i],next(B[q[m-1]] for m in range(1,len(q)+1) if uygun(dl[q[:m]],ad[q[:m]],p)),B[k])
            e=u[k] if y>0 else a[k]; s=a[q].min()*.999 if y>0 else u[q].max()*1.001; r=y*(e-s)
            if not .005<=r/e<=.12 or y*(o[i]-s)<=0: continue
            m=kar&(B<=P); z=((a[m]-e) if y>0 else (e-u[m])); z=z[z>=YAKIN*e]
            if not len(z): continue
            v=out[h].get((i,y))
            if v is None or y*(e-v[0])>0: out[h][(i,y)]=(e,r/e,z.min()/r,len(set(dl[q])))
    return out
def coin23(a):
    s,yer,b0,b1=a; H=hazir(s,yer); out=[]
    if H is None: return []
    X=g.oku(s,Path(yer)); t=H[0]; t5,o5,h5,l5,c5=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; r=np.random.default_rng(sum(map(ord,s)))
    for ad,I in isaret23(t,H[1],*H[2:5],*H[6:10],yapilar(t,X[2],X[3],X[4])).items():
        for (i,y),(e,rs,hd,N) in sorted(I.items()):
            if not b0<=t[i]<b1: continue
            j=dol(t5,h5,l5,np.searchsorted(t5,t[i]),e,rs,y,t[i]+4*SA,.0005,True)
            if j<0: continue
            w=[]; jk=j+int(r.integers(288,2016))
            for q,p in((j,e),(jk,o5[jk] if jk<len(t5) else np.nan)):
                if q>=len(t5): w+=[np.nan,0]; continue
                R,b=cik(t5,h5,l5,c5,q,p,rs,y,float(hd),14,0,.0015); w+=[R-(g.FONLAMA*(b-t5[q])/G/rs if y>0 else 0),b]
            out.append((ad,s,int(t5[j]),y,e,rs,hd,N,*w))
    return out
if __name__=='__main__':
    from spot_vadeli_olc import oz; D3=(('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2027-01-01',35)); yaz=lambda q:' '.join(f"| {n} {oz(v,m)}"+(f" (rast {v.K.mean():+.3f})" if 'K' in v else '') for n,a,b,m in D3 for v in[q[(q['T']>=ms(a))&(q['T']<ms(b))]])
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin23,P,chunksize=2) for w in z],columns=['hal','coin','T','yon','giris','risk','hd','N','R','bitis','K','_']).to_pickle('/tmp/sv/f23.pkl')
    d=pd.read_pickle('/tmp/sv/f23.pkl'); d=d[d.coin.isin(g.liste())].assign(sira=lambda x:-x.N).reset_index(drop=True)
    for h in HAL23:
        q=yer_sec(d[d.hal==h],30); w=q[q['T']<ms('2024-01-01')]; f=(w.R-w.R.mean()).groupby(w['T']//(7*G)).sum(); print(h,f'2020-23 t{w.R.sum()/np.sqrt((f**2).sum()):+.2f} hedef {q.hd.median():.1f}R stop %{100*q.risk.median():.1f}'); print('   ',yaz(q)); print('   ',*[f"{n}: L{v.R[v.yon>0].sum()/m:+.1f} S{v.R[v.yon<0].sum()/m:+.1f}" for n,a,b,m in D3 for v in[q[(q['T']>=ms(a))&(q['T']<ms(b))]]])
    A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); V=pd.read_pickle('/tmp/sv/v/kurulum.pkl'); O=ms('2022-01-01'); A=pd.concat([A[A['T']<O],V[V['T']>=O]],ignore_index=True); print('asıl model          ',yaz(g.sec(g.sart(A)))); print('asıl, trend şartı yok',yaz(g.sec(g.sart(A,'trend'))))
    x=pd.read_pickle('/tmp/sv/f22.pkl'); x=x[x.hal=='temel']; f=pd.read_pickle('/tmp/sv/f21.pkl'); f=f[f.kr=='F2']; z=x.merge(f,on=['coin','T','yon','giris'],suffixes=('','2')); print('22 temel ile 21 aynı girişte:',len(z),'R farkı en çok',np.nanmax(abs(z.R-z.R2)))
