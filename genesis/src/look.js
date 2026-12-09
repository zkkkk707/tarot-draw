// Time-varying look: exposure, atmosphere and colour grade. One place to tune the film's mood.
import { pchip, EV, clamp } from './core.js';
const K = (keys) => { const f = pchip(keys); return (t) => f(t); };
const exposure = K([[0, 1.5], [3.0, 1.4], [4.4, 1.0], [6.0, 0.9], [7.72, 0.9], [8.8, 0.86], [9.62, 0.84], [11.5, 0.9], [12.6, 1.05], [13.4, 1.12]]);
const cover = K([[9.1, 0], [9.7, 0.14], [10.5, 0.42], [11.3, 0.74], [12.2, 0.94], [13.3, 1.0]]);
const fog = K([[7.12, 0], [7.5, 0.2], [8.3, 0.11], [9.2, 0.05], [9.62, 0.12], [10.8, 0.15], [12.0, 0.11], [13.4, 0.09]]);
const air = K([[0, 0.04], [3.3, 0.04], [4.4, 0.042], [7.0, 0.042], [9.0, 0.03], [11.5, 0.03], [13.4, 0.036]]);
const bloom = K([[0, 0.085], [3.45, 0.085], [5.0, 0.10], [9.0, 0.085], [13.4, 0.08]]);
const ao = K([[0, 0.85], [13.4, 0.85]]);
// grade: [saturation, contrast, warm/cool balance (+ warm), teal-in-shadows]
const sat = K([[0, 0.94], [3.45, 0.98], [6.0, 1.06], [9.0, 1.10], [13.4, 1.12]]);
const contrast = K([[0, 1.10], [5.0, 1.08], [9.62, 1.05], [13.4, 1.07]]);
const warm = K([[0, -0.012], [3.45, 0.0], [5.5, 0.03], [7.72, 0.022], [9.62, 0.004], [13.4, 0.008]]);
const vignette = K([[0, 0.42], [5.0, 0.34], [9.62, 0.26], [11.5, 0.28], [13.4, 0.36]]);
export function lookAt(t) {
  return { exposure: exposure(t), cover: t < 9.1 ? 0 : cover(t), fog: t < 7.12 ? 0 : fog(t), air: air(t), bloom: bloom(t), ao: ao(t), sat: sat(t), contrast: contrast(t), warm: warm(t), vignette: vignette(t) };
}
