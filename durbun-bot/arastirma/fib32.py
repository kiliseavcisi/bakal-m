"""32. tur: paylaşılan işlemlerde rastgeleden ayrılan izler (4s kutu, üst üste dilim, stop büyük kutunun arkasında, dönüşte karşı tarafın baskısı) bütün coinlerde; çıkış karşı kutuda. python fib32.py [kur] (ARASTIRMA_70_40.md)"""
from fib29 import *; from neden25 import bot_cikis,DLM,DLA
from kume_olcum import ilk
CK=('karşı kutu ≥15dk','karşı kutu ≥1s','bacak ucu')
@njit(cache=True)
def kirik(t,c,Y,B,a,u):
    """yakın kenardan girip uzak kenarın ötesinde kapanan ilk mumun kapanış anı"""
    K=np.full(len(B),1<<62)
    for k in range(len(B)):
        if Y[k]==0: continue
        i=np.searchsorted(t,B[k])
        while i<len(t) and not((c[i]<a[k]) if Y[k]>0 else (c[i]>u[k])): i+=1
        if i<len(t): K[k]=t[i]+900000
    return K
@njit(cache=True)
def izler(T,y,e,rs,t,Y,B,Dt,KR,a,u,dl,ad):
    """her kurulum: üst üste dilim sayısı, 4s kutu, 4s engulf, stopun hemen önünde 2-6s kutu dibi, karşı kutular (iki küme, en yakın 12)"""
    n=len(T); F=np.zeros((n,4)); YK=np.full((n,2,12),np.nan); UZ=np.full((n,2,12),np.nan)
    for k in range(n):
        x0,x1=np.searchsorted(B,T[k]-60*86400000),np.searchsorted(B,T[k]+1); r=rs[k]*e[k]; s=e[k]-y[k]*r; m=0
        for q in range(x0,x1):
            if Y[q]==0 or KR[q]<=T[k] or dl[q]<3600000 and T[k]-B[q]>10*86400000: continue
            if Y[q]==y[k]:
                if a[q]<=e[k]*1.001 and u[q]>=e[k]*.999:
                    for w in range(15):
                        if DLA[w]==dl[q]: m|=1<<w
                    if dl[q]==4*3600000: F[k,1]=1; F[k,2]=max(F[k,2],1. if ad[q]==3 else 0.)
                uc=a[q] if y[k]>0 else u[q]; z=y[k]*(uc-s)
                if 2*3600000<=dl[q]<=6*3600000 and -.0005*e[k]<=z<=.25*r: F[k,3]=1
            elif Dt[q]>=T[k]:
                yk=a[q] if y[k]>0 else u[q]; uz=u[q] if y[k]>0 else a[q]; z=y[k]*(yk-e[k])
                if z<.0045*e[k]: continue
                for h in range(2):
                    if h==1 and dl[q]<3600000: continue
                    p=0
                    while p<12 and YK[k,h,p]==YK[k,h,p] and y[k]*(YK[k,h,p]-yk)<=0: p+=1
                    if p<12:
                        for w in range(11,p,-1): YK[k,h,w]=YK[k,h,w-1]; UZ[k,h,w]=UZ[k,h,w-1]
                        YK[k,h,p]=yk; UZ[k,h,p]=uz
        for w in range(15): F[k,0]+=m>>w&1
    return F,YK,UZ
@njit(cache=True)
def cikislar(t,h,l,c,ix,e,rs,y,YK,UZ):
    R=np.full((len(ix),2),np.nan); S=np.zeros((len(ix),2),np.int64)
    for k in range(len(ix)):
        for q in range(2):
            n=0
            while n<12 and YK[k,q,n]==YK[k,q,n]: n+=1
            if n: R[k,q],S[k,q]=bot_cikis(t,h,l,c,ix[k],e[k],rs[k],y[k],YK[k,q,:n],UZ[k,q,:n])
    return R,S
def isle32(A):
    s,yer,v=A; X=g.oku(s,Path(yer)); t,o,h,l,c,vv=X[:6]; F=[]
    for m,kay in DLM:
        Q=(t,o,h,l,c,vv) if m==15*DK else g.topla(t-kay,o,h,l,c,vv,m); z=kay if m!=15*DK else 0
        if len(Q[0])<6: continue
        f=np.vstack([g.formlar(*Q[1:5]),g.yutan(*Q[1:5])]); F.append(np.c_[Q[0][f[:,0].astype(int)]+z+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); q=np.argsort(B,kind='stable'); q=q[us[q]>al[q]]; Y,B,D,al,us,dl,ad=Y[q],B[q],D[q],al[q],us[q],F[q,4].astype(np.int64),F[q,5].astype(np.int64)
    KR=kirik(t,c.astype(float),Y,B,al,us); Dt=np.r_[t,1<<62][np.minimum(D,len(t))]; T,y=v['T'].to_numpy(np.int64),v.yon.to_numpy(np.int64); e,rs=v.e.to_numpy(float),v.rs.to_numpy(float)
    Z,YK,UZ=izler(T,y,e,rs,t,Y,B,Dt,KR,al,us,dl,ad)
    d5=pd.read_parquet(Path(yer)/f'5m/{s}.parquet',columns=list('tohlcvb')); t5=d5.t.to_numpy(np.int64); h5,l5,c5,o5,v5,b5=[d5[k].to_numpy(float) for k in 'hlcovb']; ix=np.searchsorted(t5,T); R,S=cikislar(t5,h5,l5,c5,ix,e,rs,y,YK,UZ)
    r=np.random.default_rng(sum(map(ord,s))); jk=np.clip(ix+r.integers(-2016,2016,len(ix)),0,len(t5)-1); p=o5[jk]; w=(p/e)[:,None,None]; K,_=cikislar(t5,h5,l5,c5,jk,p,rs,y,YK*w,UZ*w); K[jk>=len(t5)-5]=np.nan
    fon=np.where((y>0)[:,None],g.FONLAMA*np.maximum(S-T[:,None],0)/G,0)/rs[:,None]; mas=(.0015/rs)[:,None]; V=np.r_[0,np.cumsum(v5)]; Bc=np.r_[0,np.cumsum(b5)]; P=lambda i,j:(Bc[j]-Bc[i])/np.maximum(V[j]-V[i],1e-12); son=y*(P(np.maximum(ix-12,0),ix)-P(np.maximum(ix-2016,0),ix))
    return v[['coin','T','yon','e','rs','tf','boy','H4','y15','c15','R2','K2']].assign(N=Z[:,0],k4=Z[:,1],e4=Z[:,2],sk=Z[:,3],son=son,hd0=y*(YK[:,0,0]/e-1)/rs,hd1=y*(YK[:,1,0]/e-1)/rs,A=R[:,0]-mas[:,0]-fon[:,0],B=R[:,1]-mas[:,0]-fon[:,1],KA=K[:,0]-mas[:,0],KB=K[:,1]-mas[:,0],bA=S[:,0],bB=S[:,1])
if __name__=='__main__':
    if KUR:
        d=pd.read_pickle('/tmp/sv/f29.pkl'); d=d[(d.y15==1)&(d.rs>=.005)]; J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isle32,J,chunksize=2)).to_pickle('/tmp/sv/f32.pkl')
    d=pd.read_pickle('/tmp/sv/f32.pkl'); e=d[d['T']<O24]; print('kurulum',len(d),'karşı kutu yok %',round(100*d.A.isna().mean(),1)); S=[]
    IZ={'N≥5':e.N>=5,'N≥6':e.N>=6,'4s kutu':e.k4>0,'4s engulf':e.e4>0,'stop 2-6s kutu arkasında':e.sk>0,'karşı taraf baskın':e.son<0,'dip hacmi ≥2,5':e.H4>=2.5}
    KR={'yalın':e.e>0,**IZ,'N≥6 + 4s engulf':IZ['N≥6']&IZ['4s engulf'],'N≥5 + 4s kutu + stop kutu arkasında':IZ['N≥5']&IZ['4s kutu']&IZ['stop 2-6s kutu arkasında'],'4s engulf + stop kutu arkasında':IZ['4s engulf']&IZ['stop 2-6s kutu arkasında'],'hacimsiz bütün izler':IZ['N≥5']&IZ['4s engulf']&IZ['stop 2-6s kutu arkasında']&IZ['karşı taraf baskın'],'N≥5 + 4s kutu + dip hacmi':IZ['N≥5']&IZ['4s kutu']&IZ['dip hacmi ≥2,5'],'bütün izler + dip hacmi':IZ['N≥5']&IZ['4s kutu']&IZ['stop 2-6s kutu arkasında']&IZ['karşı taraf baskın']&IZ['dip hacmi ≥2,5']}
    for ad,m in KR.items():
        for yn,my in(('ikisi',e.e>0),('long',e.yon>0),('short',e.yon<0)):
            x=e[m&my]
            for r,k,ck in(('A','KA',CK[0]),('B','KB',CK[1]),('R2','K2',CK[2])):
                w=x[x[r].notna()]
                if len(w)>=30: S.append((ad,yn,ck,len(w)/48,100*(w[r]>0).mean(),w[r][w['T']<O22].mean(),w[r][w['T']>=O22].mean(),w[k].mean(),w[r].mean(),tt(w,r),(w[r]+.0015/w.rs).mean()))
    S=pd.DataFrame(S,columns='kural yon cikis ay isabet r2021 r2223 rast ort t masrafsız'.split()); ok=S[(S.r2021>0)&(S.r2223>0)&(S.t>=2)&(S.ay>=5)]; print('deneme',len(S),'geçen',len(ok)); print(ok.round(3).to_string()); print(S[S.ay>=5].sort_values('ort',ascending=False).head(12).round(3).to_string()); print(S[S.yon=='ikisi'].round(3).to_string())
