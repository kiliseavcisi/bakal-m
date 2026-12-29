#!/usr/bin/env node
/* Tuana's yayın üreticisi.
   Kaynak: kose/prototip (index.html tek dosya). Çıktı: her ürün, kategori ve dil için içeriği hazır HTML.
   Kullanım: node kose/araclar/yayin.js <çıktı klasörü>
   Panelden yayınlanan ürünleri canlı /cfg adresinden okur; panelde ürün eklenince ya da adı değişince yeniden çalıştırın.
   sluglar.json: verilen adresler (değişmesin diye saklanır). tarihler.json: sayfanın gerçekten değiştiği gün (sitemap lastmod). */
const fs=require("fs"),path=require("path"),crypto=require("crypto"),{execFileSync}=require("child_process");
const {chromium}=require("playwright");
const SRC=path.join(__dirname,"../prototip"),OUT=path.resolve(process.argv[2]||path.join(__dirname,"../yayin")),SITE="https://tuanasks.com";
const LANGS=["sq","en","tr","sr"],DIR={sq:"",en:"/en",tr:"/tr",sr:"/sr"};
const rd=(f,d)=>{try{return JSON.parse(fs.readFileSync(path.join(__dirname,f),"utf8"))}catch(e){return d}};
const hash=s=>crypto.createHash("sha1").update(s).digest("hex").slice(0,10);
const slug=s=>s.toLowerCase().replace(/ı/g,"i").replace(/đ/g,"dj").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"");
const FIX={home:{sq:"/",en:"/en/",tr:"/tr/",sr:"/sr/"},
 shop:{sq:"/produkte",en:"/en/products",tr:"/tr/urunler",sr:"/sr/proizvodi"},
 bag:{sq:"/krijo-canten",en:"/en/gift-bag",tr:"/tr/hediye-cantasi",sr:"/sr/poklon-kesa"},
 "b-new":{sq:"/krijo-tabakane",en:"/en/gift-tray",tr:"/tr/hediye-tepsisi",sr:"/sr/poklon-tacna"},
 help:{sq:"/ndihme",en:"/en/help",tr:"/tr/yardim",sr:"/sr/pomoc"},
 terms:{sq:"/kushtet",en:"/en/terms",tr:"/tr/kosullar",sr:"/sr/uslovi"},
 privacy:{sq:"/privatesia",en:"/en/privacy",tr:"/tr/gizlilik",sr:"/sr/privatnost"},
 returns:{sq:"/kthimet",en:"/en/returns",tr:"/tr/iade",sr:"/sr/povracaj"}};
const BASE={pr:{sq:"/produkte/",en:"/en/products/",tr:"/tr/urunler/",sr:"/sr/proizvodi/"},c:{sq:"/kategori/",en:"/en/category/",tr:"/tr/kategori/",sr:"/sr/kategorija/"},b:{sq:"/tabaka/",en:"/en/gift-trays/",tr:"/tr/hediye-tepsileri/",sr:"/sr/poklon-tacne/"}};
const MIME={html:"text/html; charset=utf-8",js:"text/javascript",css:"text/css",svg:"image/svg+xml",png:"image/png",jpg:"image/jpeg",webp:"image/webp",woff2:"font/woff2",json:"application/json",webmanifest:"application/manifest+json",ico:"image/x-icon"};
const fileOf=p=>p==="/"?"index.html":p.endsWith("/")?p.slice(1)+"index.html":p.slice(1)+".html";

(async()=>{
  let src=fs.readFileSync(path.join(SRC,"index.html"),"utf8");
  const api=(fs.readFileSync(path.join(SRC,"config.js"),"utf8").match(/^\s*api:\s*"(https[^"]+)"/m)||[])[1];
  let live={cfg:null,stock:null,at:0,noOtp:true};
  if(api)live=JSON.parse(execFileSync("curl",["-sS","-f","-m","30",api+"/cfg"],{encoding:"utf8"}));
  console.log("canlı ayar:",live.at?new Date(live.at).toISOString():"panelden henüz yayın yok, yerleşik ürünler");
  const b=await chromium.launch();
  const ctxFor=async serve=>{const c=await b.newContext({viewport:{width:1280,height:900},timezoneId:"Europe/Belgrade"});
    await c.addInitScript(l=>{if(l.cfg)localStorage.setItem("urime:cfg",JSON.stringify(l.cfg));if(l.stock)localStorage.setItem("urime:stock",JSON.stringify(l.stock));localStorage.setItem("urime:cfgAt",String(l.at||0))},live);
    await c.route("**/*",r=>{const u=new URL(r.request().url());if(api&&u.href.startsWith(api))return r.fulfill({json:live});if(u.origin!==SITE)return r.abort();return serve(r,decodeURIComponent(u.pathname))});return c};
  const send=(r,f)=>fs.existsSync(f)&&fs.statSync(f).isFile()?r.fulfill({body:fs.readFileSync(f),contentType:MIME[f.split(".").pop()]||"application/octet-stream"}):r.fulfill({status:404,body:""});

  /* 1) ürün, kategori ve tepsi listesi */
  const ev=src.replace("const prodVisible=","window.__ev=s=>eval(s);const prodVisible=");
  let c=await ctxFor((r,p)=>p==="/"?r.fulfill({body:ev,contentType:MIME.html}):send(r,path.join(SRC,p)));
  let pg=await c.newPage();await pg.goto(SITE+"/");
  const D=await pg.evaluate(()=>__ev(`(()=>{const nm=f=>Object.fromEntries(LANGS.map(l=>[l,f(l)]));return {
    pr:PROD.filter(prodVisible).map(p=>[p.id,nm(l=>(p.n&&(p.n[l]||p.n.sq))||p.id)]),
    c:OCC.filter(o=>occCount(o)).map(o=>["c-"+o,nm(l=>T[l].cOcc[o]||T.sq.cOcc[o]||o)]),
    d:DEPTS.filter(d=>deptCats(d).length).map(d=>["d-"+d.id,nm(l=>{const k=S.lang;S.lang=l;const x=deptLabel(d);S.lang=k;return x})]),
    b:TPL.filter(tplVisible).map(x=>["b-"+x.id,nm(l=>T[l].tpl[x.id]||T.sq.tpl[x.id]||x.id)])}})()`));
  await c.close();
  const saved=rd("sluglar.json",{}),used=new Set();Object.values(FIX).forEach(x=>Object.values(x).forEach(p=>used.add(p)));
  Object.values(saved).forEach(x=>Object.values(x).forEach(p=>used.add(p)));
  const PATHS={...FIX};
  for(const [kind,list] of [["pr",D.pr],["c",D.c],["c",D.d],["b",D.b]])for(const [id,names] of list){
    saved[id]=saved[id]||{};
    for(const l of LANGS)if(!saved[id][l]){let p=BASE[kind][l]+(slug(names[l])||slug(id)),q=p,n=2;while(used.has(q))q=p+"-"+n++;used.add(q);saved[id][l]=q}
    PATHS[id]=saved[id]}
  fs.writeFileSync(path.join(__dirname,"sluglar.json"),JSON.stringify(saved,null,1)+"\n");

  /* 2) ortak dosyalar: kod ve stil ayrı, adı içerikten (bir yıl önbellek) */
  if(fs.existsSync(OUT)&&fs.readdirSync(OUT).length&&!fs.existsSync(path.join(OUT,".tuanas-yayin"))){console.error("Klasör boş değil ve bu araç üretmemiş: "+OUT);process.exit(1)}
  fs.rmSync(OUT,{recursive:true,force:true});fs.mkdirSync(OUT,{recursive:true});fs.writeFileSync(path.join(OUT,".tuanas-yayin"),"");
  for(const f of fs.readdirSync(SRC))if(!["index.html","DENETIM.md","sitemap.xml","manifest.webmanifest"].includes(f))fs.cpSync(path.join(SRC,f),path.join(OUT,f),{recursive:true});
  const css=src.match(/<style>([\s\S]*?)<\/style>/)[1];
  const bi=src.indexOf('<script src="config.js"></script>'),tail=src.slice(bi);
  const js="window.TU_PATHS="+JSON.stringify(PATHS)+";\n"+fs.readFileSync(path.join(SRC,"metinler.js"),"utf8")+"\n"+[...tail.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join("\n;\n");
  const fCss=`assets/tuanas.${hash(css)}.css`,fJs=`assets/tuanas.${hash(js)}.js`;
  fs.mkdirSync(path.join(OUT,"assets"));fs.writeFileSync(path.join(OUT,fCss),css);fs.writeFileSync(path.join(OUT,fJs),js);
  const mf=JSON.parse(fs.readFileSync(path.join(SRC,"manifest.webmanifest"),"utf8"));mf.start_url="/";mf.scope="/";mf.icons.forEach(i=>i.src="/"+i.src);fs.writeFileSync(path.join(OUT,"manifest.webmanifest"),JSON.stringify(mf));
  /* dil adresten gelir; ana adrese gelen, daha önce başka dil seçmiş ziyaretçi kendi diline gider; eski ?lang= bağlantıları çalışır */
  const boot=l=>`<script>try{var H={sq:"/",en:"/en/",tr:"/tr/",sr:"/sr/"},P=location.pathname,u=new URLSearchParams(location.search),q=u.get("lang"),s=JSON.parse(localStorage.getItem("urime:lang")||'"sq"');if(H[q]){u.delete("lang");localStorage.setItem("urime:lang",JSON.stringify(q));var r=u.toString();location.replace((P==="/"||P==="/index.html"?H[q]:P)+(r?"?"+r:"")+location.hash)}else if((P==="/"||P==="/index.html")&&H[s]&&s!=="sq")location.replace(H[s]+location.search+location.hash);else localStorage.setItem("urime:lang",'"${l}"')}catch(e){}</script>`;
  const shell=l=>(src.slice(0,bi).replace(/<style>[\s\S]*?<\/style>/,`<link rel="preload" href="/fonts/onest-400-cebbb5.woff2" as="font" type="font/woff2" crossorigin>\n<link rel="stylesheet" href="/${fCss}">\n<script src="/config.js" defer></script>\n<script src="/${fJs}" defer></script>`)
     .replace(/<script>try\{var q=[\s\S]*?<\/script>/,()=>boot(l)).replace(/<html lang="[^"]*"/,`<html lang="${l==="sr"?"sr-Latn":l}"`)
     .replace(/href="(fonts\/|favicon\.svg|apple-touch|manifest)/g,'href="/$1').replace('<link rel="icon"','<link rel="icon" href="/favicon.ico" sizes="32x32">\n<link rel="icon"'));
  const SH=Object.fromEntries(LANGS.map(l=>[l,shell(l)]));
  const P2R={};for(const k in PATHS)for(const l of LANGS)P2R[PATHS[k][l]]=[k,l];

  /* 3) her sayfayı çiz ve kaydet */
  const jobs=[];for(const k in PATHS)for(const l of LANGS)jobs.push([k,l,PATHS[k][l]]);jobs.push(["404","sq","/404"]);
  const dates=rd("tarihler.json",{}),today=new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Belgrade"}),nd={},rep=[],errs=[];
  const work=async()=>{for(let j;(j=jobs.shift());){const [k,l,p]=j;
    const c=await ctxFor((r,q)=>r.request().resourceType()==="document"?r.fulfill({body:SH[l],contentType:MIME.html}):/^(image|font)$/.test(r.request().resourceType())||q.startsWith("/vendor/")?r.abort():send(r,path.join(OUT,q)));/* 3B ve görseller çizim için gerekmez */
    await c.addInitScript(l=>{localStorage.setItem("urime:lang",JSON.stringify(l));localStorage.setItem("urime:gor","1");localStorage.setItem("urime:bakim","gor")/* açılış ekranı hazır sayfaya yazılmasın */},l);
    const pg=await c.newPage();pg.on("pageerror",e=>errs.push(p+": "+e.message));
    await pg.goto(SITE+p,{waitUntil:"domcontentloaded"});await pg.waitForFunction(()=>document.querySelector("#app h1")&&!document.querySelector("#app .loading"));
    const r=await pg.evaluate(k=>{
      const $=s=>document.querySelector(s),A=$("#app");
      /* fiyat hazır HTML'e yazılmaz: panelde değişince eski fiyat kalmasın (canlı fiyatı kod yazar) */
      document.querySelectorAll(".shipl,.strip-sh,.shipn,#bmin").forEach(e=>{e.textContent=""});
      const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),L=[];while(w.nextNode())L.push(w.currentNode);
      L.forEach(n=>{if(!n.parentElement.closest("script,style")&&n.data.length<70&&/\d\s*€/.test(n.data))n.data=n.data.replace(/\s*·?\s*[−-]?\d[\d.,]*\s*€/g,"\u00a0")});
      /* tepsi çizimleri çok büyük (sayfa başına 1 MB'ı geçiyor): çerçevesi kalır, içini kod çizer */
      document.querySelectorAll("body svg").forEach(e=>{if(e.isConnected&&e.innerHTML.length>2500&&!e.querySelector("symbol")&&!e.closest("defs"))e.innerHTML=""});
      document.querySelectorAll(".ckb").forEach(e=>{e.hidden=true;e.innerHTML=""});
      document.body.removeAttribute("style");document.documentElement.removeAttribute("style");
      document.querySelectorAll("canvas").forEach(e=>e.remove());
      const ld=document.getElementById("ldp");if(ld&&/"offers"/.test(ld.textContent))ld.remove();
      if(k==="404")document.querySelectorAll('link[rel="canonical"],link[rel="alternate"]').forEach(e=>e.remove());
      const words=A.textContent.trim().split(/\s+/).length;
      return {html:"<!doctype html>\n"+document.documentElement.outerHTML,title:document.title,desc:$('meta[name="description"]').content,can:($('link[rel="canonical"]')||{}).href,h1:document.querySelectorAll("h1").length,robots:$('meta[name="robots"]').content,text:document.title+$("meta[name=\"description\"]").content+(/^b/.test(k)?"":A.textContent),words,euro:(document.body.innerText.match(/[^\n]{0,30}\d\s*€/g)||[]).slice(0,3)}},k);
    const f=path.join(OUT,fileOf(p));fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,r.html);
    const h=hash(r.text);nd[p]=dates[p]&&dates[p][0]===h?dates[p]:[h,today];
    rep.push({k,l,p,...r,html:undefined,text:undefined,kb:Math.round(r.html.length/1024)});await c.close()}};
  await Promise.all(Array.from({length:Math.max(2,Math.min(8,require('os').cpus().length))},work));await b.close();
  fs.writeFileSync(path.join(__dirname,"tarihler.json"),JSON.stringify(Object.fromEntries(Object.entries(nd).filter(([p])=>p!=="/404").sort()),null,0).replace(/\],/g,"],\n")+"\n");

  /* 4) sitemap ve llms.txt */
  const x=s=>s.replace(/&/g,"&amp;"),hl=k=>LANGS.map(l=>`<xhtml:link rel="alternate" hreflang="${l==="sr"?"sr-Latn":l}" href="${x(SITE+PATHS[k][l])}"/>`).join("")+`<xhtml:link rel="alternate" hreflang="x-default" href="${x(SITE+PATHS[k].sq)}"/>`;
  fs.writeFileSync(path.join(OUT,"sitemap.xml"),`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n`+Object.keys(PATHS).flatMap(k=>LANGS.map(l=>`<url><loc>${x(SITE+PATHS[k][l])}</loc><lastmod>${nd[PATHS[k][l]][1]}</lastmod>${hl(k)}</url>`)).join("\n")+"\n</urlset>\n");
  const by=(k,l)=>rep.find(r=>r.k===k&&r.l===l),li=k=>{const r=by(k,"en");return `- [${r.title.replace(/ · [^·]*$/,"")}](${SITE+r.p}): ${r.desc}`};
  fs.writeFileSync(path.join(OUT,"llms.txt"),`# Tuana's\n\n> ${by("home","en").desc}\n\nLanguages: Albanian (${SITE}/), English (${SITE}/en/), Turkish (${SITE}/tr/), Serbian (${SITE}/sr/). Prices and stock are shown live on each product page.\n\n## Categories\n${[...D.d,...D.c].map(a=>li(a[0])).join("\n")}\n\n## Gift trays and bags\n${["b-new","bag",...D.b.map(a=>a[0])].map(li).join("\n")}\n\n## Products\n${D.pr.map(a=>li(a[0])).join("\n")}\n\n## Help\n${["help","returns","terms","privacy"].map(li).join("\n")}\n`);
  /* 5) satır içi kodların özetleri: script-src'de 'unsafe-inline' kalmaz */
  const HS=new Set(),walk=d=>fs.readdirSync(d,{withFileTypes:true}).forEach(e=>{const f=path.join(d,e.name);if(e.isDirectory())return walk(f);if(!f.endsWith(".html"))return;
    for(const m of fs.readFileSync(f,"utf8").matchAll(/<script(?![^>]*\bsrc=)([^>]*)>([\s\S]*?)<\/script>/g))if(!/type="application\/ld\+json"/.test(m[1]))HS.add("'sha256-"+crypto.createHash("sha256").update(m[2]).digest("base64")+"'")});walk(OUT);
  const hf=path.join(OUT,"_headers"),H0=fs.readFileSync(hf,"utf8"),H1=H0.replace("script-src 'self' 'unsafe-inline'","script-src 'self' "+[...HS].join(" "));
  const uz=Math.max(...H1.split("\n").map(x=>x.length));if(H1===H0||uz>2000){console.error("CSP yazılamadı",uz);process.exit(1)}
  fs.writeFileSync(hf,H1);console.log("CSP özet:",HS.size,"| en uzun satır:",uz);
  const sec=new Date(Date.now()+31536e6).toISOString().slice(0,10);fs.mkdirSync(path.join(OUT,".well-known"),{recursive:true});
  fs.writeFileSync(path.join(OUT,".well-known/security.txt"),`Contact: ${SITE}/ndihme\nExpires: ${sec}T00:00:00.000Z\nPreferred-Languages: sq, en, tr\nCanonical: ${SITE}/.well-known/security.txt\n`);
  fs.writeFileSync(path.join(OUT,".assetsignore"),".tuanas-yayin\n.assetsignore\n");
  fs.writeFileSync(path.join(OUT,"surum.txt"),new Date().toISOString().slice(0,16)+"Z\n"); // otomatik yayını doğrulamak için
  fs.writeFileSync(path.join(OUT,".tuanas-yayin"),JSON.stringify(rep));
  const dup=f=>{const m={};rep.forEach(r=>(m[r[f]]=m[r[f]]||[]).push(r.p));return Object.entries(m).filter(e=>e[1].length>1)};
  console.log(rep.length,"sayfa | JS hatası",errs.length,errs.slice(0,3),"| h1≠1:",rep.filter(r=>r.h1!==1).map(r=>r.p),"| aynı başlık:",dup("title"),"| aynı açıklama:",dup("desc"),"| başlık>65:",rep.filter(r=>r.title.length>65).map(r=>r.title),"| açıklama>160:",rep.filter(r=>r.desc.length>160).length,"| noindex:",rep.filter(r=>/noindex/.test(r.robots)).map(r=>r.p));
  console.log("canonical hatalı:",rep.filter(r=>r.k!=="404"&&r.can!==SITE+r.p).map(r=>[r.p,r.can]),"| kelime en az:",rep.slice().sort((a,b)=>a.words-b.words).slice(0,6).map(r=>r.p+" "+r.words),"| KB en çok:",rep.slice().sort((a,b)=>b.kb-a.kb).slice(0,4).map(r=>r.p+" "+r.kb),"| kalan fiyat:",[...new Set(rep.flatMap(r=>r.euro))].slice(0,20));
})().catch(e=>{console.error(e);process.exit(1)});
