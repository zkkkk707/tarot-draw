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
  { t: 11.0, v: sph(48, 7.5, 5.3) },                      // rising between the southern hills
  { t: EV.FINAL, v: sph(40, 13, 8.6) },                   // Act IV: spiral ascent
  { t: 12.1, v: sph(34, 19.5, 15.6) },
  { t: 12.7, v: sph(30.5, 24.6, 23.6) },
  { t: 13.2, v: sph(28.8, 26.8, 28.5) },
  { t: EV.END, v: sph(28.3, 27.3, 29.7) },
  { t: 13.75, v: sph(28.0, 27.5, 30.3) },
  { t: 14.4, v: sph(27.7, 27.7, 30.9) },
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
const APERTURE = pchip([[-0.6, 0.55], [3.4, 0.6], [4.6, 0.75], [7.6, 0.7], [9.2, 1.0], [10.8, 1.0], [12.2, 0.55], [14.4, 0.42]]);

const posF = smoothed(cubicSpline(POS), 0.11, 11);
const tgtF = smoothed(cubicSpline(TGT), 0.16, 11);
const fovF = smoothed((t) => [FOV(t), ROLL(t), APERTURE(t)], 0.14, 9);

// focus subject: the core, then the sun, then the terrain ahead, then the world centre
const FOCUS = smoothed(cubicSpline([
  { t: -0.6, v: [0, 0, 0] }, { t: EV.OPEN, v: [0, 0, 0] }, { t: 5.82, v: [0, 2.4, 0] }, { t: 7.2, v: [-0.2, 3.9, -1.6] }, { t: 8.0, v: [0, 0, 0.5] },
  { t: 9.2, v: [-2.6, 0.2, 2.9] }, { t: 9.62, v: [-0.95, 0.4, 2.45] }, { t: 10.3, v: [-0.6, 0.8, 1.0] }, { t: 11.2, v: [0, 0.6, 0.5] }, { t: 12.0, v: [0, 0.5, 0] }, { t: 14.4, v: [0, 0.5, 0] }]), 0.18, 9);

export function cameraAt(t) {
  const pos = posF(t), tgt = tgtF(t), [fov, roll, aperture] = fovF(t);
  const focus = v3.len(v3.sub(FOCUS(t), pos));
  return { pos, tgt, fov, roll: roll * DEG, aperture, focus };
}
export const cameraKeys = { POS, TGT };
