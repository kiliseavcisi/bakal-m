"""7. tur B: formasyon girişi + P1 onay + P2 piyasa + P3 puan + P4 uyarlanan kol. AC=1 sınav."""
import sys,itertools; KY=sys.argv[1]; sys.argv=['x',KY]; from form import *; import form
YOL='/tmp/ar2/sis%s.pkl'%('_ac' if AC else ''); SA=3600000
def hazirla():
    d=yukle(); ham=pd.read_pickle(KY)[['coin','T','yon','tf']]; ham['T']=ham['T'].astype('int64')
    # P2: T'den önceki 24 saatte kapanan formasyonlarda long payı (saatlik)
    h=ham.drop_duplicates(['coin','T','yon']); k=h['T']//SA; n=int(k.max())+2; b=int(k.min()); L=np.bincount(k[h.yon>0]-b,minlength=n-b); S=np.bincount(k[h.yon<0]-b,minlength=n-b); cl,cs=np.r_[0,np.cumsum(L)],np.r_[0,np.cumsum(S)]; e=(d['T'].to_numpy(np.int64)//SA)-b; f=np.maximum(e-24,0); l=cl[e]-cl[f]; s=cs[e]-cs[f]; d['pay']=np.where(l+s>=30,l/np.maximum(l+s,1),np.nan); d['p2']=np.where(d.yon>0,d.pay,1-d.pay)
    # P1: aynı coin, (T-24s, T] içinde kaç ayrı dilimde aynı / ters yön
    d['ay']=0; d['te']=0; G_={c:v.sort_values('T') for c,v in ham.groupby('coin')}
    for c,v in d.groupby('coin'):
        q=G_[c]; t=q['T'].to_numpy(); y=q.yon.to_numpy(); tf=q.tf.astype('category').cat.codes.to_numpy(); a=np.searchsorted(t,v['T'].to_numpy(np.int64)-24*SA,'right'); z=np.searchsorted(t,v['T'].to_numpy(np.int64),'right')
        ay=[len(np.unique(tf[i:j][y[i:j]==w])) for i,j,w in zip(a,z,v.yon)]; te=[len(np.unique(tf[i:j][y[i:j]==-w])) for i,j,w in zip(a,z,v.yon)]; d.loc[v.index,'ay']=ay; d.loc[v.index,'te']=te
    with Pool(4) as p: Z=pd.concat(p.imap_unordered(oy,list(d.groupby('coin')),chunksize=2))
    d['buyuk']=d.tf.map(lambda x:pd.Timedelta(x.replace('w','W')) if 'w' in x else pd.Timedelta(x)).dt.total_seconds()>=4*3600
    return Z.join(d[['coin','T','yon','puan_','p2','ay','te','buyuk']],on='i').rename(columns={'yon':'y'})
def uyarla(Z):
    """P4: kol açık mı; yalnız E'den önce kapanan işlemler, 60 gün."""
    Z=Z[Z.R.notna()].copy(); Z['kol']=Z.c*4+(Z.y>0)*2+Z.buyuk; Z['ort']=np.nan
    for k,v in Z.groupby('kol'):
        t=sec(v).sort_values('B'); B=t.B.to_numpy(); C=np.r_[0,np.cumsum(t.R)]; e=v['T'].to_numpy(np.int64); j=np.searchsorted(B,e,'right'); i=np.searchsorted(B,e-60*G,'right'); n=j-i; Z.loc[v.index,'ort']=np.where(n>=30,(C[j]-C[i])/np.maximum(n,1),np.nan)
    Z=Z[Z.ort>=.02]; return Z.sort_values('ort',ascending=False).drop_duplicates('i')
def dene(Z,P):
    m=np.ones(len(Z),bool)
    if 1 in P: m&=(Z.ay>=3)&(Z.ay>Z.te)      # kendisi + en az 2 başka dilim
    if 2 in P: m&=Z.p2>=.5
    if 3 in P: m&=Z.puan_>=.8
    z=Z[m].reset_index(drop=True); return sec(uyarla(z)) if 4 in P else sec(z[z.c==2])
def yaz(P,x):
    n=12*len(YIL); print(f"{'+'.join('P%d'%k for k in P) or 'yalnız formasyon':>18}",oz(x,n),'|',' | '.join(f'{y}: %{100*(v.R>0).mean():.0f} {v.R.sum()/12:+.1f}R' for y in YIL if len(v:=x[pd.to_datetime(x.E,unit="ms").dt.year==y])),flush=True)
if __name__=='__main__':
    if os.path.exists(YOL): Z=pd.read_pickle(YOL)
    else: Z=hazirla().reset_index(drop=True); Z.to_pickle(YOL)
    KOM=[p for n in range(5) for p in itertools.combinations((1,2,3,4),n)] if not AC else [eval(os.environ['P'])]
    for P in KOM: yaz(P,dene(Z,P))
