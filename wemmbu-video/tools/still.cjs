const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');const [,,pg,out]=process.argv;const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200,{'Content-Type':f.endsWith('.js')?'text/javascript':'text/html'});r.end(d);});}).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:1920,height:1080}});p.on('pageerror',e=>console.log('ERR',e.message));
 await p.goto(`http://127.0.0.1:${srv.address().port}/${pg}`);await p.waitForFunction('window.ready===true');
 const d=await p.evaluate(()=>{renderFrame(0);return document.querySelector('canvas').toDataURL('image/png');});fs.writeFileSync(out,Buffer.from(d.split(',')[1],'base64'));await b.close();srv.close();});
