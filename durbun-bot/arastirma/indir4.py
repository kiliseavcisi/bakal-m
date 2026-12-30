"""4. tur: spot 1h mumlar, 2020-2023 (tasarım)."""
import sys; sys.argv=['x','2020-01-01','2024-01-01','0']; from indir3 import *
B4='https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/monthly/klines/'; import indir3; indir3.B=B4; os.makedirs('/tmp/sp',exist_ok=True)
AY=[f'{y}-{m:02d}' for y in range(2020,2024) for m in range(1,13)]
def bir(s):
    c=s; k=1
    for o,n in(('1000000',1e6),('1000',1e3)):
        if s.startswith(o) and s!='1000SATSUSDT': c,k=s[len(o):],n; break
    L_=[]
    for m in AY:
        b=al(f'{c}/1h/{c}-1h-{m}.zip')
        if b: d=ac(b,header=None,low_memory=False); d=d[pd.to_numeric(d[0],errors='coerce').notna()].astype(float); L_.append(pd.DataFrame({'t':np.where(d[0]>1e14,d[0]//1000,d[0]).astype('int64')+H,'c':d[4]*k,'q':d[7],'b':d[10]}))
    if not L_: return s,0
    x=pd.concat(L_).drop_duplicates('t').sort_values('t'); assert (x.t%H==0).all(); x.to_parquet(f'/tmp/sp/{s}.parquet'); return s,len(x)
if __name__=='__main__':
    C=sorted(pd.read_parquet('/tmp/ar2/pan3.parquet',columns=['coin']).coin.unique())
    with ThreadPoolExecutor(48) as h: R=list(h.map(bir,C))
    print(len(R),'coin, spotu olmayan',sum(n==0 for _,n in R),[s for s,n in R if n==0][:30])
