"""28. tur C: 0,618 + ChoCh/BoS + bacağın dibindeki formasyon, bütün coinler (ARASTIRMA_70_40.md)"""
from fib28 import *; import kume
@njit(cache=True)
def yapi28(h,l,c,w):
    """her mum kapanışında: yön, son ChoCh mumu, ChoCh'tan beri BoS sayısı, son olay mumu"""
    n=len(h); Y=np.zeros(n,np.int64); C=np.full(n,-1); B=np.zeros(n,np.int64); S=np.full(n,-1); st=np.nan; sd=np.nan; y=0; cc=-1; b=0; s=-1
    for i in range(n):
        j=i-w
        if j>=w:
            if h[j]>=h[j-w:i+1].max(): st=h[j]
            if l[j]<=l[j-w:i+1].min(): sd=l[j]
        for q in(1,-1):
            if (c[i]>st) if q>0 else (c[i]<sd):
                if y==-q: cc=i; b=0
                else: b+=1
                y=q; s=i
                if q>0: st=np.nan
                else: sd=np.nan
        Y[i]=y; C[i]=cc; B[i]=b; S[i]=s
    return Y,C,B,S
def isle(A):
    s,yer,v=A; X=g.oku(s,Path(yer)/'5m'); t=X[0]; d=np.c_[t.astype(float),np.array(X[1:5]).T.astype(float)]; T,y=v['T'].to_numpy(np.int64),v.yon.to_numpy(np.int64); R={}
    e,rs,boy=v.e.to_numpy(),v.rs.to_numpy(),v.boy.to_numpy(); dip=e-y*(rs*e-.05*boy*e); td=T-((v.sure+v.yas)*SA).to_numpy(np.int64)
    for ms_,w in((300000,5),(900000,5),(SA,3)):
        m=d if ms_==300000 else kume.topla(d,ms_,int(t[-1])+300000); q=yapi28(m[:,2],m[:,3],m[:,4],w); i=np.searchsorted(m[:,0],T-ms_,'right')-1; a={300000:'5',900000:'15',SA:'60'}[ms_]
        R['y'+a]=q[0][i]*y; R['c'+a]=np.where(q[1][i]>=0,(T-m[q[1][i],0])/SA,1e6); R['b'+a]=q[2][i]; R['s'+a]=(T-m[q[3][i],0])/SA
    for ms_ in(15*DK,30*DK,SA,2*SA,4*SA):
        m=kume.topla(d,ms_,int(t[-1])+300000); F=kume.formlar(m); en=np.zeros(len(v),bool)
        for yy in(1,-1):
            f=F[(F[:,1]==3)&(F[:,2]==yy)]; k=f[:,0].astype(int); ta=m[k,0]; kn=f[:,3] if yy>0 else f[:,4]
            for ek in range(-1,4):            # dibi içeren mumun kendisi ve sonraki 2 mum
                hed=(td//ms_+ek)*ms_; i=np.searchsorted(ta,hed); i2=np.minimum(i,len(ta)-1)
                if len(ta): en|=(y==yy)&(ta[i2]==hed)&(hed+ms_<=T)&(yy*(kn[i2]-dip)<=.0015*e)
        R[f'en{ms_//DK}']=en
    return v.assign(**R)
if __name__=='__main__':
    O=ms('2022-01-01')
    if KUR:
        d=pd.read_pickle('/tmp/sv/f28.pkl'); d=d[d.coin.isin(g.liste())&(d.boy>=.015)&(d.F==.618)&d.R2.notna()]; J=[(s,yer,v) for yer,m in(('/tmp/veri',d['T']<O),('/tmp/sv/v',d['T']>=O)) for s,v in d[m].groupby('coin')]
        with Pool(4) as q: pd.concat(q.map(isle,J,chunksize=2)).to_pickle('/tmp/sv/f28c.pkl')
    d=pd.read_pickle('/tmp/sv/f28c.pkl'); d['dn']=np.where(d['T']<O,'20-21',np.where(d['T']<ms('2024-01-01'),'22-23','24-26')); d['en']=d.en60|d.en120; d['enh']=d.en|d.en15|d.en30|d.en240
    c15=(d.y15==1)&(d.c15<=6); bos=(d.b5>=1)&(d.y5==1)&(d.s5<=3); bos15=(d.y15==1)&(d.b15>=1)&(d.s15<=3)
    for n_,m in(('hepsi',d.e>0),('15dk ChoCh',d.y15==1),('15dk ChoCh ≤6s',c15),('ChoCh sonrası BoS 15dk',bos15),('ChoCh ≤6s, BoS yok',c15&(d.b15==0)),('1s ChoCh ≤6s',(d.y60==1)&(d.c60<=6)),('dipte engulf',d.enh),('dipte 1-2s engulf',d.en),('ChoCh+engulf 1-2s',c15&d.en),('BoS+engulf 1-2s',bos15&d.en),('ChoCh+BoS5+engulf',c15&bos&d.en),('ChoCh15+60+engulf',c15&(d.y60==1)&d.en),('...+bacak≥3%+taze',c15&d.en&(d.boy>=.03)&(d.yas<=6)),('...+trend',c15&d.en&(d.boy>=.03)&(d.yas<=6)&(d.trend==1))):
        for k in(0,2,3):
            o=[]
            for dn,v in d[m].groupby('dn'): r=v[f'R{k}'].dropna(); f=(r-r.mean()).groupby(v['T']//(7*G)).sum(); o.append(f"{dn} n{len(r):6d} %{100*(r>0).mean():.0f} {r.mean():+.3f} (t{r.sum()/np.sqrt((f**2).sum()):+.1f}) rast {v[f'K{k}'].mean():+.3f}")
            print(f'{n_:24s}{CIK[k]:11s}',' | '.join(o))
