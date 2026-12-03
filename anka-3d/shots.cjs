const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname;const out=process.argv[2];const times=process.argv.slice(3).map(Number);
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'Content-Type':{'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.woff2':'font/woff2','.svg':'image/svg+xml'}[ext]||'application/octet-stream'});r.end(d)})}).listen(0,'127.0.0.1',async()=>{
 const b=await chromium.launch();const p=await b.newPage({viewport:{width:1920,height:1080}});
 p.on('pageerror',e=>console.log('ERR',e.message));
 await p.goto(`http://127.0.0.1:${srv.address().port}/index.html`);await p.waitForFunction('window.READY===true',null,{timeout:60000});
 if(out.includes('cues'))fs.writeFileSync(path.join(out,'cues.json'),JSON.stringify(await p.evaluate(()=>M)));
 for(const t of times){await p.evaluate(t=>seek(t),t);await p.screenshot({path:path.join(out,`t${t.toFixed(2).padStart(5,'0')}.png`)});}
 await b.close();srv.close();process.exit(0);});
