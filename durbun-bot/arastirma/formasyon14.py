"""14. tur: formasyon hücreleri. python formasyon14.py kur|sec|sinav"""
import sys; IS=sys.argv[1]; sys.argv=['x','','v']; from spot_vadeli import *
from cikis import sim
BOS=np.zeros(0,np.int64); AD=g.AD; DL=['<1s','1-4s','4-24s','>=1g']
def o14(a):
    s,x,yer=a; X=g.oku(s,Path(yer))[:5]; t,o=X[0],X[1]; out=[]
    for i,T,T2,y,r,ic in zip(x.index,x['T'],x.Tk,x.yon,x.risk,x.ic):
        w=[]
        for TT in(T,T2):
            j=np.searchsorted(t,TT)
            if j>=len(t) or t[j]-TT>g.SAAT: w+=[np.nan,0,np.nan,0]; continue
            e=o[j]; ek=np.zeros(2)
            for tp,gu,p in((*(g.UZUN if ic>0 else (8.,g.SURE)),g.TP1_PAY),(.5,14,0.)): w+=list(sim(*X,TT,e,e*(1-y*r),y,tp,gu,p,g.MASRAF,g.FONLAMA,0,True,BOS,BOS,0,ek))
        out.append((i,*w))
    return out
def ct(q,k):
    q=q[q[k].notna()]
    if len(q)<30: return 0.
    w=(q[k]-q[k].mean()).groupby(q['T']//(7*G)).sum(); return q[k].sum()/np.sqrt((w**2).sum())
def tek(q):
    """coinde aynı anda bir işlem"""
    son={}; al=[]
    for i,s,T,b in zip(q.index,q.coin,q['T'],q.B0):
        if son.get(s,0)<=T: al.append(i); son[s]=b
    return q.loc[al]
if IS=='kur':
    A=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); A=g.sart(A[A['T']<OL]); V=g.sart(pd.read_pickle(Kk/'v/kurulum.pkl')); L=[]; r=np.random.default_rng(14)
    for x,yer in((A,'/tmp/veri/5m'),(V,'/tmp/sv/v/5m')):
        x=x[(x.kurgu!='genis')&x.stop.notna()].copy(); x['yol']=np.where(x.kurgu=='kirik','kırık',np.where(x.geri,'geri','ilk')); x['dl']=pd.cut(x.tf.map(g.TF)/g.SAAT,[0,.999,3.999,23.99,9999],labels=DL).astype(str); x['h']=x.ad.map(lambda k:AD[int(k)])+' '+x.yol+' '+x.dl+np.where(x.yon>0,' long',' short'); x=x.sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T','h']); u=x.drop_duplicates(['coin','T','yon','risk','ic']).copy(); u['Tk']=u['T']+r.integers(288,2016,len(u))*300000
        with Pool(4) as p: D=pd.DataFrame([w for q in p.imap_unordered(o14,[(s,v,yer) for s,v in u.groupby('coin')],chunksize=2) for w in q],columns=['i','R0','B0','R5','B5','K0','_','K5','__']).set_index('i')
        u=u.join(D); x=x.merge(u[['coin','T','yon','risk','ic','R0','B0','R5','B5','K0','K5']],on=['coin','T','yon','risk','ic']); L.append(x)
    d=pd.concat(L,ignore_index=True).sort_values('T',kind='stable').reset_index(drop=True); d['dn']=np.where(d['T']<OL,'a',np.where(d['T']<ms('2024-01-01'),'b','c')); d.to_pickle('/tmp/sv/f14.pkl'); print(len(d),d.dn.value_counts().to_dict())
def oku14(c=False): d=pd.read_pickle('/tmp/sv/f14.pkl'); return d if c else d[d.dn!='c']
if IS=='sec':
    d=oku14(); d=d[d.R0.notna()]; pd.set_option('display.width',220); S=[]
    for h,q in d.groupby('h'):
        q=tek(q); a,b=q[q.dn=='a'],q[q.dn=='b']
        if min(len(a),len(b))<100: continue
        S.append(dict(h=h,na=len(a),nb=len(b),Ra=a.R0.mean(),Rb=b.R0.mean(),t=ct(q,'R0'),kontrol=q.K0.mean(),fark_t=ct(q.assign(F=q.R0-q.K0),'F'),is5=(q.R5>0).mean()*100,kis5=(q.K5[q.K5.notna()]>0).mean()*100,R5a=a.R5.mean(),R5b=b.R5.mean(),t5=ct(q,'R5')))
    S=pd.DataFrame(S).round(3); print('hücre',len(S)); print(S.sort_values('t',ascending=False).head(12).to_string()); print(S.sort_values('t').head(5).to_string())
    for k in('ad','yol','dl','yon'):
        z=d.assign(k=d[k] if k!='ad' else d.ad.map(lambda i:AD[int(i)])).drop_duplicates(['coin','T','yon','k']); print(z.groupby(['k','dn']).agg(n=('R0','size'),R=('R0','mean'),kontrol=('K0','mean'),is5=('R5',lambda r:100*(r>0).mean()),kis5=('K5',lambda r:100*(r[r.notna()]>0).mean()),R5=('R5','mean')).round(3).unstack().to_string())
    A=S[(S.Ra>0)&(S.Rb>0)&(S.t>=2.5)].h.tolist(); B=S[(S.R5a>0)&(S.R5b>0)&(S.t5>=2.5)].h.tolist(); print('seçilen kutu_13:',A,'\nseçilen 0,5R:',B); pd.to_pickle((A,B),'/tmp/sv/f14_sec.pkl')
if IS=='sinav':
    A,B=pd.read_pickle('/tmp/sv/f14_sec.pkl'); d=oku14(True); from spot_vadeli_olc import oz
    for ad,H,k,b in(('kutu_13 çıkışı',A,'R0','B0'),('0,5R',B,'R5','B5')):
        if not H: print(ad,'seçilen yok'); continue
        x=g.sec(d[d.h.isin(H)].assign(R=lambda q:q[k],bitis=lambda q:q[b])); print(ad,len(H),'hücre'); [print('  ',n,oz(x[x.dn==z],m)) for n,z,m in(('20-21','a',24),('22-23','b',24),('24-26','c',35))]
