import sys;sys.path.insert(0,"../v5")
import importlib.util
spec=importlib.util.spec_from_file_location("g5","../v5/gen5.py")
# reuse tp() without running gen5's file writes: copy minimal funcs
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
FD="/tmp/claude-0/-home-user-bakal-m/f51a3237-2b2d-52df-8d53-340e7116ef58/scratchpad/fonts/"
_f={}
def F(n):
    if n not in _f:_f[n]=TTFont(FD+n)
    return _f[n]
def tp(fn,txt,size,x,y,track=0,anchor="middle"):
    f=F(fn);gs=f.getGlyphSet();s=size/f['head'].unitsPerEm;cm=f.getBestCmap()
    gl=[gs[cm[ord(c)]] for c in txt];w=sum(g.width*s for g in gl)+track*(len(txt)-1)
    cx=x-(w/2 if anchor=="middle" else 0);d=""
    for g in gl:
        pen=SVGPathPen(gs);g.draw(TransformPen(pen,(s,0,0,-s,cx,y)));d+=pen.getCommands();cx+=g.width*s+track
    return d,w
def bbox(fn,ch,size):
    f=F(fn);gs=f.getGlyphSet();s=size/f['head'].unitsPerEm;bp=BoundsPen(gs);gs[f.getBestCmap()[ord(ch)]].draw(bp);b=bp.bounds;return [v*s for v in b]
BO="#5E1424";GO="#C9A24A";CR="#F7EEDF"
def svg(b,W,H,bg=None):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'+(f'<rect width="{W}" height="{H}" fill="{bg}"/>' if bg else "")+b+'</svg>'
def dia(x,y,r,c):return f'<path d="M{x},{y-r} L{x+r},{y} L{x},{y+r} L{x-r},{y} Z" fill="{c}"/>'
# ---- A: Bodoni wordmark, apostrophe = gold diamond (a lokum cube seen on its corner)
def wmA(ink=BO,acc=GO,size=200):
    fn="Bodoni-500.ttf";d1,w1=tp(fn,"Tuana",size,0,0,0,"left");ds,ws=tp(fn,"s",size,0,0,0,"left")
    gap=size*0.17;W=w1+gap+ws;cap=bbox(fn,"T",size)[3]
    d1,_=tp(fn,"Tuana",size,0,0,0,"left");ds,_=tp(fn,"s",size,w1+gap,0,0,"left")
    return f'<path d="{d1}{ds}" fill="{ink}"/>'+dia(w1+gap/2,-cap*0.80,size*0.075,acc),W,cap
def icoA(bg=BO,ink=CR,acc=GO):
    d,_=tp("Bodoni-700.ttf","T",330,236,380);return f'<rect width="512" height="512" rx="112" fill="{bg}"/><path d="{d}" fill="{ink}"/>'+dia(382,152,30,acc)
# ---- B: script signature
def wmB(ink=BO,size=230):
    d,w=tp("PinyonScript.ttf","Tuana’s",size,0,0,0,"left");return f'<path d="{d}" fill="{ink}"/>',w,size*0.62
def icoB(bg=BO,ink=GO):
    d,_=tp("PinyonScript.ttf","T",290,232,350);return f'<rect width="512" height="512" rx="112" fill="{bg}"/><path d="{d}" fill="{ink}"/>'
# ---- C: gift box seen from above, ribbon forms a T
def icoC(bg=BO,rib=GO):
    return (f'<rect width="512" height="512" rx="112" fill="{bg}"/>'
            f'<rect x="0" y="150" width="512" height="64" fill="{rib}"/><rect x="224" y="150" width="64" height="362" fill="{rib}"/>'
            f'<rect width="512" height="512" rx="112" fill="none"/>')
def icoC_clip(bg=BO,rib=GO):
    return (f'<clipPath id="r"><rect width="512" height="512" rx="112"/></clipPath><g clip-path="url(#r)"><rect width="512" height="512" fill="{bg}"/>'
            f'<rect x="0" y="146" width="512" height="68" fill="{rib}"/><rect x="222" y="146" width="68" height="366" fill="{rib}"/></g>')
def wmC(ink=BO,size=210):
    d,w=tp("Cormorant-600.ttf","Tuana’s",size,0,0,0,"left");return f'<path d="{d}" fill="{ink}"/>',w,bbox("Cormorant-600.ttf","T",size)[3]
def lock(ico,wm,pad=60,H=512,bg=None):
    body,w,cap=wm;sc=1;x=512+pad*1.4;y=H/2+cap/2
    return svg(f'<g>{ico}</g><g transform="translate({x},{y})">{body}</g>',int(x+w+pad*.5),H,bg)
for k,ico,wm in [("a",icoA,wmA),("b",icoB,wmB),("c",icoC_clip,wmC)]:
    open(f"{k}-icon.svg","w").write(svg(ico(),512,512))
    body,w,cap=wm();open(f"{k}-wordmark.svg","w").write(svg(f'<g transform="translate(20,{cap+40})">{body}</g>',int(w+40),int(cap+80+ (90 if k=="b" else 50))))
    body,w,cap=wm(ink=CR) if k!="a" else wmA(ink=CR)
    open(f"{k}-wordmark-dark.svg","w").write(svg(f'<g transform="translate(20,{cap+40})">{body}</g>',int(w+40),int(cap+80+(90 if k=="b" else 50)),BO))
    open(f"{k}-lockup.svg","w").write(lock(ico(),wm()))
