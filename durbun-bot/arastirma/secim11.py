"""11. tur: formasyon girişini bütün ölçülerle seçmek, ileri yürüyüş."""
import sys; sys.path[:0]=['/tmp/ar2']; sys.argv=['x','/tmp/veriH/kurulum.pkl']
from form import *; import lightgbm as lgb
DN=['2022-07-01','2023-01-01','2023-07-01','2024-01-01']; PR=dict(objective='regression',num_leaves=15,min_data_in_leaf=1000,learning_rate=.03,feature_fraction=.5,bagging_fraction=.7,bagging_freq=1,verbose=-1,num_threads=4,max_bin=63)
def ust(T,p,pay,az=500):
    """T sıralı; p önceki 30 günün (T'den küçük anlar) tahminlerinin ilk `pay`ında mı"""
    import bisect; ok=np.zeros(len(T),bool); q=[]; a=b=0; i=0; n=len(T)
    while i<n:
        j=i
        while j<n and T[j]==T[i]: j+=1
        while a<i and T[a]<T[i]-30*G: q.pop(bisect.bisect_left(q,p[a])); a+=1
        if len(q)>=az:
            e=q[int(len(q)*(1-pay))]; ok[i:j]=p[i:j]>=e
        for k in range(i,j): bisect.insort(q,p[k])
        i=j
    return ok
if __name__=='__main__':
    Z=pd.read_pickle('/tmp/ar2/sis.pkl'); Z=Z[(Z.c==2)&Z.R.notna()].copy(); d=yukle(); Z=Z.join(d[['tf','hacim','risk','kurgu']],on='i'); Z['tf']=Z.tf.astype('category').cat.codes; Z['kurgu']=Z.kurgu.astype('category').cat.codes; Z['T']=Z['T'].astype('int64')
    D=pd.read_parquet('/tmp/ar2/pan.parquet'); D3=pd.read_parquet('/tmp/ar2/pan3.parquet'); D['coin']=D.coin.astype(str); D3['coin']=D3.coin.astype(str); D=D.merge(D3[['coin','T']+[k for k in D3 if k not in D]],on=['coin','T'],how='left')      # pan3'ün alıcı payı bozuk: düzeltilmiş pan esas
    X=[k for k in D.columns if k not in('T','coin','y','s24') and not(k[0] in 'RB' and k[1:2] in('L','S'))]; assert all(D[k].abs().max()<=1.0001 for k in('al4','al24','al168')); print('al24',D.al24.quantile([.01,.5,.99]).round(3).tolist(),len(X),'ölçü')
    D=D[['coin','T']+X].assign(coin=D.coin.astype(str)).rename(columns={'T':'Tp'}); D['Tp']=D.Tp.astype('int64'); Z['coin']=Z.coin.astype(str); Z=pd.merge_asof(Z.sort_values('T'),D.sort_values('Tp'),left_on='T',right_on='Tp',by='coin',tolerance=4*H); n0=len(Z); Z=Z[Z.Tp.notna()].reset_index(drop=True); print('giriş',n0,'->',len(Z),flush=True)
    Z['saat']=Z['T']//H%24; Z['gun']=Z['T']//G%7; OZ=X+['puan_','p2','ay','te','y','tf','kurgu','hacim','risk','saat','gun']; F=Z[OZ].replace([np.inf,-np.inf],np.nan).to_numpy(np.float32); Z['p']=np.nan; ob=0
    for a,b in zip(DN,DN[1:]):
        tr=(Z.B<ms(a)).to_numpy(); te=((Z['T']>=ms(a))&(Z['T']<ms(b))).to_numpy(); assert Z['T'][tr].max()<ms(a); m=[lgb.train({**PR,'seed':s},lgb.Dataset(F[tr],Z.R[tr]),300) for s in(1,2,3)]; Z.loc[te,'p']=np.mean([k.predict(F[te]) for k in m],0); ob=ob+m[0].feature_importance('gain'); print(a,'eğitim',tr.sum(),'deneme',te.sum(),'sıra ilişkisi %.3f'%Z.p[te].corr(Z.R[te],method='spearman'),flush=True)
    Q=Z[Z.p.notna()].reset_index(drop=True); print('en etkili',[OZ[i] for i in np.argsort(-ob)[:12]]); Q['u20'],Q['u10']=ust(Q['T'].to_numpy(),Q.p.to_numpy(),.2),ust(Q['T'].to_numpy(),Q.p.to_numpy(),.1); Q.to_pickle('/tmp/ar2/secim11.pkl'); bas=ms(DN[0])+30*G; Q=Q[Q['T']>=bas]; W0=None
    for ad,m in(('puan>=0,8',Q.puan_>=.8),('hepsi',Q.y!=0),('model ilk %20',Q.u20),('model ilk %10',Q.u10),('model %20 ve puan>=0,8',Q.u20&(Q.puan_>=.8)),('model %20 long',Q.u20&(Q.y>0)),('model %20 short',Q.u20&(Q.y<0))):
        x=sec(Q[m]); w=x.groupby(x['T']//(7*G)).R.sum(); W0=w if W0 is None else W0; f=w.sub(W0,fill_value=0); print(f'{ad:>24}',oz(x,17),'| fark t%+.1f'%(f.mean()/f.std()*len(f)**.5 if f.std()>0 else 0),'|',' '.join('%+.1fR(%%%.0f)'%(v.R.sum()/n,100*(v.R>0).mean()) for a,b,n in zip(DN,DN[1:],(5,6,6)) if len(v:=x[(x['T']>=ms(a))&(x['T']<ms(b))])))
