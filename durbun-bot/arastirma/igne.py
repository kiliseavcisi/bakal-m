"""8. tur: coinin genel hacmi, fitil oranı, iğneyle stop, kapanış stopu. AC=1 sınav."""
from cikis import *
def gunluk(t,o,h,l,c,v):
    """gün -> (30 günlük ort. USDT hacmi, 30 günlük fitil oranı); yalnız önceki günler"""
    r=np.where(h>l,h-l,np.nan); d=pd.DataFrame({'g':t//G,'q':c*v,'f':(r-np.abs(c-o))/r}).groupby('g').agg(q=('q','sum'),f=('f','mean')); d=d.reindex(range(d.index.min(),d.index.max()+2)); return d.rolling(30,min_periods=10).mean().shift(1)
@njit(cache=True)
def ks(t,o,h,l,c,T,e,s,y,tp,gun,pay,mas,fon,sert):
    """İlk stop 1h kapanışında; TP1 sonrası girişteki stop dokunmayla (temel gibi). -> R, bitiş"""
    r=abs(e-s); i=np.searchsorted(t,T); gor=False; bek=False; S=e-y*sert*r
    while i<len(t):
        m=(mas+(fon*(t[i]+300000-T)/86400000 if y>0 else 0.))*e/r; ka,al=(1-pay,pay) if gor else (1.,0.)
        if bek: return y*(o[i]-e)/r-m,t[i]+300000
        ko,iy=(l[i],h[i]) if y>0 else (h[i],l[i])
        if gor and y*(ko-e)<=0: return al-m,t[i]+300000
        if not gor and y*(ko-S)<=0: return -sert-m,t[i]+300000
        if pay>0 and y*(iy-e)>=r: gor=True
        ka,al=(1-pay,pay) if gor else (1.,0.)
        if y*(iy-e)>=tp*r: return al+ka*tp-m,t[i]+300000
        if t[i]+300000>=T+gun*86400000: return al+ka*y*(c[i]-e)/r-m,t[i]+300000
        if not gor and (t[i]+300000)%3600000==0 and y*(c[i]-s)<=0: bek=True
        i+=1
    return np.nan,t[-1]+300000
def is_(a):
    s,x=a; X=g.oku(s,g.VERI5); t,o,h,l,c=X[:5]; z=pd.read_parquet(f'/tmp/veri/{s}.parquet'); D=gunluk(*[z[k].to_numpy() for k in 'tohlcv']); bos=np.zeros(0,np.int64); out=[]
    for i,T,y,st,ge,ic,ms0 in zip(x.index,x['T'],x.yon,x.stop,x.kurgu=='genis',x.ic,x.ms):
        q=D.loc[T//G] if T//G in D.index else (np.nan,np.nan); k=np.searchsorted(t,T); w=[i,q.iloc[0] if len(D) and T//G in D.index else np.nan,q.iloc[1] if T//G in D.index else np.nan,np.nan,0,np.nan,0,np.nan,np.nan,np.nan]
        if k<len(t) and t[k]-T<=g.SAAT and not ge and y*(o[k]-st)>0:
            e=o[k]; tp,gu=g.UZUN if ic>0 else (8.,g.SURE); ek=np.zeros(2); w[3],w[4]=sim(t,o,h,l,c,T,e,st,y,tp,gu,g.TP1_PAY,g.MASRAF,g.FONLAMA,0,True,bos,bos,ms0,ek); w[5],w[6]=ks(t,o,h,l,c,T,e,st,y,tp,gu,g.TP1_PAY,g.MASRAF,g.FONLAMA,2.)
            if ek[1]==0 and w[3]==w[3]:
                j=np.searchsorted(t,w[4]-300000); sa=np.searchsorted(t,(t[j]//3600000+1)*3600000)-1; w[7]=y*(c[j]-st)>0; w[8]=y*(c[sa]-st)>0; u=slice(j,min(j+49,len(t))); w[9]=(h[u].max()>=e) if y>0 else (l[u].min()<=e)
        out.append(w)
    return out,D
if __name__=='__main__':
    YOL='/tmp/ar2/igne%s.pkl'%('_ac' if AC else ''); d,x,_=yukle(); x=x[x.kurgu!='genis'].copy()
    with Pool(4) as p: Q=p.map(is_,[(s,v) for s,v in x.groupby('coin')],chunksize=2); ad=[s for s,_ in x.groupby('coin')]
    W=pd.DataFrame([w for a,_ in Q for w in a],columns=['i','hac','fit','R1','b1','R2','b2','k5','k60','don']).set_index('i'); x=x.join(W); print('hacim verisi yok',x.hac.isna().sum(),'/',len(x)); x=x[x.hac.notna()&x.R1.notna()]
    H=pd.DataFrame({s:D.q for s,(_,D) in zip(ad,Q)}); F=pd.DataFrame({s:D.f for s,(_,D) in zip(ad,Q)}); sr=H.rank(axis=1,ascending=False).stack(); fm=F.median(axis=1); gun=x['T']//G; x['sira']=sr.reindex(pd.MultiIndex.from_arrays([gun,x.coin])).to_numpy(); x['fo']=x.fit.to_numpy()-fm.reindex(gun).to_numpy(); x['R'],x['bitis']=x.R1,x.b1; x.to_pickle(YOL)
    P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]+([('24-26','2024-01-01','2026-12-01',35)] if AC else [])
    e=g.sec(x); e=e.assign(grup=pd.cut(e.hac/1e6,[0,2,10,50,200,1e9],labels=['<2M','2-10M','10-50M','50-200M','>=200M']),fg=pd.qcut(e.fo,4,labels=['az fitil','2','3','çok fitil']),yil=pd.to_datetime(e['T'],unit='ms').dt.year)
    for k in('grup','fg'): 
        for n,a,b,m in P: print(n); v=e[(e['T']>=ms(a))&(e['T']<ms(b))]; print(v.groupby(k,observed=True).agg(n=('R','size'),fitil=('fit','mean'),isabet=('R',lambda r:(r>0).mean()),stop=('k5','count'),igne5=('k5','mean'),igne60=('k60','mean'),don4s=('don','mean'),R=('R','mean'),toplamR=('R','sum'),KS=('R2','mean')).assign(stop=lambda q:q.stop/q.n).round(3).to_string())
    W0=None
    for ad_,z in(('temel',x),('hacim>=10M',x[x.hac>=1e7]),('hacim>=50M',x[x.hac>=5e7]),('ilk 30',x[x.sira<=30]),('ilk 60',x[x.sira<=60]),('az fitilli yarı',x[x.fo<0]),('60 dk kapanış stopu',x.assign(R=x.R2,bitis=x.b2))):
        v=g.sec(z[z.R.notna()]); w=v.groupby(v['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print('\n'+ad_)
        for n,a,b,m in P: u=f[(f.index>=ms(a)//(7*G))&(f.index<ms(b)//(7*G))]; print('  ',n,oz(v[(v['T']>=ms(a))&(v['T']<ms(b))],m),'fark %+.1f t%+.1f'%(u.sum()/m,u.mean()/u.std()*len(u)**.5 if u.std()>0 else 0))
