"""Short kolunun canlı modeli: S1 kuralının aynısı, bugüne kadarki bütün veriyle. Çıktı: kagit_model.npz (LightGBM gerekmeden okunur).
Kullanım: AC=1 python f3.py && AC=1 python egit.py <çıktı.npz>"""
import sys, gc, json; from m2 import *; import m2; from multiprocessing import Pool
AY=[{},dict(num_leaves=12,learning_rate=.03,min_data_in_leaf=3000,lambda_l2=200),dict(num_leaves=80,min_data_in_leaf=2000,feature_fraction=.15)]; K=['oyn1g','R3','R5']
def kur(a):
    j,k=a; p={**dict(m2.pr),**dict(num_leaves=31,learning_rate=.03,min_data_in_leaf=1000,feature_fraction=.3,lambda_l2=50),**AY[j],'num_threads':2}; y=Y[k]; tr=~np.isnan(y)&(T<SON-4*G)
    b=lgb.train(p,lgb.Dataset(F[tr],y[tr]),300); return j,k,b.model_to_string(),b.predict(F[-3000:])
def duz(metin):
    """Ağaçları düz dizilere açar: yaprak = -1-özellik yok, değer. Kök her ağacın ilk düğümü."""
    b=lgb.Booster(model_str=metin); oz,es,sol,sag,vs,nan_,dg,kok=[],[],[],[],[],[],[],[]
    def gez(n):
        i=len(oz); oz.append(-1); es.append(0.); sol.append(0); sag.append(0); vs.append(0); nan_.append(0); dg.append(0.)
        if 'leaf_value' in n: dg[i]=n['leaf_value']; return i
        assert n['decision_type']=='<=' and n['missing_type'] in('None','NaN'); oz[i]=n['split_feature']; es[i]=n['threshold']; vs[i]=int(n['default_left']); nan_[i]=int(n['missing_type']=='NaN'); sol[i]=gez(n['left_child']); sag[i]=gez(n['right_child']); return i
    for t in b.dump_model()['tree_info']: kok.append(gez(t['tree_structure']))
    return dict(oz=np.array(oz,np.int16),es=np.array(es),sol=np.array(sol,np.int32),sag=np.array(sag,np.int32),vs=np.array(vs,np.int8),nan=np.array(nan_,np.int8),dg=np.array(dg,np.float64),kok=np.array(kok,np.int32))
if __name__=='__main__':
    D,F=hazir('/tmp/ar2/pan_ac.parquet'); T=D['T'].to_numpy(); Y={k:etiket(D,k).to_numpy(np.float32) for k in K}; X=[k for k in D.columns if k not in('T','coin','y','s24') and not(k[0] in'RB' and k[1] in 'LS')]
    D[['coin','T','s24',*X]].iloc[-3000:].to_pickle('/tmp/ar2/egit_son.pkl'); np.save('/tmp/ar2/egit_F.npy',F[-3000:]); son=int(T[T<SON-4*G].max()); del D; gc.collect()
    with Pool(2) as p: Z=p.map(kur,[(j,k) for j in range(3) for k in K],chunksize=1)
    c={'ozellik':np.array(X),'son':np.array(son)}; P={}
    for j,k,m,v in Z: P[f'{j}_{k}']=v; c.update({f'{j}|{k}|{a}':d for a,d in duz(m).items()})
    np.savez_compressed(sys.argv[1],**c); np.savez('/tmp/ar2/egit_tahmin.npz',**P); print('bitti',len(X),son)
