"""34. tur: dürbünün yanında engulf / at nalı / doji desteği. python destek34.py [kur|test|denetim] (ARASTIRMA_70_40.md)"""
import sys; TEST='test' in sys.argv; DEN=[x for x in sys.argv if '|' in x]
from fib32 import *
DS=[(m,k) for m,k in DLM if m>=SA]; KOVA=lambda dl: 0 if dl<4*SA else 1 if dl<12*SA else 2
def kutular34(X):
    """bütün kutular: yön, bilindiği an, ilk değme anı, kırılma anı, alt, üst, dilim, formasyon. at nalıyla aynı mumdaki engulf düşer"""
    t,o,h,l,c,vv=X[:6]; F=[]
    for m,kay in DS:
        Q=g.topla(t-kay,o,h,l,c,vv,m)
        if len(Q[0])<6: continue
        n=g.formlar(*Q[1:5]); e=g.yutan(*Q[1:5]); e=e[~((e[:,1]==3)&np.isin(e[:,0],n[n[:,1]==1][:,0]))]; f=np.vstack([n,e]); F.append(np.c_[Q[0][f[:,0].astype(int)]+kay+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); F=F[F[:,0]<=t[-1]+15*DK]; al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,F[:,0].astype(np.int64),F[:,1].astype(np.int64),al,us,60*G); q=np.argsort(B,kind='stable'); q=q[(us[q]>al[q])&(Y[q]!=0)]
    Y,B,D,al,us=Y[q],B[q],D[q],al[q],us[q]; return Y,B,np.r_[t,1<<62][np.minimum(D,len(t))],kirik(t,c.astype(float),Y,B,al,us),al,us,np.array([KOVA(x) for x in F[q,4]],np.int64),F[q,5].astype(np.int64)
@njit(cache=True)
def destek(T,y,lo,hi,once,Y,B,Dt,KR,a,u,kv,ad):
    """bit alanı: formasyon (0 dürbün,1 at nalı,2 doji/doji+engulf,3 engulf) x dilim kovası; sütun 0 kırılmamış, 1 taze (once anından önce değilmemiş)"""
    S=np.zeros((len(T),2),np.int64)
    for k in range(len(T)):
        for q in range(np.searchsorted(B,T[k]-60*86400000),np.searchsorted(B,T[k]+1)):
            if Y[q]!=y[k] or KR[q]<=T[k] or a[q]>hi[k] or u[q]<lo[k]: continue
            f=2 if ad[q]==4 else ad[q]; b=1<<(3*f+kv[q]); S[k,0]|=b
            if Dt[q]>=once[k]: S[k,1]|=b
    return S
def isle34(A):
    s,yer,v,tip=A; X=g.oku(s,Path(yer)); K=kutular34(X); T=v['T'].to_numpy(np.int64); y=v.yon.to_numpy(np.int64)
    if tip=='eski': p,q=v.dip.to_numpy(float),v.giris.to_numpy(float); lo,hi,once=np.minimum(p,q),np.maximum(p,q),T-v.yas.to_numpy(np.int64)
    else: e=v.e.to_numpy(float); lo,hi,once=e*.999,e*1.001,T
    S=destek(T,y,lo,hi,once,*K); return v.assign(d0=S[:,0],d1=S[:,1])
var=lambda x,f,k=None:(x>>(3*f)&(7 if k is None else 1<<k))>0
def gruplar(v,s):
    x=v[s].to_numpy(); kv=('1-3s','4-8s','12s+'); E,N,D=var(x,3),var(x,1),var(x,2); Z={'tek başına':~E&~N&~D,'engulf':E,'at nalı':N,'engulf + at nalı':E&N,'engulf ya da at nalı':E|N,'engulf, at nalı yok':E&~N,'at nalı, engulf yok':N&~E,'doji':D,'yalnız doji':D&~E&~N}
    for k,n in enumerate(kv): Z['engulf '+n]=var(x,3,k); Z['at nalı '+n]=var(x,1,k); Z['doji '+n]=var(x,2,k)
    Z['engulf 4s üstü']=Z['engulf 4-8s']|Z['engulf 12s+']; Z['at nalı 4s üstü']=Z['at nalı 4-8s']|Z['at nalı 12s+']; return Z
def fark(v,m,R):
    """destekli ortalama - desteksiz ortalama, haftalık kümeli t"""
    r=v[R].to_numpy(); a,b=r[m],r[~m]; w=(v['T']//(7*G)).to_numpy(); z=np.where(m,(r-a.mean())/len(a),-(r-b.mean())/len(b)); return a.mean()-b.mean(),(a.mean()-b.mean())/np.sqrt((pd.Series(z).groupby(w).sum()**2).sum())
def test():
    n=96*120; r=np.random.default_rng(3); c=100+r.normal(0,.3,n).cumsum(); o=np.r_[100,c[:-1]]; h,l=np.maximum(o,c)+.1,np.minimum(o,c)-.1; t=np.arange(n)*900000; X=[t,o,h,l,c,np.ones(n)]; K=kutular34(X)
    i=np.arange(5000,8000,7); T=t[i]; y=np.where(i%2,1,-1); e=o[i]; a=destek(T,y,e*.999,e*1.001,T,*K); assert (a[:,0]>0).mean()>.3
    for q in(0,1500,2999//7*7): 
        j=5000+q//7*7; Z=[X[0]]+[x.copy() for x in X[1:]]; [x.__setitem__(slice(j,None),50.) for x in Z[1:5]]; m=i<=j; b=destek(T[m],y[m],e[m]*.999,e[m]*1.001,T[m],*kutular34(Z)); assert (a[m]==b).all(),'geleceğe bakıyor'
    H=[x for x in zip(*K[:2],K[6],K[7])]; Q=g.topla(t,o,h,l,c,X[5],SA); nl=g.formlar(*Q[1:5]); nl=nl[nl[:,1]==1]; e=g.yutan(*Q[1:5]); e=e[e[:,1]==3]; assert len(nl) and np.isin(nl[:,0],e[:,0]).all()   # at nalı her zaman engulf'tur
    s1={(int(Q[0][int(f[0])]+SA)) for f in nl}; m3=[b for (yy,b,k,f) in H if f==3 and k==0]; top=sum(1 for f in e); assert len(m3)<sum(len(g.yutan(*g.topla(t,o,h,l,c,X[5],m)[1:5])) for m in(SA,2*SA,3*SA)); print('test tamam')
if __name__=='__main__':
    if TEST: test(); sys.exit()
    if KUR:
        A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); V=pd.read_pickle('/tmp/sv/v/kurulum.pkl'); D=pd.concat([A[A['T']<O22],V[V['T']>=O22]],ignore_index=True); D=g.sart(D); D=D[D.R.notna()]; f=pd.read_pickle('/tmp/sv/f33.pkl')
        for tip,d in(('eski',D),('fib',f)):
            J=[(s,yer,v,tip) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
            with Pool(4) as q: pd.concat(q.map(isle34,J,chunksize=2)).to_pickle(f'/tmp/sv/d34_{tip}.pkl')
    P=(('20-21',0,O22,24),('22-23',O22,O24,24)); D=pd.read_pickle('/tmp/sv/d34_eski.pkl'); f=pd.read_pickle('/tmp/sv/d34_fib.pkl'); say=0; GEC=[]
    f=f[f.d0.map(lambda x:x&7)>0]
    for ad,v,R in(('eski model, sinyal dürbün',D[D.ad==0],'R'),('0,618 + dürbün, karşı kutu',f[f.A.notna()],'A'),('0,618 + dürbün + hacim ≥2,5, karşı kutu',f[f.A.notna()&(f.H4>=2.5)],'A'),('0,618 + dürbün, 0,5R limit',f[f.Y.notna()],'Y')):
        e=v[v['T']<O24].reset_index(drop=True)
        print(f'\n== {ad}: '+' | '.join(f"{n} n{len(w)} %{100*(w[R]>0).mean():.1f} {w[R].mean():+.3f}" for n,a,b,_ in P for w in[e[(e['T']>=a)&(e['T']<b)]]))
        for s,sn in(('d0','kırılmamış'),('d1','taze')):
            for k,m in gruplar(e,s).items():
                if m.sum()<30 or (~m).sum()<30: print(f'{sn:10s} {k:24s} az ({m.sum()})'); continue
                fk,tf=fark(e,m,R); o=[]; ok=tf>=2 and m.sum()/48>=5; say+=1
                for n,a,b,ay in P:
                    z=((e['T']>=a)&(e['T']<b)).to_numpy(); x,w=e[z&m][R],e[z&~m][R]; ok&=len(x)>0 and x.mean()>0 and x.mean()>w.mean(); o.append(f"{n} {len(x)/ay:5.0f}/ay %{100*(x>0).mean():.1f} {x.mean():+.3f} (yok {w.mean():+.3f})")
                print(f'{sn:10s} {k:24s}',' | '.join(o),f'| fark {fk:+.3f} t{tf:+.1f}','GEÇTİ' if ok else '')
                if ok: GEC.append((tf,ad,s,k))
    print('deneme',say,'geçen',sorted(GEC,reverse=True))
    print('\n== eski model, botun yerleriyle (ayda R)'); e=D[D['T']<O24]
    def yaz(n,x):
        x=g.sec(x); print(f'{n:34s}',' | '.join(f"{p} {len(w)/ay:.0f}/ay %{100*(w.R>0).mean():.1f} {w.R.mean():+.3f} {w.R.sum()/ay:+.1f}R/ay" for p,a,b,ay in P for w in[x[(x['T']>=a)&(x['T']<b)]]),flush=True)
    yaz('hepsi (bugünkü)',e)
    for k,n in((0,'dürbün'),(1,'at nalı'),(3,'engulf'),(4,'doji+engulf')): yaz('sinyal '+n,e[e.ad==k])
    w=e[e.ad==0]; Z=gruplar(w,'d0')
    for k in('tek başına','engulf','at nalı','engulf + at nalı','engulf ya da at nalı','engulf 4s üstü','at nalı 4s üstü'): yaz('dürbün, '+k,w[Z[k]])
