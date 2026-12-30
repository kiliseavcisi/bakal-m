"""21. tur: paylaşılan işlemin formasyonlarıyla kutudan kutuya. python form21.py [kur] (ARASTIRMA_70_40.md)"""
import sys; KUR='kur' in sys.argv; sys.argv=['x']; from kume19 import *; from kume_olcum import benzer
from yalniz20 import sec as yer_sec
KR={'F1':((2,3,4),None),'F2':((2,3,4),benzer)}
def coin21(a):
    s,yer,b0,b1=a; X=g.oku(s,Path(yer)); t,o,h,l,c,v=X[:6]; F=[]
    if len(t)<90*96: return []
    for m in DL:
        A=g.topla(t,o,h,l,c,v,m); f=np.vstack([g.formlar(*A[1:5]),g.yutan(*A[1:5])]); F.append(np.c_[A[0][f[:,0].astype(int)]+m,f[:,2:5],np.full(len(f),m),f[:,1]])
    F=np.vstack(F); F=F[np.argsort(F[:,0],kind='stable')]; T,y=F[:,0].astype(np.int64),F[:,1].astype(np.int64); al,us=F[:,2].copy(),F[:,3].copy(); Y,B,D=ilk(t,h,l,c,T,y,al,us,60*G)
    Z=[f.astype(float) if j else f for j,f in enumerate(g.oku(s,Path(yer)/'5m')[:5])]; t5,o5,h5,l5,c5=Z; out=[]
    for ad,(izin,sart) in KR.items():
        r=np.random.default_rng(sum(map(ord,s)))
        for i,y,e,rs,hd,N in girisler(t,o,Y,B,D,al,us,F[:,4],F[:,5],izin,sart):
            if not b0<=t[i]<b1 or hd<1.5: continue
            j=dolum(t5,h5,l5,np.searchsorted(t5,t[i]),e,rs,y,t[i]+4*SA)
            if j<0: continue
            jk=j+int(r.integers(288,2016)); w=[]
            for q,p,f in((j,e,True),(jk,o5[jk] if jk<len(t5) else 0,False)):
                if q>=len(t5): w+=[np.nan,0]; continue
                R,b=cikis(t5,h5,l5,c5,q,p,rs,y,float(hd),14,f); w+=[R-(g.FONLAMA*(b-t5[q])/G/rs if y>0 else 0),b]
            out.append((ad,s,int(t5[j]),y,e,rs,hd,N,*w))
    return out
if __name__=='__main__':
    if KUR:
        P=[(p.stem,k,ms(a),ms(b)) for k,a,b in(('/tmp/veri','2020-01-01','2022-01-01'),('/tmp/sv/v','2022-01-01','2026-12-01')) for p in sorted(Path(k).glob('*USDT.parquet'))]
        with Pool(4) as q: pd.DataFrame([w for z in q.imap_unordered(coin21,P,chunksize=3) for w in z],columns=['kr','coin','T','yon','giris','risk','hd','N','R','bitis','K','_']).to_pickle('/tmp/sv/f21.pkl')
    d=pd.read_pickle('/tmp/sv/f21.pkl'); d=d[d.coin.isin(g.liste())].sort_values(['T','N','coin'],ascending=[True,False,True],kind='stable').reset_index(drop=True); d['sira']=-d.N
    from spot_vadeli_olc import oz
    for k in KR:
        for ad,m in(('iki yön',d.yon!=0),('long: alıcıdan gir satıcıda çık',d.yon>0),('short: satıcıdan gir alıcıda çık',d.yon<0)):
            x=yer_sec(d[(d.kr==k)&m],20); print(k,ad); [print('  ',n,oz(z,mm),f'| rastgele an {z.K.mean():+.3f}R') for n,p,q,mm in(('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24),('24-26','2024-01-01','2027-01-01',35)) for z in[x[(x['T']>=ms(p))&(x['T']<ms(q))]]]
            w=x[x['T']<ms('2024-01-01')]; f=(w.R-w.R.mean()).groupby(w['T']//(7*G)).sum(); print('   2020-23 t%+.2f'%(w.R.sum()/np.sqrt((f**2).sum())))
