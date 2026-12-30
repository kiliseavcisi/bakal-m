"""19. tur kuralının ölçümdeki tanımı: kume19.py ve tests/test_kume.py kullanır."""
import numpy as np; from numba import njit
G=86_400_000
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
def benzer(dl,ad):
    """21. tur F2: paylaşılan işlemdeki dizilim"""
    SA=3_600_000; return len(set(dl))>=4 and ((dl>=8*SA)&(ad==3)).any() and ((dl<=4*SA)&((ad==2)|(ad==4))).any()
def girisler(t,o,Y,B,D,a,u,dl,ad=None,izin=None,sart=None):
    """[(mum, yön, giriş, stop, hedefR, N)]; aynı mumda en yakın kutu. ad: formasyon no; izin: kümeye girebilenler; sart: kümenin dilim ve formasyonlarına ek koşul"""
    out={}; n=len(t); ok=np.ones(len(Y),bool) if izin is None else np.isin(ad,izin)
    for k in np.flatnonzero((Y!=0)&(D<n)&ok):
        i=D[k]; y=Y[k]
        if t[i]-B[k]>60*G: continue
        T=t[i]; taz=(B<=T)&(D>=i)&(T-B<=60*G); q=taz&ok&(Y==y)&(a<=u[k])&(u>=a[k]); N=len(set(dl[q]))
        if N<3 or (sart is not None and not sart(dl[q],ad[q])): continue
        e=u[k] if y>0 else a[k]; s=a[q].min()*.999 if y>0 else u[q].max()*1.001; r=y*(e-s)
        if not .005<=r/e<=.12 or y*(o[i]-s)<=0: continue
        p=taz&(Y==-y)&(D>i)&((a>e) if y>0 else (u<e)); hd=(a[p].min()-e)/r if y>0 and p.any() else (e-u[p].max())/r if p.any() else 8.
        z=out.get((i,y))
        if z is None or y*(e-z[2])>0: out[(i,y)]=(i,y,e,r/e,min(hd,8.),N)
    return [out[x] for x in sorted(out)]
