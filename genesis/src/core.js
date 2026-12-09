// Shared constants, easing and small math helpers (pure JS: used by browser and node tools).
export const FPS = 60;
export const FRAMES = 823;                 // 13.733 s, matches the reference track
export const DURATION = FRAMES / FPS;

// Music event table (seconds), measured from the reference audio track (126 BPM, bar = 1.904 s).
export const EV = {
  START: 0.10,   // first note
  OPEN: 3.45,    // bass steps up, hats enter      -> armillary core unlocks
  MID: 5.82,     // bar line inside second phrase  -> sun & moon fully parted
  HIT: 7.12,     // the rhythm break                -> the plates slam flat and the mountains erupt
  PRE: 7.25,     // bass steps up again, sub drops out (riser)
  DROP: 7.72,    // kick enters                    -> heaven/earth: plates lock into the world disc
  REVEAL: 9.62,  // bar 2 of the drop              -> landscape revealed
  FINAL: 11.53,  // bar 3 of the drop              -> spiral ascent
  END: 13.43,    // last kick                      -> final composition reached
};

export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
export const sat = (x) => clamp(x, 0, 1);
export const lerp = (a, b, t) => a + (b - a) * t;
export const ramp = (t, a, b) => sat((t - a) / (b - a));
export const smooth = (x) => { x = sat(x); return x * x * (3 - 2 * x); };
export const smoother = (x) => { x = sat(x); return x * x * x * (x * (6 * x - 15) + 10); };
export const sstep = (t, a, b) => smooth(ramp(t, a, b));
export const ssstep = (t, a, b) => smoother(ramp(t, a, b));
export const DEG = Math.PI / 180;

// Step response of an under-damped second-order system: zero initial velocity, slight overshoot, settles at 1.
// This is what a heavy mechanism driven to a new position actually does, so every mechanical move uses it.
export function spring(tau, a = 7, b = 6) {
  if (tau <= 0) return 0;
  return 1 - Math.exp(-a * tau) * (Math.cos(b * tau) + (a / b) * Math.sin(b * tau));
}

// ---- landscape growth ----
// Each point of the terrain carries a baked (start, duration) for its slow growth. Until REJOIN that growth is
// replaced by an eruption at EV.HIT: the land shoots up to the level the slow growth would have reached at REJOIN,
// overshoots and settles, then the baked growth carries on. The GLSL twin of this function is GROW_GLSL.
export const REJOIN = 10.0, ERUPT = { a: 5.5, b: 10.0, s0: 8.60, s1: 8.86 };
// eruption time of a point from its baked start: the core of the massif and the lake basin go at EV.HIT,
// then the wave runs outwards and reaches the rim foothills with the kick at EV.DROP
export const eruptAt = (start) => EV.HIT + (EV.DROP - EV.HIT) * smooth((start - ERUPT.s0) / (ERUPT.s1 - ERUPT.s0));
export function growG(t, start, dur) {
  dur = Math.max(dur, 0.05); const g = smoother((Math.max(t, REJOIN) - start) / dur);
  return t < REJOIN ? g * spring(t - eruptAt(start), ERUPT.a, ERUPT.b) : g;
}
export const GROW_GLSL = `
float growG(float t, float st, float du) {
  float g = clamp((max(t, ${REJOIN.toFixed(3)}) - st) / max(du, 0.05), 0.0, 1.0); g = g * g * g * (g * (g * 6.0 - 15.0) + 10.0);
  if (t < ${REJOIN.toFixed(3)}) { float tau = t - (${EV.HIT.toFixed(3)} + ${(EV.DROP - EV.HIT).toFixed(3)} * smoothstep(${ERUPT.s0.toFixed(3)}, ${ERUPT.s1.toFixed(3)}, st));
    g *= tau <= 0.0 ? 0.0 : 1.0 - exp(-${ERUPT.a.toFixed(3)} * tau) * (cos(${ERUPT.b.toFixed(3)} * tau) + ${(ERUPT.a / ERUPT.b).toFixed(4)} * sin(${ERUPT.b.toFixed(3)} * tau)); }
  return g;
}
// the lake fills after the basin has dropped: 0 = dry, 1 = full
float waterFill(float t) { return smoothstep(7.45, 8.75, t); }
`;

// ---- tiny vector / quaternion helpers (arrays) ----
export const v3 = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]),
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  lerp: (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)],
};
// quaternion [x,y,z,w]
export const quat = {
  axis: (ax, ang) => { const s = Math.sin(ang / 2), n = v3.norm(ax); return [n[0] * s, n[1] * s, n[2] * s, Math.cos(ang / 2)]; },
  mul: (a, b) => [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]],
  conj: (q) => [-q[0], -q[1], -q[2], q[3]],
  rot: (q, v) => { // rotate vector
    const [x, y, z, w] = q; const ux = y * v[2] - z * v[1], uy = z * v[0] - x * v[2], uz = x * v[1] - y * v[0];
    const uux = y * uz - z * uy, uuy = z * ux - x * uz, uuz = x * uy - y * ux;
    return [v[0] + 2 * (w * ux + uux), v[1] + 2 * (w * uy + uuy), v[2] + 2 * (w * uz + uuz)];
  },
};

// ---- deterministic RNG + gradient noise ----
export function mulberry32(seed) {
  let a = seed >>> 0;
  return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
export function makeNoise(seed = 1) {
  const rnd = mulberry32(seed); const p = new Uint8Array(512); const perm = new Uint8Array(256);
  for (let i = 0; i < 256; i++) perm[i] = i;
  for (let i = 255; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); const t = perm[i]; perm[i] = perm[j]; perm[j] = t; }
  for (let i = 0; i < 512; i++) p[i] = perm[i & 255];
  const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
  const g2 = (h, x, y) => { switch (h & 7) { case 0: return x + y; case 1: return x - y; case 2: return -x + y; case 3: return -x - y; case 4: return x; case 5: return -x; case 6: return y; default: return -y; } };
  const g3 = (h, x, y, z) => { h &= 15; const u = h < 8 ? x : y, v = h < 4 ? y : (h === 12 || h === 14) ? x : z; return ((h & 1) ? -u : u) + ((h & 2) ? -v : v); };
  function n2(x, y) {
    let X = Math.floor(x), Y = Math.floor(y); x -= X; y -= Y; X &= 255; Y &= 255; const u = fade(x), v = fade(y);
    const a = p[X] + Y, b = p[X + 1] + Y;
    return lerp(lerp(g2(p[a], x, y), g2(p[b], x - 1, y), u), lerp(g2(p[a + 1], x, y - 1), g2(p[b + 1], x - 1, y - 1), u), v) * 0.7071 * 1.4;
  }
  function n3(x, y, z) {
    let X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z); x -= X; y -= Y; z -= Z; X &= 255; Y &= 255; Z &= 255;
    const u = fade(x), v = fade(y), w = fade(z); const A = p[X] + Y, AA = p[A] + Z, AB = p[A + 1] + Z, B = p[X + 1] + Y, BA = p[B] + Z, BB = p[B + 1] + Z;
    return lerp(lerp(lerp(g3(p[AA], x, y, z), g3(p[BA], x - 1, y, z), u), lerp(g3(p[AB], x, y - 1, z), g3(p[BB], x - 1, y - 1, z), u), v),
      lerp(lerp(g3(p[AA + 1], x, y, z - 1), g3(p[BA + 1], x - 1, y, z - 1), u), lerp(g3(p[AB + 1], x, y - 1, z - 1), g3(p[BB + 1], x - 1, y - 1, z - 1), u), v), w);
  }
  function fbm2(x, y, oct = 5, lac = 2.03, gain = 0.5) { let a = 0.5, s = 0, n = 0; for (let i = 0; i < oct; i++) { s += a * n2(x, y); n += a; x = x * lac + 17.3; y = y * lac - 9.1; a *= gain; } return s / n; }
  function ridged2(x, y, oct = 5, lac = 2.07, gain = 0.52) { let a = 0.5, s = 0, n = 0, w = 1; for (let i = 0; i < oct; i++) { let v = 1 - Math.abs(n2(x, y)); v *= v; s += a * v * w; n += a; w = clamp(v * 1.6, 0, 1); x = x * lac + 31.7; y = y * lac + 11.9; a *= gain; } return s / n; }
  function fbm3(x, y, z, oct = 4, lac = 2.02, gain = 0.5) { let a = 0.5, s = 0, n = 0; for (let i = 0; i < oct; i++) { s += a * n3(x, y, z); n += a; x = x * lac + 7.1; y = y * lac + 3.3; z = z * lac - 5.7; a *= gain; } return s / n; }
  return { n2, n3, fbm2, ridged2, fbm3 };
}

// ---- time-keyed splines ----
// Natural cubic spline through (t_i, y_i) for vectors; optional clamped end slopes. Returns f(t) -> array.
export function cubicSpline(keys, { v0 = null, v1 = null } = {}) {
  const n = keys.length, dim = keys[0].v.length; const ts = keys.map(k => k.t);
  const M = []; // second derivatives per dim
  for (let d = 0; d < dim; d++) {
    const y = keys.map(k => k.v[d]); const a = new Float64Array(n), b = new Float64Array(n), c = new Float64Array(n), r = new Float64Array(n);
    for (let i = 1; i < n - 1; i++) { const h0 = ts[i] - ts[i - 1], h1 = ts[i + 1] - ts[i]; a[i] = h0; b[i] = 2 * (h0 + h1); c[i] = h1; r[i] = 6 * ((y[i + 1] - y[i]) / h1 - (y[i] - y[i - 1]) / h0); }
    if (v0) { const h = ts[1] - ts[0]; b[0] = 2 * h; c[0] = h; r[0] = 6 * ((y[1] - y[0]) / h - v0[d]); } else { b[0] = 1; c[0] = 0; r[0] = 0; }
    if (v1) { const h = ts[n - 1] - ts[n - 2]; a[n - 1] = h; b[n - 1] = 2 * h; r[n - 1] = 6 * (v1[d] - (y[n - 1] - y[n - 2]) / h); } else { a[n - 1] = 0; b[n - 1] = 1; r[n - 1] = 0; }
    for (let i = 1; i < n; i++) { const m = a[i] / b[i - 1]; b[i] -= m * c[i - 1]; r[i] -= m * r[i - 1]; }
    const m2 = new Float64Array(n); m2[n - 1] = r[n - 1] / b[n - 1]; for (let i = n - 2; i >= 0; i--) m2[i] = (r[i] - c[i] * m2[i + 1]) / b[i];
    M.push({ y, m2 });
  }
  return (t) => {
    t = clamp(t, ts[0], ts[n - 1]); let i = 0; while (i < n - 2 && t > ts[i + 1]) i++;
    const h = ts[i + 1] - ts[i], A = (ts[i + 1] - t) / h, B = (t - ts[i]) / h; const out = new Array(dim);
    for (let d = 0; d < dim; d++) { const { y, m2 } = M[d]; out[d] = A * y[i] + B * y[i + 1] + ((A * A * A - A) * m2[i] + (B * B * B - B) * m2[i + 1]) * h * h / 6; }
    return out;
  };
}
// Monotone (PCHIP) scalar track: never overshoots its keys. keys: [[t, v], ...]
export function pchip(keys) {
  const n = keys.length, t = keys.map(k => k[0]), y = keys.map(k => k[1]); const h = [], d = [], m = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) { h[i] = t[i + 1] - t[i]; d[i] = (y[i + 1] - y[i]) / h[i]; }
  for (let i = 1; i < n - 1; i++) { if (d[i - 1] * d[i] > 0) { const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]); } }
  m[0] = 0; m[n - 1] = 0;
  return (x) => {
    x = clamp(x, t[0], t[n - 1]); let i = 0; while (i < n - 2 && x > t[i + 1]) i++;
    const s = (x - t[i]) / h[i], s2 = s * s, s3 = s2 * s;
    return (2 * s3 - 3 * s2 + 1) * y[i] + (s3 - 2 * s2 + s) * h[i] * m[i] + (-2 * s3 + 3 * s2) * y[i + 1] + (s3 - s2) * h[i] * m[i + 1];
  };
}
// Gaussian-in-time smoothing of any vector function (removes acceleration kinks, keeps timing).
export function smoothed(f, sigma, taps = 9) {
  const w = [], o = []; let sum = 0;
  for (let i = 0; i < taps; i++) { const x = (i / (taps - 1) - 0.5) * 5; const g = Math.exp(-0.5 * x * x); w.push(g); o.push(x * sigma); sum += g; }
  return (t) => { let out = null; for (let i = 0; i < taps; i++) { const v = f(t + o[i]); if (!out) out = v.map(() => 0); for (let d = 0; d < v.length; d++) out[d] += v[d] * w[i] / sum; } return out; };
}
