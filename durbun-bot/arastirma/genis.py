import sys; sys.path.insert(0,'/home/user/bakal-m/durbun-bot')
import os; os.environ['GECMIS_VERI']='/tmp/veri'
import gecmis_test as g,pandas as pd,numpy as np
from numba import njit
from multiprocessing import Pool
K=[(s,t) for s in(.06,.08,.12,.16) for t in(.4,.5,.6)]; KA=np.array(K)
@njit
def yur(t,o,h,l,c,TT,Y,K,mas,fon,G):
    n=len(TT); R=np.full((n,len(K)),np.nan); B=np.zeros((n,len(K)),np.int64)
    for a in range(n):
        T,y=TT[a],Y[a]; i0=np.searchsorted(t,T)
        if i0>=len(t) or t[i0]-T>3600000: continue
        e=o[i0]
        for k in range(len(K)):
            p,hd=K[k]
            for i in range(i0,len(t)):
                ko=l[i] if y>0 else h[i]; iy=h[i] if y>0 else l[i]; m=(mas+(fon*(t[i]+900000-T)/G if y>0 else 0.))/p
                if y*(ko-e)/e<=-p: x=-1.
                elif y*(iy-e)/e>=hd*p: x=hd
                elif t[i]+900000>=T+14*G: x=y*(c[i]-e)/e/p
                else: continue
                R[a,k]=x-m; B[a,k]=t[i]+900000; break
    return R,B
@njit
def tek(co,T,B,n):
    bos=np.zeros(n,np.int64); out=np.zeros(len(T),np.bool_)
    for i in range(len(T)):
        if B[i]>0 and T[i]>=bos[co[i]]: out[i]=True; bos[co[i]]=B[i]
    return out
def bir(a):
    s,i,T,y=a; return i,*yur(*g.oku(s)[:5],T,y,KA,g.MASRAF,g.FONLAMA,g.GUN)
def oz(x,m,ay):
    q=x[m]; r=q.R; 
    if len(q)<30: return 'az'
    s=(r-r.mean()).groupby(q['T']//(7*g.GUN)).sum(); e=np.r_[0,q.sort_values('b').R.cumsum()]
    A,Z=np.sort(q['T'].to_numpy()),np.sort(q.b.to_numpy()); ac=np.arange(1,len(A)+1)-np.searchsorted(Z,A,'right')
    return f"ayda {len(q)/ay:4.0f} %{100*(r>0).mean():.1f} {r.mean():+.3f}R ayda {r.sum()/ay:+5.1f}R t{r.sum()/np.sqrt((s**2).sum()):+.1f} düşüş {(np.maximum.accumulate(e)-e).max():.0f}R en çok açık {ac.max()}"
if __name__=='__main__':
    d=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); d=d[d.e200>0]
    d=d.sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T','yon']).reset_index(drop=True)
    J=[(s,v.index.to_numpy(),v['T'].to_numpy(np.int64),v.yon.to_numpy(np.int64)) for s,v in d.groupby('coin')]
    R=np.full((len(d),len(K)),np.nan); B=np.zeros((len(d),len(K)),np.int64)
    with Pool(4) as p:
        for i,r,b in p.imap_unordered(bir,J): R[i]=r; B[i]=b
    G={"btc":d.btc4>0,"genişlik":d.gen>=.6,"yürüyor":d.e50>=.04,"kaçmış":d.ed<=.20,"ısı":d.isi<.22}
    al=lambda c: np.logical_and.reduce([np.ones(len(d),bool),*(v for k,v in G.items() if k not in c)])
    ge=(d.kurgu=='genis').to_numpy()
    W={'geniş yolu, bütün şartlar':ge&al(()),'BÜTÜN girişler, bütün şartlar':al(()),**{f'bütün girişler, {k} şartı yok':al((k,)) for k in G},'bütün girişler, yalnız trend':al(tuple(G)),'küçük periyot hariç, bütün şartlar':al(())&~d.tf.isin(['5m','10m','15m','20m','30m']).to_numpy()}
    co=d.coin.astype('category').cat.codes.to_numpy(); C=[]
    for ad,m in W.items():
        for k in range(len(K)):
            x=pd.DataFrame({'T':d['T'][m],'b':B[m,k],'R':R[m,k],'co':co[m]}); x=x[tek(x.co.to_numpy(),x['T'].to_numpy(),x.b.to_numpy(),300)]
            e=x['T']<g.BOL; C.append((ad,K[k],(x.R[e]>0).mean(),x.R[e].sum()/47,oz(x,e,47),oz(x,~e,35),(x.R[~e]>0).mean(),x.R[~e].sum()/35))
    for ad,k,w,a,s1,s2,_,_ in C:
        if k[0]==.12 and k[1]==.5: print(f"{ad:38s}{k} 20-23 {s1} || 24-26 {s2}")
    print('\n20-23 de %70+ olanlardan ayda en çok R (seçim yalnız 20-23 ile):')
    for c in sorted([c for c in C if c[2]>=.70],key=lambda c:-c[3])[:10]: print(f"{c[0]:38s}{c[1]} 20-23 {c[4]} || 24-26 {c[5]}")
    iyi=[c for c in C if c[6]>=.7]; print('\nİki dönemde %70+ :',sum(c[2]>=.7 for c in iyi),'/',len(C),' 24-26 en yüksek aylık R (%70+):',max(c[7] for c in iyi) if iyi else None)
