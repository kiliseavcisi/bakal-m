import math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
FD="/tmp/claude-0/-home-user-bakal-m/f51a3237-2b2d-52df-8d53-340e7116ef58/scratchpad/fonts/"
_f={}
def F(n):
    if n not in _f:_f[n]=TTFont(FD+n)
    return _f[n]
def tp(fn,txt,size,x,y,track=0,kern=None):
    f=F(fn);gs=f.getGlyphSet();s=size/f['head'].unitsPerEm;cm=f.getBestCmap()
    gl=[gs[cm[ord(c)]] for c in txt];kern=kern or {}
    w=sum(g.width*s for g in gl)+track*(len(txt)-1)+sum(kern.get(i,0) for i in range(len(txt)))
    cx=x-w/2;d=""
    for i,(c,g) in enumerate(zip(txt,gl)):
        cx+=kern.get(i,0);pen=SVGPathPen(gs);g.draw(TransformPen(pen,(s,0,0,-s,cx,y)));d+=pen.getCommands();cx+=g.width*s+track
    return d,w
BO="#5E1424";GO="#C9A24A";GOL="#E3C77E";CR="#F7EEDF"
def lz(x,y,r,c):return f'<path d="M{x},{y-r} L{x+r*.8},{y} L{x},{y+r} L{x-r*.8},{y} Z" fill="{c}"/>'
def rule(x1,x2,y,c,w=1.6):return f'<rect x="{x1}" y="{y-w/2}" width="{x2-x1}" height="{w}" fill="{c}"/>'
def svg(b,W=1200,H=700,bg=BO):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="{bg}"/>{b}</svg>'
def A(fg=GO,sub=CR):
    d,w=tp("BodoniModa-Display.ttf","TUANA’S",150,600,390,22);b=f'<path d="{d}" fill="{fg}"/>'
    b+=rule(600-w/2,575,222,fg)+lz(600,222,9,fg)+rule(625,600+w/2,222,fg)
    d,_=tp("Cormorant-Medium.ttf","ËMBËLSIRA ARTIZANALE",30,600,470,9);b+=f'<path d="{d}" fill="{sub}"/>'
    d,_=tp("Cormorant-Medium.ttf","PRISHTINË",22,600,520,12);b+=f'<path d="{d}" fill="{fg}" opacity=".85"/>'
    return b
def B(fg=GO,sub=CR):
    d,w=tp("PinyonScript.ttf","Tuana’s",230,600,400);b=f'<path d="{d}" fill="{fg}"/>'
    d2,w2=tp("Cinzel-Medium.ttf","PRISHTINË",26,600,500,14);b+=f'<path d="{d2}" fill="{sub}"/>'
    b+=rule(600-w2/2-150,600-w2/2-30,491,fg,1.4)+rule(600+w2/2+30,600+w2/2+150,491,fg,1.4)
    return b
def oct(cx,cy,r):
    pts=[(cx+r*math.cos(math.pi/8+i*math.pi/4),cy+r*math.sin(math.pi/8+i*math.pi/4)) for i in range(8)]
    return "M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in pts)+" Z"
def C(fg=GO,sub=CR):
    cx,cy=600,270
    b=f'<path d="{oct(cx,cy,150)}" fill="none" stroke="{fg}" stroke-width="3"/><path d="{oct(cx,cy,136)}" fill="none" stroke="{fg}" stroke-width="1.2"/>'
    d,_=tp("BodoniModa-Display.ttf","T",210,cx,cy+74);b+=f'<path d="{d}" fill="{fg}"/>'
    b+=lz(cx,cy-112,7,fg)+lz(cx,cy+112,7,fg)
    d,_=tp("Cinzel-Medium.ttf","TUANA’S",64,600,520,20);b+=f'<path d="{d}" fill="{sub}"/>'
    d,_=tp("Cormorant-Medium.ttf","ËMBËLSIRA ARTIZANALE",22,600,566,8);b+=f'<path d="{d}" fill="{fg}"/>'
    return b
for k,f in {"a":A,"b":B,"c":C}.items():
    open(f"{k}.svg","w").write(svg(f()))
    open(f"{k}-light.svg","w").write(svg(f(BO,BO),bg=CR))
