"""29. tur: 0,618 tarifine hacim. python fib29.py [kur] (ARASTIRMA_70_40.md)"""
from fib28 import *
H5=['H1','H2','H3','H4','H5']; YON=dict(H1=1,H2=1,H3=-1,H4=1,H5=1)
@njit(cache=True)
def hacimler(t,h,c,V,Bc,td,T,ust,y,bi):
    """h: işlem yönünde uç (long tepe, short eksi dip), c: yönlü kapanış, V/Bc: birikmeli hacim ve alıcı hacmi (başta 0)"""
    out=np.full((len(T),5),np.nan)
    for k in range(len(T)):
        if y[k]!=bi: continue
        a=np.searchsorted(t,td[k]); i=np.searchsorted(t,T[k]); n0=a-2016
        if n0<0 or i>=len(t) or i-a<3: continue
        nor=(V[a]-V[n0])/2016
        if nor<=0: continue
        j=a+np.argmax(h[a:i]); it=(V[j+1]-V[a])/(j+1-a)
        if it<=0: continue
        for q in range(a,i):
            if c[q]>ust[k]: out[k,0]=(V[q+1]-V[max(0,q-2)])/3/nor; break
        out[k,1]=it/nor
        if i>j+1: out[k,2]=(V[i]-V[j+1])/(i-j-1)/it
        s=a-(t[a]%3600000)//300000
        if s>=0 and s+12<=i: out[k,3]=(V[s+12]-V[s])/12/nor
        if s>=0 and s+24<=i: out[k,3]=max(out[k,3],(V[s+24]-V[s+12])/12/nor)
        p=(Bc[j+1]-Bc[a])/(V[j+1]-V[a]); out[k,4]=p if bi>0 else 1-p
    return out
def ust_bul(t,Hh,Ll,ms_,td):
    """dipten önce onaylanmış son tepe (fib28 ile aynı)"""
    k5=t//ms_; bb=np.flatnonzero(np.r_[True,k5[1:]!=k5[:-1]]); hh=np.maximum.reduceat(Hh,bb); ll=np.minimum.reduceat(Ll,bb); ta=k5[bb]*ms_; _,U=pivotlar(hh,ll,W)
    p=np.searchsorted(ta,td); q=np.searchsorted(U,p-W)-1; return np.where((q>=0)&(len(U)>0),hh[U[np.maximum(q,0)]] if len(U) else np.nan,np.nan)
def hesap(d5,v):
    """v: T, yon, tf (saat), td (ms)"""
    t=d5.t.to_numpy(np.int64); o,h,l,c,vv,b=[d5[x].to_numpy(float) for x in 'ohlcvb']; V=np.r_[0,np.cumsum(vv)]; B=np.r_[0,np.cumsum(b)]; T,y,td=[v[x].to_numpy(np.int64) for x in('T','yon','td')]; O=np.full((len(v),5),np.nan)
    for yy in(1,-1):
        Hh,Ll,C=(h,l,c) if yy>0 else (-l,-h,-c); us=np.full(len(v),np.nan)
        for tf in np.unique(v.tf): m=(v.tf==tf).to_numpy()&(y==yy); us[m]=ust_bul(t,Hh,Ll,int(round(tf*SA)),td[m])
        m=y==yy; O[m]=hacimler(t,Hh,C,V,B,td,T,us,y,yy)[m]
    return v.assign(**{k:O[:,i] for i,k in enumerate(H5)})
def isle(A):
    s,yer,v=A; d5=pd.read_parquet(Path(yer)/f'5m/{s}.parquet',columns=list('tohlcvb')); v=v.assign(td=np.round((v['T']-(v.sure+v.yas)*SA)/300000).astype(np.int64)*300000); return hesap(d5,v)
O22,O24=ms('2022-01-01'),ms('2024-01-01')
def tt(v,R): r=v[R]; f=(r-r.mean()).groupby(v['T']//(7*G)).sum(); return r.sum()/max(1e-9,np.sqrt((f**2).sum()))
if __name__=='__main__':
    if KUR:
        d=pd.read_pickle('/tmp/sv/f28c.pkl'); J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isle,J,chunksize=2)).to_pickle('/tmp/sv/f29.pkl')
    d=pd.read_pickle('/tmp/sv/f29.pkl'); print('ölçülemeyen %',d[H5].isna().mean().mul(100).round(1).to_dict()); d=d.dropna(subset=H5); e=d[d['T']<O24]
    d['ce']=(d.y15==1)&(d.c15<=6)&(d.en60|d.en120); e=d[d['T']<O24]; E={}
    print('eşikler'); 
    for h in H5:
        for p in(.5,.3,.2,.1): E[h,p]=e[h].quantile(1-p if YON[h]>0 else p)
        print(h,[round(E[h,p],2) for p in(.5,.3,.2,.1)])
    F=lambda x,h,p:(x[h]>=E[h,p]) if YON[h]>0 else (x[h]<=E[h,p])
    KR={f'{h} en uç %{int(100*p)}':(lambda x,h=h,p=p:F(x,h,p)) for h in H5 for p in(.5,.3,.2,.1)}; KR['hacimsiz']=lambda x:x.e>0
    for p in(.5,.3): KR[f'H1+H2+H3 %{int(100*p)}']=lambda x,p=p:F(x,'H1',p)&F(x,'H2',p)&F(x,'H3',p); KR[f'beşi %{int(100*p)}']=lambda x,p=p:np.logical_and.reduce([F(x,h,p) for h in H5])
    S=[]
    for taban,mb in(('yalın',lambda x:x.e>0),('ChoCh+engulf',lambda x:x.ce)):
        for yn,my in(('ikisi',lambda x:x.e>0),('long',lambda x:x.yon>0),('short',lambda x:x.yon<0)):
            x=e[mb(e)&my(e)]
            for ad,f in KR.items():
                v=x[f(x)]; a,b=v[v['T']<O22],v[v['T']>=O22]
                for k in(0,2,3):
                    r=f'R{k}'; w=v[v[r].notna()]
                    if len(w)<30: continue
                    S.append((taban,yn,ad,k,len(w)/48,100*(w[r]>0).mean(),a[r].mean(),b[r].mean(),w[f'K{k}'].mean(),w[r].mean(),tt(w,r),(w[r]+.0015/w.rs).mean()))
    S=pd.DataFrame(S,columns='taban yon kural hedef ay isabet r2021 r2223 rast ort t masrafsız'.split()); S.to_pickle('/tmp/sv/s29.pkl')
    ok=S[(S.r2021>0)&(S.r2223>0)&(S.t>=2)&(S.ay>=5)]; print('deneme',len(S),'geçen',len(ok)); print(ok.round(3).to_string())
    print('en iyi 20'); print(S[S.ay>=5].sort_values('ort',ascending=False).head(20).round(3).to_string()); print('bacak tepesi, yalın, ikisi'); print(S[(S.taban=='yalın')&(S.yon=='ikisi')&(S.hedef==2)].round(3).to_string())
