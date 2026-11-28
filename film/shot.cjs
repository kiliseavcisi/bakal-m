const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1440,height:900}});
await p.goto('https://pasadonerks.com/',{waitUntil:'networkidle',timeout:60000});await p.waitForTimeout(2000);
await p.screenshot({path:'site_full.png',fullPage:true});
const info=await p.evaluate(()=>{const o={};for(const el of document.querySelectorAll('h1,h2,h3,a,button,body,header,.elementor-heading-title,p,span')){const cs=getComputedStyle(el);const k=cs.fontFamily+'|'+cs.color+'|'+cs.backgroundColor;o[k]=(o[k]||0)+1}
const r=getComputedStyle(document.documentElement);const vars={};for(const n of ['--e-global-color-primary','--e-global-color-secondary','--e-global-color-text','--e-global-color-accent','--e-global-typography-primary-font-family','--e-global-typography-text-font-family'])vars[n]=r.getPropertyValue(n);
const prices=[...document.querySelectorAll('.price,.woocommerce-Price-amount')].map(e=>e.closest('li,.product,div')?.innerText.replace(/\s+/g,' ').slice(0,80));
return {o:Object.entries(o).sort((a,b)=>b[1]-a[1]).slice(0,15),vars,prices:prices.slice(0,30)}});
console.log(JSON.stringify(info,null,1));await b.close();})();
