// Dumps a top-down preview of the baked terrain (albedo with simple hillshade) as a PPM, for eyeballing the layout.
import fs from 'node:fs'; import { bakeTerrain, bakeMaps } from '../src/terrain.js';
const N = +process.argv[2] || 1024; const t0 = Date.now(); const T = bakeTerrain(N); const t1 = Date.now(); const M = bakeMaps(T); const t2 = Date.now();
console.log("bake", t1 - t0, "ms; maps", t2 - t1, "ms; scale", T.scale.toFixed(3), "sites", JSON.stringify(T.sites));
let mn = 1e9, mx = -1e9; for (const h of T.H) { mn = Math.min(mn, h); mx = Math.max(mx, h); } console.log('H range', mn.toFixed(3), mx.toFixed(3));
const out = Buffer.alloc(N * N * 3); const L = [-0.5, 0.62, -0.6]; const ll = Math.hypot(...L);
for (let i = 0; i < N * N; i++) { const gx = M.A[i * 4 + 1], gz = M.A[i * 4 + 2]; const nl = 1 / Math.hypot(gx, 1, gz); const sh = Math.max(0, (-gx * L[0] + L[1] - gz * L[2]) * nl / ll); const g = M.C[i * 4 + 3] / 255;
  for (let c = 0; c < 3; c++) { let v = M.C[i * 4 + c] / 255; v = v * (0.25 + 0.95 * sh); if (g > 0.3) v = [0.95, 0.75, 0.3][c] * (0.4 + sh); out[i * 3 + c] = Math.max(0, Math.min(255, Math.round(v * 255))); } }
fs.writeFileSync(process.argv[3] || '/tmp/claude-0/s/686783431346/scratchpad/work/terrain.ppm', Buffer.concat([Buffer.from(`P6\n${N} ${N}\n255\n`), out]));
