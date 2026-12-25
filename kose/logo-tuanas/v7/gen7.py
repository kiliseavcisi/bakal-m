import sys;sys.path.insert(0,"../v6")
src=open("../v6/gen6.py").read().split("# ---- A:")[0]
exec(src)
def wmC(ink="#5E1424",size=210):
    d,w=tp("Cormorant-600.ttf","Tuana’s",size,0,0,0,"left");return f'<path d="{d}" fill="{ink}"/>',w,bbox("Cormorant-600.ttf","T",size)[3]
BO="#5E1424";BO2="#4A0F1C";GO="#C9A24A";GOD="#A8823A";GOL="#E2C478";CR="#F7EEDF"
R=112;Y=176;H=64;X=224;W=64   # ribbon geometry on 512 box
def clip(inner,bg=BO):return f'<clipPath id="k"><rect width="512" height="512" rx="{R}"/></clipPath><g clip-path="url(#k)"><rect width="512" height="512" fill="{bg}"/>{inner}</g>'
def ribbon(c1=GO,c2=GO):return f'<rect x="{X}" y="{Y}" width="{W}" height="{512-Y}" fill="{c2}"/><rect x="0" y="{Y}" width="512" height="{H}" fill="{c1}"/>'
def bow(c=GO,cd=GOD,k=1.55):
    cx=256;cy=Y+4
    def loop(sg,o,i):
        return (f'M{cx},{cy} C{cx+sg*30*k},{cy-62*k} {cx+sg*112*k},{cy-66*k} {cx+sg*108*k},{cy-22*k} C{cx+sg*104*k},{cy+10*k} {cx+sg*50*k},{cy+16*k} {cx},{cy} Z '
                f'M{cx+sg*22*k},{cy-6*k} C{cx+sg*40*k},{cy-38*k} {cx+sg*86*k},{cy-40*k} {cx+sg*84*k},{cy-20*k} C{cx+sg*82*k},{cy-2*k} {cx+sg*50*k},{cy+2*k} {cx+sg*22*k},{cy-6*k} Z')
    return f'<path fill-rule="evenodd" d="{loop(-1,0,0)} {loop(1,0,0)}" fill="{c}"/><rect x="{cx-20*k}" y="{cy-18*k}" width="{40*k}" height="{40*k}" rx="{11*k}" fill="{c}"/><rect x="{cx-20*k}" y="{cy-18*k}" width="{40*k}" height="{40*k}" rx="{11*k}" fill="{cd}" opacity=".35"/>'
V={
 "1-sade":clip(ribbon()),
 "2-fiyonk":clip(ribbon()+bow()),
 "4-fiyonk-derin":clip(ribbon(GO,GOD)+bow()),
 "3-derinlik":clip(f'<rect width="512" height="512" fill="{BO}"/><rect x="0" y="0" width="512" height="{Y}" fill="{BO2}" opacity=".0"/>'+ribbon(GO,GOD)+f'<rect x="0" y="{Y}" width="512" height="10" fill="{GOL}" opacity=".9"/>'),
}
for k,v in V.items():open(f"icon-{k}.svg","w").write(svg(v,512,512))
# wordmark
body,w,cap=wmC(size=210)
open("wordmark.svg","w").write(svg(f'<g transform="translate(20,{cap+40})">{body}</g>',int(w+40),int(cap+90)))
body2,_,_=wmC(ink=CR,size=210)
open("wordmark-light.svg","w").write(svg(f'<g transform="translate(20,{cap+40})">{body2}</g>',int(w+40),int(cap+90)))
for k,v in V.items():
    x=512+84;y=256+cap/2
    open(f"lockup-{k}.svg","w").write(svg(f'{v}<g transform="translate({x},{y})">{body}</g>',int(x+w+30),512))
