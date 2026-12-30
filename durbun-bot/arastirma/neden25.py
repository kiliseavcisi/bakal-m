"""25. tur: kutudan_2 bütün dilimlerde, botun çıkışıyla; kaybın dökümü. python neden25.py [kur] (ARASTIRMA_70_40.md)"""
from model24 import *; from model24 import _yapilar
DK=60_000; DLM=[(15*DK,0),(30*DK,0),(45*DK,0),(SA,0),(2*SA,0),(3*SA,0),(4*SA,0),(6*SA,0),(8*SA,0),(12*SA,0),(G,0),(2*G,0),(3*G,G),(7*G,4*G),(14*G,4*G)]
DLA=np.array([m for m,_ in DLM],np.int64); SLER=np.array(sorted((m for m,_ in DLM if m>=90*DK),reverse=True),np.int64); COLS=['i','y','S','e','rs','kok','nk']+[f'k{i}' for i in range(12)]+[f'z{i}' for i in range(12)]
@njit(cache=True)
def tara(t,o,Y,B,D,a,u,dl,ad,YN,TA,KOK,SL):
    """kutular B'ye göre sıralı. Satır: mum, yön, ölçek, giriş, stop oranı, kök kutuda mı, karşı kutu sayısı, yakın ve uzak kenarlar"""
    n=len(t); out=[]
    for k in range(len(Y)):
        i=D[k]; y=Y[k]
        if y==0 or i>=n or ad[k]<2 or YN[i]!=y: continue
        T=t[i]
        if T-B[k]>60*86400000 or dl[k]<3600000 and T-B[k]>10*86400000: continue
        x0,x1=np.searchsorted(B,T-60*86400000),np.searchsorted(B,T+1)
        for S in SL:
            if dl[k]>S or 6*dl[k]<S: continue
            lo,hi=np.inf,-np.inf; en=1<<62; bu=ku=False; mask=0; tam=0
            for q in range(x0,x1):
                if Y[q]!=y or D[q]<i or ad[q]<2 or dl[q]>S or 6*dl[q]<S or a[q]>u[k] or u[q]<a[k] or dl[q]<3600000 and T-B[q]>10*86400000: continue
                lo=min(lo,a[q]); hi=max(hi,u[q]); en=min(en,B[q]-dl[q])
                if tam: continue
                bu|=3*dl[q]>=2*S and ad[q]==3; ku|=3*dl[q]<=S and ad[q]!=3
                for w in range(15):
                    if DLA[w]==dl[q]: mask|=1<<w
                if bu and ku:
                    m=0; son=0.
                    for w in range(15):
                        if mask>>w&1 and DLA[w]>=1.3*son: m+=1; son=DLA[w]
                    if m>=4: tam=B[q]
            if not tam or TA[i]<en: continue
            P=max(TA[i],tam,B[k]); e=u[k] if y>0 else a[k]; s=lo*.999 if y>0 else hi*1.001; r=y*(e-s)
            if not .005<=r/e<=.12 or y*(o[i]-e)<=0: continue
            yk=[]; uz=[]
            for q in range(x0,x1):
                if Y[q]==-y and D[q]>i and B[q]<=P and 6*dl[q]>=S and not(dl[q]<3600000 and T-B[q]>10*86400000):
                    z=a[q]-e if y>0 else e-u[q]
                    if z>=.0045*e: yk.append(z); uz.append(float(q))
            if not yk: continue
            v=np.zeros(33); v[31]=en; v[32]=P; ix=np.argsort(np.array(yk))[:12]; v[0]=i; v[1]=y; v[2]=S; v[3]=e; v[4]=r/e; v[5]=1. if y*(KOK[i]-s)>=0 and y*(e-KOK[i])>=0 else 0.; v[6]=len(ix)
            for m,g_ in enumerate(ix): q=int(uz[g_]); v[7+m]=a[q] if y>0 else u[q]; v[19+m]=u[q] if y>0 else a[q]
            out.append(v); break
    return out
@njit(cache=True)
def ayrilis(t,o,h,l,c,v,b,en,P,y):
    """kutudan ayrılış: [en, P] içinde yöndeki en güçlü 1s mum: gövde/ATR(14), hacim/önceki 30 günün ortancası, yöndeki tarafın payı, mumun açılışı"""
    i=np.searchsorted(t,en); eb=-9.; ix=-1
    while i<len(t) and t[i]+3600000<=P:
        if i>=15:
            A=0.
            for k in range(i-14,i): A+=max(h[k],c[k-1])-min(l[k],c[k-1])
            f=y*(c[i]-o[i])/(A/14) if A>0 else -9.
            if f>eb: eb,ix=f,i
        i+=1
    if ix<720 or v[ix]<=0: return eb if ix>=0 else np.nan,np.nan,np.nan,0
    m=np.median(v[ix-720:ix]); pay=b[ix]/v[ix]
    return eb,v[ix]/m if m>0 else np.nan,pay if y>0 else 1-pay,t[ix]
@njit(cache=True)
def bot_cikis(t,h,l,c,j,e,rs,y,yk,uz,gun=30):
    """M9-M12: yarısı ilk kutuda, stop girişe, kırılan kutunun arkasına"""
    st=e*(1-y*rs); R=0.; kal=1.; T=t[j]+gun*86400000; j0=j
    while j<len(t) and t[j]<T:
        if (l[j]<=st) if y>0 else (h[j]>=st): return R+kal*y*(st/e-1)/rs,t[j]+300000
        if j>j0 and kal==1. and ((h[j]>=yk[0]) if y>0 else (l[j]<=yk[0])): R=.5*y*(yk[0]/e-1)/rs; kal=.5; st=max(st,e) if y>0 else min(st,e)
        if (t[j]+300000)%900000==0:
            for q in range(len(yk)):
                z=yk[q]*(1-y*.001)
                if y*(c[j]-uz[q])>0 and y*(z-st)>0: st=z
        j+=1
    if j>=len(t): return np.nan,t[-1]+300000
    return R+kal*y*(c[j-1]/e-1)/rs,t[j-1]+300000
@njit(cache=True)
def sonrasi(t,h,l,j,e,rs,y,hd,gun=14):
    """(stop oldu mu, stoptan önce en iyi R, 2R tersi görmeden hedefe vardı mı, 14 günde hedefe vardı mı, 2R tersi gördü mü)"""
    T=t[j]+gun*86400000; stop=False; iyi=0.; iki=False; h2=False; hh=False; j0=j
    while j<len(t) and t[j]<T:
        kt=y*((l[j] if y>0 else h[j])/e-1)/rs; f=y*((h[j] if y>0 else l[j])/e-1)/rs
        if kt<=-1: stop=True
        if kt<=-2: iki=True
        if j>j0:
            if not stop: iyi=max(iyi,f)
            if f>=hd:
                hh=True; h2=not iki; break
        j+=1
    return stop,iyi,h2,hh,iki
def coin25(A):
    s,yer,b0,b1=A; X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    if len(t)<90*96: return []
    for m,kay in DLM:
        A=(t,o,h,l,c,v) if m==15*DK else g.topla(t-kay,o,h,l,c,v,m); z=kay if m!=15*DK else 0
        if len(A[0])<6: continue
        f=np.vstack([g.formlar(*A[1:5]),g.yutan(*A[1:5])]); F.append(np.c_[A[0][f[:,0].astype(int)]+z+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); q=np.argsort(B,kind='stable'); q=q[us[q]>al[q]]
    W=_yapilar(t,h,l,c)[0]; KK=np.r_[np.nan,kokler(*[x.astype(float) for x in(h,l,c)],9)[:-1]]
    I=tara(t,o.astype(float),Y[q],B[q],D[q],al[q],us[q],F[q,4].astype(np.int64),F[q,5].astype(np.int64),W[0].astype(np.int64),W[1].astype(np.int64),KK,SLER)
    zt,zo,zh,zl,zc,zv=g.topla(t,o,h,l,c,v,SA); b_=pd.read_parquet(Path(yer)/f'{s}.parquet',columns=['t','b']); b_=b_.groupby(b_.t//SA*SA).b.sum().reindex(zt).to_numpy(float); assert np.nanmax(b_/np.maximum(zv,1e-9))<=1.001,s
    t5,o5,h5,l5,c5=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; r=np.random.default_rng(sum(map(ord,s))); en={}; out=[]
    for x in I:
        k=(int(x[0]),int(x[1]))
        if k not in en or (x[2],x[1]*x[3])>(en[k][2],x[1]*en[k][3]): en[k]=x
    for (i,y),x in sorted(en.items()):
        if not b0<=t[i]<b1: continue
        e,rs,nk=x[3],x[4],int(x[6]); yk,uz=x[7:7+nk].copy(),x[19:19+nk].copy(); hd=y*(yk[0]/e-1)/rs
        j=dol(t5,h5,l5,np.searchsorted(t5,t[i]),e,rs,y,t[i]+4*SA,.0005,True)
        if j<0: continue
        fon=lambda b,q:g.FONLAMA*(b-t5[q])/G/rs if y>0 else 0
        R,b=bot_cikis(t5,h5,l5,c5,j,e,rs,y,yk,uz); R1,b1_=cik(t5,h5,l5,c5,j,e,rs,y,float(hd),14,0,0.); R2,b2=cik(t5,h5,l5,c5,j,e,rs*2,y,float(hd/2),14,0,0.)
        jk=j+int(r.integers(288,2016)); K=np.nan
        if jk<len(t5): p=o5[jk]; f=p/e; K,bk=bot_cikis(t5,h5,l5,c5,jk,p,rs,y,yk*f,uz*f)
        ay=ayrilis(zt,*[f.astype(float) for f in(zo,zh,zl,zc,zv)],b_,x[31],x[32],y)
        out.append((s,int(t5[j]),y,int(x[2]),e,rs,hd,x[5],R,b,.0015/rs+fon(b,j),R1,R2,K,*sonrasi(t5,h5,l5,j,e,rs,y,float(hd)),*ay[:3],ay[3]<W[1][i]<=ay[3]+SA,int(x[31]),int(x[32])))
    return out
C=['coin','T','yon','S','giris','risk','hd','kok','R','bitis','mas','R1','R2','K','stop','iyi','h2','hh','iki','guc','hac','pay','kirdi','bas','P']
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        if 'dene' in __import__('os').environ: P=P[200:208]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin25,P,chunksize=2) for w in z],columns=C).to_pickle('/tmp/sv/f25.pkl')
    d=pd.read_pickle('/tmp/sv/f25.pkl'); d=d[d.coin.isin(g.liste())&d.R.notna()].reset_index(drop=True); d['net']=d.R-d.mas; d['dn']=np.where(d['T']<ms('2022-01-01'),'20-21',np.where(d['T']<ms('2024-01-01'),'22-23','24-26')); AY={'20-21':24,'22-23':24,'24-26':35}; d['sira']=-d.S
    d['boy']=pd.cut(d.S/SA,[0,4,8,24,1e4],labels=['2-4s','6-8s','12s-1g','2g+'])
    tt=lambda v,k:(lambda f:v[k].sum()/np.sqrt((f**2).sum()) if len(f)>3 else np.nan)((v[k]-v[k].mean()).groupby(v['T']//(7*G)).sum())
    oz1=lambda v:f"n{len(v):6d} kazanan %{100*(v.net>0).mean():.0f} masrafsız {v.R.mean():+.3f} masraf {v.mas.mean():.3f} net {v.net.mean():+.3f} (t{tt(v,'net'):+.1f}) rastgele an {v.K.mean():+.3f} stop %{100*v.risk.median():.1f}"
    def yer_(q): return yer_sec(q,30)
    print('A. BOTUN 30 YERİYLE'); q=yer_(d)
    for n,v in q.groupby('dn'): print(n,oz1(v),f'aylık {v.net.sum()/AY[n]:+.1f}R masrafsız {v.R.sum()/AY[n]:+.1f}R, {len(v)/AY[n]:.0f}/ay')
    print('B. ölçek x dönem (bütün girişler)')
    for (b,n),v in d.groupby(['boy','dn'],observed=True): print(f'{b:7s}',n,oz1(v))
    for (y,n),v in d.groupby(['yon','dn']): print('long ' if y>0 else 'short',n,oz1(v))
    print('C. zarar dökümü (bütün girişler)')
    for b,v in [('hepsi',d),*d.groupby('boy',observed=True)]:
        z=v[v.net<0]; S=z[z.stop]; k={'masraf':(z.R>=0),'dar stop':(z.R<0)&z.h2,'erken: 2R geri gidip hedefe vardı':(z.R<0)&~z.h2&z.hh,'yanlış yön: 2R ters, hedef yok':(z.R<0)&~z.hh&z.iki}
        print(f'{b:7s} zararlı %{100*len(z)/len(v):.0f}',' | '.join(f'{a} %{100*m.mean():.0f} ({z.net[m].sum()/z.net.sum()*100:.0f} zarar payı)' for a,m in k.items()),f"| stopu 2 kat geniş, tek hedef: {((v.R2*1)-v.mas/2).mean():+.3f} (ilk stopla tek hedef {(v.R1-v.mas).mean():+.3f})")
    print('D. ayrılış gücü: eşikler 2020-23, 24-26 denetim')
    X={'gövde≥2 ATR':d.guc>=2,'hacim≥2 kat':d.hac>=2,'alıcı/satıcı payı≥%55':d.pay>=.55,'kırılımı bu mum yaptı':d.kirdi.astype(bool),'gövde≥2 ve hacim≥2':(d.guc>=2)&(d.hac>=2),'ETH gibi: gövde≥2, hacim≥2, pay≥%54, kök':(d.guc>=2)&(d.hac>=2)&(d.pay>=.54)&(d.kok>0),'kök kutuda':d.kok>0}
    for a,m in X.items():
        for y in(1,-1): print(f"{a:42s} {'long ' if y>0 else 'short'}",' | '.join(f"{n} güçlü {u.net.mean():+.3f} (n{len(u)}, rast {u.K.mean():+.3f}) zayıf {w.net.mean():+.3f}" for n in AY for u,w in[(d[m&(d.yon==y)&(d.dn==n)],d[~m&(d.yon==y)&(d.dn==n)])]))
    for a,m in X.items():
        q=yer_(d[m]); print(f'30 yerle {a:42s}',' | '.join(f"{n} {v.net.sum()/AY[n]:+.1f}R/ay %{100*(v.net>0).mean():.0f} t{tt(v,'net'):+.1f}" for n,v in q.groupby('dn')))
    pd.to_pickle(d,'/tmp/sv/f25b.pkl')
