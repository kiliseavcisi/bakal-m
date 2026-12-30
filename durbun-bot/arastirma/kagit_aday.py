"""Aday kural kaydı (KAGIT_KOLLAR.md). python kagit_aday.py <çıktı klasörü> [başlangıç günü]
Yalnız okur ve dosyaya yazar; bot, cüzdan ve borsa emriyle bağı yok."""
import json, os, re, sys; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
os.environ['GECMIS_VERI']='/tmp/canli'; sys.path[:0]=[str(Path(__file__).resolve().parent.parent),str(Path(__file__).resolve().parent)]
import numpy as np, pandas as pd
from zincir18 import ekle
G=86_400_000; SONSUZ=1<<62; BASLA='2026-12-31'; ms=lambda s:pd.Timestamp(s).value//10**6
def gun_sec(gunler):
    """gunler: {gün: {"yok": dosyası olmayan coinler}}. (gün, kapatılan coinler): kapatılan = son 3 günde hiç dosyası yok"""
    kap=set.intersection(*[set(v) for v in (gunler[k]['yok'] for k in list(gunler)[-3:])]) if len(gunler)>=3 else set()
    for k in reversed(list(gunler)):
        if set(gunler[k]['yok'])<=kap: return k,kap
    return None,kap
def yalin(s): return re.sub(r'^(1000000|1000)','',s)
def isaretle(d,L,pay=1_800_000):
    """d'ye 'kaynak2' (canlı / sonradan) ekler; vadelide çıkmayan canlı girişleri döndürür"""
    kul=set(); K=[]
    for s,y,T in zip(d.coin,d.yon,d['T']):
        a=[(abs(z['sinyal']-T),i) for i,z in enumerate(L) if i not in kul and yalin(z['coin'])==yalin(s) and z['yon']==y and abs(z['sinyal']-T)<=pay]
        if a: kul.add(min(a)[1])
        K.append('canlı' if a else 'sonradan')
    return d.assign(isaret=K),[z for i,z in enumerate(L) if i not in kul]
def kol(d,R,B,sec):
    """yer sınırıyla kol; açık işlem yerini tutar, R'si boş kalır"""
    x=d.assign(acik=d[R].isna()); x=x.assign(R=x[R].fillna(0.),bitis=np.where(x.acik,SONSUZ,x[B])); x=sec(x); return x.assign(R=x.R.where(~x.acik))
def degisen(eski,yeni):
    """kapanmış eski sonuçlardan yeni kayıtta olmayan ya da R'si değişenler"""
    k=['kol','coin','yon','T']; e=eski[eski.R.notna()]
    if not len(e): return 0
    m=e.merge(yeni[k+['R']].drop_duplicates(k),on=k,how='left',suffixes=('','2')); return int((~np.isclose(m.R,m.R2)).sum())
def kollar(d,sec):
    s=d[d.yon<0]; nal=s[(s.ad==1)&~s.geri&(s.kurgu!='kirik')&(s.dk>=4*3_600_000)&(s.dk<G)]
    return pd.concat([kol(x,R,B,sec).assign(kol=n) for n,x,R,B in(('temel',d,'R0','B0'),('ikinci deneme',d[d.E2],'R0','B0'),('yalnız short',s,'R0','B0'),('at nalı short 0,5R',nal,'R5','B5')) if len(x)],ignore_index=True)
def guncelle(C):
    import canli as K, gecmis_test as g
    t0={}
    for s in C:
        p=g.VERI5/f'{s}.parquet'
        if not p.exists(): raise SystemExit(f'{s}: mum dosyası yok; önce canli.py çalıştırılmalı')
        t0[s]=int(pd.read_parquet(p,columns=['t']).t.iloc[-1])
    bas=pd.Timestamp(min(t0.values())+300_000,unit='ms').normalize(); son=pd.Timestamp.now('UTC').tz_localize(None).normalize()-pd.Timedelta(days=1); gun={}; al={}
    with ThreadPoolExecutor(16) as h:
        for x in pd.date_range(min(bas,son-pd.Timedelta(days=2)),son):
            k=f'{x:%Y-%m-%d}'; r=dict(zip(C,h.map(lambda s:K.kl(s,k),C))); al[k]=r; gun[k]={'yok':[s for s in C if r[s] is None]}
    D,kap=gun_sec(gun)
    if D is None: raise SystemExit('tam yayımlanmış gün yok; eski kayıt duruyor')
    def yaz(s):
        p=g.VERI5/f'{s}.parquet'; d=pd.read_parquet(p); e=[r[s] for k,r in al.items() if k<=D and r[s] is not None]
        if e:
            q=pd.concat(e); q=q[q.t>t0[s]]; q=pd.DataFrame({'t':q.t,'o':q.o,'h':q.h,'l':q.l,'c':q.c,'v':q.q/q.c,'b':q.b/q.c}); d=pd.concat([d,q]).drop_duplicates('t').sort_values('t'); d=d[(d[list('ohlc')]>0).all(axis=1)].reset_index(drop=True)
        z=d[d.t>=ms(D)-3*G].t.diff().max()
        if s not in kap and (d.t.iloc[-1]<ms(D)+G-300_000 or z>300_000): return s
        for yol,y in((p,d),(g.VERI/f'{s}.parquet',d.groupby(d.t//900000*900000).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),b=('b','sum')).reset_index())): t=yol.with_suffix('.tmp'); y.to_parquet(t); os.replace(t,yol)
    bos=[s for s in map(yaz,C) if s]; return D,sorted(kap),bos
def main(yer,basla=BASLA):
    import gecmis_test as g; yer=Path(yer); yer.mkdir(parents=True,exist_ok=True); Lp=g.VERI/'liste_tam.txt'
    if not Lp.exists(): Lp.write_text((g.VERI/'liste.txt').read_text())
    C=Lp.read_text().split(); D,kap,bos=guncelle(C); (g.VERI/'liste.txt').write_text(' '.join(s for s in C if s not in bos))
    d=g.sart(g.kurulumlar()); d=d[(d.kurgu!='genis')&(d['T']>=ms(basla)-60*G)].reset_index(drop=True); d['dk']=d.tf.map(g.TF)
    argv,sys.argv=sys.argv,['x']; import erken17 as E; sys.argv=argv; from numpy import searchsorted as ss; W=np.full((len(d),4),np.nan)
    for s,x in d.groupby('coin'):
        X=g.oku(s,g.VERI5)[:5]; t,o=X[0],X[1]
        for ix,T,y,r,ic in zip(x.index,x['T'],x.yon,x.risk,x.ic):
            i=ss(t,T)
            if i>=len(t) or t[i]-T>g.SAAT: W[ix]=np.nan; continue
            tp,gu=g.UZUN if ic>0 else (8.,g.SURE); W[ix]=[*E.sim(*X,i,T,o[i],r,y,1.,.25,float(tp),gu,g.MASRAF,g.FONLAMA),*E.sim(*X,i,T,o[i],r,y,99.,0.,.5,14,g.MASRAF,g.FONLAMA)]
    d['R0'],d['B0'],d['R5'],d['B5']=W.T; d=d[d.B0.notna()].reset_index(drop=True); d=ekle(d,d.dk); k=kollar(d,g.sec); k=k[k['T']>=ms(basla)].reset_index(drop=True)
    Lf=yer/'defter.jsonl'; L=[z for z in map(json.loads,Lf.read_text().splitlines()) if ms(basla)<=z['sinyal']<ms(D)+G] if Lf.exists() else []; P=[]; yok=[]
    for n,x in k.groupby('kol',sort=False): a,b=isaretle(x,L); P.append(a); yok=b if n=='temel' else yok
    k=pd.concat(P) if P else k.assign(isaret=''); k=k.assign(formasyon=k.ad.map(lambda i:g.AD[int(i)]),giris_utc=pd.to_datetime(k['T'],unit='ms'))[['kol','isaret','coin','yon','tf','formasyon','giris_utc','T','giris','stop','risk','R','bitis']].sort_values(['kol','T'])
    f=yer/'kagit_aday.csv'; n=degisen(pd.read_csv(f),k) if f.exists() else 0; t=f.with_suffix('.tmp'); k.to_csv(t,index=False); os.replace(t,f)
    print(f'son gün {D}; kapatılan {kap}; verisi eksik {bos}; değişen eski sonuç {n}; canlıda görülüp vadelide çıkmayan {len(yok)}: {[z["coin"] for z in yok]}')
    for (q,i),x in k.groupby(['kol','isaret'],sort=False): c=x[x.R.notna()]; print(f'{q:20s} {i:9s} kapanan {len(c):4d} açık {len(x)-len(c):3d} isabet %{100*(c.R>0).mean() if len(c) else 0:.0f} toplam {c.R.sum():+.1f}R')
if __name__=='__main__': main(*sys.argv[1:3])
