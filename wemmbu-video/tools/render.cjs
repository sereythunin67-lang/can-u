const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');
const [,,page_,outDir,fps]=process.argv;const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200,{'Content-Type':f.endsWith('.js')?'text/javascript':'text/html'});r.end(d);});}).listen(0,async()=>{
 const port=srv.address().port;fs.mkdirSync(outDir,{recursive:true});
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:1920,height:1080}});
 p.on('console',m=>console.log('page:',m.text()));p.on('pageerror',e=>console.log('ERR',e.message));
 await p.goto(`http://127.0.0.1:${port}/${page_}`);await p.waitForFunction('window.ready===true',null,{timeout:60000});
 const dur=await p.evaluate('DUR');const n=Math.round(dur*fps);
 for(let i=0;i<n;i++){const d=await p.evaluate(t=>{renderFrame(t);return document.querySelector('canvas').toDataURL('image/jpeg',0.95);},i/fps);
  fs.writeFileSync(path.join(outDir,`f${String(i).padStart(5,'0')}.jpg`),Buffer.from(d.split(',')[1],'base64'));if(i%60==0)console.log('frame',i,'/',n);}
 await b.close();srv.close();});
