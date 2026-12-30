# Ekranları kırpar (belge: DEMO_VE_SUNUM.md). Kullanım: python3 kirp.py EKRAN_KOKU PROVA_KLASORU GORSEL_KLASORU
# EKRAN_KOKU: sonuna -tr, -sq, -en eklenince cek.mjs çıktı klasörü olan yol (ör. /tmp/shots7)
import sys
from PIL import Image
kok, prova, out = sys.argv[1:]
# ad: ekran, {dil: (üst, alt)}; soldaki menü (510 px) kesilir
KUTU = {
    's-bugun': ('03-bugun', {'tr': (40, 900), 'sq': (40, 900), 'en': (40, 900)}),
    's-okuma': ('04-okuma', {'tr': (276, 1070), 'sq': (144, 952), 'en': (240, 1040)}),
    's-mukerrer': ('05-mukerrer', {'tr': (280, 1028), 'sq': (280, 1028), 'en': (280, 1028)}),
    's-z': ('06-z-raporu', {'tr': (224, 1056), 'sq': (224, 1056), 'en': (250, 1090)}),
    'k-kasa': ('07-kasa', {'tr': (540, 1460), 'sq': (540, 1460), 'en': (540, 1460)}),
    's-banka': ('08-banka', {'tr': (656, 1488), 'sq': (656, 1488), 'en': (656, 1488)}),
    's-bordro': ('09-bordro', {'tr': (352, 960), 'sq': (356, 1000), 'en': (352, 960)}),
    's-kdv': ('10-kdv', {'tr': (224, 1016), 'sq': (224, 1016), 'en': (224, 1016)}),
    'k-ozet': ('14-ozet', {'tr': (40, 1206), 'sq': (40, 1342), 'en': (40, 1306)}),
    's-ozetserit': ('14-ozet', {'tr': (225, 415), 'sq': (225, 460), 'en': (225, 415)}),
    's-ozetadim': ('14-ozet', {'tr': (630, 1206), 'sq': (766, 1342), 'en': (730, 1306)}),
    'k-ara': ('15-ara', {'tr': (40, 640), 'sq': (40, 640), 'en': (40, 640)}),
}
ONAY = {'tr': (888, 272, 1994, 1530), 'sq': (888, 254, 1994, 1548), 'en': (888, 272, 1994, 1530)}
TEL = ['01-telefon-fatura', '02-telefon-gonderildi', '20-telefon-durum', '21-telefon-bordro', '22-telefon-istek', '23-telefon-sonuc']
def ac(yol, boy):
    i = Image.open(yol).convert('RGB')
    if i.size != boy: raise SystemExit(f'Beklenmeyen ekran boyutu: {yol} {i.size}')
    return i
for L in ('tr', 'sq', 'en'):
    e = '' if L == 'tr' else '-' + L
    for ad, (ekran, k) in KUTU.items():
        ac(f'{kok}-{L}/{ekran}.png', (2880, 1800)).crop((510, k[L][0], 2850, k[L][1])).save(f'{out}/{ad}{e}.webp', quality=88)
    ac(f'{kok}-{L}/11-onay.png', (2880, 1800)).crop(ONAY[L]).save(f'{out}/k-onay{e}.webp', quality=90)
    for t in TEL: ac(f'{kok}-{L}/{t}-{L}.png', (780, 1688)).save(f'{out}/{t}-{L}.webp', quality=88)
    a, b = ac(f'{prova}/prova-yan-{L}.png', (2880, 1840)), ac(f'{prova}/prova-site-{L}.png', (2120, 1840))
    a.crop((0, 228, 758, 1240)).save(f'{out}/s-atkyan{e}.webp', quality=90)
    m = Image.new('RGB', (2880, 1400), 'white'); m.paste(a.crop((0, 0, 760, 1400)), (0, 0)); m.paste(b.crop((0, 0, 2120, 1400)), (760, 0))
    m.resize((1920, 933), Image.LANCZOS).save(f'{out}/k-prova{e}.webp', quality=88)
    print(L, 'TAMAM')
