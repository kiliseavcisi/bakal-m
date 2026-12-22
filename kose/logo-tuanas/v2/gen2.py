import math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
FD="/mnt/skills/examples/canvas-design/canvas-fonts/"
_f={}
def font(n):
    if n not in _f:_f[n]=TTFont(FD+n)
    return _f[n]
def glyph(fn,ch):
    f=font(fn);cmap=f.getBestCmap();g=cmap.get(ord(ch));gs=f.getGlyphSet();return gs[g],f['head'].unitsPerEm
def text_path(fn,txt,size,x,y,track=0,anchor="middle"):
    """horizontal text baseline at y"""
    f=font(fn);gs=f.getGlyphSet();upm=f['head'].unitsPerEm;s=size/upm;cmap=f.getBestCmap()
    w=sum(gs[cmap[ord(c)]].width*s+track for c in txt)-track
    cx=x-(w/2 if anchor=="middle" else 0);d=""
    for c in txt:
        g=gs[cmap[ord(c)]];pen=SVGPathPen(gs);g.draw(TransformPen(pen,(s,0,0,-s,cx,y)));d+=pen.getCommands();cx+=g.width*s+track
    return d,w
def arc_text(fn,txt,size,cx,cy,r,top=True,track=0):
    f=font(fn);gs=f.getGlyphSet();upm=f['head'].unitsPerEm;s=size/upm;cmap=f.getBestCmap()
    ws=[gs[cmap[ord(c)]].width*s for c in txt];total=sum(ws)+track*(len(txt)-1)
    ang=total/r;a=-math.pi/2-ang/2 if top else math.pi/2+ang/2
    d=""
    for c,w in zip(txt,ws):
        mid=a+(w/2)/r*(1 if top else -1)
        px,py=cx+r*math.cos(mid),cy+r*math.sin(mid)
        rot=mid+math.pi/2 if top else mid-math.pi/2
        co,si=math.cos(rot),math.sin(rot)
        # glyph local: x from -w/2..w/2, baseline at 0 (top: baseline on circle, letters outward)
        pen=SVGPathPen(gs);g=gs[cmap[ord(c)]]
        # local point (u,v) font units -> (u*s - w/2, -v*s) ; then rotate, translate
        a11,a12=co*s,-si*(-s);a21,a22=si*s,co*(-s)
        tx=px+co*(-w/2)-si*0;ty=py+si*(-w/2)+co*0
        if not top:
            # baseline inward: shift so cap height sits inside circle
            pass
        g.draw(TransformPen(pen,(a11,a21,a12,a22,tx,ty)));d+=pen.getCommands()
        a+= (w+track)/r*(1 if top else -1)
    return d
BO="#6E1A2B";GO="#C9A24A";CR="#F7EEDF"
def diamond(x,y,r,c):return f'<path d="M{x},{y-r} L{x+r},{y} L{x},{y+r} L{x-r},{y} Z" fill="{c}"/>'
def svg(body,vb="0 0 512 512"):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{body}</svg>'

# ---------- A: round seal, big T monogram
def A(bg=BO,fg=GO,ink=CR):
    c=256
    b=f'<circle cx="{c}" cy="{c}" r="248" fill="{bg}"/>'
    b+=f'<circle cx="{c}" cy="{c}" r="232" fill="none" stroke="{fg}" stroke-width="4"/>'
    b+=f'<circle cx="{c}" cy="{c}" r="164" fill="none" stroke="{fg}" stroke-width="3"/>'
    b+=f'<path d="{arc_text("LibreBaskerville-Regular.ttf","TUANA’S",50,c,c,180,True,10)}" fill="{ink}"/>'
    b+=f'<path d="{arc_text("LibreBaskerville-Regular.ttf","ËMBËLSIRA",30,c,c,206,False,8)}" fill="{ink}"/>'
    b+=diamond(c-200,c,7,fg)+diamond(c+200,c,7,fg)
    d,_=text_path("Gloock-Regular.ttf","T",230,c,c+82);b+=f'<path d="{d}" fill="{fg}"/>'
    d,_=text_path("LibreBaskerville-Regular.ttf","EST. 2026",18,c,c+124,4);b+=f'<path d="{d}" fill="{ink}"/>'
    return b
# ---------- B: arched shop-sign emblem
def B(bg=BO,fg=GO,ink=CR):
    b=f'<path d="M56,470 V230 A200,200 0 0 1 456,230 V470 Z" fill="{bg}"/>'
    b+=f'<path d="M76,452 V232 A180,180 0 0 1 436,232 V452 Z" fill="none" stroke="{fg}" stroke-width="4"/>'
    d,w=text_path("YoungSerif-Regular.ttf","Tuana’s",74,256,322);b+=f'<path d="{d}" fill="{ink}"/>'
    d,_=text_path("LibreBaskerville-Regular.ttf","EST. 2026",20,256,200,6);b+=f'<path d="{d}" fill="{fg}"/>'
    b+=f'<rect x="146" y="372" width="220" height="3" fill="{fg}"/>'
    d,_=text_path("LibreBaskerville-Regular.ttf","ËMBËLSIRA · PRISHTINË",17,256,412,3);b+=f'<path d="{d}" fill="{ink}"/>'
    # wrapped sweet ornament on top
    b+=f'<g fill="{fg}"><ellipse cx="256" cy="130" rx="26" ry="18"/><path d="M232,130 L204,112 L210,130 L204,148 Z M280,130 L308,112 L302,130 L308,148 Z"/></g>'
    return b
# ---------- C: scalloped seal with italic wordmark
def C(bg=BO,fg=GO,ink=CR):
    c=256;n=28;R=226;r=16;pts=[]
    d="";
    for i in range(n):
        a0=2*math.pi*i/n;a1=2*math.pi*(i+1)/n
        x1,y1=c+R*math.cos(a1),c+R*math.sin(a1)
        if i==0:d+=f"M{c+R:.2f},{c:.2f}"
        d+=f" A{r*1.62:.2f},{r*1.62:.2f} 0 0 1 {x1:.2f},{y1:.2f}"
    b=f'<path d="{d} Z" fill="{bg}"/>'
    b+=f'<circle cx="{c}" cy="{c}" r="200" fill="none" stroke="{fg}" stroke-width="3"/>'
    b+=f'<circle cx="{c}" cy="{c}" r="190" fill="none" stroke="{fg}" stroke-width="1.5"/>'
    d2,_=text_path("Lora-BoldItalic.ttf","Tuana’s",92,c,c+28);b+=f'<path d="{d2}" fill="{ink}"/>'
    b+=f'<path d="{arc_text("LibreBaskerville-Regular.ttf","ËMBËLSIRA ARTIZANALE",19,c,c,160,True,5)}" fill="{fg}"/>'
    b+=f'<path d="{arc_text("LibreBaskerville-Regular.ttf","PRISHTINË · 2026",19,c,c,175,False,5)}" fill="{fg}"/>'
    b+=f'<rect x="196" y="{c+60}" width="120" height="2.5" fill="{fg}"/>'+diamond(c,c+61,6,fg)
    return b
for k,f in {"a":A,"b":B,"c":C}.items():
    open(f"{k}.svg","w").write(svg(f()))
    open(f"{k}-mono.svg","w").write(svg(f("#000","#fff","#fff")))
