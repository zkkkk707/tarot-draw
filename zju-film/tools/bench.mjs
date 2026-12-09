import http from 'http';import fs from 'fs';import path from 'path';import {createRequire} from 'module';
const require=createRequire(import.meta.url);const {chromium}=require('/opt/node-tools/node_modules/playwright');
const root=path.resolve('.');const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.woff2':'font/woff2','.woff':'font/woff','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml','.json':'application/json'};
const srv=http.createServer((q,s)=>{const p=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(p,(e,d)=>{if(e){s.writeHead(404);s.end();return;}s.writeHead(200,{'content-type':mime[path.extname(p)]||'application/octet-stream'});s.end(d);});}).listen(8765);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--enable-webgl','--disable-gpu-vsync']});
const pg=await b.newPage();pg.on('console',m=>console.log('[page]',m.text()));pg.on('pageerror',e=>console.log('[err]',e.message));
await pg.goto('http://localhost:8765/tools/bench.html');await pg.waitForFunction('window.__result',null,{timeout:120000});
console.log(JSON.stringify(await pg.evaluate('window.__result')));await b.close();srv.close();
