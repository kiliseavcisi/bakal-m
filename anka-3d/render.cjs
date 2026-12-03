// node render.cjs outdir i0 i1   (subframe indices; 2 subframes per 60fps frame)
const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname;const [out,a,b]=process.argv.slice(2);const i0=+a,i1=+b;fs.mkdirSync(out,{recursive:true});
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'Content-Type':{'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png','.mjs':'text/javascript','.woff2':'font/woff2','.svg':'image/svg+xml','.webp':'image/webp','.jpg':'image/jpeg'}[ext]||'application/octet-stream'});r.end(d)})});
const subT=i=>Math.floor(i/2)/60+((i%2)-0.5)/240;
async function open(port){const br=await chromium.launch();const p=await br.newPage({viewport:{width:1920,height:1080}});await p.goto(`http://127.0.0.1:${port}/index.html`);await p.waitForFunction('window.READY===true',null,{timeout:60000});return {br,p};}
srv.listen(0,'127.0.0.1',async()=>{const port=srv.address().port;let {br,p}=await open(port);
 for(let i=i0;i<i1;i++){const f=`${out}/s${String(i-i0).padStart(5,'0')}.png`;
  for(let tr=0;tr<4;tr++){try{await p.evaluate(t=>seek(Math.max(0,t)),subT(i));await p.screenshot({path:f});break;}catch(e){console.log('retry',i,e.message);try{await br.close()}catch{};({br,p}=await open(port));}}}
 try{await br.close()}catch{};srv.close();process.exit(0);});
