"""34. tur b: girişin önündeki karşı kutular. python on34.py [kur|test] (ARASTIRMA_70_40.md)"""
from destek34 import *
@njit(cache=True)
def onu(T,y,e,r,Y,B,Dt,KR,a,u,kv,ad):
    """bit alanı: bölge (0: 0-0,5R, 1: 0,5-1R) x formasyon x dilim kovası; yalnız taze karşı kutu"""
    S=np.zeros(len(T),np.int64)
    for k in range(len(T)):
        for q in range(np.searchsorted(B,T[k]-60*86400000),np.searchsorted(B,T[k]+1)):
            if Y[q]!=-y[k] or KR[q]<=T[k] or Dt[q]<T[k]: continue
            z=((a[q]-e[k]) if y[k]>0 else (e[k]-u[q]))/r[k]
            if 0<z<=1: S[k]|=1<<(12*(z>.5)+3*(2 if ad[q]==4 else ad[q])+kv[q])
    return S
def isleon(A):
    s,yer,v,tip=A; K=kutular34(g.oku(s,Path(yer))); e=(v.giris if tip=='eski' else v.e).to_numpy(float); r=(v.risk if tip=='eski' else v.rs).to_numpy(float)*e
    return v.assign(on=onu(v['T'].to_numpy(np.int64),v.yon.to_numpy(np.int64),e,r,*K))
def testo():
    n=96*120; r=np.random.default_rng(5); c=100+r.normal(0,.3,n).cumsum(); o=np.r_[100,c[:-1]]; h,l=np.maximum(o,c)+.1,np.minimum(o,c)-.1; t=np.arange(n)*900000; X=[t,o,h,l,c,np.ones(n)]; i=np.arange(5000,8000,7); y=np.where(i%2,1,-1); e=o[i]; ri=np.full(len(i),5.); a=onu(t[i],y,e,ri,*kutular34(X)); assert (a>0).mean()>.1
    for j in(5000,6400,7995): Z=[t]+[x.copy() for x in X[1:]]; [x.__setitem__(slice(j,None),50.) for x in Z[1:5]]; m=i<=j; assert (a[m]==onu(t[i[m]],y[m],e[m],ri[m],*kutular34(Z))).all()
    print('test tamam')
def duz(v,m,R,rk):
    """stop genişliği onda birliklerinde ortalaması alınmış R'nin farkı"""
    q=pd.qcut(v[rk],10,labels=False,duplicates='drop'); w=v.assign(_=v[R]-v[R].groupby([q,v['T']<O22]).transform('mean')); return fark(w,m,'_')
FR=('dürbün','at nalı','doji','engulf'); KV=('1-3s','4-8s','12s+')
def yollar(v):
    x=v.on.to_numpy(); b=lambda zs,fs,ks:sum(1<<(12*z+3*f+k) for z in zs for f in fs for k in ks); T3,T4=(0,1,2),(0,1,2,3); Z={}
    for zn,zs in(('0-0,5R',(0,)),('0,5-1R',(1,)),('0-1R',(0,1))):
        Z[zn+' herhangi']=b(zs,T4,T3); Z[zn+' engulf/at nalı/dürbün']=b(zs,(0,1,3),T3)
        for f,n in enumerate(FR): Z[f'{zn} {n}']=b(zs,(f,),T3)
        for k,n in enumerate(KV): Z[f'{zn} {n}']=b(zs,T4,(k,))
    return {k:(x&m)==0 for k,m in Z.items()}
if __name__=='__main__':
    if TEST: testo(); sys.exit()
    if KUR:
        for tip in('eski','fib'):
            d=pd.read_pickle(f'/tmp/sv/d34_{tip}.pkl'); J=[(s,yer,v,tip) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
            with Pool(4) as q: pd.concat(q.map(isleon,J,chunksize=2)).to_pickle(f'/tmp/sv/o34_{tip}.pkl')
    P=(('20-21',0,O22,24),('22-23',O22,O24,24)); D=pd.read_pickle('/tmp/sv/o34_eski.pkl'); f=pd.read_pickle('/tmp/sv/o34_fib.pkl'); GEC=[]; say=0
    for ad,v,R,rk in(('eski model',D,'R','risk'),('0,618, karşı kutu',f[f.A.notna()],'A','rs'),('0,618, 0,5R limit',f[f.Y.notna()],'Y','rs')):
        e=v[v['T']<O24].reset_index(drop=True); print(f'\n== {ad}')
        for k,m in yollar(e).items():
            fk,tf=fark(e,m,R); dk,dt=duz(e,m,R,rk); o=[]; ok=dt>=2; say+=1
            for n,a,b,ay in P:
                z=((e['T']>=a)&(e['T']<b)).to_numpy(); x,w=e[z&m][R],e[z&~m][R]; ok&=x.mean()>0 and x.mean()>w.mean(); o.append(f"{n} açık {len(x)/ay:5.0f}/ay %{100*(x>0).mean():.1f} {x.mean():+.3f} · kapalı {len(w)/ay:5.0f}/ay %{100*(w>0).mean():.1f} {w.mean():+.3f}")
            print(f'{k:30s}',' | '.join(o),f'| fark {fk:+.3f} t{tf:+.1f} düz {dk:+.3f} t{dt:+.1f}','GEÇTİ' if ok else '')
            if ok: GEC.append((dt,ad,k))
    print('deneme',say,'geçen',sorted(GEC,reverse=True)); e=D[D['T']<O24]; Z=yollar(e)
    for k in('0-0,5R herhangi','0-1R herhangi','0-1R engulf','0-1R at nalı','0-1R dürbün'):
        x=g.sec(e[Z[k]]); print(f'botun yerleriyle, açık: {k:22s}',' | '.join(f"{p} {len(w)/ay:.0f}/ay %{100*(w.R>0).mean():.1f} {w.R.sum()/ay:+.1f}R/ay" for p,a,b,ay in P for w in[x[(x['T']>=a)&(x['T']<b)]]))
