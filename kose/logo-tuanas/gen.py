SW=20
def wm(color="#000",fill_a=False):
    p=[]
    def L(d,dx):p.append(f'<path transform="translate({dx},0)" d="{d}"/>')
    L("M15,70 V172 A28,28 0 0 0 43,200 H52 M0,112 H46",0)       # t
    L("M0,110 V170 A30,30 0 0 0 60,170 M60,110 V200",72)           # u
    L("M35,120 A35,35 0 1 0 35,190 A35,35 0 1 0 35,120 M70,110 V200",154) # a
    L("M0,110 V200 M0,140 A30,30 0 0 1 60,140 V200",250)           # n
    L("M35,120 A35,35 0 1 0 35,190 A35,35 0 1 0 35,120 M70,110 V200",332) # a
    L("M47.2,118 A22.5,22.5 0 1 0 30,155 A22.5,22.5 0 1 1 12.8,192",428) # s
    extra="".join(f'<circle cx="{dx+35}" cy="155" r="45" fill="{color}" stroke="none"/>' for dx in (154,332)) if fill_a else ""
    return f'<g fill="none" stroke="{color}" stroke-width="{SW}" stroke-linecap="round" stroke-linejoin="round">{"".join(p)}{extra}</g>'
SYM={
"a":'<circle cx="112" cy="140" r="84"/><rect x="176" y="56" width="40" height="168" rx="20"/>',
"b":'<rect x="23" y="57" width="210" height="144" fill="#fff" fill-opacity="0"/><g fill="none" stroke="#000" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"><path d="M40,92 V138 A44,44 0 0 0 128,138 V118 A44,44 0 0 1 216,118 V164"/></g>',
"c":'<path fill-rule="evenodd" d="M128,96 C100,44 36,46 36,84 C36,120 96,118 128,96 Z M112,92 C94,72 60,68 60,84 C60,100 92,100 112,92 Z M128,96 C156,44 220,46 220,84 C220,120 160,118 128,96 Z M144,92 C162,72 196,68 196,84 C196,100 164,100 144,92 Z"/><g fill="none" stroke="#000" stroke-width="30" stroke-linecap="round"><path d="M128,96 V176 A36,36 0 0 0 164,212 H176"/></g><circle cx="128" cy="96" r="22"/>',
}
for k,s in SYM.items():
    open(f"{k}-symbol.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">{s}</svg>')
    open(f"{k}-lockup.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 256">{s}<g transform="translate(316,-20)">{wm(fill_a=(k=="a"))}</g></svg>')
open("wordmark.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 56 520 158">{wm()}</svg>')
