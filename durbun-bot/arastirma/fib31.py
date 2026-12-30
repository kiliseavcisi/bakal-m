"""31. tur: 0,618 tarifine hacim profili. python fib31.py [kur] (ARASTIRMA_70_40.md)"""
from fib29 import *
P4=['P1','P2','P3','P4']; YNP=dict(P1=1,P2=1,P3=-1,P4=1); KUT=20
@njit(cache=True)
def dagit(p,h,l,v,i0,i1,alt,g_):
    """5dk hacmi mumun fiyat aralığına eşit dağıtılır; kutu genişliği g_, alt: ilk kutunun altı"""
    n=len(p)
    for i in range(i0,i1):
        if v[i]<=0: continue
        x0=(l[i]-alt)/g_; x1=(h[i]-alt)/g_
        if x1-x0<1e-9: x1=x0+1e-9
        for b in range(max(0,int(np.floor(x0))),min(n-1,int(np.floor(x1)))+1): p[b]+=v[i]*max(0.,min(x1,b+1.)-max(x0,float(b)))/(x1-x0)
@njit(cache=True)
def profiller(t,h,l,v,T,td,e,rs,boy,y,bi):
    """h,l yönlü (short'ta eksi). P1: bacağın profilinde girişin yoğunluğu / ortalama; P2: önceki 7 günün profilinde aynı oran; P3: 7 günün en yoğun fiyatının girişe uzaklığı / bacak boyu; P4: bacak aralığındaki 7 günlük hacmin dip-giriş arasındaki payı"""
    out=np.full((len(T),4),np.nan)
    for k in range(len(T)):
        if y[k]!=bi: continue
        i=np.searchsorted(t,T[k]); a=np.searchsorted(t,td[k]); s=i-2016
        if s<0 or i>=len(t) or i-a<3 or t[i]-t[s]!=2016*300000: continue        # boşluklu geçmiş dışarıda
        E=bi*e[k]; L=boy[k]*e[k]; dip=E-(rs[k]*e[k]-.05*L); g_=L/KUT
        p=np.zeros(KUT); dagit(p,h,l,v,a,i,dip,g_); j=min(KUT-1,max(0,int((E-dip)/g_)))
        if p.mean()>0: out[k,0]=p[max(0,j-1):j+2].mean()/p.mean()
        lo=l[s:i].min(); hi=h[s:i].max(); n=int((hi-lo)/g_)+2
        if n>4000: continue
        q=np.zeros(n); dagit(q,h,l,v,s,i,lo,g_); j=int((E-lo)/g_)
        if q.sum()<=0 or not 0<=j<n: continue
        out[k,1]=q[max(0,j-1):j+2].mean()/q.mean(); m=(q[:-2]+q[1:-1]+q[2:]); c=np.argmax(m)+1; out[k,2]=abs(lo+(c+.5)*g_-E)/L
        d0=max(0,int((dip-lo)/g_)); d1=min(n,int((dip+L-lo)/g_)+1); al=q[d0:d1].sum()
        if al>0: out[k,3]=q[d0:j+1].sum()/al
    return out
def hesapP(d5,v):
    t=d5.t.to_numpy(np.int64); h,l,vv=[d5[x].to_numpy(float) for x in 'hlv']; T,y,td=[v[x].to_numpy(np.int64) for x in('T','yon','td')]; e,rs,boy=[v[x].to_numpy(float) for x in('e','rs','boy')]; O=np.full((len(v),4),np.nan)
    for yy in(1,-1): m=y==yy; O[m]=profiller(t,h if yy>0 else -l,l if yy>0 else -h,vv,T,td,e,rs,boy,y,yy)[m]
    return v.assign(**{k:O[:,i] for i,k in enumerate(P4)})
def isleP(A):
    s,yer,v=A; d5=pd.read_parquet(Path(yer)/f'5m/{s}.parquet',columns=list('thlv')); return hesapP(d5,v.assign(td=np.round((v['T']-(v.sure+v.yas)*SA)/300000).astype(np.int64)*300000))
if __name__=='__main__':
    if KUR:
        d=pd.read_pickle('/tmp/sv/f29.pkl'); J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O22),('/tmp/sv/v',d['T']>=O22)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isleP,J,chunksize=2)).to_pickle('/tmp/sv/f31.pkl')
    d=pd.read_pickle('/tmp/sv/f31.pkl'); print('ölçülemeyen %',d[P4].isna().mean().mul(100).round(1).to_dict()); d=d.dropna(subset=P4+['H4']); d['ce']=(d.y15==1)&(d.c15<=6)&(d.en60|d.en120); e=d[d['T']<O24]; S=[]
    KR={}
    for h in P4:
        for p in(.5,.3,.2,.1):
            es=e[h].quantile(1-p if YNP[h]>0 else p); KR[f'{h} en uç %{int(100*p)} ({es:.2f})']=lambda x,h=h,es=es:(x[h]>=es) if YNP[h]>0 else (x[h]<=es)
    for ad in list(KR): 
        if '%30' in ad: KR[ad+' + dip ≥2,5x']=lambda x,f=KR[ad]:f(x)&(x.H4>=2.5)
    KR['dip ≥2,5x']=lambda x:x.H4>=2.5
    for taban,mb in(('yalın',lambda x:x.e>0),('ChoCh+engulf',lambda x:x.ce)):
        for yn,my in(('ikisi',lambda x:x.e>0),('long',lambda x:x.yon>0),('short',lambda x:x.yon<0)):
            x=e[mb(e)&my(e)]
            for ad,f in KR.items():
                v=x[f(x)]; v2=v['T']<O22
                for k in(0,2,3):
                    r=f'R{k}'; m=v[r].notna(); w=v[m]
                    if len(w)>=30: S.append((taban,yn,ad,CIK[k],len(w)/48,100*(w[r]>0).mean(),w[r][w['T']<O22].mean(),w[r][w['T']>=O22].mean(),w[f'K{k}'].mean(),w[r].mean(),tt(w,r)))
    S=pd.DataFrame(S,columns='taban yon kural hedef ay isabet r2021 r2223 rast ort t'.split()); ok=S[(S.r2021>0)&(S.r2223>0)&(S.t>=2)&(S.ay>=5)]; print('deneme',len(S),'geçen',len(ok)); print(ok.round(3).to_string())
    print(S[S.ay>=5].sort_values('ort',ascending=False).head(12).round(3).to_string()); print(S[(S.taban=='yalın')&(S.yon=='ikisi')&(S.hedef==CIK[2])].round(3).to_string())
