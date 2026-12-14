const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');const root=__dirname;
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200);r.end(d);});}).listen(0,async()=>{
 const b=await chromium.launch();const u=`http://127.0.0.1:${srv.address().port}/brand.html`;
 let p=await b.newPage({viewport:{width:1080,height:1080}});await p.goto(u+'?a#pfp');await p.waitForFunction('window.ready===true');await p.screenshot({path:'pfp_text.png'});
 p=await b.newPage({viewport:{width:1920,height:1080}});await p.goto(u+'?b#wm');await p.waitForFunction('window.ready===true');await p.screenshot({path:'watermark.png',omitBackground:true});
 await b.close();srv.close();});
