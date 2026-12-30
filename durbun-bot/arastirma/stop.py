"""Stop incelemesi: kutu_13 işlemleri, 2020-23, 5m mum."""
from cikis import *; import cikis as C
def son_(a):
    s,x=a; X=g.oku(s,g.VERI5); t,o,h,l,c=X[:5]; out=[]
    for i,T,y,st,b in zip(x.index,x['T'],x.yon,x.stop,x.bitis):
        j=np.searchsorted(t,T); e=o[j]; k=np.searchsorted(t,b); z=min(k+864,len(t)); r=abs(e-st); u=(h[k:z].max()-e if y>0 else e-l[k:z].min())/r if z>k else np.nan; w=(st-l[k:z].min() if y>0 else h[k:z].max()-st)/r if z>k else np.nan
        out.append((i,u,w))
    return out
d,x,t=yukle(); S=pd.read_pickle('/tmp/ar2/cikis.pkl')['temel']; tg=dict(list(t.groupby('coin'))); S=S[S.kurgu!='genis'].copy()
with Pool(4) as p:
    K={i:tuple(k) for ix,r,b,ks in p.imap_unordered(bir,[(s,v,tg[s]) for s,v in S.groupby('coin')]) for i,k in zip(ix,ks)}
    U={i:(u,w) for q in p.imap_unordered(son_,[(s,v) for s,v in S[S.R<0].groupby('coin')]) for i,u,w in q}
S['en']=[K[i][0] for i in S.index]; S['s']=[int(K[i][1]) for i in S.index]; print('sonuç payı (0 stop,1 TP1 sonrası girişte,3 hedef,4 süre):',S.s.value_counts(normalize=True).round(3).to_dict(),'| R:',S.groupby('s').R.agg(['sum','mean']).round(2).to_dict())
Z=S[S.s==0].copy(); Z['sure']=(Z.bitis-Z['T'])/3600000; Z['u']=[U[i][0] for i in Z.index]; Z['w']=[U[i][1] for i in Z.index]
print('stop olan',len(Z),'medyan süre sa %.0f'%Z.sure.median(),'ilk 4 saatte %.0f%%'%(100*(Z.sure<4).mean()),'ilk günde %.0f%%'%(100*(Z.sure<24).mean()))
print('stoptan önce görülen en iyi kâr: <0,25R %.0f%% | 0,25-0,5 %.0f%% | 0,5-1 %.0f%%'%tuple(100*((Z.en>=a)&(Z.en<b)).mean() for a,b in((-9,.25),(.25,.5),(.5,1.01))))
print('stoptan sonra 3 günde: girişe dönen %.0f%%, +1R gören %.0f%%, stopun ötesine en az 1R daha giden %.0f%%'%(100*(Z.u>=0).mean(),100*(Z.u>=1).mean(),100*(Z.w>=1).mean()))
S['dilim']=pd.cut(S.ms/3600000,[0,1,4,12,24,72,999],labels=['<=1s','1-4s','4-12s','12-24s','1-3g','>3g']); S['stop%']=pd.qcut(S.risk,4).astype(str); S['yil']=pd.to_datetime(S['T'],unit='ms').dt.year; S['saat']=pd.to_datetime(S['T'],unit='ms').dt.hour//4*4
for k in('dilim','yon','kurgu','stop%','saat','yil','puan'): print(S.groupby(k,observed=True).agg(n=('R','size'),stop=('s',lambda v:round((v==0).mean(),2)),R=('R','mean'),toplam=('R','sum')).round(2).T.to_string())
