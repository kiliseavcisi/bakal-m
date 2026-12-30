"""6. tur: ters formasyonda çıkış senaryoları. AC=1: 2024-26 da okunur."""
import sys,os; sys.path.insert(0,'/home/user/bakal-m/durbun-bot'); os.environ['GECMIS_VERI']='/tmp/veri'
import gecmis_test as g,numpy as np,pandas as pd; from numba import njit; from multiprocessing import Pool
ms=lambda s:pd.Timestamp(s).value//10**6; G=86400000; M5=300000; AC=os.environ.get('AC')=='1'; SON=ms('2026-12-01') if AC else ms('2024-01-01')
SEN=['temel','Ç1','Ç2','Ç3','Ç4','Ç5','Ç6','Ç7','Ç8']
@njit(cache=True)
def sim(t,o,h,l,c,T,e,s,y,tp,gun,pay,mas,fon,k,ters,TA,TM,ms0,ek):
    """ters: bu coinde ters yöndeki formasyon anları (sıralı), TM dilimi. k: senaryo no. ek: (en iyi R, TP1)."""
    r=abs(e-s); i=np.searchsorted(t,T); j=np.searchsorted(TA,T,'right'); gor=False; n=0; bek=False; en=0.
    while i<len(t):
        m=(mas+(fon*(t[i]+300000-T)/86400000 if y>0 else 0.))*e/r; ka,al=(1-pay,pay) if gor else (1.,0.)
        if bek:
            v=y*(o[i]-e)/r
            ge=(k in(1,2,3,7,8)) or (k==4 and v>0) or (k==5 and v<0)
            if k==6 and v>0 and not gor and y*(o[i]-e)>0: s=e
            bek=False
            if ge and y*(o[i]-s)>0 and v<tp: ek[0]=en; ek[1]=2; return al+ka*v-m,t[i]+300000
        ko,iy=(l[i],h[i]) if y>0 else (h[i],l[i]); st=e if gor else s
        if y*(ko-st)<=0: ek[0]=en; ek[1]=1 if gor else 0; return (al if gor else y*(st-e)/r)-m,t[i]+300000
        en=max(en,y*(iy-e)/r)
        if pay>0 and y*(iy-e)>=r: gor=True
        ka,al=(1-pay,pay) if gor else (1.,0.)
        if y*(iy-e)>=tp*r: ek[0]=en; ek[1]=3; return al+ka*tp-m,t[i]+300000
        if t[i]+300000>=T+gun*86400000: ek[0]=en; ek[1]=4; return al+ka*y*(c[i]-e)/r-m,t[i]+300000
        while j<len(TA) and TA[j]<=t[i]:            # BoS kapanışından sonraki mum bu mumdur; çıkış ertesinde
            z=TM[j]; uy=(k in(1,4,5,6,8) and z<ms0) or (k in(2,7) and z<ms0 and z*4>=ms0) or (k==3 and z>=ms0)
            if uy and k==7 and not gor: uy=False
            if uy:
                n+=1
                if k!=8 or n>=2: bek=True
            j+=1
        i+=1
    ek[0]=en; ek[1]=5; return np.nan,t[-1]+300000
def bir(a):
    s,x,d=a; X=g.oku(s,g.VERI5); m=X[0]<SON+ (0 if not AC else 0); t,o,h,l,c=[z[m] for z in X[:5]]; R=np.full((len(x),len(SEN)),np.nan); B=np.zeros((len(x),len(SEN)),np.int64); K=np.zeros((len(x),2)); D={y:(v['T'].to_numpy(np.int64),v.ms.to_numpy(np.int64)) for y,v in d.groupby('yon')}; bos=(np.zeros(0,np.int64),)*2
    for q,(T,y,st,gi,ge,ic,ms0) in enumerate(zip(x['T'],x.yon,x.stop,x.giris,x.kurgu=='genis',x.ic,x.ms)):
        i=np.searchsorted(t,T)
        if i>=len(t) or t[i]-T>g.SAAT: continue
        e=o[i]; sp=e*(1-y*g.GENIS_STOP) if ge else st
        if not y*(e-sp)>0: continue
        tp,gu=(.5,g.SURE) if ge else g.UZUN if ic>0 else (8.,g.SURE); TA,TM=D.get(-y,bos)
        for k in range(len(SEN)):
            ek=np.zeros(2); R[q,k],B[q,k]=sim(t,o,h,l,c,T,e,sp,y,tp,gu,0. if ge else g.TP1_PAY,g.MASRAF,g.FONLAMA,k,True,TA,TM,ms0,ek)
            if k==0: K[q]=ek
    return x.index.to_numpy(),R,B,K
def yukle():
    d=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); d=d[(d['T']<SON)]; d['ms']=d.tf.map(g.TF).astype('int64'); x=g.sart(d); t=d[['coin','T','yon','ms']].drop_duplicates().sort_values(['T','ms']); return d,x,t
def oz(k,ay):
    r=k.R; w=(r-r.mean()).groupby(k['T']//(7*G)).sum(); e=np.r_[0,k.sort_values('bitis').R.cumsum()]; return f"ayda {len(k)/ay:4.0f} %{100*(r>0).mean():.1f} {r.mean():+.3f}R ayda {r.sum()/ay:+5.1f}R t{r.sum()/np.sqrt((w**2).sum()):+.1f} düşüş {(np.maximum.accumulate(e)-e).max():.0f}R"
if __name__=='__main__':
    d,x,t=yukle(); tg=dict(list(t.groupby('coin'))); print('aday',len(x),flush=True); R=np.full((len(d),len(SEN)),np.nan); B=np.zeros((len(d),len(SEN)),np.int64); K=np.zeros((len(d),2)); yer=pd.Series(np.arange(len(d)),index=d.index)
    with Pool(4) as p:
        for i,r,b,k in p.imap_unordered(bir,[(s,v,tg[s]) for s,v in x.groupby('coin')],chunksize=2): q=yer[i].to_numpy(); R[q],B[q],K[q]=r,b,k
    q=yer[x.index].to_numpy(); x=x.assign(R0=x.R,b0=x.bitis,en=K[q,0],son=K[q,1]); P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]+([('24-26','2024-01-01','2026-12-01',35)] if AC else []); W={}; S={}
    e=g.sec(x); print('bilinen (15m)',[oz(e[(e['T']>=ms(a))&(e['T']<ms(b))],m) for _,a,b,m in P])
    for k,ad in enumerate(SEN):
        z=x.assign(R=R[q,k],bitis=B[q,k]); v=g.sec(z); S[ad]=v; W[ad]=v.groupby(v['T']//(7*G)).R.sum(); f=W[ad].sub(W['temel'],fill_value=0); fs=[]
        for n,a,b,m in P: u=f[(f.index>=ms(a)//(7*G))&(f.index<ms(b)//(7*G))]; fs.append('%s fark %+.1fR/ay t%+.1f'%(n,u.sum()/m,u.mean()/u.std()*len(u)**.5 if u.std()>0 else 0))
        print(f'\n{ad}',*['\n   '+n+' '+oz(v[(v['T']>=ms(a))&(v['T']<ms(b))],m) for n,a,b,m in P],'\n  ',' | '.join(fs),flush=True)
    pd.to_pickle(S,'/tmp/ar2/cikis%s.pkl'%('_ac' if AC else ''))
