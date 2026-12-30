"""Etiket ve seçim denemeleri; çift (long+short birlikte) işlem ölçümü."""
import sys; from ortak import *
import lightgbm as lgb
def hazir(yol='/tmp/ar2/pan.parquet'):
    D=pd.read_parquet(yol,columns=[k for k in __import__('pyarrow.parquet',fromlist=['x']).read_schema(yol).names if not(k[0]=='B' and k[1] in 'LS')]); D[D.select_dtypes('float32').columns]=D.select_dtypes('float32').replace([np.inf,-np.inf],np.nan); X=[k for k in D.columns if k not in('T','coin','y','s24') and not(k[0] in'RB' and k[1] in 'LS')]
    g=D.groupby('T'); Q=g[[k for k in X if k!='yas']].rank(pct=True).astype('float32'); M=D[['T']].join(g[['r24','r168','f1','sg24','al24','qa','r4']].median().add_prefix('m_'),on='T').iloc[:,1:]
    return D,np.hstack([D[X].to_numpy(np.float32),Q.to_numpy(np.float32),M.to_numpy(np.float32)])
def orta(D,x): return x-x.groupby(D['T']).transform('mean')
def etiket(D,k):
    if k=='ham1g': return D.groupby('T').y.rank(pct=True)-.5
    if k=='oyn1g': return orta(D,(D.y/D.s24).clip(-4,4))
    if k=='sira_oyn1g': return (D.y/D.s24).groupby(D['T']).rank(pct=True)-.5
    i=int(k[-1]); return orta(D,(D[f'RL{i}']-D[f'RS{i}'])/2)
pr=dict(objective='regression',learning_rate=.03,num_leaves=31,min_data_in_leaf=1000,feature_fraction=.3,bagging_fraction=.5,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=1,seed=1)
def tah(a):
    k,yil=a; y=Y[k]; tr=(T<ms(yil+'-01-01')-4*G)&~np.isnan(y); te=(T>=ms(yil+'-01-01'))&(T<ms(str(int(yil)+1)+'-01-01'))
    return k,te,lgb.train(pr,lgb.Dataset(F[tr],y[tr]),300).predict(F[te])
if __name__=='__main__':
    from multiprocessing import Pool
    D,F=hazir(); T=D['T'].to_numpy(); K=['ham1g','oyn1g','sira_oyn1g','R3','R5']; Y={k:etiket(D,k).to_numpy(float) for k in K}
    with Pool(4) as p: Z=p.map(tah,[(k,y) for k in K for y in('2022','2023')],chunksize=1)
    for k in K: D['p_'+k]=np.nan
    for k,te,v in Z: D.loc[te,'p_'+k]=v
    D=D[D.p_R3.notna()]; r=D[['p_'+k for k in K]].groupby(D['T']).rank(pct=True); D['p_ort']=r.mean(axis=1); D.to_pickle('/tmp/ar2/m2.pkl')
    yn=orta(D,(D.y/D.s24).clip(-4,4))
    for k in K+['ort']:
        s=D['p_'+k].groupby(D['T']).rank(pct=True); print('==',k,'kor %.3f'%s.corr(yn.groupby(D['T']).rank(pct=True)),' 1g oynaklık birimi üst/alt %%2: %+.3f %+.3f'%(yn[s>.98].mean(),yn[s<=.02].mean()))
        for q in(.02,.05):
            for i,b in((1,(1,1)),(2,(2,.5)),(3,(2,1)),(5,(3,1))):
                x=sec(pd.concat([pd.DataFrame({'coin':D.coin[m],'E':D['T'][m],'B':D[f'B{y}{i}'][m],'R':D[f'R{y}{i}'][m].astype(float)}) for y,m in(('L',s>1-q),('S',s<=q))]))
                print('  ',q,b,' || '.join(f"{a} {oz(x[(x.E>=ms(a+'-01-01'))&(x.E<ms(a+'-01-01')+365*G)],12)}" for a in('2022','2023')))
