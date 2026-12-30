"""19. tur: python kume19.py [sinav N cikis] (ARASTIRMA_70_40.md)"""
import sys; from pathlib import Path; from multiprocessing import Pool
SV=sys.argv[1:]; sys.argv=['x','','v']; from spot_vadeli import g
import numpy as np, pandas as pd; from numba import njit; from eskiform15 import cikis, dolum
SA=3_600_000; G=24*SA; DL=[2*SA,4*SA,6*SA,8*SA,12*SA,G]; ms=lambda s:pd.Timestamp(s).value//10**6
@njit(cache=True)
def ilk(t,h,l,c,T,y,a,u,son):
    """(kutunun yönü, bilindiği an, ilk değen mum). y=0 doji: yön ilk kapanış kırılımı"""
    n=len(T); Y=np.zeros(n,np.int64); B=T.copy(); D=np.full(n,len(t))
    for k in range(n):
        i=np.searchsorted(t,T[k]); q=y[k]
        while q==0 and i<len(t) and t[i]<T[k]+son:
            if c[i]>u[k]: q=1
            elif c[i]<a[k]: q=-1
            i+=1
        Y[k]=q; B[k]=t[i-1]+900000 if y[k]==0 and i else T[k]
        if q==0: continue
        while i<len(t) and not((l[i]<=u[k]) if q>0 else (h[i]>=a[k])): i+=1
        D[k]=i
    return Y,B,D
def girisler(t,o,Y,B,D,a,u,dl):
    """[(mum, yön, giriş, stop, hedefR, N)]; aynı mumda en yakın kutu"""
    out={}; n=len(t)
    for k in np.flatnonzero((Y!=0)&(D<n)):
        i=D[k]; y=Y[k]
        if t[i]-B[k]>60*G: continue
        T=t[i]; taz=(B<=T)&(D>=i)&(T-B<=60*G); q=taz&(Y==y)&(a<=u[k])&(u>=a[k]); N=len(set(dl[q]))
        if N<3: continue
        e=u[k] if y>0 else a[k]; s=a[q].min()*.999 if y>0 else u[q].max()*1.001; r=y*(e-s)
        if not .005<=r/e<=.12 or y*(o[i]-s)<=0: continue
        p=taz&(Y==-y)&(D>i)&((a>e) if y>0 else (u<e)); hd=(a[p].min()-e)/r if y>0 and p.any() else (e-u[p].max())/r if p.any() else 8.
        z=out.get((i,y))
        if z is None or y*(e-z[2])>0: out[(i,y)]=(i,y,e,r/e,min(hd,8.),N)
    return [out[x] for x in sorted(out)]
def coin(a):
    s,yer,b0,b1=a; X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    if len(t)<90*96: return []
    for m in DL:
        A=g.topla(t,o,h,l,c,v,m); f=np.vstack([g.formlar(*A[1:5]),g.yutan(*A[1:5])]); F.append(np.c_[A[0][f[:,0].astype(int)]+m,f[:,2:5],np.full(len(f),m)])
    F=np.vstack(F); F=F[np.argsort(F[:,0],kind='stable')]; T,y,al,us,dl=F[:,0].astype(np.int64),F[:,1].astype(np.int64),F[:,2].copy(),F[:,3].copy(),F[:,4]; Y,B,D=ilk(t,h,l,c,T,y,al,us,60*G)
    Z=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; t5,o5,h5,l5,c5=Z; r=np.random.default_rng(sum(map(ord,s))); out=[]
    for i,y,e,rs,hd,N in girisler(t,o,Y,B,D,al,us,dl):
        if not b0<=t[i]<b1: continue
        j=dolum(t5,h5,l5,np.searchsorted(t5,t[i]),e,rs,y,t[i]+4*SA)
        if j<0: continue
        jk=j+int(r.integers(288,2016)); w=[]
        for tp in(hd,.5):
            for q,p,f in((j,e,True),(jk,o5[jk] if jk<len(t5) else 0,False)):
                if q>=len(t5): w+=[np.nan,0]; continue
                R,b=cikis(t5,h5,l5,c5,q,p,rs,y,float(tp),14,f); w+=[R-(g.FONLAMA*(b-t5[q])/G/rs if y>0 else 0),b]
        out.append((s,int(t5[j]),y,e,rs,hd,N,*w))
    return out
def sec(x,b,yer=20):
    ac={}; al=[]
    for i,s,T,z in zip(x.index,x.coin,x['T'],x[b]):
        ac={k:v for k,v in ac.items() if v>T}
        if s not in ac and len(ac)<yer: ac[s]=z; al.append(i)
    return x.loc[al]
def main():
    P=[(p.stem,'/tmp/sv/v',ms('2024-01-01'),ms('2026-12-01')) for p in sorted(Path('/tmp/sv/v').glob('*.parquet'))] if SV else [(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2024-01-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
    with Pool(4) as q: d=pd.DataFrame([w for z in q.imap_unordered(coin,P,chunksize=3) for w in z],columns=['coin','T','yon','giris','risk','hd','N','R0','B0','K0','_','R5','B5','K5','__']).sort_values(['T','N','coin'],ascending=[True,False,True],kind='stable').reset_index(drop=True)
    d.to_pickle('/tmp/sv/f19'+('s' if SV else '')+'.pkl'); d['dn']=np.where(d['T']<ms('2022-01-01'),'20-21',np.where(d['T']<ms('2024-01-01'),'22-23','24-26')); AY={'20-21':24,'22-23':24,'24-26':35}
    for N in(3,4):
        for k,m in(('0',1.5),('5',0.)):
            if SV and (str(N),k)!=(SV[1],SV[2]): continue
            x=d[(d.N>=N)&(d.hd>=m)&d['R'+k].notna()]; q=sec(x,'B'+k); R=q['R'+k]; s=f"N{N} {'karşı kutu' if k=='0' else '0,5R':10s}"
            for dn,z in q.groupby('dn'): rr=z['R'+k]; kk=z['K'+k].dropna(); s+=f" | {dn} {len(z)/AY[dn]:.0f}/ay %{100*(rr>0).mean():.1f} {rr.mean():+.3f} (rast %{100*(kk>0).mean():.1f} {kk.mean():+.3f}) {rr.sum()/AY[dn]:+.1f}R/ay L{rr[z.yon>0].sum()/AY[dn]:+.1f} S{rr[z.yon<0].sum()/AY[dn]:+.1f}"
            w=(R-R.mean()).groupby(q['T']//(7*G)).sum(); print(s,f'| t{R.sum()/np.sqrt((w**2).sum()):+.2f} ort hedef {q.hd.median():.1f}R risk %{100*q.risk.median():.1f}')
if __name__=='__main__': main()
