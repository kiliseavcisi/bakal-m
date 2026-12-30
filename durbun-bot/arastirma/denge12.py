"""12. tur: limit emirle düşük masraf ve long/short dengesi. python denge12.py (2022-23)"""
import sys; sys.path[:0]=['/tmp/ar2']; import os; sys.argv=['x','/tmp/veriA/kurulum.pkl' if os.environ.get('AC')=='1' else '/tmp/veriH/kurulum.pkl']
from form import *; import heapq
MK,TK,KY=.0002,.0005,.00025      # maker, taker, piyasa emrinde kayma (tek yön); piyasa gidiş-dönüş = MAS=0,0015
def o12(a):
    s,x=a; v=oku(s); t,o,h,l,c,q,b,ft,fc=v; n=len(x); T=x['T'].to_numpy(np.int64)+M5; y=x.yon.to_numpy(np.int64); u=np.clip(3*x.s24.to_numpy(float),.01,.45); out=[]
    for ad,L in(('piyasa',np.zeros(n)),('limit',x.giris.to_numpy(float))):
        R,B,E=oyna(t,o,h,l,c,ft,fc,T,y,L,H,u,u*.35,np.full(n,10*G),0.,SON-5*M5); out.append(pd.DataFrame({'i':x.index,'ad':ad,'R0':R,'B':B,'E':E,'u':u}))
    return pd.concat(out)
def denge(x,K):
    """Zamana göre; açık long - açık short farkının mutlak değeri K'yı aşacaksa girme. Coinde tek işlem."""
    x=x[x.R.notna()].sort_values(['E','coin'],kind='stable'); ac=[]; net=0; dolu={}; al=[]
    for j,(s,E,B,y) in enumerate(zip(x.coin,x.E,x.B,x.y)):
        while ac and ac[0][0]<=E: net-=heapq.heappop(ac)[1]
        if dolu.get(s,0)>E or abs(net+y)>K and abs(net+y)>abs(net): continue
        heapq.heappush(ac,(B,y)); net+=y; dolu[s]=B; al.append(j)
    return x.iloc[al]
def masraf(R0,u,limit):
    """R0 masrafsız. Limit: giriş maker; hedefte çıkış maker; stop ve süre çıkışı piyasa."""
    if not limit: return R0-MAS/u
    he=R0>=.35*.9; return R0-(MK+np.where(he,MK,TK+KY))/u
if __name__=='__main__':
    d=yukle(); d=d[d.puan_>=.8]; 
    with Pool(4) as p: Z=pd.concat(p.imap_unordered(o12,list(d.groupby('coin')),chunksize=2))
    Z=Z.join(d[['coin','yon','T']],on='i').rename(columns={'yon':'y'}); m=(Z.ad=='limit').to_numpy(); Z['R']=np.where(m,masraf(Z.R0.to_numpy(),Z.u.to_numpy(),True),masraf(Z.R0.to_numpy(),Z.u.to_numpy(),False)); Z.to_pickle('/tmp/ar2/denge12%s.pkl'%('_ac' if AC else '')); print('limit dolma %.2f'%(Z.R0[m].notna().mean()/Z.R0[~m].notna().mean()),'ortalama stop %.3f'%Z.u.mean(),'masraf piyasa %.4fR'%(MAS/Z.u).mean())
    W0=None
    for ad,q in(('piyasa',Z[~m]),('limit',Z[m])):
        for K in((9999,) if AC else (9999,20,10,5)):
            x=denge(q,K); w=x.groupby(x.E//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print(f'{ad:>7} denge {K if K<9999 else "yok":>4}',oz(x,12*len(YIL)),'| fark t%+.1f'%(f.mean()/f.std()*len(f)**.5 if f.std()>0 else 0),'|',' '.join('%d %+.1fR(%%%.1f)'%(y,v.R.sum()/12,100*(v.R>0).mean()) for y in YIL if len(v:=x[(x.E>=ms(f'{y}-01-01'))&(x.E<ms(f'{y+1}-01-01'))])),'L%d/S%d'%((x.y>0).sum(),(x.y<0).sum()))
