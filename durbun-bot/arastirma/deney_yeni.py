import numpy as np,pandas as pd,yeni,indir3,io,zipfile
from ortak import H,M5,ms
def test_karisik_sira_ve_yayin_gecikmesi(monkeypatch):
    g=ms('2023-05-01')//86400000; z=pd.date_range('2023-05-01',periods=288,freq='5min'); d=pd.DataFrame({'create_time':z.astype(str),**{k:np.arange(288.)+1 for k in indir3.AD}}).sample(frac=1,random_state=1)
    b=io.BytesIO(); zipfile.ZipFile(b,'w').writestr('a.csv',d.to_csv(index=False)) if False else None
    with zipfile.ZipFile(b,'w') as f: f.writestr('a.csv',d.to_csv(index=False))
    monkeypatch.setattr(indir3,'al',lambda k:b.getvalue()); x=indir3.gun(('X',g)); r=x[x.t==g*86400000+4*H].iloc[0]
    assert r.oi==48 and r.z==g*86400000+4*H-M5          # 03:55 kaydı; 04:00 kaydı görülmez
def yaz(yol,o):
    t=np.arange(len(o))*H+ms('2022-01-01'); pd.DataFrame({'t':t,'z':t-M5,'oi':o,'oiv':o,'tc':o,'tp':o,'gl':o,'tk':o,'pr':o*0.}).to_parquet(yol/'X_2022.parquet')
def test_gelecek_ve_sicrama(tmp_path,monkeypatch):
    monkeypatch.setattr(yeni,'Mv',str(tmp_path)+'/'); r=np.random.default_rng(1); o=np.exp(np.cumsum(r.normal(0,.01,1500)))
    yaz(tmp_path,o); a=yeni.ozel('X').set_index('T'); p=o.copy(); p[1000:]*=3; yaz(tmp_path,p); b=yeni.ozel('X').set_index('T')
    pd.testing.assert_frame_equal(a.iloc[:1000],b.iloc[:1000])
    p=o.copy(); p[1000:]*=1000; yaz(tmp_path,p); c=yeni.ozel('X'); assert c.do24.abs().max()<.5            # çarpan sıçraması sinyal değil
