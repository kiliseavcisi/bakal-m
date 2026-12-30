"""F6: kutu_13 girişlerini yeni veriyle seçmek. Eşik 2022'den, sınama 2023'te. Yalnız 2022-23 okunur."""
import sys,os; sys.path.insert(0,'/home/user/bakal-m/durbun-bot'); os.environ['GECMIS_VERI']='/tmp/veri'
import gecmis_test as g
from yeni import *
d=g.sart(pd.read_pickle('/tmp/veri/kurulumlar.pkl')); d=d[(d['T']>=ms('2022-01-01'))&(d['T']<ms('2024-01-01'))]; k=g.sec(d).rename(columns={'T':'E0'}).copy()
with Pool(4) as p: Z=pd.concat([z for z in p.imap_unordered(ozel,sorted(k.coin.unique()),chunksize=2) if z is not None])
k['T']=(k.E0//H)*H; k=k.merge(Z,on=['coin','T'],how='left'); k['E']=k.E0; k['B']=k.bitis; k['yil']=pd.to_datetime(k.E,unit='ms').dt.year
print('işlem',len(k),'yeni verisi olan %.2f'%k.do24.notna().mean()); 
for y,v in k.groupby('yil'): print(y,oz(v,12),'| verisi olan',oz(v[v.do24.notna()],12))
S=[]
for f in YE:
    for ad,x in((f,k[f]),(f+'·yön',k[f]*k.yon)):
        a,b=k[k.yil==2022],k[k.yil==2023]; e=x[a.index].median(); r=[]
        for v in(a,b):
            u=v.R[x[v.index]>e]; w=v.R[x[v.index]<=e]; r+=[u.mean()-w.mean(),(u.mean()-w.mean())/np.sqrt(u.var()/len(u)+w.var()/len(w)) if min(len(u),len(w))>20 else np.nan]
        S.append((ad,*r))
S=pd.DataFrame(S,columns=['özellik','fark22','t22','fark23','t23']).round(2).sort_values('t22',key=abs,ascending=False); print(S.head(14).to_string(index=False)); print('işareti tutan:',(np.sign(S.t22)==np.sign(S.t23)).sum(),'/',len(S))
sec_=S[S.t22.abs()>=2]; m=pd.Series(0,index=k.index)
for _,r in sec_.iterrows():
    f=r['özellik']; x=k[f.split('·')[0]]*(k.yon if '·' in f else 1); m+=np.sign(r.t22)*np.sign(x-x[k.yil==2022].median()).fillna(0)
print('seçilen',list(sec_['özellik'])); 
for ad,z in(('hepsi',k),('puan>0',k[m>0]),('puan<=0',k[m<=0])): print(ad,' || '.join(f'{y} '+oz(z[z.yil==y],12) for y in(2022,2023)))
