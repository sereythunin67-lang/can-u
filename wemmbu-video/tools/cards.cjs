const http=require('http'),fs=require('fs'),path=require('path');const {chromium}=require('playwright');const root=__dirname;
const cards=JSON.parse(fs.readFileSync('cards.json'));fs.mkdirSync('cards',{recursive:true});
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end();}r.writeHead(200);r.end(d);});}).listen(0,async()=>{
 const b=await chromium.launch();const p=await b.newPage({viewport:{width:1920,height:1080}});
 for(const [name,data] of cards){await p.goto(`http://127.0.0.1:${srv.address().port}/card.html?n=${name}#`+encodeURIComponent(JSON.stringify(data)));await p.waitForFunction('window.ready===true');await p.waitForTimeout(150);
  await p.screenshot({path:`cards/${name}.png`,omitBackground:data.type==='lt'});}
 await b.close();srv.close();console.log('done',cards.length);});
