// 世界布局（一幅长卷，自 z=0 的墨滴起向 -z 展开）：
//   山河(0~-290) → 瀑布(-290) → 西湖(-295~-545) → 临安古城(-550~-775) → 龙井茶山(-780~-990) → 钱塘江与新城(-990~-1640)
import { G0 } from './shaders.js';
import { GROW, M } from './timeline.js';
import { cameraPath } from './rig.js';

// ---- 可复现随机数 ----------------------------------------------------------
export function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function hash(x, y) { let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vnoise(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1);
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}
export function fbm(x, y, oct = 5) { let s = 0, a = 0.5, f = 1; for (let i = 0; i < oct; i++) { s += a * vnoise(x * f, y * f); f *= 2.03; a *= 0.5; } return s; }
function ridged(x, y, oct = 6) { let s = 0, a = 0.5, f = 1, w = 1; for (let i = 0; i < oct; i++) { let n = 1 - Math.abs(vnoise(x * f, y * f) * 2 - 1); n *= n; s += n * a * w; w = Math.min(1, n * 1.6); f *= 2.1; a *= 0.5; } return s; }
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;

// ---- 关键区域 ----------------------------------------------------------------
export const LAKE = { cx: 40, cz: -420, rx: 118, rz: 126 };
export const CLIFF_Z = -288;
export const CANAL_X = -30;
export const TOWER = { x: -30, z: -735 };
export const WALL_Z = -775;
// 钱塘江中心线（自左侧入画，转向 -z）
export const RIVER = [[-330, -1000], [-200, -1004], [-95, -1020], [-25, -1055], [2, -1110], [4, -1200], [-2, -1320], [-6, -1450], [0, -1560], [6, -1700]];
export const RIVER_HALF = 36;
export function valleyX(z) { return 7 * Math.sin(z * 0.021) + 3 * Math.sin(z * 0.055); }

// 江心线：距离、沿线弧长（用于笔锋前沿）
const riverSeg = []; { let acc = 0; for (let i = 0; i < RIVER.length - 1; i++) { const [ax, az] = RIVER[i], [bx, bz] = RIVER[i + 1]; const L = Math.hypot(bx - ax, bz - az); riverSeg.push({ ax, az, bx, bz, L, acc }); acc += L; } }
export const RIVER_LEN = riverSeg.reduce((a, s) => a + s.L, 0);
export function riverInfo(x, z) {
  let best = 1e9, along = 0;
  for (const s of riverSeg) {
    const dx = s.bx - s.ax, dz = s.bz - s.az; let t = ((x - s.ax) * dx + (z - s.az) * dz) / (s.L * s.L); t = Math.min(1, Math.max(0, t));
    const d = Math.hypot(x - (s.ax + dx * t), z - (s.az + dz * t)); if (d < best) { best = d; along = s.acc + t * s.L; }
  }
  return { d: best, along };
}
export function riverPoint(along) {
  for (const s of riverSeg) if (along <= s.acc + s.L) { const t = (along - s.acc) / s.L; return [lerp(s.ax, s.bx, t), lerp(s.az, s.bz, t)]; }
  const s = riverSeg[riverSeg.length - 1]; return [s.bx, s.bz];
}
export function riverX(z) { // z<-1060 时江心 x
  for (const s of riverSeg) if ((z - s.az) * (z - s.bz) <= 0 && s.az !== s.bz) return lerp(s.ax, s.bx, (z - s.az) / (s.bz - s.az));
  return 0;
}

// 类型：0 宣纸/原野 1 山 2 湖岸/湖底 3 古城 4 茶山 5 江 6 城市地面 7 溪流
export function heightAt(x, z) {
  let h = G0, type = 0, birth = 0.0;
  const bx = ss(300, 230, Math.abs(x)), bz = ss(85, 25, z) * ss(-1660, -1590, z);
  const edge = bx * bz;

  // ---------- 山河（墨滴之后） ----------
  if (z < 12 && z > -330) {
    const vx = valleyX(z);
    const dv = Math.abs(x - vx);
    const scale = Math.min(1, 0.012 + Math.pow(Math.max(0, -z) / 150, 1.25)); // 近墨滴处是微缩山，远处是大山
    const env = ss(1.0, 3.5 + 40 * scale, dv) * ss(12, -1.5, z) * ss(-330, -292, z);
    let m = ridged(x * 0.018 + 3.1, z * 0.018 + 7.7) * 1.15 + fbm(x * 0.05, z * 0.05) * 0.25;
    // 主峰（3.81s 隆起完成）
    m += 1.6 * Math.exp(-(((x + 38) / 26) ** 2 + ((z + 188) / 30) ** 2));
    m += 1.0 * Math.exp(-(((x - 46) / 24) ** 2 + ((z + 150) / 28) ** 2));
    m += 0.8 * Math.exp(-(((x - 30) / 20) ** 2 + ((z + 245) / 22) ** 2));
    const mh = m * 58 * scale * env;
    // 谷底台地：在瀑布前升至 22
    const floor = 22 * ss(-110, -265, z) * ss(-295, -286, z) * ss(60, 30, dv);
    // 溪流（就是那一笔墨）
    const streamW = 0.06 + Math.min(2.2, Math.max(0, -z) * 0.03);
    const stream = ss(streamW * 1.8, streamW * 0.4, dv) * (z < 0.2 ? 1 : 0);
    const hh = G0 + floor + mh - stream * 0.15 * Math.min(1, scale * 6);
    if (hh > h) { h = hh; type = mh > 0.6 ? 1 : 0; }
    if (stream > 0.4) type = 7;
    birth = 0.95 + Math.max(0, -z) / 100 + (hash(Math.floor(x / 9), Math.floor(z / 9)) - 0.5) * 0.25;
    if (z > -6) birth = 1.05 + (-z) * 0.06;
  }
  // ---------- 西湖 ----------
  const lk = ((x - LAKE.cx) / LAKE.rx) ** 2 + ((z - LAKE.cz) / LAKE.rz) ** 2;
  const lkN = lk + (fbm(x * 0.02, z * 0.02) - 0.5) * 0.25;
  if (z < -280 && z > -600) {
    // 环湖群山（西、南）
    const ringW = ss(1.25, 1.9, lkN) * ss(3.6, 2.4, lkN);
    let hills = (ridged(x * 0.02 + 11, z * 0.02 + 5) * 0.8 + 0.4) * 38 * ringW * ss(110, 40, x) ;
    hills += 16 * Math.exp(-(((x - 62) / 18) ** 2 + ((z + 572) / 16) ** 2)); // 夕照山（雷峰塔）
    hills += 20 * Math.exp(-(((x - 20) / 30) ** 2 + ((z + 288) / 14) ** 2)) * ss(-280, -300, z); // 宝石山
    const shore = G0 + 0.3 + hills;
    if (shore > h) { h = shore; type = hills > 3 ? 1 : 2; birth = 3.9 + (-z - 290) / 120; }
    if (lkN < 1.0) { h = -2.6 * ss(1.0, 0.75, lkN) - 0.2; type = 2; birth = 4.4 + (-z - 290) / 150; }
  }
  // 小瀛洲（三潭印月）
  { const d = Math.hypot((x - 26) / 9, (z + 392) / 7); if (d < 1.4) { const ih = G0 + 0.4 * ss(1.4, 0.8, d) - 0.15; if (ih > h - 0.01) { h = Math.max(h, ih); type = 2; } } }
  // 苏堤
  { const sx = -52 + 6 * Math.sin(z * 0.02); const d = Math.abs(x - sx); if (z < -300 && z > -545 && d < 3.2) { h = Math.max(h, G0 + 0.5 * ss(3.2, 1.8, d)); type = 2; } }

  // ---------- 临安古城 ----------
  const tn = (fbm(x * 0.025 + 9, z * 0.025) - 0.5) * 50;
  if (z < -545 && z > -790 && x < 40 + tn && x > -140 + tn) {
    const town = ss(-545, -560, z);
    h = lerp(h, G0 + 0.2, town); birth = M.townStroke - 0.2;
    type = (x < 30 + tn * 0.6 && x > -128 + tn * 0.6 && z > -770 + tn * 0.3) ? 3 : 0;
    // 河道
    const cd = Math.abs(x - CANAL_X);
    if (z < -548 && z > -705 && cd < 6) { h = -1.5 * ss(6, 4.5, cd) + (G0 + 0.2) * ss(4.5, 6, cd); birth = M.townStroke; }
    if (Math.hypot(x - TOWER.x, z - TOWER.z) < 16) h = Math.max(h, G0 + 1.6 * ss(16, 10, Math.hypot(x - TOWER.x, z - TOWER.z)));
  }
  // ---------- 龙井茶山 ----------
  if (z < -778 && z > -1000) {
    const t = ss(-778, -800, z) * ss(-1000, -975, z);
    let th = (fbm(x * 0.012 + 40, z * 0.012) * 1.4 - 0.25) * 46 + 10 * Math.exp(-(((x + 90) / 60) ** 2 + ((z + 900) / 60) ** 2));
    th = Math.max(0, th) * t;
    // 梯田化（层层茶垄）
    const step = 2.0; const q = th / step, f = Math.floor(q), r = q - f;
    const terr = (f + ss(0.25, 0.75, r)) * step;
    const tt = G0 + lerp(th, terr, 0.75);
    if (tt > h || type === 3) { h = Math.max(G0, tt); type = th > 1.2 + tn * 0.05 ? 4 : 0; birth = 12.9 + (-z - 778) / 190; }
  }
  // ---------- 钱塘江 & 城市 ----------
  if (z < -985) {
    const ri = riverInfo(x, z);
    const bank = ss(RIVER_HALF + 2, RIVER_HALF - 3, ri.d);
    type = ri.d < RIVER_HALF + 6 ? 5 : 6;
    h = G0 + 0.1 - bank * 4.2;
    // 城市背后的远山
    const far = Math.max(0, fbm(x * 0.01 + 7, z * 0.01) - 0.45) * 90 * ss(150, 260, Math.abs(x)) ;
    if (far > 0.5) { h += far; type = 1; }
    birth = GROW.riverStrokeStart + (ri.along / RIVER_LEN) * (GROW.riverStrokeEnd - GROW.riverStrokeStart) + 0.05;
    if (type !== 5) birth = Math.min(birth, 17.6);
  }
  // 边缘回归宣纸
  h = G0 + (h - G0) * edge;
  if (edge < 0.6 && type !== 1) type = 0;
  return { h, type, birth };
}

// ---- 非均匀网格：墨滴附近极细（微距），远处变粗 ----------------------------
function axis(min, max, focus, fine, coarse, growth) {
  const out = [focus];
  let s = fine, p = focus; while (p < max) { p += s; out.push(Math.min(p, max)); s = Math.min(coarse, s * growth); }
  s = fine; p = focus; const neg = []; while (p > min) { p -= s; neg.push(Math.max(p, min)); s = Math.min(coarse, s * growth); }
  return neg.reverse().concat(out);
}

export function buildTerrainArrays() {
  const xs = axis(-310, 310, 0, 0.03, 2.2, 1.06);
  const zs = axis(-1680, 95, 0, 0.03, 2.0, 1.05);
  const nx = xs.length, nz = zs.length;
  const H = new Float32Array(nx * nz), T = new Float32Array(nx * nz), B = new Float32Array(nx * nz);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const r = heightAt(xs[i], zs[j]); const k = j * nx + i; H[k] = r.h; T[k] = r.type; B[k] = r.birth;
  }
  // 沿摄影机路径保证净空（防止穿模），柔和下压
  const path = cameraPath(0, 28.3, 1 / 60);
  const findI = (arr, v) => { let a = 0, b = arr.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (arr[m] < v) a = m; else b = m; } return a; };
  for (const c of path) {
    const [cx, cy, cz] = c.pos; const R = Math.max(4, Math.min(30, cy * 1.5 + 4));
    const i0 = findI(xs, cx - R), i1 = findI(xs, cx + R) + 1, j0 = findI(zs, cz - R), j1 = findI(zs, cz + R) + 1;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const k = j * nx + i; const d = Math.hypot(xs[i] - cx, zs[j] - cz);
      const clear = Math.max(0.25, Math.min(3.5, cy * 0.35));
      const lim = cy - clear + d * d * 0.05 + d * 0.3;
      if (H[k] > lim) H[k] = Math.max(Math.min(H[k], lim), Math.min(H[k], G0));
    }
  }
  return { xs, zs, nx, nz, H, T, B };
}
