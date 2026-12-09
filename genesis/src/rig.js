// Kinematics of the armillary sphere, the gimbal plates (the future world disc), sun and moon.
// Pure functions of time so that every frame can be rendered independently and checked from node.
import { EV, DEG, spring, sstep, ssstep, smoother, ramp, quat, v3, lerp, cubicSpline, smoothed } from './core.js';

export const LAT = 34.8 * DEG;                                  // latitude of Kaifeng, the Northern Song capital
export const POLE = [0, Math.sin(LAT), -Math.cos(LAT)];          // celestial pole (north = -Z, up = +Y)
export const QP = quat.axis([1, 0, 0], LAT - Math.PI / 2);       // rotates +Y onto the pole

// Six concentric gimbal plates on a common east-west axle. Flat (angle 0) they tile the world disc.
export const PLATE_R = [0.72, 1.75, 2.85, 3.9, 4.85, 5.75, 6.6];
export const PLATE_TH = 0.16;
export const DISC_R = 6.6;
export const NPLATES = PLATE_R.length - 1;

export const RINGS = [
  { name: 'horizon', rIn: 9.6, rOut: 10.5, th: 0.30, off: 0 },          // 地平环
  { name: 'meridianA', rIn: 9.02, rOut: 9.5, th: 0.15, off: 0.2 },      // 子午双环
  { name: 'meridianB', rIn: 9.02, rOut: 9.5, th: 0.15, off: -0.2 },
  { name: 'equatorFixed', rIn: 8.5, rOut: 8.92, th: 0.24, off: 0 },     // 天常赤道环
  { name: 'colure', rIn: 8.02, rOut: 8.4, th: 0.16, off: 0 },           // 二至环 (三辰仪)
  { name: 'ecliptic', rIn: 7.58, rOut: 7.92, th: 0.2, off: 0 },         // 黄道环
  { name: 'equatorMoving', rIn: 7.26, rOut: 7.5, th: 0.26, off: 0 },    // 游旋赤道环
  { name: 'innerA', rIn: 6.88, rOut: 7.16, th: 0.11, off: 0.13 },       // 四游双环
  { name: 'innerB', rIn: 6.88, rOut: 7.16, th: 0.11, off: -0.13 },
];

// ---- mechanism angles ----
const CAGE_AT_OPEN = [-100, 75, -140, 110, -50, 150];     // plate angles (deg) at the moment the cage unlocks
const CAGE_SPIN = [-7.0, 5.5, -4.6, 6.4, -5.2, 4.2];     // slow spin (deg/s) while closed
const OPEN_FAN = [-30, 22, -27, 28, -21, 30];            // "open" fan: alternately ruffled, upper hemisphere free
const OPEN_DELAY = [0.0, 0.07, 0.14, 0.21, 0.28, 0.35];  // inner -> outer
const LOCK_DELAY = [0.0, 0.03, 0.06, 0.09, 0.12, 0.15];  // ripple outward when the earth settles
export const LOCK_T = 6.77;                              // the plates slam flat on the beat before the eruption
const lockStep = (k, t) => spring(t - LOCK_T - LOCK_DELAY[k], 11, 9.5);

export function plateAngle(k, t) {
  const cage = CAGE_AT_OPEN[k] + CAGE_SPIN[k] * (t - EV.OPEN);
  const o = spring(t - EV.OPEN - OPEN_DELAY[k], 3.0, 2.7);
  const breath = 1 + 0.05 * Math.sin(0.9 * t + k * 1.7);
  const inhale = 1 + 0.2 * ssstep(t, LOCK_T - 0.55, LOCK_T);           // wind-up before the slam
  const open = OPEN_FAN[k] * breath * inhale;
  const l = lockStep(k, t);
  return (cage * (1 - o) + open * o) * (1 - l) * DEG;
}
export function plateLock(k, t) { return lockStep(k, t); }
// rotation of the whole plate assembly (and the inner double ring carrying its axle) about the pole
export function assemblyAngle(t) { return -46 * DEG * (1 - ssstep(t, -0.6, EV.OPEN + 0.35)); }
// rotation of the middle (three-luminaries) layer about the pole
export const TWEAK = { mid: 0 };
export function midAngle(t) { return (38 + TWEAK.mid + 4.5 * t + 48 * spring(t - EV.OPEN, 2.6, 2.2) + 30 * spring(t - EV.DROP, 2.2, 1.9)) * DEG; }

export function ringQuat(name, t) {
  const g = quat.mul(QP, quat.axis([0, 1, 0], midAngle(t)));
  switch (name) {
    case 'horizon': return [0, 0, 0, 1];
    case 'meridianA': case 'meridianB': return quat.axis([0, 0, 1], -Math.PI / 2);           // axis -> +X
    case 'equatorFixed': return QP;
    case 'equatorMoving': return g;
    case 'colure': return quat.mul(g, quat.axis([0, 0, 1], Math.PI / 2));
    case 'ecliptic': return quat.mul(g, quat.axis([0, 0, 1], 23.44 * DEG));
    case 'innerA': case 'innerB': return quat.mul(quat.mul(QP, quat.axis([0, 1, 0], assemblyAngle(t))), quat.axis([1, 0, 0], Math.PI / 2));
  }
  throw new Error('ring ' + name);
}
export function assemblyQuat(t) { return quat.mul(quat.mul(QP, quat.axis([0, 1, 0], assemblyAngle(t))), quat.conj(QP)); }
export function plateQuat(k, t) { return quat.mul(assemblyQuat(t), quat.axis([1, 0, 0], plateAngle(k, t))); }

// ---- sun and moon ----
export const SUN_R = 0.55, MOON_R = 0.42;
export const SUN_FINAL = [-0.2, 4.2, -1.8], MOON_FINAL = [0.8, 3.6, 3.1];
// "the light and clear rose to become heaven": the ember lifts out of its cup; sun drifts north over the massif, moon parts southwards
const gate = (f, t0) => (t) => (t <= t0 ? [0, 0, 0] : f(t));
const sunPath = smoothed(gate(cubicSpline([
  { t: 3.9, v: [0, 0, 0] }, { t: 4.6, v: [0.0, 0.42, -0.03] }, { t: 5.4, v: [-0.03, 1.8, -0.4] },
  { t: 6.3, v: [-0.12, 3.3, -1.2] }, { t: 7.3, v: [-0.19, 4.12, -1.74] }, { t: 9.0, v: SUN_FINAL }, { t: 14.5, v: [-0.2, 4.26, -1.8] }], { v0: [0, 0, 0], v1: [0, 0.01, 0] }), 3.9), 0.12);
const moonPath = smoothed(gate(cubicSpline([
  { t: 4.1, v: [0, 0, 0] }, { t: 4.75, v: [0.03, 0.5, 0.12] }, { t: 5.5, v: [0.2, 1.6, 0.9] },
  { t: 6.4, v: [0.55, 2.9, 2.3] }, { t: 7.4, v: [0.77, 3.52, 3.0] }, { t: 9.0, v: MOON_FINAL }, { t: 14.5, v: [0.8, 3.54, 3.1] }], { v0: [0, 0, 0], v1: [0, -0.01, 0] }), 4.1), 0.12);
export const sunPos = (t) => sunPath(t);
export const moonPos = (t) => moonPath(t);
// 0 = banked ember inside the cage, 1 = fully risen sun
export const sunIgnite = (t) => 0.10 + 0.9 * ssstep(t, EV.OPEN, EV.OPEN + 2.3);

// ---- growth of the landscape (per point delay is baked with the terrain) ----
export const GROW_T0 = 8.12, GROW_DUR = 1.55;
export const growth = (t, delay) => smoother((t - GROW_T0 - delay) / GROW_DUR);

// ---- clearance queries ----
function ringDist(P, q, r, off = 0) {
  const p = quat.rot(quat.conj(q), P); const rho = Math.hypot(p[0], p[2]);
  const dr = Math.max(r.rIn - rho, 0, rho - r.rOut), dy = Math.max(Math.abs(p[1] - off) - r.th / 2, 0);
  return Math.hypot(dr, dy);
}
export function clearance(P, t, bodies = true) {
  let best = { d: 1e9, name: '' };
  for (const r of RINGS) { const d = ringDist(P, ringQuat(r.name, t), r, r.off); if (d < best.d) best = { d, name: r.name }; }
  for (let k = 0; k < NPLATES; k++) {
    const d = ringDist(P, plateQuat(k, t), { rIn: PLATE_R[k], rOut: PLATE_R[k + 1], th: PLATE_TH }, -PLATE_TH / 2);
    if (d < best.d) best = { d, name: 'plate' + k };
  }
  if (!bodies) return best;
  const ds = v3.len(v3.sub(P, sunPos(t))) - SUN_R - 0.3; if (ds < best.d) best = { d: ds, name: 'sun' };
  const dm = v3.len(v3.sub(P, moonPos(t))) - MOON_R - 0.12; if (dm < best.d) best = { d: dm, name: 'moon' };
  return best;
}
