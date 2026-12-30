"""DONMUŞ KURAL: üç etiketli sıralama (oyn1g,R3,R5), 4 saatte bir, üst/alt %5, stop 2x24s oynaklık, hedef 0,4 stop, en çok 7 gün, coinde 1 işlem."""
from m2 import *; import m2,gc,sys; from multiprocessing import Pool
YIL=['2024','2025','2026'] if AC else ['2022','2023']; KUR=(3.,.35,10)
def cik(a):
    s,x=a; t,o,h,l,c,q,b,ft,fc=oku(s); n=len(x); out=[]; TT=x['T'].to_numpy(); y=x.yo.to_numpy()
    for g,geç in((0,M5),(1,3*M5)):
        u=np.clip(KUR[0]*x.s24.to_numpy(float),.015,.45); R,B,E=oyna(t,o,h,l,c,ft,fc,TT+geç,y,np.zeros(n),H,u,u*KUR[1],np.full(n,KUR[2]*G),MAS,SON-5*M5)
        out.append(pd.DataFrame({'gec':g,'coin':s,'E':np.where(E>0,E,TT+geç),'B':B,'R':R,'y':y,'q':x.q.to_numpy(),'u':u}))
    return pd.concat(out)
def isaret(a):
    """Açık işlemler her gün 00:00'da fiyatlanır."""
    s,x=a; X=oku(s); t,o,c=X[0],X[1],X[4]; d={}
    for E,B,R,y,u in zip(x.E,x.B,x.R,x.y,x.u):
        e=o[min(np.searchsorted(t,E),len(t)-1)]; k=E//G+1; once=0.
        while k*G<B: 
            j=max(np.searchsorted(t,k*G)-1,0); v=y*(c[j]/e-1)/u; d[k]=d.get(k,0)+v-once; once=v; k+=1
        d[k]=d.get(k,0)+R-once
    return d
def gunluk(x):
    with Pool(4) as p: Z=p.map(isaret,list(x.groupby('coin')))
    S=pd.Series(0.,index=range(int(x.E.min()//G),int(x.B.max()//G)+2))
    for d in Z:
        for k,v in d.items(): S[k]+=v
    return S
if __name__=='__main__':
    D,F=hazir('/tmp/ar2/pan%s.parquet'%('_ac' if AC else '')); T=D['T'].to_numpy(); K=['oyn1g','R3','R5']; Y={k:etiket(D,k).to_numpy(np.float32) for k in K}; D=D[['coin','T','s24']].copy(); gc.collect(); m2.T,m2.F,m2.Y=T,F,Y; m2.pr['num_threads']=2
    AY=[{},dict(num_leaves=12,learning_rate=.03,min_data_in_leaf=3000,lambda_l2=200),dict(num_leaves=80,min_data_in_leaf=2000,feature_fraction=.15)]; tp=0; ok=None
    for ek in AY:
        m2.pr.update(dict(num_leaves=31,learning_rate=.03,min_data_in_leaf=1000,feature_fraction=.3,lambda_l2=50)); m2.pr.update(ek)
        with Pool(2) as p: Z=p.map(tah,[(k,y) for k in K for y in YIL],chunksize=1)
        P=pd.DataFrame(np.nan,index=D.index,columns=K)
        for k,te,v in Z: P.loc[te,k]=v
        tp=tp+P.groupby(D['T']).rank(pct=True).mean(axis=1)/3; print('model bitti',flush=True)
    ok=P.R3.notna(); del m2.F,F; D=D[ok]; s=tp[ok].groupby(D['T']).rank(pct=True); w=(s>.9)|(s<=.1); D.assign(p=tp[ok]).to_pickle('/tmp/ar2/tah%s.pkl'%('_ac' if AC else ''))
    J=pd.DataFrame({'coin':D.coin[w].astype(str),'T':D['T'][w],'s24':D.s24[w],'yo':np.where(s[w]>.5,1,-1),'q':np.where(s[w]>.5,1-s[w],s[w])})
    with Pool(4) as p: Z=pd.concat(p.imap_unordered(cik,list(J.groupby('coin'))))
    Z.to_pickle('/tmp/ar2/son%s.pkl'%('_ac' if AC else '')); print('coin/an',D.groupby([D['T']//(365*G)]).apply(lambda z:len(z)/z['T'].nunique()).round(0).tolist())
    for ad,q,g in(('ASIL %10',.1,0),('15 dk gecikme',.1,1),('ikincil %5',.05,0)):
        x=sec(Z[(Z.gec==g)&(Z.q<=q+1e-9)]); ay=(x.E.max()-x.E.min())/G/30.44; print('\n==',ad,'| tümü',oz(x)); 
        for a in YIL: v=x[(x.E>=ms(a+'-01-01'))&(x.E<ms(str(int(a)+1)+'-01-01'))]; print('  ',a,oz(v),'| long',oz(v[v.y>0]),'| short',oz(v[v.y<0]))
        S=gunluk(x); e=S.cumsum(); A=np.sort(x.E.to_numpy()); Bz=np.sort(x.B.to_numpy()); ac=np.arange(1,len(A)+1)-np.searchsorted(Bz,A,'right'); mo=S.groupby(pd.to_datetime(S.index*G,unit='ms').to_period('M')).sum()
        print('   günlük fiyatlanan düşüş %.0fR, yıllık Sharpe %.2f, açık işlem ort %d en çok %d, ay: 40R+ %d/%d, zararlı %d, en kötü %.0fR, medyan %.0fR'%((e.cummax()-e).max(),S.mean()/S.std()*365**.5,ac.mean(),ac.max(),(mo>=40).sum(),len(mo),(mo<0).sum(),mo.min(),mo.median())); print('   maliyet %%0,10: %+.1f, %%0,20: %+.1f R/ay'%tuple((x.R+k/x.u).sum()/ay for k in(.0005,-.0005)))
        if q==.1 and g==0: print('  ',mo.round(0).astype(int).to_dict().__str__().replace("Period('",'').replace("', 'M')",''))
