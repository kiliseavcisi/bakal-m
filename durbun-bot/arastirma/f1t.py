"""F1: aynı sıralama, eski özellikler ile eski+yeni yan yana. Yarım yıllık ileri yürüyüş."""
from yeni import *; import m2,lightgbm as lgb,gc; from olay import cik
DN=['2022-07-01','2023-01-01','2023-07-01','2024-01-01']; K=['oyn1g','R3','R5']
def fit(a):
    set_,k,i,sd=a; b,e=ms(DN[i]),ms(DN[i+1]); y=Y[k]; tr=(T<b-4*G)&~np.isnan(y); te=(T>=b)&(T<e); A=F[:,:n0] if set_=='eski' else F
    p={**m2.pr,'num_threads':2,'seed':sd}; return set_,k,te,lgb.train(p,lgb.Dataset(A[tr],y[tr]),300).predict(A[te])
if __name__=='__main__':
    from yeni import YE
    D=pd.read_parquet('/tmp/ar2/pan3.parquet'); yk=YE+['oih']; D[D.select_dtypes('float32').columns]=D.select_dtypes('float32').replace([np.inf,-np.inf],np.nan)
    X=[k for k in D.columns if k not in('T','coin','y','s24',*yk) and not(k[0] in'RB' and k[1] in 'LS')]; g=D.groupby('T'); q=lambda ks:g[ks].rank(pct=True).to_numpy(np.float32)
    Mk=['r24','r168','f1','sg24','al24','qa','r4']; md=D[['T']].join(g[Mk].median().add_prefix('m_'),on='T').iloc[:,1:].to_numpy(np.float32); my=D[['T']].join(g[['do24','glz','tpz','prz']].median().add_prefix('m_'),on='T').iloc[:,1:].to_numpy(np.float32)
    F=np.hstack([D[X].to_numpy(np.float32),q([k for k in X if k!='yas']),md]); n0=F.shape[1]; F=np.hstack([F,D[yk].to_numpy(np.float32),q(yk),my]); T=D['T'].to_numpy(); Y={k:m2.etiket(D,k).to_numpy(np.float32) for k in K}; print(F.shape,n0,flush=True)
    with Pool(2) as p: Z=p.map(fit,[(s,k,i,sd) for sd in(2,3) for s in('eski','yeni') for k in K for i in range(3)],chunksize=1)
    w1=pd.read_pickle('/tmp/ar2/f1y.pkl'); J=[]; n=len(Z)//2
    yn=m2.orta(D,(D.y/D.s24).clip(-4,4)).groupby(D['T']).rank(pct=True); top={}
    for sd in(2,3):
        for s in('eski','yeni'):
            P=pd.DataFrame(np.nan,index=D.index,columns=K)
            for a,k,te,v in Z[(sd-2)*n:(sd-1)*n]:
                if a==s: P.loc[te,k]=v
            r=P.groupby(D['T']).rank(pct=True).mean(axis=1).where(P.R3.notna()).groupby(D['T']).rank(pct=True); top[s,sd]=r
    for s in('eski','yeni'):
        top[s,1]=w1['s_'+s]; o=sum(top[s,i] for i in(1,2,3)); top[s,'ort']=o.groupby(D['T']).rank(pct=True)
    for (s,sd),r in top.items():
        w=(r>.9)|(r<=.1); J.append(pd.DataFrame({'ad':f'{s}|{sd}','coin':D.coin[w],'T':D['T'][w],'s24':D.s24[w],'y':np.where(r[w]>.5,1,-1)}))
    with Pool(4) as p: O=pd.concat(p.imap_unordered(cik,list(pd.concat(J).groupby('coin')),chunksize=4))
    O.to_pickle('/tmp/ar2/f1y_tohum.pkl'); W={}
    for (a,c),x in O.groupby(['ad','c']):
        x=sec(x); s,sd=a.split('|'); ic=[round(top[s,int(sd) if sd!='ort' else sd][(T>=ms(b))&(T<ms(e))].corr(yn),3) for b,e in zip(DN,DN[1:])]
        print(a,'çıkış',c,oz(x,18),'dönemler',[round(x.R[(x.E>=ms(b))&(x.E<ms(e))].sum()/6,1) for b,e in zip(DN,DN[1:])],'ilişki',ic); W[a,c]=x.groupby(x.E//(7*G)).R.sum()
    for c in(0,1):
        for sd in(1,2,3,'ort'):
            f=W[f'yeni|{sd}',c].sub(W[f'eski|{sd}',c],fill_value=0); print('fark çıkış',c,'tohum',sd,'ayda %+.1fR t%+.1f'%(f.sum()/18,f.mean()/f.std()*len(f)**.5))
