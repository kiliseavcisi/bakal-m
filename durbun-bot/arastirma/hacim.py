"""8. tur: küçük dilim x kutu hacmi x coin hacmi x çıkış. Aynı girişler (alcik.py), 50 yer."""
from alcik import *
if __name__=='__main__':
    d=pd.read_pickle('/tmp/veri/kurulumlar.pkl'); d=d[(d['T']<SON)&(d.kurgu!='genis')&d.stop.notna()&d.R.notna()]; d['ms']=d.tf.map(g.TF).astype('int64'); print('hacim eşiği',d.hacim.min().round(2),'dağılım',d.hacim.quantile([.25,.5,.75,.9,.97]).round(2).to_dict())
    x=d.sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T']); yer=pd.Series(np.arange(len(x)),index=x.index); R=np.full((len(x),len(CK)),np.nan); B=np.zeros((len(x),len(CK)),np.int64)
    with Pool(4) as p:
        for i,r,b in p.imap_unordered(b2,[(s,v) for s,v in x.groupby('coin')],chunksize=2): q=yer[i].to_numpy(); R[q],B[q]=r,b
    # coin hacmi: son 30 günün ortalama günlük USDT hacmi
    def gun(s):
        z=pd.read_parquet(f'/tmp/veri/{s}.parquet',columns=['t','c','v']); q=(z.c*z.v).groupby(z.t//G).sum(); return q.rolling(30,min_periods=10).mean().shift(1)
    Q={s:gun(s) for s in x.coin.unique()}; x=x.assign(ch=[Q[s].get(T//G,np.nan) for s,T in zip(x.coin,x['T'])]); pd.to_pickle((x,R,B),'/tmp/ar2/hacim.pkl')
    P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]; H1=3600000; ad=list(CK); tr=x.e200.to_numpy()>0
    def g_(etiket,m,ks=(0,1,2,3)):
        i=np.flatnonzero(m); xx=x.iloc[i]; T=xx['T'].to_numpy(); out=[]
        for k in ks:
            al,_=port(xx,R[i,k],B[i,k],50); v=pd.DataFrame({'T':T[al],'bitis':B[i,k][al],'R':R[i,k][al]}); s=[]
            for n,a,b,mm in P:
                z=v[(v['T']>=ms(a))&(v['T']<ms(b))]; s.append(f"{len(z)/mm:4.0f}/ay %{100*(z.R>0).mean():2.0f} {z.R.mean():+.3f} {z.R.sum()/mm:+6.1f}R" if len(z)>30 else 'az')
            out.append(f'{ad[k]:>5}: '+' | '.join(s))
        print(f'\n{etiket}  (2020-21 | 2022-23)\n   '+'\n   '.join(out))
    h=x.hacim.to_numpy(); mz=x.ms.to_numpy(); ch=x.ch.to_numpy()
    for dn,md in(('küçük dilim <=1s',mz<=H1),('küçük dilim 1-4s',(mz>H1)&(mz<4*H1)),('büyük dilim >=4s',mz>=4*H1)):
        for hn,mh in(('kutu hacmi 1,5-2x',(h<2)),('2-3x',(h>=2)&(h<3)),('3-5x',(h>=3)&(h<5)),('>=5x',h>=5)): g_(f'{dn}, {hn}, trend yönünde',md&mh&tr)
    for hn,mh in(('coin <10M$',ch<1e7),('10-50M$',(ch>=1e7)&(ch<5e7)),('>=50M$',ch>=5e7)): g_(f'küçük dilim <4s, {hn}, trend yönünde',(mz<4*H1)&mh&tr)
    g_('küçük dilim <4s, kutu >=3x ve coin >=50M$, trend yönünde',(mz<4*H1)&(h>=3)&(ch>=5e7)&tr,(0,1,2,3,4,5))
