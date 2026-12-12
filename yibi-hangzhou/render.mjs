// 用无头 Chromium 逐帧渲染并直接编码为视频（帧与音轨逐帧对齐）
// 用法：node render.mjs --w 1280 --h 720 --from 0 --to 1695 --step 1 --out out/preview.mp4 [--frames-dir dir] [--jobs 3]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process';
import { createRequire } from 'node:module'; const { chromium } = createRequire(import.meta.url)('playwright');
const A = Object.fromEntries(process.argv.slice(2).join(' ').split('--').filter(Boolean).map(s => { const [k, ...v] = s.trim().split(' '); return [k, v.join(' ') || true]; }));
const Wd = +(A.w || 1280), Hd = +(A.h || 720), from = +(A.from || 0), to = +(A.to ?? 1695), step = +(A.step || 1), q = +(A.q || 0.93);
const root = path.dirname(new URL(import.meta.url).pathname);
const types = { '.js': 'text/javascript', '.html': 'text/html', '.m4a': 'audio/mp4', '.json': 'application/json' };
const server = http.createServer((req, res) => { const f = path.join(root, decodeURIComponent(req.url.split('?')[0])); fs.readFile(f, (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream' }); res.end(d); }); });
await new Promise(r => server.listen(0, r)); const port = server.address().port;
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] });
const page = await browser.newPage({ viewport: { width: 800, height: 450 } });
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text().slice(0, 2000)); });
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.goto(`http://localhost:${port}/index.html?w=${Wd}&h=${Hd}&msaa=${A.msaa ?? 4}`);
await page.waitForFunction(() => window.YB && window.YB.ready, null, { timeout: 0 });
const frames = []; for (let i = from; i <= to; i += step) frames.push(i);
let ff = null;
if (A.out) {
  fs.mkdirSync(path.dirname(A.out), { recursive: true });
  ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(60 / step), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', A.preset || 'medium', '-crf', A.crf || '16', '-pix_fmt', 'yuv420p', A.out], { stdio: ['pipe', 'inherit', 'inherit'] });
}
if (A['frames-dir']) fs.mkdirSync(A['frames-dir'], { recursive: true });
const t0 = Date.now();
for (const [n, i] of frames.entries()) {
  await page.evaluate(i => window.YB.renderFrame(i), i);
  const url = await page.evaluate(q => window.YB.grab(q), q);
  const buf = Buffer.from(url.split(',')[1], 'base64');
  if (ff) { if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); }
  if (A['frames-dir']) fs.writeFileSync(path.join(A['frames-dir'], `f${String(i).padStart(5, '0')}.jpg`), buf);
  if (n % 20 === 0 || n === frames.length - 1) { const el = (Date.now() - t0) / 1000; console.log(`frame ${i} (${n + 1}/${frames.length}) ${(el / (n + 1)).toFixed(2)}s/f eta ${((frames.length - n - 1) * el / (n + 1) / 60).toFixed(1)}min`); }
}
if (ff) { ff.stdin.end(); await new Promise(r => ff.on('close', r)); }
await browser.close(); server.close();
