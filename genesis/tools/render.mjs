// Offline renderer: N headless Chromium workers render frames deterministically; each chunk of frames is piped into its own
// ffmpeg process as a visually lossless intermediate segment, so the job is resumable and any section can be redone alone.
//   node tools/render.mjs --w 3840 --h 2160 --out out/4k --workers 4 [--from 0 --to 824] [--chunk 12] [--step 1]
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs'; import { WebSocketServer } from 'ws'; import { spawn } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path';
import { startServer } from './server.mjs'; import { FRAMES, FPS } from '../src/core.js';
const A = {}; for (let i = 2; i < process.argv.length; i += 2) A[process.argv[i].replace(/^--/, '')] = process.argv[i + 1];
const W = +A.w || 1280, H = +A.h || 720, OUT = path.resolve(A.out || 'out/preview'), NW = +A.workers || 3, CH = +A.chunk || 12, FROM = +A.from || 0, TO = Math.min(+A.to || FRAMES, FRAMES), STEP = +A.step || 1, MSAA = A.msaa ?? '4', CRF = A.crf || '8', EXTRA = A.extra || '', RECYCLE = +A.recycle || 5;
fs.mkdirSync(OUT, { recursive: true });
const port = 8300 + Math.floor(Math.random() * 300); const srv = await startServer(port, async () => {});
const wss = new WebSocketServer({ server: srv, maxPayload: W * H * 4 + 1024 }); const waiting = new Map();
wss.on('connection', (sock, req) => { const id = +new URL(req.url, 'http://x').searchParams.get('worker'); sock.on('message', (data) => { const w = waiting.get(id); if (w) { waiting.delete(id); w(data); } }); });
const chunks = []; for (let a = Math.floor(FROM / CH) * CH; a < TO; a += CH) { const name = path.join(OUT, `seg_${String(a).padStart(4, '0')}.mkv`); if (!fs.existsSync(name)) chunks.push({ a, b: Math.min(a + CH, FRAMES), name }); }
const total = chunks.reduce((s, c) => s + Math.ceil((c.b - c.a) / STEP), 0); let done = 0; const t0 = Date.now();
console.log(`render ${W}x${H}  frames ${FROM}..${TO} step ${STEP}  ${chunks.length} chunks (${total} frames) on ${NW} workers -> ${OUT}`);
const log = (s) => { const line = `[${new Date().toISOString().slice(11, 19)}] ${s}`; console.log(line); };
async function launch(id) {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-gpu-vsync', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--js-flags=--max-old-space-size=4096'] });
  const page = await browser.newPage({ viewport: { width: 320, height: 180 } });
  page.on('console', (m) => { if (m.type() === 'error') log(`w${id} console: ${m.text().slice(0, 400)}`); }); page.on('pageerror', (e) => log(`w${id} pageerror: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/film.html?w=${W}&h=${H}&msaa=${MSAA}&ws=${port}&worker=${id}${EXTRA}`); await page.waitForFunction('window.ready === true || window.initError', null, { timeout: 600000 });
  const err = await page.evaluate('window.initError'); if (err) throw new Error(err); return { browser, page };
}
function encoder(name) {
  const tmp = name.replace(/\.mkv$/, '.part.mkv');
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(FPS / STEP), '-i', '-', '-vf', 'vflip', '-c:v', 'libx264rgb', '-preset', 'veryfast', '-crf', CRF, '-g', '1000', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const closed = new Promise((res, rej) => ff.on('close', (c) => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  return { write: (buf) => new Promise((res, rej) => ff.stdin.write(buf, (e) => e ? rej(e) : res())), finish: async () => { ff.stdin.end(); await closed; fs.renameSync(tmp, name); }, abort: () => { try { ff.kill('SIGKILL'); } catch (e) {} try { fs.unlinkSync(tmp); } catch (e) {} } };
}
async function worker(id) {
  let B = null, fails = 0, served = 0;
  while (chunks.length) {
    const c = chunks.shift(); let enc = null;
    if (B && served >= RECYCLE) { try { await B.browser.close(); } catch (e) {} B = null; served = 0; }   // bound any slow memory growth
    try {
      if (!B) B = await launch(id);
      enc = encoder(c.name);
      for (let f = c.a; f < c.b; f += STEP) {
        let timer; const got = new Promise((res, rej) => { waiting.set(id, (d) => { clearTimeout(timer); res(d); }); timer = setTimeout(() => rej(new Error('frame timeout ' + f)), 600000); });
        let [, data] = await Promise.all([B.page.evaluate((f) => window.sendFrame(f), f), got]); await enc.write(data); data = null; done++;
      }
      await enc.finish(); fails = 0; served++;
      const el = (Date.now() - t0) / 1000, rate = done / el; log(`w${id} seg ${c.a}-${c.b}  ${done}/${total}  ${(el / done).toFixed(2)} s/frame overall, eta ${((total - done) / rate / 60).toFixed(1)} min`);
    } catch (e) {
      log(`w${id} FAILED chunk ${c.a}: ${String(e.message || e).slice(0, 300)}`); if (enc) enc.abort(); waiting.delete(id); chunks.push(c);
      try { if (B) await B.browser.close(); } catch (e2) {} B = null; if (++fails > 4) { log(`w${id} giving up`); break; }
    }
  }
  if (B) await B.browser.close();
}
await Promise.all(Array.from({ length: NW }, (_, i) => worker(i)));
wss.close(); srv.close(); log(`finished ${done} frames in ${((Date.now() - t0) / 60000).toFixed(1)} min`);
