// node snap.cjs outdir scale t1 t2 ...
const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'Content-Type':{'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png','.mjs':'text/javascript','.woff2':'font/woff2','.svg':'image/svg+xml','.webp':'image/webp','.jpg':'image/jpeg'}[ext]||'application/octet-stream'});r.end(d)})}).listen(0,'127.0.0.1',async()=>{
 const port=srv.address().port;const [out,sc,...ts]=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
 const b=await chromium.launch();const p=await b.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:+sc});
 p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>console.log('LOG',m.text()));
 await p.goto(`http://127.0.0.1:${port}/index.html`);await p.waitForFunction('window.READY===true',null,{timeout:30000});
 for(const t of ts){await p.evaluate(t=>seek(+t),t);await p.screenshot({path:`${out}/t${(+t).toFixed(2).padStart(6,'0')}.png`});}
 if(out.includes('cues')){fs.writeFileSync('cues.json',JSON.stringify(await p.evaluate(()=>M.cues)))}
 await b.close();srv.close();process.exit(0);});
