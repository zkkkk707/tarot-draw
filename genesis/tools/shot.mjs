// Renders individual frames for inspection:  node tools/shot.mjs <outDir> <w> <h> <t1,t2,...|f:frame,...> [msaa]
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs'; import fs from 'node:fs'; import path from 'node:path'; import { startServer } from './server.mjs';
const [outDir, w = '960', h = '540', list = '0', msaa = '4', extra = ''] = process.argv.slice(2);
const port = 8700 + Math.floor(Math.random() * 200); const srv = await startServer(port, async () => {});
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-gpu-vsync'] });
const page = await browser.newPage({ viewport: { width: 640, height: 360 } });
page.on('console', (m) => { const t = m.text(); if (m.type() === 'error' || m.type() === 'warning') console.log('[' + m.type() + ']', t.slice(0, 1500)); });
page.on('pageerror', (e) => console.log('[pageerror]', e.message));
const t0 = Date.now(); await page.goto(`http://127.0.0.1:${port}/film.html?w=${w}&h=${h}&msaa=${msaa}${extra}`);
await page.waitForFunction('window.ready === true || window.initError', null, { timeout: 300000 });
const err = await page.evaluate('window.initError'); if (err) { console.log('INIT ERROR', err); await browser.close(); srv.close(); process.exit(1); }
console.log('init', Date.now() - t0, 'ms'); fs.mkdirSync(outDir, { recursive: true });
for (const item of list.split(',')) {
  const frame = item.startsWith('f:') ? +item.slice(2) : Math.round(+item * 60); const t1 = Date.now();
  const url = await page.evaluate(async (f) => { window.film.renderFrame(f); const c = document.querySelector('canvas'); return c.toDataURL('image/png'); }, frame);
  const name = path.join(outDir, `f${String(frame).padStart(4, '0')}.png`); fs.writeFileSync(name, Buffer.from(url.split(',')[1], 'base64')); console.log(name, Date.now() - t1, 'ms');
}
await browser.close(); srv.close();
