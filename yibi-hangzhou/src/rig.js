// 摄影机运动控制：均匀三次 B 样条（位置/观察点 C2 连续）+ 高斯平滑的时间映射（速度渐变）
import { CAM, TIME_SMOOTH_SIGMA } from './timeline.js';

const N = CAM.length;
const U_MAX = N - 3;

function bspline(pts, u) {
  u = Math.min(Math.max(u, 0), U_MAX - 1e-6);
  const j = Math.floor(u), s = u - j;
  const s2 = s * s, s3 = s2 * s;
  const b0 = (1 - s) ** 3 / 6, b1 = (3 * s3 - 6 * s2 + 4) / 6, b2 = (-3 * s3 + 3 * s2 + 3 * s + 1) / 6, b3 = s3 / 6;
  const a = pts[j], b = pts[j + 1], c = pts[j + 2], d = pts[j + 3];
  return [0, 1, 2].map(k => a[k] * b0 + b[k] * b1 + c[k] * b2 + d[k] * b3);
}

// 时间键：曲线参数 u = k-1 时最接近第 k 个控制点
const keys = CAM.map((c, k) => [c.t, k - 1, c.f]);
function linKey(t, idx) {
  if (t <= keys[0][0]) { const [t0, a] = [keys[0][0], keys[0][idx]], [t1, b] = [keys[1][0], keys[1][idx]]; return a + (b - a) * (t - t0) / (t1 - t0); }
  for (let i = 1; i < keys.length; i++) if (t <= keys[i][0]) {
    const t0 = keys[i - 1][0], t1 = keys[i][0], a = keys[i - 1][idx], b = keys[i][idx];
    return a + (b - a) * (t - t0) / (t1 - t0);
  }
  const L = keys.length; const t0 = keys[L - 2][0], t1 = keys[L - 1][0], a = keys[L - 2][idx], b = keys[L - 1][idx];
  return b + (b - a) * (t - t1) / (t1 - t0) * (idx === 2 ? 0 : 1);
}

// 预计算：分段线性 → 高斯卷积（C∞，单调性保持）
const DT = 1 / 600, T0 = -2, T1 = 32;
const n = Math.round((T1 - T0) / DT);
const rawU = new Float64Array(n), rawF = new Float64Array(n);
for (let i = 0; i < n; i++) { const t = T0 + i * DT; rawU[i] = linKey(t, 1); rawF[i] = linKey(t, 2); }
function gauss(arr, sigma) {
  const r = Math.ceil(sigma * 3 / DT), w = []; let ws = 0;
  for (let k = -r; k <= r; k++) { const v = Math.exp(-0.5 * (k * DT / sigma) ** 2); w.push(v); ws += v; }
  const out = new Float64Array(arr.length);
  for (let i = 0; i < arr.length; i++) {
    let s = 0;
    for (let k = -r; k <= r; k++) s += arr[Math.min(arr.length - 1, Math.max(0, i + k))] * w[k + r];
    out[i] = s / ws;
  }
  return out;
}
const smU = gauss(rawU, TIME_SMOOTH_SIGMA), smF = gauss(rawF, TIME_SMOOTH_SIGMA * 1.5);
function lookup(arr, t) {
  const x = (t - T0) / DT; const i = Math.min(n - 2, Math.max(0, Math.floor(x))); const f = x - i;
  return arr[i] * (1 - f) + arr[i + 1] * f;
}

const P = CAM.map(c => c.p), L = CAM.map(c => c.l);
export function sampleCamera(t) {
  const u = lookup(smU, t);
  const focal = lookup(smF, t);
  const fovV = 2 * Math.atan(12 / focal) * 180 / Math.PI; // 全画幅 36×24mm 垂直视角
  return { pos: bspline(P, u), look: bspline(L, u), focal, fov: fovV, u };
}

// 找到摄影机穿过某个 z 平面的时刻（用于把桥洞、花窗精确放到摄影机路径上）
export function cameraAtZ(z, tA, tB) {
  let a = tA, b = tB;
  for (let i = 0; i < 60; i++) { const m = (a + b) / 2; const p = sampleCamera(m).pos; if ((p[2] - z) * (sampleCamera(a).pos[2] - z) > 0) a = m; else b = m; }
  return sampleCamera((a + b) / 2);
}

export function cameraPath(t0, t1, step = 1 / 30) {
  const out = []; for (let t = t0; t <= t1; t += step) out.push({ t, ...sampleCamera(t) }); return out;
}
