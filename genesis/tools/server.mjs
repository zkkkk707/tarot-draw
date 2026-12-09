// Static file server + frame sink. Usage: node server.mjs <port>
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const root = path.join(path.dirname(new URL(import.meta.url).pathname), '..');
const mime = {'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.wasm':'application/wasm','.bin':'application/octet-stream'};
export function startServer(port, onFrame){
  const srv = http.createServer((req,res)=>{
    const u = new URL(req.url, 'http://x');
    if(req.method==='POST' && u.pathname==='/frame'){
      const chunks=[]; req.on('data',c=>chunks.push(c)); req.on('end',async()=>{ try{ await onFrame(u.searchParams, Buffer.concat(chunks)); res.writeHead(200,{'Access-Control-Allow-Origin':'*'}); res.end('ok'); }catch(e){ res.writeHead(500); res.end(String(e)); } });
      return;
    }
    let p = path.normalize(path.join(root, decodeURIComponent(u.pathname)));
    if(!p.startsWith(root)){ res.writeHead(403); res.end(); return; }
    fs.readFile(p,(err,data)=>{ if(err){ res.writeHead(404); res.end('nf'); return; } res.writeHead(200,{'Content-Type':mime[path.extname(p)]||'application/octet-stream','Cache-Control':'no-store'}); res.end(data); });
  });
  return new Promise(r=>srv.listen(port,'127.0.0.1',()=>r(srv)));
}
if(process.argv[1]===new URL(import.meta.url).pathname){ startServer(+process.argv[2]||8765, async()=>{}).then(()=>console.log('listening')); }
