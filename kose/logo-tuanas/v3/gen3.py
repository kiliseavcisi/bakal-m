import sys;sys.path.insert(0,"../v2")
from gen2 import text_path
BO="#6E1A2B";GO="#C9A24A";CR="#F7EEDF";SK="#F3C9A8";BL="#EC9A92";HA="#3E211B";PK="#EBA7B6";PI="#A9BC6B";CH="#5B3426";GO2="#E2C27A"
def girl(bg=True):
    s=""
    if bg:s+=f'<circle cx="256" cy="256" r="236" fill="{CR}"/>'
    s+=f'<clipPath id="cl"><circle cx="256" cy="256" r="236"/></clipPath><g clip-path="url(#cl)">'
    # body
    s+=f'<path d="M108,520 C112,418 178,372 256,372 C334,372 400,418 404,520 Z" fill="{BO}"/>'
    s+=f'<path d="M226,372 L256,410 L286,372 Z" fill="{CR}" opacity=".9"/>'
    s+=f'<rect x="236" y="320" width="40" height="58" rx="14" fill="{SK}"/>'
    # hair back (bob)
    s+=f'<path d="M166,250 C160,170 206,138 256,138 C306,138 352,170 346,250 C344,292 336,322 318,336 L194,336 C176,322 168,292 166,250 Z" fill="{HA}"/>'
    # bun + bow
    s+=f'<circle cx="256" cy="120" r="40" fill="{HA}"/>'
    s+=f'<path d="M256,156 C236,132 204,136 206,156 C208,176 238,174 256,156 Z M256,156 C276,132 308,136 306,156 C304,176 274,174 256,156 Z" fill="{GO}"/><circle cx="256" cy="156" r="11" fill="{GO}"/><circle cx="256" cy="156" r="5" fill="{GO2}"/>'
    # face
    s+=f'<ellipse cx="256" cy="262" rx="74" ry="80" fill="{SK}"/>'
    # bangs
    s+=f'<path d="M180,248 C176,196 212,168 256,168 C302,168 338,196 334,246 C318,232 300,214 290,196 C276,220 236,240 180,248 Z" fill="{HA}"/>'
    # eyes, cheeks, smile
    s+=f'<g fill="none" stroke="{HA}" stroke-width="6" stroke-linecap="round"><path d="M220,272 Q231,260 242,272"/><path d="M270,272 Q281,260 292,272"/></g>'
    s+=f'<circle cx="214" cy="296" r="13" fill="{BL}" opacity=".75"/><circle cx="298" cy="296" r="13" fill="{BL}" opacity=".75"/>'
    s+=f'<path d="M242,306 Q256,320 270,306" fill="none" stroke="{BO}" stroke-width="6" stroke-linecap="round"/>'
    # sweets on tray
    s+=f'<rect x="168" y="388" width="34" height="34" rx="8" fill="{PK}"/><rect x="172" y="392" width="10" height="5" rx="2.5" fill="#fff" opacity=".6"/>'
    s+=f'<circle cx="232" cy="402" r="20" fill="{CH}"/><path d="M220,398 Q232,388 244,398" fill="none" stroke="{GO2}" stroke-width="3" stroke-linecap="round"/>'
    s+=f'<rect x="258" y="386" width="36" height="36" rx="8" fill="{PI}"/><rect x="262" y="390" width="10" height="5" rx="2.5" fill="#fff" opacity=".6"/>'
    s+=f'<circle cx="320" cy="404" r="18" fill="{PK}"/><circle cx="314" cy="398" r="4" fill="#fff" opacity=".6"/>'
    s+=f'<circle cx="350" cy="408" r="14" fill="{CH}"/>'
    # tray
    s+=f'<path d="M140,416 H372 C372,436 360,448 340,448 H172 C152,448 140,436 140,416 Z" fill="{GO}"/><rect x="140" y="412" width="232" height="8" rx="4" fill="{GO2}"/>'
    # hands
    s+=f'<circle cx="146" cy="424" r="16" fill="{SK}"/><circle cx="366" cy="424" r="16" fill="{SK}"/>'
    s+='</g>'
    s+=f'<circle cx="256" cy="256" r="236" fill="none" stroke="{BO}" stroke-width="10"/>'
    return s
def word(x,y,size=120,col=BO,sub=GO):
    d,w=text_path("YoungSerif-Regular.ttf","Tuana’s",size,x,y);o=f'<path d="{d}" fill="{col}"/>'
    d2,_=text_path("Outfit-Regular.ttf","ËMBËLSIRA",size*0.2,x,y+size*0.42,size*0.09);o+=f'<path d="{d2}" fill="{sub}"/>'
    return o,w
open("mark.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">{girl()}</svg>')
w,_=word(256,628,120)
open("stacked.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 0 560 700">{girl()}{w}</svg>')
w,ww=word(560,300,150,sub=GO)
d,ww=text_path("YoungSerif-Regular.ttf","Tuana’s",150,0,0)
w,_=word(560+ww/2,300,150)
open("horizontal.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(600+ww)} 512">{girl()}{w}</svg>')
