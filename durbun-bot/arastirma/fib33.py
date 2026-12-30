"""33. tur: stop olacak 0,618 kurulumlarını girişten önce elemek; +0,5R limit çıkış. python fib33.py [kur|test] (ARASTIRMA_70_40.md)"""
import sys; TEST='test' in sys.argv
from fib29 import *
from itertools import combinations
OL=['N','k4','e4','sk','H4','son','rs','rsv','oyn','trend','btr','c24','b24','boy','yas','sure','saat']; ASMA,MH,MS=.0005,.0005,.0012
@njit(cache=True)
def yarim(t,h,l,c,j,e,rs,y,asma,gun=20):
    """(net olmayan R, bitiş anı): dolum mumunda yalnız stop; aynı mumda önce stop; hedef ancak aşılınca dolar"""
    s=e*(1-y*rs); hd=e*(1+y*.5*rs); hd*=1+y*asma
    for i in range(j,len(t)):
        if (l[i]<=s) if y>0 else (h[i]>=s): return -1.,t[i]+300000
        if i>j and ((h[i]>=hd) if y>0 else (l[i]<=hd)): return .5,t[i]+300000
        if t[i]-t[j]>=gun*86400000: return y*(c[i]/e-1)/rs,t[i]+300000
    return np.nan,0
def net(R,b,t0,rs,y): return R-(MH if R==.5 else MS)/rs-(g.FONLAMA*(b-t0)/G/rs if y>0 else 0)
def onceki(t,h,l,c,T):
    """dolum mumundan önceki kapanmış mumlardan: 24s ortalama 5dk mum boyu, 24s gidiş"""
    i=np.searchsorted(t,T); C=np.r_[0,np.cumsum((h-l)/c)]; ok=i>=289; k=np.where(ok,i,289); return np.where(ok,(C[k]-C[k-288])/288,np.nan),np.where(ok,c[k-1]/c[k-289]-1,np.nan)
def ema4(t,c):
    k=t//(4*SA); j=np.flatnonzero(np.r_[k[1:]!=k[:-1],False]); return (k[j]+1)*4*SA,c[j],pd.Series(c[j]).ewm(span=200,adjust=False).mean().to_numpy()
def isle33(A):
    s,yer,v=A; t,o,h,l,c=[x.astype(float) if q else x for q,x in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; r=np.random.default_rng(sum(map(ord,s))); T=v['T'].to_numpy(np.int64); y=v.yon.to_numpy(); rs=v.rs.to_numpy(); e=v.e.to_numpy(); I=np.searchsorted(t,T); O=np.full((len(v),2),np.nan)
    for k in range(len(v)):
        for q,(j,p) in enumerate(((I[k],e[k]),(I[k]+int(r.integers(-2016,2016)),np.nan))):
            if not 0<j<len(t): continue
            if q: p=o[j]
            R,b=yarim(t,h,l,c,j,p,rs[k],y[k],ASMA)
            if np.isfinite(R): O[k,q]=net(R,b,t[j],rs[k],y[k])
    oy,c24=onceki(t,h,l,c,T); b=g.oku('BTCUSDT',Path(yer)/'5m'); bt,bc=b[0],b[4].astype(float); _,b24=onceki(bt,b[2].astype(float),b[3].astype(float),bc,T); za,ck,em=ema4(bt,bc); q=np.searchsorted(za,T,'right')-1
    return v.assign(Y=O[:,0],KY=O[:,1],oyn=oy,rsv=rs/oy,c24=y*c24,b24=y*b24,btr=np.where(q>=200,(y*(ck[q]-em[q])>0)*1.,np.nan),saat=(T//SA)%24*1.)
def test():
    t=np.arange(4)*300000; f=np.full; D=lambda *m: [np.array(x,float) for x in zip(*m)]
    h,l,c=D((101,99,100),(105.01,99,100),(100,89,90),(100,99,100)); assert yarim(t,h,l,c,0,100.,.1,1,ASMA)[0]==-1            # hedefe değdi, aşmadı → dolmadı
    h,l,c=D((106,99,100),(106,89,100),(100,99,100),(100,99,100)); assert yarim(t,h,l,c,0,100.,.1,1,ASMA)[0]==-1               # dolum mumu ve aynı mum
    h,l,c=D((101,99,100),(105.1,99,100),(100,99,100),(100,99,100)); assert yarim(t,h,l,c,0,100.,.1,1,ASMA)[0]==.5
    r=np.random.default_rng(1); c=100+r.normal(0,1,600).cumsum()*.1; t=np.arange(600)*300000; a=onceki(t,c+1,c-1,c,np.array([t[400]])); d=c.copy(); d[400:]=1; b=onceki(t,d+1,d-1,d,np.array([t[400]])); assert a[0]==b[0] and a[1]==b[1]; print('test tamam')
def ozet33(ad,v,tum):
    st,kz=(tum.Y<0).sum(),(tum.Y>0).sum(); ay=max(1,(v['T'].max()-v['T'].min())/(30.4*G)) if len(v) else 1
    return f"{ad}: n {len(v)} ayda {len(v)/ay:.0f} isabet %{100*(v.Y>0).mean():.1f} net {v.Y.mean():+.3f} t {tt(v,'Y'):+.1f} | rast {v.KY.mean():+.3f} (%{100*(v.KY>0).mean():.1f}) | elenen stop %{100*(1-(v.Y<0).sum()/st):.0f} kaybedilen kazanan %{100*(1-(v.Y>0).sum()/kz):.0f}"
if __name__=='__main__':
    if TEST: test(); sys.exit()
    if KUR:
        a=pd.read_pickle('/tmp/sv/f32.pkl').drop_duplicates(['coin','T','yon','tf']); b=pd.read_pickle('/tmp/sv/f29.pkl')[['coin','T','yon','tf','trend','yas','sure']].drop_duplicates(['coin','T','yon','tf']); d=a.merge(b,on=['coin','T','yon','tf'],how='left'); assert len(d)==len(a)
        J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isle33,J,chunksize=2)).to_pickle('/tmp/sv/f33.pkl')
    d=pd.read_pickle('/tmp/sv/f33.pkl'); print('eksik %',d[OL].isna().mean().mul(100).round(1).to_dict()); d=d.dropna(subset=OL+['Y','KY']); A,B=d[d['T']<O22],d[(d['T']>=O22)&(d['T']<O24)]; print(ozet33('2020-21 hepsi',A,A)); print(ozet33('2022-23 hepsi',B,B))
    print('— maliyet: stop en az'); 
    for x in(.01,.015,.02,.03,.05):
        for n,v in(('2020-21',A),('2022-23',B)): print(f'%{100*x:g}',ozet33(n,v[v.rs>=x],v))
    print('— tek tek, net R, beşte birler (2020-21 | 2022-23)')
    for o in OL:
        E=np.unique(A[o].quantile([.2,.4,.6,.8])); f=lambda v:' '.join(f'{x:+.3f}' for x in v.Y.groupby(np.searchsorted(E,v[o],'right')).mean()); print(f'{o:6s}',np.round(E,3),f(A),'|',f(B))
    S=[(o,yn,x) for o in OL for x in np.unique(A[o].quantile([.2,.4,.6,.8])) for yn in(1,-1)]; mk=lambda v,s:(v[s[0]].to_numpy()>=s[2]) if s[1]>0 else (v[s[0]].to_numpy()<s[2])
    M=[mk(A,s) for s in S]; R=A.Y.to_numpy(); y20=(A['T']<ms('2021-01-01')).to_numpy(); say=0
    def puan(m):
        n=m.sum(); a,b=m&y20,m&~y20
        if n<480 or a.sum()<100 or b.sum()<100: return -9
        return min(R[a].mean(),R[b].mean())
    kal=[((i,),puan(m)) for i,m in enumerate(M)]; say+=len(kal)
    for u in(1,2,3):
        if u>1:
            on=[k for k,_ in sorted(kal,key=lambda z:-z[1])[:60]]; ad={tuple(sorted(k+(i,))) for k in on for i in range(len(S)) if S[i][0] not in {S[j][0] for j in k}}; kal=[(k,puan(np.logical_and.reduce([M[i] for i in k]))) for k in ad]; say+=len(kal)
        k,p=max(kal,key=lambda z:z[1]); print(f'\n{u} şart:',[(S[i][0],'≥' if S[i][1]>0 else '<',round(float(S[i][2]),4)) for i in k],f'puan {p:+.3f}')
        for n,v in(('2020-21',A),('2022-23',B)): print(ozet33(n,v[np.logical_and.reduce([mk(v,S[i]) for i in k])],v))
    print('deneme',say)
