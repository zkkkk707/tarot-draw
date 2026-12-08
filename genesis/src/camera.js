// One continuous camera move: a single spiral around the instrument that tightens, dives and releases.
// Azimuth runs monotonically (S -> E -> N -> W -> S -> ESE), 458 degrees in total.
import { EV, DEG, cubicSpline, pchip, smoothed, v3, lerp } from './core.js';

const sph = (az, el, d) => [d * Math.cos(el * DEG) * Math.cos(az * DEG), d * Math.sin(el * DEG), d * Math.cos(el * DEG) * Math.sin(az * DEG)];

// position keys
const POS = [
  { t: -0.6, v: sph(132, 42, 33.5) },
  { t: 0.0, v: sph(125, 40.5, 31.0) },                    // Act I: the whole instrument, high oblique
  { t: 1.2, v: sph(109, 37, 25.6) },
  { t: 2.3, v: sph(90, 32, 19.0) },
  { t: EV.OPEN, v: sph(65, 26.5, 13.4) },                 // cage unlocks
  { t: 4.1, v: sph(49, 24, 9.2) },                        // Act II: through the opening rings
  { t: 4.7, v: sph(34, 20, 6.5) },
  { t: 5.15, v: sph(16, 14, 4.85) },
  { t: 5.6, v: [4.25, 0.95, 0.4] },                    // low on the axle corridor, looking up at sun & moon
  { t: 6.3, v: [3.8, 1.75, -1.6] },
  { t: 6.9, v: [2.1, 3.8, -3.45] },
  { t: 7.4, v: [-0.35, 5.4, -3.9] },                        // apex behind the sun, hanging through the riser
  { t: EV.DROP, v: [-1.75, 5.5, -3.15] },
  { t: 8.25, v: [-4.1, 4.3, -1.3] },                      // Act III: dive
  { t: 8.7, v: [-5.25, 2.6, 1.15] },
  { t: 9.15, v: [-4.5, 1.2, 2.9] },
  { t: EV.REVEAL, v: [-2.4, 0.52, 3.2] },                 // out over the lake, the sun above the main peak
  { t: 10.1, v: [-0.2, 0.36, 3.08] },
  { t: 10.55, v: [1.85, 0.44, 2.85] },
  { t: 11.0, v: sph(55, 8.5, 5.3) },                      // rising out over the southern shore
  { t: EV.FINAL, v: sph(54, 14.5, 8.6) },                 // Act IV: out through the widest gap between the rings
  { t: 12.1, v: sph(46, 19.5, 15.6) },
  { t: 12.7, v: sph(35.5, 24.6, 24.2) },
  { t: 13.2, v: sph(30.0, 26.8, 28.4) },
  { t: EV.END, v: sph(28.8, 27.3, 29.5) },
  { t: 13.75, v: sph(28.3, 27.5, 30.1) },
  { t: 14.4, v: sph(28.0, 27.7, 30.7) },
];
// look-at keys
const TGT = [
  { t: -0.6, v: [0, 0.3, 0] }, { t: 2.0, v: [0, 0.1, 0] }, { t: EV.OPEN, v: [0, 0.0, 0] }, { t: 4.7, v: [0.0, 0.55, 0] },
  { t: 5.2, v: [0.0, 1.5, 0.1] }, { t: 5.7, v: [0.1, 2.3, 0.2] }, { t: 6.4, v: [0.1, 2.9, 0.2] }, { t: 6.95, v: [0.2, 2.3, 0.5] },
  { t: 7.4, v: [0.2, 1.3, 0.8] }, { t: EV.DROP, v: [0.1, 0.5, 0.8] }, { t: 8.25, v: [-0.5, 0.3, 0.9] }, { t: 8.7, v: [-1.0, 0.6, 0.3] },
  { t: 9.15, v: [-0.9, 1.3, -0.8] }, { t: EV.REVEAL, v: [-0.7, 1.9, -1.5] }, { t: 10.1, v: [-0.9, 1.9, -2.0] }, { t: 10.55, v: [-0.9, 1.6, -1.8] },
  { t: 11.0, v: [-0.5, 1.2, -1.0] }, { t: EV.FINAL, v: [0, 0.9, -0.2] }, { t: 12.4, v: [0, 1.25, 0] }, { t: 13.2, v: [0, 1.7, 0] }, { t: 14.4, v: [0, 1.85, 0] },
];
const FOV = pchip([[-0.6, 40], [0, 40], [2.6, 39], [3.45, 40], [4.4, 45], [5.82, 47], [7.4, 46], [8.4, 52], [9.62, 54], [10.6, 52], [11.6, 44], [12.6, 38], [13.4, 36], [14.4, 36]]);
const ROLL = pchip([[-0.6, 0], [3.4, 0], [4.4, -3], [5.6, 0], [6.6, 5], [7.5, 0], [8.5, -9], [9.3, -4], [10.3, 5], [11.2, 0], [14.4, 0]]);
// aperture as a blur scale (0 = pinhole); focus distance follows the subject of each shot
const APERTURE = pchip([[-0.6, 0.6], [3.4, 0.7], [4.6, 0.9], [7.6, 0.8], [9.2, 1.6], [10.8, 1.6], [12.2, 0.7], [14.4, 0.45]]);

const posF = smoothed(cubicSpline(POS), 0.11, 11);
const tgtF = smoothed(cubicSpline(TGT), 0.16, 11);
const fovF = smoothed((t) => [FOV(t), ROLL(t), APERTURE(t)], 0.14, 9);

// focus subject: the core, then the sun, then the terrain ahead, then the world centre
const FOCUS = smoothed(cubicSpline([
  { t: -0.6, v: [0, 0, 0] }, { t: EV.OPEN, v: [0, 0, 0] }, { t: 5.82, v: [0, 2.4, 0] }, { t: 7.2, v: [-0.2, 3.9, -1.6] }, { t: 8.0, v: [0, 0, 0.5] },
  { t: 9.1, v: [-1.6, 0.2, 2.0] }, { t: 9.62, v: [-1.0, 1.3, -1.9] }, { t: 10.4, v: [-0.9, 1.4, -2.0] }, { t: 11.2, v: [-0.3, 0.8, -0.6] }, { t: 12.0, v: [0, 0.5, 0] }, { t: 14.4, v: [0, 0.5, 0] }]), 0.18, 9);

// Speed ramp around the rhythm break. Only the camera is re-timed (the world keeps the film's clock): it runs ahead
// through the apex and the dive at RAMP.fast x, brakes hard so that at EV.HIT it hangs low over the western shore in
// slow motion while the mountains erupt in front of it, then eases back onto the film's timeline at RAMP.t1.
const RAMP = { t0: 5.4, up: 0.5, brake: 0.3, slow: 0.3, release: 9.3, t1: 10.0 };
const sm = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
function speedAt(t, F) {
  if (t <= RAMP.t0 || t >= RAMP.t1) return 1;
  if (t < RAMP.t0 + RAMP.up) return 1 + (F - 1) * sm((t - RAMP.t0) / RAMP.up);
  if (t < EV.HIT - RAMP.brake) return F;
  if (t < EV.HIT) return F + (RAMP.slow - F) * sm((t - (EV.HIT - RAMP.brake)) / RAMP.brake);
  if (t < RAMP.release) return RAMP.slow;
  return RAMP.slow + (1 - RAMP.slow) * sm((t - RAMP.release) / (RAMP.t1 - RAMP.release));
}
const CLK = (() => {
  const dt = 1 / 2400, n = Math.round((RAMP.t1 - RAMP.t0) / dt); const integ = (F) => { let s = 0; for (let i = 0; i < n; i++) s += speedAt(RAMP.t0 + (i + 0.5) * dt, F) * dt; return s; };
  const i1 = integ(1), i2 = integ(2), F = 1 + (RAMP.t1 - RAMP.t0 - i1) / (i2 - i1);        // the integral is linear in F
  const tab = new Float64Array(n + 1); tab[0] = RAMP.t0; for (let i = 0; i < n; i++) tab[i + 1] = tab[i] + speedAt(RAMP.t0 + (i + 0.5) * dt, F) * dt;
  return { dt, n, tab, F };
})();
export const rampSpeed = (t) => speedAt(t, CLK.F);
export function camClock(t) {
  if (t <= RAMP.t0 || t >= RAMP.t1) return t;
  const x = (t - RAMP.t0) / CLK.dt, i = Math.min(CLK.n - 1, Math.floor(x)); return CLK.tab[i] + (CLK.tab[i + 1] - CLK.tab[i]) * (x - i);
}
// while the mountains erupt the lens holds focus on the massif
const HERO = [-1.3, 1.2, -1.7];
const heroW = (t) => sm((t - (EV.HIT - 0.35)) / 0.3) * (1 - sm((t - 9.2) / 0.7));
export function cameraAt(time) {
  const t = camClock(time);
  const pos = posF(t), tgt = tgtF(t), [fov, roll, aperture] = fovF(t);
  const focus = v3.len(v3.sub(v3.lerp(FOCUS(t), HERO, heroW(time)), pos));
  return { pos, tgt, fov, roll: roll * DEG, aperture, focus };
}
export const cameraKeys = { POS, TGT };
