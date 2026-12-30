from cikis import *; import heapq
CK={'temel':None,'A05':(.5,14),'A1':(1.,14),'A2':(2.,14),'A1k':(1.,2),'A2k':(2.,2)}
def b2(a):
    s,x=a; X=g.oku(s,g.VERI5); m=X[0]<SON; t,o,h,l,c=[z[m] for z in X[:5]]; R=np.full((len(x),len(CK)),np.nan); B=np.zeros((len(x),len(CK)),np.int64); bos=np.zeros(0,np.int64); ek=np.zeros(2)
    for q,(T,y,st,ic,ms0) in enumerate(zip(x['T'],x.yon,x.stop,x.ic,x.ms)):
        i=np.searchsorted(t,T)
        if i>=len(t) or t[i]-T>g.SAAT or not y*(o[i]-st)>0: continue
        for k,v in enumerate(CK.values()):
            tp,gu,pa=(*(g.UZUN if ic>0 else (8.,g.SURE)),g.TP1_PAY) if v is None else (*v,0.); R[q,k],B[q,k]=sim(t,o,h,l,c,T,o[i],st,y,tp,gu,pa,g.MASRAF,g.FONLAMA,0,True,bos,bos,ms0,ek)
    return x.index.to_numpy(),R,B
def port(x,R,B,cap,kapali=None):
    """x zamana göre sıralı. kapali: coin en az bu ana kadar yeniden açılmaz."""
    ac=[]; dolu={}; al=[]; kac=0
    for i,(s,T,r,b) in enumerate(zip(x.coin,x['T'],R,B)):
        if r!=r: continue
        while ac and ac[0]<=T: heapq.heappop(ac)
        if dolu.get(s,0)>T: continue
        if len(ac)>=cap: kac+=1; continue
        heapq.heappush(ac,b); dolu[s]=b if kapali is None else max(b,kapali[i]); al.append(i)
    return np.array(al),kac
if __name__=='__main__':
    d,x,_=yukle(); x=x[x.kurgu!='genis'].sort_values(['T','hacim'],ascending=[True,False],kind='stable').drop_duplicates(['coin','T']); print('giriş adayı',len(x)); yer=pd.Series(np.arange(len(x)),index=x.index); R=np.full((len(x),len(CK)),np.nan); B=np.zeros((len(x),len(CK)),np.int64)
    with Pool(4) as p:
        for i,r,b in p.imap_unordered(b2,[(s,v) for s,v in x.groupby('coin')],chunksize=2): q=yer[i].to_numpy(); R[q],B[q]=r,b
    P=[('20-21','2020-01-01','2022-01-01',24),('22-23','2022-01-01','2024-01-01',24)]+([('24-26','2024-01-01','2026-12-01',35)] if AC else []); T=x['T'].to_numpy()
    for cap in(50,20):
        W={}; print(f'\n#### en çok {cap} açık işlem ({cap}R)')
        for k,ad in list(enumerate(CK))+[(2,'A1 yeniden giriş yok'),(3,'A2 yeniden giriş yok')]:
            al,kac=port(x,R[:,k],B[:,k],cap,B[:,0] if 'yok' in ad else None); v=pd.DataFrame({'T':T[al],'bitis':B[al,k],'R':R[al,k]}); W[ad]=v.groupby(v['T']//(7*G)).R.sum(); f=W[ad].sub(W['temel'],fill_value=0); print(f'{ad} | kaçan giriş ayda {kac/(48+35*AC):.0f}')
            for n,a,b,m in P:
                z=v[(v['T']>=ms(a))&(v['T']<ms(b))]; ki=((z.bitis-z['T']).sum()/G)/(m*30.44); u=f[(f.index>=ms(a)//(7*G))&(f.index<ms(b)//(7*G))]; print('   ',n,oz(z,m),f'| kilitli ort {ki:.0f}R, kilitli R başına günde {100*z.R.sum()/(m*30.44)/ki:+.2f}% | temele fark {u.sum()/m:+.1f}R/ay t{u.mean()/u.std()*len(u)**.5 if u.std()>0 else 0:+.1f}')
