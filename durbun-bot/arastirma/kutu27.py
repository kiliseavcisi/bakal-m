"""27. tur: genç küçük kutu + 15m ChoCh, çıkış karşı kutuda, bütün coinler. python kutu27.py [kur] (ARASTIRMA_70_40.md)"""
from neden25 import *; from model24 import _yapilar
AD27=('ilk','1s+','4s+')
@njit(cache=True)
def tara27(t,o,Y,B,D,a,u,dl,ad,YN):
    """15dk-4s kutu, bilindikten sonraki 3 saatte ilk dokunuş, ChoCh yönü. Satır: mum, yön, giriş, stop oranı, dilim, üst üste dilim sayısı, en yakın hedefler (ilk, 1s+, 4s+)"""
    n=len(t); out=[]
    for k in range(len(Y)):
        i=D[k]; y=Y[k]
        if y==0 or i>=n or ad[k]<2 or dl[k]>4*3600000 or YN[i]!=y: continue
        T=t[i]
        if T<B[k] or T-B[k]>3*3600000: continue
        e=u[k] if y>0 else a[k]; s=a[k]*.999 if y>0 else u[k]*1.001; r=y*(e-s)/e
        if not .005<=r<=.12 or y*(o[i]-e)<=0: continue
        x0,x1=np.searchsorted(B,T-60*86400000),np.searchsorted(B,T+1); h=np.full(3,np.inf); mask=0
        for q in range(x0,x1):
            if dl[q]<3600000 and T-B[q]>10*86400000: continue
            if Y[q]==y and D[q]>=i and a[q]<=u[k] and u[q]>=a[k]:
                for w in range(15):
                    if DLA[w]==dl[q]: mask|=1<<w
            if Y[q]==-y and D[q]>i:
                z=y*((a[q] if y>0 else u[q])/e-1)
                if z<.0045: continue
                h[0]=min(h[0],z)
                if dl[q]>=3600000: h[1]=min(h[1],z)
                if dl[q]>=4*3600000: h[2]=min(h[2],z)
        N=0
        for w in range(15): N+=mask>>w&1
        out.append(np.array([i,y,e,r,dl[k],N,h[0],h[1],h[2]]))
    return out
def coin27(A):
    s,yer,b0,b1=A; X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    if len(t)<90*96: return []
    for m,kay in DLM:
        Q=(t,o,h,l,c,v) if m==15*DK else g.topla(t-kay,o,h,l,c,v,m); z=kay if m!=15*DK else 0
        if len(Q[0])<6: continue
        f=np.vstack([g.formlar(*Q[1:5]),g.yutan(*Q[1:5])]); F.append(np.c_[Q[0][f[:,0].astype(int)]+z+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); q=np.argsort(B,kind='stable'); q=q[us[q]>al[q]]
    I=tara27(t,o.astype(float),Y[q],B[q],D[q],al[q],us[q],F[q,4].astype(np.int64),F[q,5].astype(np.int64),_yapilar(t,h,l,c)[0][0].astype(np.int64))
    t5,o5,h5,l5,c5=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; r=np.random.default_rng(sum(map(ord,s))); en={}; out=[]
    for x in I:
        k=(int(x[0]),int(x[1]))
        if k not in en or x[1]*x[2]>x[1]*en[k][2]: en[k]=x
    for (i,y),x in sorted(en.items()):
        if not b0<=t[i]<b1: continue
        e,rs=x[2],x[3]; j=dol(t5,h5,l5,np.searchsorted(t5,t[i]),e,rs,y,t[i]+4*SA,.0005,True)
        if j<0: continue
        w=[]; jk=j+int(r.integers(288,2016))
        for hd in x[6:9]/rs:
            for qj,p in((j,e),(jk,o5[jk] if jk<len(t5) else np.nan)):
                if not np.isfinite(hd) or qj>=len(t5): w+=[np.nan,0]; continue
                R,b=cik(t5,h5,l5,c5,qj,p,rs,y,float(hd),20,0,.0015); w+=[R-(g.FONLAMA*(b-t5[qj])/G/rs if y>0 else 0),b]
        out.append((s,int(t5[j]),y,e,rs,x[4]/SA,int(x[5]),*x[6:9]/rs,*w))
    return out
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin27,P,chunksize=2) for w in z],columns=['coin','T','yon','e','rs','dl','N','h0','h1','h2','R0','B0','K0','_0','R1','B1','K1','_1','R2','B2','K2','_2']).to_pickle('/tmp/sv/f27.pkl')
    d=pd.read_pickle('/tmp/sv/f27.pkl'); d=d[d.coin.isin(g.liste())]; d['dn']=np.where(d['T']<ms('2022-01-01'),'20-21',np.where(d['T']<ms('2024-01-01'),'22-23','24-26'))
    for n_,m in(('hepsi',d.N>0),('3+ dilim üst üste',d.N>=3)):
        for k,ad in enumerate(AD27):
            o=[]
            for dn,v in d[m].groupby('dn'):
                v=v[v[f'R{k}'].notna()]; R=v[f'R{k}']; f=(R-R.mean()).groupby(v['T']//(7*G)).sum(); o.append(f"{dn} n{len(v)} %{100*(R>0).mean():.0f} {R.mean():+.3f}R (t{R.sum()/np.sqrt((f**2).sum()):+.1f}) masraf {(.0015/v.rs).mean():.2f} rast {v[f'K{k}'].mean():+.3f}")
            print(n_,'| çıkış',ad,'|',' | '.join(o))
