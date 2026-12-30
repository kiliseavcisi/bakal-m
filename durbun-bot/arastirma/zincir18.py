"""18. tur: python zincir18.py [sinav KURAL R0|R5] (ARASTIRMA_70_40.md)"""
import sys; import numpy as np, pandas as pd
SA=3_600_000; G=24*SA; KUR=['E1','E2','E3','E4']
def ekle(d,dk):
    """d: coin,yon,T,R0,B0; dk: dilim (ms). E1-E4 sütunlarını ekler; yalnız T anında bilinenlerle"""
    E=np.zeros((len(d),4),bool); d=d.reset_index(drop=True); dk=np.asarray(dk)
    for _,x in d.groupby(['coin','yon']):
        ix=x.index.to_numpy(); T,B,R=x['T'].to_numpy(),x.B0.to_numpy(),x.R0.to_numpy(); k=dk[ix]; ok=~np.isnan(R)
        o=np.argsort(np.where(ok,B,1<<62),kind='stable'); Bo=B[o][:ok.sum()]; Ro=R[o][:ok.sum()]
        j=np.searchsorted(Bo,T,'right')-1; v=(j>=0)&(len(Bo)>0)
        if len(Bo): v&=Bo[np.maximum(j,0)]>=T-7*G; r=Ro[np.maximum(j,0)]; E[ix,0]=v&(r>0); E[ix,1]=v&(r<=0)
        for q,(alt,kuc,sure) in enumerate(((4*SA,SA,2*G),(12*SA,4*SA,7*G))):
            b=np.flatnonzero(k>=alt); Tb,Bb=T[b],B[b]; s=np.argsort(Tb,kind='stable'); Tb,Bb=Tb[s],Bb[s]
            for i in np.flatnonzero(k<kuc):
                a,z=np.searchsorted(Tb,T[i]-sure),np.searchsorted(Tb,T[i]); E[ix[i],2+q]=z>a and (Bb[a:z]>T[i]).any()
    return d.assign(**{n:E[:,i] for i,n in enumerate(KUR)})
def main():
    SV=sys.argv[1:]; sys.argv=['x','','v']; from spot_vadeli import g
    from spot_vadeli_olc import oz
    d=pd.read_pickle('/tmp/sv/f14.pkl'); d=d if SV else d[d.dn!='c']; d=ekle(d,d.tf.map(g.TF)); ct=lambda q:q.R.sum()/np.sqrt(((q.R-q.R.mean()).groupby(q['T']//(7*G)).sum()**2).sum())
    for R,b in(('R0','B0'),('R5','B5')):
        x=d[d[R].notna()].assign(R=lambda q:q[R],bitis=lambda q:q[b])
        for k in['hepsi']+KUR:
            if SV and (k,R)!=(SV[1],SV[2]): continue
            q=g.sec(x if k=='hepsi' else x[x[k]]); print(R,k,*[f'| {n} {oz(q[q.dn==n],m)}' for n,m in(('a',24),('b',24),('c',35)) if (q.dn==n).any()],f'| t{ct(q):+.2f}')
if __name__=='__main__': main()
