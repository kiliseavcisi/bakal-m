"""Fikir 3: coinleri birbirine göre sıralama. 4 saatte bir özellik + üç bariyerli sonuç. Yalnız kapanan mumlar."""
from ortak import *
from multiprocessing import Pool
BA=[(1.,.5),(1.,1.),(2.,.5),(2.,1.),(3.,.5),(3.,1.)]        # stop: 24 saatlik oynaklık katı; hedef: stop katı
def saat(X):
    t,o,h,l,c,q,b,ft,fc=X
    s=pd.DataFrame({'k':t//H,'h':h,'l':l,'c':c,'q':q,'b':b}).groupby('k').agg(h=('h','max'),l=('l','min'),c=('c','last'),q=('q','sum'),b=('b','sum'))
    return s.reindex(np.arange(s.index[0],s.index[-1]+1))
def bir(s):
    X=oku(s)
    if X is None or s=='BTCUSDT': return None
    t,o,h,l,c,q,b,ft,fc=X; S=saat(X); L=np.log(S.c); r=L.diff(); btc=BT.reindex(S.index); rb=btc.diff(); f={}
    sg=np.sqrt((r**2).rolling(168,min_periods=100).mean()); f['sig']=sg
    be=(r*rb).rolling(336,min_periods=168).mean()/(rb**2).rolling(336,min_periods=168).mean(); f['beta']=be
    for n in(1,4,12,24,72,168,336,720): 
        x=L-L.shift(n); f[f'r{n}']=x/(sg*n**.5); f[f'e{n}']=(x-be*(btc-btc.shift(n)))/(sg*n**.5)
    for n in(24,168,720): 
        hi,lo=S.h.rolling(n,min_periods=n//2).max(),S.l.rolling(n,min_periods=n//2).min(); f[f'yer{n}']=(S.c-lo)/(hi-lo); f[f'tep{n}']=np.log(S.c/hi)/(sg*n**.5)
    q24=S.q.rolling(24).sum(); f['q24']=np.log(q24.clip(lower=1)); f['qa']=np.log(q24.clip(lower=1)/(S.q.rolling(720,min_periods=200).sum()/30).clip(lower=1)); f['q4']=np.log(S.q.rolling(4).sum().clip(lower=1)*6/q24.clip(lower=1))
    for n in(4,24,168): f[f'al{n}']=S.b.rolling(n).sum()/S.q.rolling(n).sum()-.5
    f['sg24']=np.sqrt((r**2).rolling(24).mean())/sg; f['am']=(r.abs()/S.q.clip(lower=1)).rolling(168,min_periods=100).mean().mul(1e9).pipe(np.log); f['cev']=((S.h-S.l)/S.c).rolling(24).mean()/sg; f['max']=r.rolling(168,min_periods=100).max()/sg; f['min']=r.rolling(168,min_periods=100).min()/sg
    T=(S.index.to_numpy()+1)*H; j=np.searchsorted(ft,T-1,'right'); f['f1']=np.where(j>0,fc[j]-fc[np.maximum(j-1,0)],np.nan); f['f3g']=fc[j]-fc[np.searchsorted(ft,T-3*G,'right')]; f['f14g']=fc[j]-fc[np.searchsorted(ft,T-14*G,'right')]
    f['yas']=(T-t[0])/G
    for n in(1440,2160): x=L-L.shift(n); f[f'r{n}']=x/(sg*n**.5); f[f'e{n}']=(x-be*(btc-btc.shift(n)))/(sg*n**.5)
    ei=r-be*rb; f['eis']=ei.rolling(168,min_periods=100).std()/sg; f['eis30']=np.log(ei.rolling(720,min_periods=200).std()); f['carp']=r.rolling(168,min_periods=100).skew(); f['carp30']=r.rolling(720,min_periods=200).skew()
    lq=np.log(S.q.clip(lower=1)); f['kfh']=r.rolling(168,min_periods=100).corr(lq); f['oto']=r.rolling(168,min_periods=100).corr(r.shift(1)); f['sgsg']=np.log(sg/np.sqrt((r**2).rolling(720,min_periods=200).mean()))
    f['e24g']=(L.shift(24)-L.shift(168)-be*(btc.shift(24)-btc.shift(168)))/(sg*12); f['e168g']=(L.shift(168)-L.shift(720)-be*(btc.shift(168)-btc.shift(720)))/(sg*23.5)
    dd=(L-L.shift(24)); f['yukgun']=(np.sign(dd)).rolling(720,min_periods=200).mean(); f['ayrik']=np.sign(L-L.shift(720))*(np.sign(r).rolling(720,min_periods=200).mean()); f['fz']=pd.Series(f['f3g'],index=S.index)-pd.Series(f['f14g'],index=S.index)*3/14; f['q7']=np.log((S.q.rolling(168,min_periods=100).sum()/7).clip(lower=1)/(S.q.rolling(720,min_periods=200).sum()/30).clip(lower=1))
    assert all(f[f'al{n}'].abs().max()<=.5001 for n in(4,24,168)),(s,'alıcı payı 0-1 dışında')
    D=pd.DataFrame(f,index=S.index).astype('float32'); D['T']=T; D['s24']=sg*24**.5; m=(T%(4*H)==0)&(q24.to_numpy()>=5e6)&(S.index-S.index[0]>=168)&(sg>.0005).to_numpy()&S.c.notna().to_numpy(); D=D[m]; n=len(D)
    if n<50: return None
    TT=D['T'].to_numpy(); kes=SON-5*M5; z=np.zeros(n); su=np.full(n,3*G)
    for i,(st,he) in enumerate(BA):
        for y in(1,-1):
            u=np.clip(st*D.s24.to_numpy(float),.02,.45); R,B,E=oyna(t,o,h,l,c,ft,fc,TT+M5,np.full(n,y),z,H,u,u*he,su,MAS,kes); a='L' if y>0 else 'S'; D[f'R{a}{i}']=R.astype('float32'); D[f'B{a}{i}']=B
    i0=np.searchsorted(t,TT+M5); i1=np.searchsorted(t,TT+G); ok=(i1<len(t))&(i0<len(t)); D['y']=np.where(ok,np.log(c[np.minimum(i1,len(t)-1)]/o[np.minimum(i0,len(t)-1)]),np.nan).astype('float32'); D['coin']=s; return D.reset_index(drop=True)
def basla():
    global BT; X=oku('BTCUSDT'); BT=np.log(saat(X).c)
if __name__=='__main__':
    basla(); C=coinler()
    with Pool(4,basla) as p: Z=[z for z in p.imap_unordered(bir,C,chunksize=2) if z is not None]
    D=pd.concat(Z,ignore_index=True); D['coin']=D.coin.astype('category'); D=D.sort_values(['T','coin'],kind='stable').reset_index(drop=True); D.to_parquet('/tmp/ar2/pan%s.parquet'%('_ac' if AC else '')); print(D.shape,D.coin.nunique(),pd.to_datetime(D['T'].max(),unit='ms'))
