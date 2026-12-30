"""F2-F5: olay fikirleri, 2022-23. Her hücre bir deneme."""
from yeni import *
CI=((3.,.35,10),(2.,1.,7))
def cik(a):
    s,x=a; X=oku(s); t,o,h,l,c,q,b,ft,fc=X; n=len(x); out=[]
    for i,(st,he,g) in enumerate(CI):
        u=np.clip(st*x.s24.to_numpy(float),.015,.45); R,B,E=oyna(t,o,h,l,c,ft,fc,x['T'].to_numpy()+M5,x.y.to_numpy(),np.zeros(n),H,u,u*he,np.full(n,g*G),MAS,SON-5*M5); out.append(pd.DataFrame({'ad':x.ad.to_numpy(),'c':i,'coin':s,'E':E,'B':B,'R':R,'y':x.y.to_numpy()}))
    return pd.concat(out)
def olaylar(D):
    """r4: 4 saatlik getiri, saatlik oynaklık x karekök(4) biriminde -> günlük birime çevrilir."""
    r4=D.r4*(4/24)**.5; r24=D.r24; g=D.groupby('coin',sort=False); O={}; i=np.sign
    for e in(.7,1.2):
        m=r4.abs()>=e; 
        for p in(.05,.10): O[f'F2 hareket {e} poz -{p:.0%}']=(m&(D.do4<=-p),-i(r4))
        O[f'F2 kontrol {e} poz düşmedi']=(m&(D.do4>-.01),-i(r4))
    for e in(2,3):
        m=D.glz.abs()>=e; O[f'F3 kalabalık z{e}']=(m,-i(D.glz)); O[f'F3 z{e} + büyükler ters']=(m&(D.glz*D.tpz<0)&(D.tpz.abs()>=1),-i(D.glz)); O[f'F3 büyükleri izle z{e}']=(D.tpz.abs()>=e,i(D.tpz))
    s1,d1=r24.groupby(D.coin).shift(1),D.do24.groupby(D.coin).shift(1); ar=D['T']-g['T'].shift(1)==4*H
    for e in(.1,.2): O[f'F4 birikme {e:.0%}']=(ar&(d1>=e)&(s1.abs()<.6)&(r4.abs()>=.5),i(r4)); 
    O['F4 kontrol birikme yok']=(ar&(d1.abs()<.03)&(s1.abs()<.6)&(r4.abs()>=.5),i(r4))
    for e in(3,5): O[f'F5 prim z{e}']=((D.prz.abs()>=e)&(D.pr.abs()>=.001),-i(D.prz))
    for e in(.1,.2): O[f'F2b 24s poz -{e:.0%}, düşüşte al/yükselişte sat']=((D.do24<=-e)&(r24.abs()>=1),-i(r24)); O[f'F4b 24s poz +{e:.0%}, hareketi izle']=((D.do24>=e)&(r24.abs()>=1),i(r24))
    return pd.concat([pd.DataFrame({'ad':k,'coin':D.coin[m],'T':D['T'][m],'s24':D.s24[m],'y':y[m].astype(np.int64)}) for k,(m,y) in O.items()],ignore_index=True)
def olc(D):
    J=olaylar(D)
    with Pool(4) as p: return pd.concat(p.imap_unordered(cik,list(J.groupby('coin')),chunksize=4),ignore_index=True)
if __name__=='__main__':
    D=pd.read_parquet('/tmp/ar2/pan3.parquet'); D=D[D['T']>=ms('2022-01-01')].reset_index(drop=True); Z=olc(D); Z.to_pickle('/tmp/ar2/olay.pkl')
    for (ad,c),x in Z.groupby(['ad','c'],sort=False):
        x=sec(x); print(f'\n{ad} | çıkış {CI[c]}',*[f'\n    {y} '+oz(x[(x.E>=ms(f"{y}-01-01"))&(x.E<ms(f"{y+1}-01-01"))],12) for y in(2022,2023)],'\n    long ',oz(x[x.y>0],24),'\n    short',oz(x[x.y<0],24))
