const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'Content-Type':{'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.woff2':'font/woff2','.svg':'image/svg+xml'}[ext]||'application/octet-stream'});r.end(d)})}).listen(0,'127.0.0.1',async()=>{
 const b=await chromium.launch({args:process.argv[2]?process.argv[2].split(' '):[]});const p=await b.newPage({viewport:{width:1920,height:1080}});
 p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>console.log('LOG',m.text().slice(0,200)));
 await p.goto(`http://127.0.0.1:${srv.address().port}/index.html`);await p.waitForFunction('window.READY===true',null,{timeout:60000});
 console.log(await p.evaluate(()=>{const g=document.createElement('canvas').getContext('webgl2');const d=g.getExtension('WEBGL_debug_renderer_info');return d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):'?'}));
 for(const t of [5,18]){const t0=Date.now();for(let i=0;i<5;i++){await p.evaluate(t=>seek(t),t+i/240);await p.screenshot({path:'/tmp/claude-0/b.png'});}console.log('t',t,(Date.now()-t0)/5,'ms/frame');}
 await b.close();srv.close();process.exit(0);});
