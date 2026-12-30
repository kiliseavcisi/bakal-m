from paylasilan import izle
Z=dict(yon=1,giris=100.,stop=98.,hedef=106.,an=60000)
def M(*x,t0=60000): return [(t0+i*60000,o,h,l,c) for i,(o,h,l,c) in enumerate(x)]
D=lambda z,m:izle(z,m)["durum"]
def test_onceki_mum_sayilmaz(): assert D(Z,M((101,101,99,101),(101,102,100.5,101),t0=0))=="bekliyor"
def test_stop_once(): assert D(Z,M((101,101,100,100),(100,107,97,100)))=="stop" and D(Z,M((101,107,99,106)))=="açık" and D(Z,M((101,101,100,100),(100,107,99,106)))=="hedef"
def test_hemen_dolar_ve_kacar():
    k=izle(Z,M((99,99.5,98.5,99))); assert k["durum"]=="açık" and k["o_anki_fiyat"]==99 and D(Z,M((101,107,100.5,106)))=="dolmadan kaçtı"
def test_bosluk(): m=M((101,101,100,100),(100,101,99,100),(1,1,1,1)); m[2]=(m[2][0]+60000,1,1,1,1); assert izle(Z,m)["uyari"] and D(Z,M((100,100,97,99),t0=300000))=="veri eksik"
def test_gecersiz(): assert D({**Z,"stop":101.},[])=="geçersiz" and D({**Z,"hedef":99.},[])=="geçersiz"
def test_short(): assert D(dict(yon=-1,giris=100.,stop=102.,hedef=94.,an=60000),M((99,100,99,100),(100,100,93,94)))=="hedef"
