import sys; sys.argv=['x','','v']; from spot_vadeli import *
from cikis import sim
BOS=np.zeros(0,np.int64)
def oyn(a):
    """x'teki sinyaller `yer` fiyatlarıyla: giriş T'deki 5m açılışı, stop sinyaldeki yüzde uzaklık. -> R, bitiş, ilk stop vurdu mu"""
    s,x,yer=a; X=g.oku(s,Kk/yer/'5m')[:5]; t,o=X[0],X[1]; out=[]
    for i,T,y,r,ge,ic in zip(x.index,x['T'],x.yon,x.risk,x.kurgu=='genis',x.ic):
        j=np.searchsorted(t,T); w=(np.nan,0,0)
        if j<len(t) and t[j]-T<=g.SAAT:
            e=o[j]; ek=np.zeros(2); r=.12 if ge else r; tp,gu=(.5,14) if ge else g.UZUN if ic>0 else (8.,g.SURE); R,B=sim(*X,T,e,e*(1-y*r),y,tp,gu,0. if ge else g.TP1_PAY,g.MASRAF,g.FONLAMA,0,True,BOS,BOS,0,ek); w=(R,B,int(ek[1]==0))
        out.append((i,*w))
    return out
def hepsi(p,x,yer):
    D={i:w for q in p.imap_unordered(oyn,[(s,v,yer) for s,v in x.groupby('coin')],chunksize=2) for i,*w in q}; return x.assign(R=[D[i][0] for i in x.index],bitis=[D[i][1] for i in x.index],st=[D[i][2] for i in x.index])
def oz(q,m):
    if len(q)<30: return f'n{len(q)}'
    w=(q.R-q.R.mean()).groupby(q['T']//(7*G)).sum(); e=np.r_[0,q.sort_values('bitis').R.cumsum()]; return f"{len(q)/m:4.0f}/ay %{100*(q.R>0).mean():.1f} {q.R.mean():+.3f}R {q.R.sum()/m:+6.1f}R/ay t{q.R.sum()/np.sqrt((w**2).sum()):+.1f} düşüş {(np.maximum.accumulate(e)-e).max():.0f}"
if __name__=='__main__':
    A={k:g.sart(pd.read_pickle(Kk/k/'kurulum.pkl')) for k in 'sv'}; P=[('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2026-12-01',35)]
    # formasyon düzeyi: aynı coin, yön, an tekildir
    U={k:v.sort_values(['T','hacim'],ascending=[True,False]).drop_duplicates(['coin','yon','T']) for k,v in A.items()}; m=esle(U['s'],U['v']); print('elemeden geçen giriş: spot',len(U['s']),'vadeli',len(U['v']),'ortak',len(m),'-> spotun %%%.0f, vadelinin %%%.0f'%(100*len(m)/len(U['s']),100*len(m)/len(U['v'])))
    ort=pd.MultiIndex.from_frame(U['v'].loc[[j for _,j in m],['coin','yon','T']]); av=pd.MultiIndex.from_frame(A['v'][['coin','yon','T']])
    with Pool(4) as p: H={'spot sinyal + spot fiyat':hepsi(p,A['s'],'s'),'vadeli sinyal + vadeli fiyat':hepsi(p,A['v'],'v'),'spot sinyal + vadeli fiyat':hepsi(p,A['s'],'v')}
    H['ikisinde birden + vadeli fiyat']=H['vadeli sinyal + vadeli fiyat'][av.isin(ort)]; H['yalnız vadelide + vadeli fiyat']=H['vadeli sinyal + vadeli fiyat'][~av.isin(ort)]
    a,b=H['spot sinyal + spot fiyat'],H['spot sinyal + vadeli fiyat']; k=(a.kurgu!='genis')&a.R.notna()&b.R.notna(); a,b=a[k],b[k]; print('aynı sinyal, ilk stop: spotta %%%.1f, vadelide %%%.1f; yalnız vadelide vuran %%%.1f, yalnız spotta %%%.1f'%tuple(100*x.mean() for x in(a.st,b.st,(b.st==1)&(a.st==0),(a.st==1)&(b.st==0)))); W0=None; S={}
    for ad in('vadeli sinyal + vadeli fiyat','spot sinyal + spot fiyat','spot sinyal + vadeli fiyat','ikisinde birden + vadeli fiyat','yalnız vadelide + vadeli fiyat'):
        x=g.sec(H[ad]); S[ad]=x; w=x.groupby(x['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print('\n'+ad,'| fark t%+.1f'%(f.mean()/f.std()*len(f)**.5 if f.std()>0 else 0))
        for n,q,r,mm in P: v=x[(x['T']>=ms(q))&(x['T']<ms(r))]; u=f[(f.index>=ms(q)//(7*G))&(f.index<ms(r)//(7*G))]; print('  ',n,oz(v,mm),f'fark {u.sum()/mm:+.1f}R/ay | short {v.R[v.yon<0].sum()/mm:+.1f}R long {v.R[v.yon>0].sum()/mm:+.1f}R')
    print('\nseçilen işlemlerden ortak:',len(esle(S['spot sinyal + spot fiyat'],S['vadeli sinyal + vadeli fiyat'])),'/',len(S['spot sinyal + spot fiyat']),len(S['vadeli sinyal + vadeli fiyat'])); pd.to_pickle(S,'/tmp/sv/sonuc.pkl')
