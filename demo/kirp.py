# V7 ekranlarını kırpar (belge: DEMO_VE_SUNUM.md). Kullanım: python3 kirp.py EKRAN_TR EKRAN_SQ PROVA_KLASORU GORSEL_KLASORU
import sys
from PIL import Image
tr, sq, prova, out = sys.argv[1:]
def kes(yol, kutu, ad):
    i = Image.open(yol).convert('RGB')
    if i.size != (2880, 1800): raise SystemExit(f'Beklenmeyen ekran boyutu: {yol} {i.size}')
    i.crop(kutu).save(f'{out}/{ad}.webp', quality=88); print(ad, kutu[2]-kutu[0], kutu[3]-kutu[1])
for d, e, serit, adim, son in ((tr, '', (225, 415), (630, 1206), 1206), (sq, '-sq', (225, 460), (766, 1342), 1342)):
    kes(f'{d}/14-ozet.png', (510, 40, 2850, son), 'k-ozet'+e)
    kes(f'{d}/14-ozet.png', (510, serit[0], 2850, serit[1]), 's-ozetserit'+e)
    kes(f'{d}/14-ozet.png', (510, adim[0], 2850, adim[1]), 's-ozetadim'+e)
    kes(f'{d}/15-ara.png', (510, 40, 2850, 640), 'k-ara'+e)
    L = 'sq' if e else 'tr'
    a, b = (Image.open(f'{prova}/prova-{x}-{L}.png').convert('RGB') for x in ('yan', 'site'))
    if a.size != (2880, 1840) or b.size != (2120, 1840): raise SystemExit('Beklenmeyen prova boyutu')
    a.crop((0, 228, 758, 1240)).save(f'{out}/s-atkyan{e}.webp', quality=90); print('s-atkyan'+e)
    m = Image.new('RGB', (2880, 1400), 'white'); m.paste(a.crop((0, 0, 760, 1400)), (0, 0)); m.paste(b.crop((0, 0, 2120, 1400)), (760, 0))
    m.resize((1920, 933), Image.LANCZOS).save(f'{out}/k-prova{e}.webp', quality=88); print('k-prova'+e)
