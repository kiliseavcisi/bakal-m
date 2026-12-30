from spot import *; from olay import cik,CI
D=pd.read_parquet('/tmp/ar2/pan4.parquet'); D=D[D['T']>=ms('2021-01-01')].reset_index(drop=True); g=D.groupby('T'); s=g.sa24.rank(pct=True); f=g.al24.rank(pct=True); r=D.r24; i=np.sign(r); O={}
for e in(.7,1.5):
    m=r.abs()>=e; ss=np.where(i>0,s,1-s); ff=np.where(i>0,f,1-f)
    O[f'F8 spot öncü {e}, izle']=(m&(ss>=.8)&(ff<=.5),i); O[f'F8 vadeli öncü {e}, tersine']=(m&(ff>=.8)&(ss<=.5),-i); O[f'F8 kontrol {e}, izle']=(m,i)
J=pd.concat([pd.DataFrame({'ad':k,'coin':D.coin[m],'T':D['T'][m],'s24':D.s24[m],'y':y[m].astype(np.int64)}) for k,(m,y) in O.items()])
with Pool(4) as p: Z=pd.concat(p.imap_unordered(cik,list(J.groupby('coin')),chunksize=4))
for (ad,c),x in Z.groupby(['ad','c'],sort=False):
    x=sec(x); print(f'\n{ad} | çıkış {CI[c]}',*[f'\n   {y} '+oz(x[(x.E>=ms(f"{y}-01-01"))&(x.E<ms(f"{y+1}-01-01"))],12) for y in(2021,2022,2023)],'\n   hepsi',oz(x,36))
D['g4']=D.groupby('coin').r4.shift(-1)*D.groupby('coin').s24.shift(-1)*(4/24)**.5; D.loc[D.groupby('coin')['T'].shift(-1)-D['T']!=4*H,'g4']=np.nan
m=D.groupby('T').g4.mean().dropna(); z=pd.to_datetime(m.index,unit='ms'); T_=pd.DataFrame({'m':m.to_numpy(),'gun':z.dayofweek,'saat':z.hour,'yil':z.year}); q=T_.groupby(['gun','saat']).m.agg(['mean','std','count']); q['t']=q['mean']/q['std']*q['count']**.5; q['net%']=(q['mean'].abs()-MAS)*100
for y in(2021,2022,2023): q[y]=T_[T_.yil==y].groupby(['gun','saat']).m.mean()*100
print('\nF9 (0=Pazartesi, UTC)\n',q.sort_values('t',key=abs,ascending=False).head(8).round(4))
