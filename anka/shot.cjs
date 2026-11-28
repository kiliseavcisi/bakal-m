const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1440,height:900}});
await p.goto('https://ankadrs.com/tr/',{waitUntil:'networkidle',timeout:60000});await p.waitForTimeout(2500);
await p.screenshot({path:'site_full.png',fullPage:true});
const info=await p.evaluate(()=>{const o={};for(const el of document.querySelectorAll('h1,h2,h3,a,button,body,div,p,span')){const cs=getComputedStyle(el);for(const k of [cs.color,cs.backgroundColor])o[k]=(o[k]||0)+1;const f=cs.fontFamily;o['F:'+f]=(o['F:'+f]||0)+1}
const imgs=[...document.images].map(i=>i.currentSrc||i.src);const email=[...document.querySelectorAll('a')].map(a=>a.innerText).filter(t=>t.includes('@'));
return {o:Object.entries(o).sort((a,b)=>b[1]-a[1]).slice(0,25),imgs,email}});
console.log(JSON.stringify(info,null,1));await b.close();})();
