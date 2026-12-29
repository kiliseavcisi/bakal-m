/* Bakım ekranının oyunlu zemini. İz efekti: "Dotted Trail Cursor" (Hyperiux Vault, 21st.dev/@hyperiux) düz JavaScript'e uyarlandı.
   Eklenenler: yazının arkasında altın iz bordoya döner, tıklayınca dalga, 6 altın yaprak oyunu. */
(function(){"use strict";
var G=document.getElementById("gate"),C=G&&G.querySelector("canvas");if(!C)return;
var still=matchMedia("(prefers-reduced-motion: reduce)").matches,N=18,DUR=1500;
var tray=G.querySelector(".m-tray"),slots=[].slice.call(G.querySelectorAll(".m-slot")),say=G.querySelector(".m-say"),again=G.querySelector(".m-again"),field=G.querySelector(".m-field"),W=JSON.parse(field.dataset.w);

/* ---------- çizim ---------- */
var VS="#version 300 es\nin vec2 q;void main(){gl_Position=vec4(q,0.,1.);}",
FS="#version 300 es\nprecision highp float;\n"+
"uniform vec2 uT["+N+"];uniform float uP,uK;uniform vec4 uS[6];uniform vec3 uR;out vec4 o;\n"+
"const vec3 BG=vec3(.369,.078,.141),GOLD=vec3(.902,.761,.463),WINE=vec3(.604,.196,.286),SAFE=vec3(.482,.133,.212),DOT=vec3(.545,.200,.278),HOLE=vec3(.369,.078,.141);\n"+
"float sg(vec2 p,vec2 a,vec2 b){vec2 d=b-a;float l=dot(d,d);return distance(p,a+d*(l>.0001?clamp(dot(p-a,d)/l,0.,1.):0.));}\n"+
"float sm(float a,float b,float k){float h=clamp(.5+.5*(b-a)/k,0.,1.);return mix(b,a,h)-k*h*(1.-h);}\n"+
"void main(){vec2 f=gl_FragCoord.xy;float H=78.*uK,rib=1e9;\n"+
"for(int i=0;i<"+(N-1)+";i++){float h=float(i)/"+(N-1)+".;rib=min(rib,sg(f,uT[i],uT[i+1])-H*mix(.32,1.,pow(1.-h,1.1)));}\n"+
"float hd=distance(f,uT[0]),b=sm(rib,hd-H,H*.55);\n"+
"float ink=clamp(pow(1.-smoothstep(-H*.9,H*.95,b),.75)*uP+pow((1.-smoothstep(0.,290.*uK,hd))*uP,2.)*.5,0.,1.);\n"+
"vec3 tint=mix(GOLD,WINE,smoothstep(-H*1.5,H*.9,b));\n"+
/* dalga: tıklanan noktadan genişleyen halka */
"float rw=0.;if(uR.z>0.){float d=distance(f,uR.xy),r=uR.z*1100.*uK;rw=(1.-smoothstep(0.,95.*uK,abs(d-r)))*(1.-uR.z);}\n"+
"float s=0.;for(int i=0;i<6;i++){vec2 e=max(max(uS[i].xy-f,f-uS[i].zw),0.);s=max(s,1.-smoothstep(4.*uK,84.*uK,length(e)));}\n"+
"tint=mix(tint,SAFE,s);vec3 c=mix(BG,tint,ink);\n"+
"float sp=32.*uK;vec2 g=mod(f,sp)-sp*.5;float a=max(ink,rw),z=1.35*uK*(1.+ink*1.8+rw*2.6*(1.-s)),d=1.-smoothstep(z-.9,z+.9,length(g));\n"+
"vec3 dc=mix(mix(DOT,HOLE,ink),GOLD,rw*(1.-s));o=vec4(mix(c,dc,d*mix(1.,.45,s)),1.);}";
var gl=C.getContext("webgl2",{antialias:false,alpha:false}),U={},K=1,ok=false;
function sh(t,s){var x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);return x}
if(gl){var P=gl.createProgram();gl.attachShader(P,sh(gl.VERTEX_SHADER,VS));gl.attachShader(P,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(P);
  if(gl.getProgramParameter(P,gl.LINK_STATUS)){ok=true;gl.useProgram(P);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
    var q=gl.getAttribLocation(P,"q");gl.enableVertexAttribArray(q);gl.vertexAttribPointer(q,2,gl.FLOAT,false,0,0);["uT","uP","uK","uS","uR"].forEach(function(n){U[n]=gl.getUniformLocation(P,n)})}}
if(!ok)C.hidden=true;

var T=new Float32Array(N*2),px=0,py=0,ex=0,ey=0,pres=0,inside=false,seeded=false,moved=-1e9,touched=false,rip=null,frame=0,S=new Float32Array(24);
function rects(){/* yazının gerçekten kapladığı alan (blok genişliği değil) */return ["h1",".m-c p",".m-fb",".m-logo",".g-l",".m-say"].map(function(k){var g=document.createRange();g.selectNodeContents(G.querySelector(k));return g.getBoundingClientRect()})}
function size(){if(!ok)return;K=Math.min(devicePixelRatio||1,1.5);C.width=Math.round(innerWidth*K);C.height=Math.round(innerHeight*K);gl.viewport(0,0,C.width,C.height);
  rects().forEach(function(r,i){S.set([(r.left-6)*K,(innerHeight-r.bottom-4)*K,(r.right+6)*K,(innerHeight-r.top+4)*K],i*4)});draw(0)}
function draw(rz){gl.uniform2fv(U.uT,T);gl.uniform1f(U.uP,pres);gl.uniform1f(U.uK,K);gl.uniform4fv(U.uS,S);gl.uniform3f(U.uR,rip?rip.x*K:0,rip?(innerHeight-rip.y)*K:0,rz);gl.drawArrays(gl.TRIANGLES,0,3)}
function loop(now){frame=0;if(document.hidden)return;var idle=now-moved;
  /* dokunulmadıysa iz kendi kendine gezinir: ekranın oynanabilir olduğu anlaşılır */
  var auto=!touched||idle>6000;if(auto){var t=now/1000;px=innerWidth*(.5+.4*Math.sin(t*.43+1.2));py=innerHeight*(.52+.36*Math.sin(t*.61))}
  if(!seeded){seeded=true;ex=px;ey=py;for(var i=0;i<N;i++){T[i*2]=px*K;T[i*2+1]=(innerHeight-py)*K}}
  var x=Math.min(Math.max((idle-100)/1100,0),1),fade=auto?0:x*x*x*(x*(x*6-15)+10);
  pres+=((auto?.62:inside?1:0)-pres)*.08;if(!auto)pres=Math.min(pres,1-fade);
  var e=auto?.06:.22;ex+=(px-ex)*e;ey+=(py-ey)*e;T[0]=ex*K;T[1]=(innerHeight-ey)*K;
  for(var j=1;j<N;j++){T[j*2]+=(T[j*2-2]-T[j*2])*.45;T[j*2+1]+=(T[j*2-1]-T[j*2+1])*.45}
  var rz=0;if(rip){rz=(now-rip.t)/DUR;if(rz>=1){rip=null;rz=0}else rz=1-Math.pow(1-Math.max(rz,.001),2)}
  draw(rz);frame=requestAnimationFrame(loop)}
function go(){if(ok&&!still&&!frame)frame=requestAnimationFrame(loop)}
function wave(x,y){if(!still)rip={x:x,y:y,t:performance.now()}}

/* ---------- oyun: 6 altın yaprak ---------- */
var petals=[],got=0;
function place(){var bad=rects().concat([tray,again,G.querySelector(".m-ig")].map(function(e){return e.getBoundingClientRect()})),w=innerWidth,h=innerHeight,done=[];
  petals.forEach(function(p){if(p.got)return;var best=null,bs=-1e9;
    for(var n=0;n<90;n++){var x=34+Math.random()*(w-68),y=34+Math.random()*(h-68),m=1e9;
      bad.forEach(function(r){if(r.width)m=Math.min(m,Math.hypot(Math.max(r.left-x,0,x-r.right),Math.max(r.top-y,0,y-r.bottom))-30)});
      m=Math.min(m,60);done.forEach(function(d){m=Math.min(m,(Math.hypot(d[0]-x,d[1]-y)-60)*.6)});if(m>bs){bs=m;best=[x,y]}if(m>=60)break}
    done.push(best);p.x=best[0];p.y=best[1];p.el.style.left=p.x+"px";p.el.style.top=p.y+"px"})}
function near(x,y,r){petals.forEach(function(p){if(p.got)return;var d=Math.hypot(p.x-x,p.y-y);p.el.style.setProperty("--n",Math.max(0,1-d/170).toFixed(3));if(d<r)take(p)})}
function take(p){if(p.got)return;p.got=true;var i=got++,s=slots[i],r=s.getBoundingClientRect(),hadFocus=document.activeElement===p.el;
  p.el.classList.add("go");p.el.style.transform="translate("+(r.left+r.width/2-p.x)+"px,"+(r.top+r.height/2-p.y)+"px) rotate("+(i*60+360)+"deg)";p.el.disabled=true;
  if(hadFocus){var nx=petals.filter(function(z){return !z.got})[0];if(nx)nx.el.focus()}
  setTimeout(function(){s.classList.add("on");p.el.classList.add("off");if(got<6)say.textContent=got+" / 6";
    if(got===6&&slots.every(function(z){return z.classList.contains("on")})){say.textContent=W[1];again.hidden=false;tray.classList.add("full");var b=tray.getBoundingClientRect();wave(b.left+b.width/2,b.top+b.height/2);if(hadFocus)again.focus();size()}},still?0:720)}
function start(){got=0;field.textContent="";petals=[];slots.forEach(function(s){s.classList.remove("on")});tray.classList.remove("full");again.hidden=true;say.textContent=W[0];
  for(var i=0;i<6;i++){var b=document.createElement("button");b.type="button";b.className="m-petal";b.setAttribute("aria-label",W[2]);b.style.setProperty("--d",(-i*.9)+"s");b.style.setProperty("--a",(i*60+20)+"deg");
    b.innerHTML='<svg viewBox="-20 -34 40 68" aria-hidden="true"><path d="M0-32C17-12 17 12 0 32C-17 12-17-12 0-32Z"/></svg>';(function(p){b.addEventListener("click",function(){take(p)});petals.push(p)})({el:b,got:false});field.appendChild(b)}
  place()}
again.addEventListener("click",function(){start();size()});

/* ---------- imleç ve parmak ---------- */
function move(e){px=e.clientX;py=e.clientY;moved=performance.now();touched=inside=true;near(px,py,e.pointerType==="mouse"?26:36);
  if(!still){tray.style.setProperty("--rx",((.5-py/innerHeight)*16).toFixed(2)+"deg");tray.style.setProperty("--ry",((px/innerWidth-.5)*20).toFixed(2)+"deg")}}
addEventListener("pointermove",move,{passive:true});
addEventListener("pointerdown",function(e){move(e);if(!e.target.closest("a,button"))wave(e.clientX,e.clientY)},{passive:true});
addEventListener("pointerup",function(e){if(e.pointerType!=="mouse")inside=false});
document.documentElement.addEventListener("pointerleave",function(){inside=false});
document.addEventListener("visibilitychange",go);
var rt;addEventListener("resize",function(){clearTimeout(rt);rt=setTimeout(function(){size();place()},120)});
start();size();go();if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){size();if(!got)place()});
})();
