const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');
const pages=process.argv.slice(2);const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200,{'Content-Type':f.endsWith('.js')?'text/javascript':'text/html'});r.end(d);});}).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 for(const pg of pages){const p=await b.newPage({viewport:{width:1920,height:1080}});p.on('pageerror',e=>console.log(pg,'ERR',e.message));
  await p.goto(`http://127.0.0.1:${srv.address().port}/${pg}`);await p.waitForFunction('window.ready===true',null,{timeout:60000}).catch(e=>console.log(pg,'not ready'));
  const dur=await p.evaluate('window.DUR').catch(()=>0);if(!dur)continue;
  for(const f of [0.35,0.95]){const d=await p.evaluate(t=>{renderFrame(t);return document.querySelector('canvas').toDataURL('image/jpeg',0.85);},dur*f);fs.writeFileSync(`prev_${pg}_${f}.jpg`,Buffer.from(d.split(',')[1],'base64'));}
  await p.close();}
 await b.close();srv.close();});
