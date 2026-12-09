// Procedural "blue-green landscape" (青绿山水) height field and baked maps for the world disc.
// Pure JS (typed arrays) so the browser and the node checking tools share the exact same terrain.
import { makeNoise, mulberry32, clamp, sat, lerp, smooth, smoother, sstep, growG } from './core.js';
import { DISC_R, PLATE_R, GROW_T0, GROW_DUR } from './rig.js';

export const EXTENT = 6.72;            // maps cover [-EXTENT, EXTENT]^2
export const WATER_Y = -0.026;         // water surface (plate top is y = 0)
export const HMAX = 2.9;

// x east, z south. Massif to the north-west, lake in the centre-south, river gorge running east to the rim.
const PEAKS = [
  [-1.2, -2.9, 2.30, 2.3], [-0.5, -2.2, 1.5, 1.2], [0.9, -3.3, 1.85, 1.9], [-3.2, -1.7, 1.65, 1.8], [-2.4, -3.6, 1.35, 1.5],
  [2.7, -2.1, 1.45, 1.6], [4.0, -0.95, 1.08, 1.25], [3.7, 0.3, 1.0, 1.0], [-4.5, 0.5, 1.15, 1.4],
  [-0.6, -5.0, 0.95, 1.3], [2.6, -4.6, 1.0, 1.2], [-3.9, -3.9, 0.9, 1.2], [4.6, -3.0, 0.8, 1.1], [-5.3, -1.6, 0.85, 1.1],
  [4.35, 3.0, 0.95, 1.0], [5.3, 3.3, 0.7, 0.9], [1.7, 5.0, 0.7, 1.2], [-1.4, 5.3, 0.6, 1.2], [-3.9, 3.9, 0.8, 1.3], [-5.3, 2.2, 0.7, 1.0],
  [-2.6, 0.1, 0.6, 0.85], [5.3, 0.5, 0.5, 0.8], [1.6, -1.0, 0.6, 0.8],
];
const ISLANDS = [[-0.95, 2.45, 0.2, 0.34], [0.75, 1.55, 0.3, 0.2], [0.25, 3.05, 0.14, 0.15], [-1.75, 1.35, 0.12, 0.13], [1.25, 3.0, 0.1, 0.1]];
const LAKE = [[0.0, 0.2, 1.45], [-1.0, 2.3, 1.55], [0.95, 2.35, 1.35]];
export const RIVER = [[2.1, 2.3], [3.0, 2.02], [3.85, 1.72], [4.65, 1.55], [5.4, 1.75], [6.1, 2.0], [6.9, 2.24]];
export const CASCADE = [[-0.95, -1.6], [-0.55, -1.25], [-0.1, -1.0], [0.25, -0.7], [0.3, -0.42]];
// level building sites: [x, z, height, radius]
export const SITES = { islandPavilion: [-0.95, 2.45, 0.17, 0.2], hall: [1.6, -1.0, 0.5, 0.3], pagoda: [-2.6, 0.1, 0.5, 0.2], cliffPavilion: [5.3, 0.5, 0.42, 0.2] };
export const RIVER_MOUTH = RIVER[RIVER.length - 1];

function segDist(px, pz, a, b) {
  const vx = b[0] - a[0], vz = b[1] - a[1], wx = px - a[0], wz = pz - a[1];
  const u = clamp((wx * vx + wz * vz) / (vx * vx + vz * vz), 0, 1); return { d: Math.hypot(wx - u * vx, wz - u * vz), u };
}
export function polyDist(px, pz, pts) {
  let best = 1e9, along = 0, acc = 0;
  for (let i = 0; i < pts.length - 1; i++) { const L = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]); const s = segDist(px, pz, pts[i], pts[i + 1]); if (s.d < best) { best = s.d; along = acc + s.u * L; } acc += L; }
  return { d: best, along };
}

// Droplet-based hydraulic erosion (after Hans Beyer / Sebastian Lague). Works on a slope-normalised copy of the map.
function erode(H, N, step, drops, seed) {
  const rnd = mulberry32(seed), K = 0.035 / step; const map = new Float32Array(N * N); for (let i = 0; i < map.length; i++) map[i] = H[i] * K;
  const inertia = 0.06, capF = 5, minCap = 0.01, erodeS = 0.32, depS = 0.3, evap = 0.012, grav = 4, life = 36, rad = 3;
  const bo = [], bw = []; let ws = 0;
  for (let y = -rad; y <= rad; y++) for (let x = -rad; x <= rad; x++) { const d = Math.hypot(x, y); if (d < rad) { bo.push([x, y]); const w = 1 - d / rad; bw.push(w); ws += w; } }
  for (let i = 0; i < bw.length; i++) bw[i] /= ws;
  for (let it = 0; it < drops; it++) {
    let px = rnd() * (N - 2 * rad - 2) + rad, py = rnd() * (N - 2 * rad - 2) + rad, dx = 0, dy = 0, speed = 1, water = 1, sed = 0;
    for (let l = 0; l < life; l++) {
      const nx = Math.floor(px), ny = Math.floor(py), o = ny * N + nx, u = px - nx, v = py - ny;
      const hNW = map[o], hNE = map[o + 1], hSW = map[o + N], hSE = map[o + N + 1];
      const gx = (hNE - hNW) * (1 - v) + (hSE - hSW) * v, gy = (hSW - hNW) * (1 - u) + (hSE - hNE) * u;
      const h0 = hNW * (1 - u) * (1 - v) + hNE * u * (1 - v) + hSW * (1 - u) * v + hSE * u * v;
      dx = dx * inertia - gx * (1 - inertia); dy = dy * inertia - gy * (1 - inertia);
      const len = Math.hypot(dx, dy); if (len < 1e-9) break; dx /= len; dy /= len; px += dx; py += dy;
      if (px < rad + 1 || px >= N - rad - 2 || py < rad + 1 || py >= N - rad - 2) break;
      const mx = Math.floor(px), my = Math.floor(py), o2 = my * N + mx, u2 = px - mx, v2 = py - my;
      const h1 = map[o2] * (1 - u2) * (1 - v2) + map[o2 + 1] * u2 * (1 - v2) + map[o2 + N] * (1 - u2) * v2 + map[o2 + N + 1] * u2 * v2;
      const dh = h1 - h0, cap = Math.max(-dh * speed * water * capF, minCap);
      if (sed > cap || dh > 0) {
        const dep = dh > 0 ? Math.min(dh, sed) : (sed - cap) * depS; sed -= dep;
        map[o] += dep * (1 - u) * (1 - v); map[o + 1] += dep * u * (1 - v); map[o + N] += dep * (1 - u) * v; map[o + N + 1] += dep * u * v;
      } else {
        const amt = Math.min((cap - sed) * erodeS, -dh);
        for (let b = 0; b < bo.length; b++) { const q = (ny + bo[b][1]) * N + nx + bo[b][0]; const w = amt * bw[b]; const d = map[q] < w ? map[q] : w; map[q] -= d; sed += d; }
      }
      speed = Math.sqrt(Math.max(speed * speed + dh * grav, 0)); water *= 1 - evap;
    }
  }
  for (let i = 0; i < map.length; i++) H[i] = map[i] / K;
}

const smin = (a, b, k) => { const h = sat(0.5 + 0.5 * (b - a) / k); return lerp(b, a, h) - k * h * (1 - h); };

export function bakeTerrain(N = 1024, seed = 20261) {
  const nz = makeNoise(seed), nz2 = makeNoise(seed + 77);
  const H = new Float32Array(N * N), start = new Float32Array(N * N), dur = new Float32Array(N * N), water = new Float32Array(N * N), keep = new Float32Array(N * N);
  const step = 2 * EXTENT / N; const X = (i) => (i + 0.5) * step - EXTENT;
  // 1. mountains: broad envelope carrying a ridged multifractal so that ridgelines connect the summits
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = X(i), z = X(j), r = Math.hypot(x, z), idx = j * N + i; if (r > DISC_R + 0.2) continue;
    const wx = x + 0.5 * nz.fbm2(x * 0.38 + 3.1, z * 0.38 - 1.7, 3), wz = z + 0.5 * nz.fbm2(x * 0.38 - 8.4, z * 0.38 + 5.2, 3);
    let acc = 0;
    for (let p = 0; p < PEAKS.length; p++) { const P = PEAKS[p], d = Math.hypot(wx - P[0], wz - P[1]) / P[3]; if (d > 1.6) continue; const c = P[2] * Math.exp(-Math.pow(d * 1.45, 2.3)); acc += c * c * c; }
    const env = Math.cbrt(acc);
    const rid = nz.ridged2(wx * 0.6 + 11, wz * 0.6 - 4, 6);
    let h = env * (0.22 + 1.3 * Math.pow(rid, 1.15));
    h += sstep(h, 0.05, 0.5) * 0.07 * nz.fbm2(x * 2.4, z * 2.4, 4);
    H[idx] = Math.pow(Math.max(h, 0), 1.1);
  }
  // 2. hydraulic erosion carves gullies and builds talus fans
  erode(H, N, step, Math.round(N * N * 0.42), seed + 5);
  let mx = 0; for (let i = 0; i < H.length; i++) if (H[i] > mx) mx = H[i];
  const sc = HMAX / mx; for (let i = 0; i < H.length; i++) H[i] *= sc;
  // building shelves take the natural height of their site
  const bilH = (x, z) => { const fx = clamp((x + EXTENT) / step - 0.5, 0, N - 1.001), fz = clamp((z + EXTENT) / step - 0.5, 0, N - 1.001), i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j, o = j * N + i; return lerp(lerp(H[o], H[o + 1], u), lerp(H[o + N], H[o + N + 1], u), v); };
  for (const k in SITES) { const S = SITES[k]; if (k === 'islandPavilion') { S.y = S[2]; continue; } let s = 0, n = 0; for (let a = 0; a < 12; a++) { s += bilH(S[0] + 0.6 * S[3] * Math.cos(a * 0.5236), S[1] + 0.6 * S[3] * Math.sin(a * 0.5236)); n++; } S.y = Math.max(S[2] * 0.75, s / n + 0.05); }
  // 3. lowlands, shelves, water, rim
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = X(i), z = X(j), r = Math.hypot(x, z), idx = j * N + i;
    if (r > DISC_R + 0.2) { H[idx] = 0; start[idx] = GROW_T0 + 0.8; dur[idx] = GROW_DUR; continue; }
    let h = H[idx];
    const st = h * 15 + 1.3 * nz.n2(x * 1.1, z * 1.1); h += sstep(h, 0.12, 0.5) * 0.012 * (Math.abs((st % 1 + 1) % 1 - 0.5) * 2 - 0.5);   // faint strata, like cut jade
    h += 0.045 + 0.05 * sat(0.5 + nz2.fbm2(x * 0.8 + 40, z * 0.8, 3)) + 0.012 * nz2.n2(x * 4.2, z * 4.2);                              // rolling lowland
    for (const k in SITES) { const S = SITES[k], d = Math.hypot(x - S[0], z - S[1]); if (d < S[3] * 1.8) h = lerp(h, S.y, 1 - sstep(d, S[3], S[3] * 1.8)); }
    // lake
    let lakeD = 1e9; for (const L of LAKE) lakeD = smin(lakeD, Math.hypot(x - L[0], z - L[1]) - L[2], 0.5);
    lakeD += 0.22 * nz.fbm2(x * 1.2 + 9, z * 1.2 + 2, 3);
    let wmask = 0, wstart = 0, wdur = 0;
    const lakeIn = 1 - sstep(lakeD, -0.14, 0.16);
    if (lakeIn > 0) {
      let bed = -0.115 + 0.02 * nz2.n2(x * 2.2, z * 2.2), isl = 0;
      for (const I of ISLANDS) { const d = Math.hypot(x - I[0], z - I[1]) / (I[3] * (1 + 0.35 * nz.n2(x * 5 + I[0] * 7, z * 5))); if (d < 1.6) { const w = 1 - smooth((d - 0.5) / 1.1); const top = I[2] * (0.75 + 0.5 * nz.ridged2(x * 4, z * 4, 3)); if (w > isl) { isl = w; bed = lerp(-0.115, top, w); } } }
      const S = SITES.islandPavilion, dS = Math.hypot(x - S[0], z - S[1]); if (dS < S[3] * 1.5) bed = lerp(bed, S.y, 1 - sstep(dS, S[3] * 0.8, S[3] * 1.5));
      h = lerp(h, bed, lakeIn); wmask = lakeIn; wstart = 8.5 + 0.1 * Math.hypot(x, z - 1.2); wdur = 0.75;
    }
    // river: lake outlet -> spout in the rim
    const rv = polyDist(x, z + 0.05 * Math.sin(x * 4.1), RIVER), rw = 0.13 + 0.02 * Math.sin(rv.along * 2.3), rIn = 1 - sstep(rv.d, rw, rw + 0.22);
    if (rIn > 0) { h = lerp(h, -0.085, rIn); if (rIn > wmask) { wstart = 9.2 + 0.29 * rv.along; wdur = 0.55; wmask = rIn; } }
    // mountain cascade gully
    const cs = polyDist(x, z, CASCADE), cIn = 1 - sstep(cs.d, 0.03, 0.11); if (cIn > 0 && lakeIn < 0.5) h -= cIn * Math.min(0.05, Math.max(h, 0) * 0.25);
    // rim: the raised bronze border of the tray, cut by the spout
    h = lerp(h, 0.07, sstep(r, DISC_R - 0.36, DISC_R - 0.2) * (1 - rIn));
    H[idx] = clamp(h, -0.125, HMAX + 0.3); water[idx] = wmask; keep[idx] = sstep(r, DISC_R - 0.26, DISC_R - 0.2) * (1 - rIn);
    const landStart = GROW_T0 + 0.085 * r + 0.11 + 0.2 * (nz2.fbm2(x * 0.5 + 100, z * 0.5, 2) + 0.5), wm = sat(wmask * 1.5);
    start[idx] = lerp(landStart, wstart || landStart, wm); dur[idx] = lerp(GROW_DUR, wdur || GROW_DUR, wm);
  }
  return { N, H, start, dur, water, keep, step, scale: sc, sites: JSON.parse(JSON.stringify(Object.fromEntries(Object.entries(SITES).map(([k, v]) => [k, { x: v[0], z: v[1], y: v.y, r: v[3] }])))) };
}

// ---- sampling helpers ----
export function sampler(T) {
  const { N, step } = T;
  const bil = (A, x, z) => {
    const fx = clamp((x + EXTENT) / step - 0.5, 0, N - 1.001), fz = clamp((z + EXTENT) / step - 0.5, 0, N - 1.001);
    const i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j, o = j * N + i;
    return lerp(lerp(A[o], A[o + 1], u), lerp(A[o + N], A[o + N + 1], u), v);
  };
  const height = (x, z) => bil(T.H, x, z);
  const growthAt = (x, z, t) => growG(t, bil(T.start, x, z), bil(T.dur, x, z));
  const heightAt = (x, z, t) => height(x, z) * growthAt(x, z, t);
  const slope = (x, z) => { const e = step; return Math.hypot(height(x + e, z) - height(x - e, z), height(x, z + e) - height(x, z - e)) / (2 * e); };
  return { height, growthAt, heightAt, slope, water: (x, z) => bil(T.water, x, z) };
}

// ---- baked colour / auxiliary maps (browser + node) ----
const hex = (h) => [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255];
const mix3 = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
export function bakeMaps(T, seed = 991) {
  const { N, H, step } = T; const nz = makeNoise(seed);
  // blurred height for curvature (ridges vs gullies)
  const blur = boxBlur(H, N, 5), blur2 = boxBlur(H, N, 14);
  const A = new Float32Array(N * N * 4);          // H, dH/dx, dH/dz, start
  const C = new Uint8Array(N * N * 4);            // albedo rgb (sRGB), gold-line mask
  const X = new Uint8Array(N * N * 4);            // duration/2, thinness, water mask, keep-bronze
  const ochre = hex(0x76562a), sand = hex(0x5e673c), green = hex(0x1f8060), dgreen = hex(0x12503f), lgreen = hex(0x4f9a72), blue = hex(0x17508f), dblue = hex(0x0f2f5c), lblue = hex(0x5b9bd0), ink = hex(0x0b1614), white = hex(0xcfe0d2), bed = hex(0x163f40);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const idx = j * N + i, x = (i + 0.5) * step - EXTENT, z = (j + 0.5) * step - EXTENT, r = Math.hypot(x, z);
    const i0 = Math.max(i - 1, 0), i1 = Math.min(i + 1, N - 1), j0 = Math.max(j - 1, 0), j1 = Math.min(j + 1, N - 1);
    const gx = (H[j * N + i1] - H[j * N + i0]) / ((i1 - i0) * step), gz = (H[j1 * N + i] - H[j0 * N + i]) / ((j1 - j0) * step);
    const h = H[idx], sl = Math.hypot(gx, gz), cv = (h - blur[idx]) * 26, cv2 = (h - blur2[idx]) * 9;
    A[idx * 4] = h; A[idx * 4 + 1] = gx; A[idx * 4 + 2] = gz; A[idx * 4 + 3] = T.start[idx];
    const hn = h / HMAX, n1 = nz.fbm2(x * 0.55 + 5, z * 0.55, 3), n2 = nz.fbm2(x * 3.1, z * 3.1, 3), n3 = nz.n2(x * 11, z * 11);
    // classic scheme: ochre feet, malachite flanks, azurite crowns — with whole mountains leaning green or blue
    let col = mix3(sand, ochre, sstep(hn, 0.0, 0.03));
    col = mix3(col, lgreen, sstep(hn + 0.02 * n2, 0.012, 0.04) * (0.62 + 0.38 * sat(0.5 + 2 * n1)));
    col = mix3(col, ochre, sstep(hn + 0.04 * n2, 0.07, 0.12) * (1 - sstep(hn, 0.12, 0.2)) * 0.55);
    col = mix3(col, green, sstep(hn + 0.05 * n2, 0.1, 0.24));
    col = mix3(col, dgreen, sstep(hn + 0.06 * n2, 0.2, 0.36) * 0.7);
    const blueLean = sat(0.5 + 2.2 * n1);
    col = mix3(col, blue, sstep(hn + 0.07 * n2, 0.26 + 0.2 * (1 - blueLean), 0.5 + 0.24 * (1 - blueLean)));
    col = mix3(col, dblue, sstep(hn, 0.55, 0.85) * 0.45 * blueLean);
    col = mix3(col, lblue, sstep(hn + 0.05 * n3, 0.78, 0.98) * 0.55);
    // steep faces: ink jade with ochre strata showing through
    const steep = sstep(sl, 1.5, 3.4) * sstep(hn, 0.05, 0.14);
    const strat = sstep(Math.abs(((h * 13 + 0.6 * n1) % 1 + 1) % 1 - 0.5), 0.3, 0.5);
    col = mix3(col, mix3(ink, ochre, 0.3 * strat), steep * 0.7);
    // gullies darker, ridges brighter
    col = mix3(col, ink, sat(-cv * 1.6) * 0.55 * sstep(hn, 0.05, 0.2));
    col = mix3(col, white, sat(cv * 0.9 - 0.25) * 0.13 * sstep(hn, 0.15, 0.4));
    col = col.map(c => c * (0.9 + 0.16 * n2 + 0.05 * n3));
    // water beds
    const w = T.water[idx]; if (w > 0) col = mix3(col, mix3(bed, sand, sstep(h, -0.09, -0.01) * 0.6), sat(w * 1.3));
    // gold: ridge outlines (金碧山水) and the seams between the plates (inlaid orbits)
    let gold = sat(cv * 1.4 - 1.25) * sstep(hn, 0.2, 0.34) * sstep(sl, 0.4, 1.0);
        gold *= 1 - sat(w * 2);
    C[idx * 4] = toSRGB(col[0]); C[idx * 4 + 1] = toSRGB(col[1]); C[idx * 4 + 2] = toSRGB(col[2]); C[idx * 4 + 3] = Math.round(sat(gold) * 255);
    X[idx * 4] = Math.round(sat(T.dur[idx] / 2) * 255); X[idx * 4 + 1] = Math.round(sat(0.5 + cv2 * 0.6) * 255); X[idx * 4 + 2] = Math.round(sat(w) * 255); X[idx * 4 + 3] = Math.round(sat(T.keep[idx]) * 255);
  }
  return { A, C, X };
}
function toSRGB(c) { c = sat(c); return Math.round(255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055)); }
function boxBlur(src, N, rad) {
  const tmp = new Float32Array(N * N), out = new Float32Array(N * N), w = 2 * rad + 1;
  for (let j = 0; j < N; j++) { let s = 0; const o = j * N; for (let i = -rad; i <= rad; i++) s += src[o + clamp(i, 0, N - 1)]; for (let i = 0; i < N; i++) { tmp[o + i] = s / w; s += src[o + clamp(i + rad + 1, 0, N - 1)] - src[o + clamp(i - rad, 0, N - 1)]; } }
  for (let i = 0; i < N; i++) { let s = 0; for (let j = -rad; j <= rad; j++) s += tmp[clamp(j, 0, N - 1) * N + i]; for (let j = 0; j < N; j++) { out[j * N + i] = s / w; s += tmp[clamp(j + rad + 1, 0, N - 1) * N + i] - tmp[clamp(j - rad, 0, N - 1) * N + i]; } }
  return out;
}
