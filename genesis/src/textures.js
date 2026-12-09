// Procedurally drawn engraving patterns and noise volumes (browser only).
import * as THREE from 'three';
import { mulberry32, makeNoise, clamp, lerp } from './core.js';

export const ROWS = 8, ROW_H = 128, ATLAS_W = 4096;
// Glyph strips for the luopan / armillary scales. Each strip is one revolution; glyphs stand radially.
const STRIPS = [
  { kind: 'trigram', n: 8 },
  { kind: 'text', n: 10, s: '甲乙丙丁戊己庚辛壬癸' },                                              // ten heavenly stems
  { kind: 'text', n: 12, s: '子丑寅卯辰巳午未申酉戌亥' },                                           // twelve earthly branches
  { kind: 'text2', n: 24, s: '立春雨水惊蛰春分清明谷雨立夏小满芒种夏至小暑大暑立秋处暑白露秋分寒露霜降立冬小雪大雪冬至小寒大寒' }, // 24 solar terms
  { kind: 'text', n: 28, s: '角亢氐房心尾箕斗牛女虚危室壁奎娄胃昴毕觜参井鬼柳星张翼轸' },             // 28 lunar mansions
  { kind: 'hexagram', n: 64 },                                                                    // Fu Xi's circular order
  { kind: 'jiazi', n: 60 },                                                                       // sexagenary cycle
  { kind: 'stars', n: 32 },                                                                       // small star-and-line asterisms
];
export const ROW = { trigram: 0, stems: 1, branches: 2, terms: 3, mansions: 4, hexagram: 5, jiazi: 6, stars: 7 };

function canvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

export function makeAtlas() {
  const c = canvas(ATLAS_W, ROWS * ROW_H), g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#fff'; g.strokeStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
  const font = (px) => `${px}px "Noto Serif SC", "Source Han Serif SC", "Songti SC", "WenQuanYi Zen Hei", serif`;
  const rnd = mulberry32(77);
  STRIPS.forEach((S, row) => {
    const y0 = row * ROW_H, cw = ATLAS_W / S.n, cy = y0 + ROW_H / 2;
    for (let i = 0; i < S.n; i++) {
      const cx = (i + 0.5) * cw;
      if (S.kind === 'trigram' || S.kind === 'hexagram') {
        const lines = S.kind === 'trigram' ? 3 : 6, bits = S.kind === 'trigram' ? [7, 6, 5, 4, 3, 2, 1, 0][i] : i;
        const W = S.kind === 'trigram' ? 150 : 44, H = 92, lh = H / lines, th = lh * 0.56;
        for (let l = 0; l < lines; l++) {
          const yang = (bits >> l) & 1, y = y0 + (ROW_H - H) / 2 + (lines - 1 - l) * lh + (lh - th) / 2;
          if (yang) g.fillRect(cx - W / 2, y, W, th); else { g.fillRect(cx - W / 2, y, W * 0.42, th); g.fillRect(cx + W * 0.08, y, W * 0.42, th); }
        }
      } else if (S.kind === 'text') { g.font = font(Math.min(94, cw * 0.82)); g.fillText(S.s[i], cx, cy + 4); }
      else if (S.kind === 'text2') { g.font = font(56); g.fillText(S.s[2 * i], cx, cy - 27); g.fillText(S.s[2 * i + 1], cx, cy + 33); }
      else if (S.kind === 'jiazi') { g.font = font(50); g.fillText('甲乙丙丁戊己庚辛壬癸'[i % 10], cx, cy - 26); g.fillText('子丑寅卯辰巳午未申酉戌亥'[i % 12], cx, cy + 30); }
      else if (S.kind === 'stars') {
        const n = 3 + Math.floor(rnd() * 4), pts = []; let px = cx - cw * 0.3, py = cy + (rnd() - 0.5) * 60;
        for (let k = 0; k < n; k++) { pts.push([px, py]); px += cw * 0.6 / (n - 1) * (0.7 + 0.6 * rnd()); py = clamp(py + (rnd() - 0.5) * 70, y0 + 22, y0 + ROW_H - 22); }
        g.lineWidth = 3; g.beginPath(); pts.forEach((p, k) => (k ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]))); g.stroke();
        pts.forEach((p) => { g.beginPath(); g.arc(p[0], p[1], 7.5, 0, 6.2832); g.fill(); g.fillStyle = '#000'; g.beginPath(); g.arc(p[0], p[1], 3.2, 0, 6.2832); g.fill(); g.fillStyle = '#fff'; });
      }
    }
  });
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; t.colorSpace = THREE.NoColorSpace; t.flipY = false;
  return t;
}

// R: cloud-and-thunder fret (云雷纹), tileable. G: star chart with asterism lines. B: ruyi cloud scrolls.
export function makePatterns() {
  const N = 512, c = canvas(N, N), g = c.getContext('2d');
  const layer = (draw) => { const l = canvas(N, N), x = l.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, N, N); x.strokeStyle = '#fff'; x.fillStyle = '#fff'; x.lineCap = 'butt'; draw(x); return x.getImageData(0, 0, N, N).data; };
  // --- leiwen: interlocking squared spirals, 4 x 4 cells ---
  const R = layer((x) => {
    const cell = N / 4; x.lineWidth = cell * 0.085;
    for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) {
      const ox = i * cell, oy = j * cell, m = cell * 0.09, flip = (i + j) % 2;
      x.save(); x.translate(ox + cell / 2, oy + cell / 2); if (flip) x.scale(-1, 1); x.translate(-cell / 2, -cell / 2);
      let a = m, b = cell - m; const stepIn = cell * 0.17; x.beginPath(); x.moveTo(a, b); // square spiral inward
      let L = a, T = a, Rr = b, B = b;
      x.lineTo(L, T); x.lineTo(Rr, T); x.lineTo(Rr, B - stepIn); L += stepIn; x.lineTo(L, B - stepIn); T += stepIn; x.lineTo(L, T); Rr -= stepIn; x.lineTo(Rr, T); x.lineTo(Rr, B - 2 * stepIn - cell * 0.02);
      x.stroke(); x.restore();
    }
  });
  // --- star chart ---
  const rnd = mulberry32(4242);
  const G = layer((x) => {
    x.lineWidth = 2.2;
    for (let k = 0; k < 15; k++) {
      let px = rnd() * N, py = rnd() * N; const n = 3 + Math.floor(rnd() * 5), pts = [[px, py]];
      for (let i = 1; i < n; i++) { const a = rnd() * 6.283, d = 26 + rnd() * 40; px += Math.cos(a) * d; py += Math.sin(a) * d; pts.push([px, py]); }
      for (const [dx, dy] of [[0, 0], [N, 0], [-N, 0], [0, N], [0, -N]]) {
        x.beginPath(); pts.forEach((p, i) => (i ? x.lineTo(p[0] + dx, p[1] + dy) : x.moveTo(p[0] + dx, p[1] + dy))); x.stroke();
        pts.forEach((p) => { x.beginPath(); x.arc(p[0] + dx, p[1] + dy, 5.5, 0, 6.2832); x.fill(); });
      }
    }
    for (let k = 0; k < 60; k++) { x.beginPath(); x.arc(rnd() * N, rnd() * N, 1.6 + rnd() * 1.6, 0, 6.2832); x.fill(); }
  });
  // --- ruyi cloud scrolls ---
  const B = layer((x) => {
    x.lineWidth = 7;
    for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) {
      const cx = (i + 0.5) * N / 2 + (j % 2) * 0, cy = (j + 0.5) * N / 2, s = N / 2;
      for (const sgn of [-1, 1]) { x.beginPath(); for (let a = 0; a < 9.6; a += 0.1) { const r = s * 0.022 * (a + 0.6); const px = cx + sgn * (s * 0.2 - Math.cos(a) * r * sgn * sgn), py = cy - Math.sin(a) * r * 0.9; a === 0 ? x.moveTo(px, py) : x.lineTo(px, py); } x.stroke(); }
      x.beginPath(); x.moveTo(cx - s * 0.46, cy + s * 0.3); x.bezierCurveTo(cx - s * 0.2, cy + s * 0.44, cx + s * 0.2, cy + s * 0.44, cx + s * 0.46, cy + s * 0.3); x.stroke();
    }
  });
  const img = g.createImageData(N, N);
  for (let i = 0; i < N * N; i++) { img.data[i * 4] = R[i * 4]; img.data[i * 4 + 1] = G[i * 4]; img.data[i * 4 + 2] = B[i * 4]; img.data[i * 4 + 3] = 255; }
  g.putImageData(img, 0, 0);
  // soften edges a little so the bump has a bevel
  const c2 = canvas(N, N), g2 = c2.getContext('2d'); g2.filter = 'blur(1.6px)'; g2.drawImage(c, 0, 0);
  const t = new THREE.CanvasTexture(c2); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; t.colorSpace = THREE.NoColorSpace;
  return t;
}

// Tileable RGBA value-noise fbm (different seed per channel).
export function makeNoiseTexture(N = 512) {
  const data = new Uint8Array(N * N * 4);
  for (let ch = 0; ch < 4; ch++) {
    const rnd = mulberry32(100 + ch * 17), acc = new Float32Array(N * N); let amp = 0.5, tot = 0;
    for (let oct = 0, f = 4; oct < 7; oct++, f *= 2) {
      const lat = new Float32Array(f * f); for (let i = 0; i < f * f; i++) lat[i] = rnd();
      for (let y = 0; y < N; y++) { const fy = y / N * f, y0 = Math.floor(fy), ty = fy - y0, sy = ty * ty * (3 - 2 * ty), ya = (y0 % f) * f, yb = ((y0 + 1) % f) * f;
        for (let x = 0; x < N; x++) { const fx = x / N * f, x0 = Math.floor(fx), tx = fx - x0, sx = tx * tx * (3 - 2 * tx), xa = x0 % f, xb = (x0 + 1) % f;
          acc[y * N + x] += amp * lerp(lerp(lat[ya + xa], lat[ya + xb], sx), lerp(lat[yb + xa], lat[yb + xb], sx), sy); } }
      tot += amp; amp *= ch === 3 ? 0.62 : 0.5;
    }
    for (let i = 0; i < N * N; i++) data[i * 4 + ch] = clamp(Math.round(acc[i] / tot * 255), 0, 255);
  }
  const t = new THREE.DataTexture(data, N, N, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 4; t.needsUpdate = true;
  return t;
}

// Tileable 3D noise volume for clouds: R = low-frequency Perlin-Worley shape, G = higher-frequency Worley erosion.
export function makeCloudVolume(N = 64) {
  const data = new Uint8Array(N * N * N * 4); const nz = makeNoise(909);
  const worley = (cells, seed) => { const rnd = mulberry32(seed), pts = new Float32Array(cells * cells * cells * 3); for (let i = 0; i < pts.length; i++) pts[i] = rnd();
    return (x, y, z) => { const fx = x * cells, fy = y * cells, fz = z * cells, ix = Math.floor(fx), iy = Math.floor(fy), iz = Math.floor(fz); let best = 9;
      for (let dz = -1; dz <= 1; dz++) for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const cx = ((ix + dx) % cells + cells) % cells, cy = ((iy + dy) % cells + cells) % cells, cz = ((iz + dz) % cells + cells) % cells, o = ((cz * cells + cy) * cells + cx) * 3;
        const px = ix + dx + pts[o] - fx, py = iy + dy + pts[o + 1] - fy, pz = iz + dz + pts[o + 2] - fz, d = px * px + py * py + pz * pz; if (d < best) best = d; }
      return 1 - Math.min(1, Math.sqrt(best)); }; };
  const w1 = worley(4, 1), w2 = worley(8, 2), w3 = worley(16, 3);
  // periodic Perlin via lattice wrap: sample makeNoise on a torus-free trick (blend of shifted copies)
  const per = (x, y, z, f) => { const X = x * f, Y = y * f, Z = z * f, wx = x, wy = y, wz = z;
    const a = nz.n3(X, Y, Z), b = nz.n3(X - f, Y, Z), c = nz.n3(X, Y - f, Z), d = nz.n3(X - f, Y - f, Z), e = nz.n3(X, Y, Z - f), g = nz.n3(X - f, Y, Z - f), h = nz.n3(X, Y - f, Z - f), k = nz.n3(X - f, Y - f, Z - f);
    return lerp(lerp(lerp(a, b, wx), lerp(c, d, wx), wy), lerp(lerp(e, g, wx), lerp(h, k, wx), wy), wz); };
  for (let z = 0; z < N; z++) for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N, w = z / N, o = ((z * N + y) * N + x) * 4;
    const p = 0.5 + 0.5 * (per(u, v, w, 4) * 0.6 + per(u, v, w, 8) * 0.3 + per(u, v, w, 16) * 0.15) / 0.75;
    const wl = w1(u, v, w) * 0.6 + w2(u, v, w) * 0.28 + w3(u, v, w) * 0.12;
    const shape = clamp((p - (1 - wl) * 0.42) / (1 - (1 - wl) * 0.42), 0, 1);
    data[o] = Math.round(shape * 255); data[o + 1] = Math.round((w2(u, v, w) * 0.6 + w3(u, v, w) * 0.4) * 255); data[o + 2] = Math.round(p * 255); data[o + 3] = 255;
  }
  const t = new THREE.Data3DTexture(data, N, N, N); t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true;
  return t;
}
