// HDR post pipeline: reflection pre-pass, MSAA scene, ambient occlusion, volumetric atmosphere (cloud sea, mist,
// airlight around sun and moon), depth of field, camera motion blur, bloom, tone mapping and grade.
import * as THREE from 'three';
import { shared } from './materials.js';
import { DISC_R } from './rig.js';
import { lookAt } from './look.js';

const VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const COMMON = /* glsl */`
precision highp float; precision highp sampler3D;
uniform sampler2D tDepth; uniform mat4 uInvProj; uniform mat4 uCamWorld; uniform float uNear; uniform float uFar; uniform float uSeed;
varying vec2 vUv;
float linZ(float d){ return uNear * uFar / (uFar - d * (uFar - uNear)); }
vec3 viewPos(vec2 uv, float d){ vec4 p = uInvProj * vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0); return p.xyz / p.w; }
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
float luma(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
`;

// ---------------- ambient occlusion (half resolution) ----------------
const AO_FRAG = COMMON + /* glsl */`
uniform vec2 uRes; uniform float uFpx; uniform float uRadius;
void main(){
  float d = texture2D(tDepth, vUv).r; if (d >= 0.999999) { gl_FragColor = vec4(1.0); return; }
  vec2 px = 1.0 / uRes; vec3 P = viewPos(vUv, d);
  vec3 Pr = viewPos(vUv + vec2(px.x, 0.0), texture2D(tDepth, vUv + vec2(px.x, 0.0)).r), Pl = viewPos(vUv - vec2(px.x, 0.0), texture2D(tDepth, vUv - vec2(px.x, 0.0)).r);
  vec3 Pu = viewPos(vUv + vec2(0.0, px.y), texture2D(tDepth, vUv + vec2(0.0, px.y)).r), Pd = viewPos(vUv - vec2(0.0, px.y), texture2D(tDepth, vUv - vec2(0.0, px.y)).r);
  vec3 dx = abs(Pr.z - P.z) < abs(P.z - Pl.z) ? Pr - P : P - Pl; vec3 dy = abs(Pu.z - P.z) < abs(P.z - Pd.z) ? Pu - P : P - Pd;
  vec3 N = normalize(cross(dx, dy)); float z = -P.z;
  float rpx = clamp(uRadius * uFpx / z, 2.5, uRes.y * 0.09); float rw = rpx * z / uFpx;
  float rot = ign(gl_FragCoord.xy + uSeed) * 6.2832, ao = 0.0;
  for (int i = 0; i < 12; i++) { float fi = (float(i) + 0.5) / 12.0, a = rot + float(i) * 2.39996; vec2 suv = vUv + vec2(cos(a), sin(a)) * rpx * sqrt(fi) * px;
    vec3 v = viewPos(suv, texture2D(tDepth, suv).r) - P; float vv = dot(v, v), vn = dot(v, N);
    ao += max(0.0, vn - 0.02 * rw - 0.0015 * z) / (vv + 0.02 * rw * rw) * step(vv, rw * rw * 2.5); }
  gl_FragColor = vec4(vec3(clamp(1.0 - ao * rw * 0.19, 0.0, 1.0)), 1.0);
}`;
const AOBLUR_FRAG = COMMON + /* glsl */`
uniform sampler2D tAO; uniform vec2 uRes;
void main(){ float z0 = linZ(texture2D(tDepth, vUv).r), acc = 0.0, w = 0.0;
  for (int j = -1; j <= 2; j++) for (int i = -1; i <= 2; i++) { vec2 uv = vUv + (vec2(float(i), float(j)) - 0.5) / uRes; float z = linZ(texture2D(tDepth, uv).r), k = 1.0 / (0.02 + abs(z - z0) / z0 * 40.0); acc += texture2D(tAO, uv).r * k; w += k; }
  gl_FragColor = vec4(vec3(acc / w), 1.0); }`;

// ---------------- volumetric atmosphere (low resolution) ----------------
const VOL_FRAG = COMMON + /* glsl */`
uniform sampler3D tCloud; uniform sampler2D tNoise; uniform vec3 uCamPos; uniform float uTime; uniform float uCover; uniform float uFog; uniform float uAir; uniform float uDiscR;
uniform vec3 uSunPos; uniform vec3 uSunCol; uniform vec3 uMoonPos; uniform vec3 uMoonCol; uniform vec3 uKeyDir; uniform vec3 uKeyCol;
const float YB = -2.3, YT = 0.76, SIG = 4.6; const int STEPS = 44;
float gH;
float coverAt(vec2 xz){
  float r = length(xz); float base = 0.28 + 0.72 * smoothstep(2.4, 5.3, r);
  float n = texture2D(tNoise, xz * 0.052 + vec2(0.31, 0.77) + uTime * vec2(0.0011, 0.0006)).r;
  float c = base * smoothstep(0.2, 0.52, n + 0.3 * (base - 0.5));
  c *= mix(0.0, 1.0, smoothstep(1.5, 3.4, length(xz - vec2(0.15, 1.75))));
  c *= mix(0.15, 1.0, smoothstep(0.6, 1.5, length(xz - vec2(4.3, 2.0)) / 1.5));
  return clamp(c, 0.0, 1.0) * uCover;
}
float dens(vec3 p, float fine){
  float r = length(p.xz), spill = smoothstep(uDiscR - 0.5, uDiscR + 1.9, r);
  float yc = mix(0.44, -1.7, spill * spill), th = mix(0.30, 0.5, sqrt(spill));
  float hy = 1.0 - abs(p.y - yc) / th; gH = hy; if (hy <= 0.0) return 0.0;
  float cov = coverAt(p.xz);
  if (spill > 0.0) { float streams = texture2D(tNoise, vec2(atan(p.z, p.x) * 0.2, 0.37)).g; cov *= mix(1.0, smoothstep(0.42, 0.7, streams), smoothstep(0.0, 0.35, spill)) * pow(1.0 - spill, 1.3); }
  if (cov < 0.02) return 0.0;
  vec3 q = p * vec3(0.33, 0.62, 0.33) + vec3(uTime * 0.011, spill * uTime * 0.05, uTime * 0.007);
  float d = clamp((texture(tCloud, q).r - (1.0 - cov * 0.8)) / 0.26, 0.0, 1.0) * smoothstep(0.0, 0.5, hy);
  if (fine > 0.5 && d > 0.0) { float e = texture(tCloud, q * 3.3 + vec3(0.0, uTime * 0.01, 0.0)).g; d = clamp((d - (1.0 - e) * 0.38) / 0.62, 0.0, 1.0); }
  return d;
}
vec3 airlight(vec3 o, vec3 d, float S, vec3 L, vec3 I, float hmin){ vec3 q = L - o; float s0 = dot(q, d); float h = sqrt(max(dot(q, q) - s0 * s0, hmin * hmin)); return I * (atan((S - s0) / h) + atan(s0 / h)) / h; }
void main(){
  float dpt = texture2D(tDepth, vUv).r; vec3 vp = viewPos(vUv, dpt); vec3 wp = (uCamWorld * vec4(vp, 1.0)).xyz; vec3 o = uCamPos; vec3 d = wp - o; float S = length(d); d /= S; if (dpt >= 0.999999) S = 400.0;
  vec3 col = vec3(0.0); float T = 1.0;
  // 1. airlight: sun and moon glow in a thin homogeneous medium
  float Sa = min(S, 90.0);
  col += (airlight(o, d, Sa, uSunPos, uSunCol, 0.5) + airlight(o, d, Sa, uMoonPos, uMoonCol, 0.4)) * uAir * 0.0796;
  // 2. mist pooled over the miniature world (analytic height fog inside the rim)
  float A = dot(d.xz, d.xz), B = dot(o.xz, d.xz), C = dot(o.xz, o.xz);
  if (uFog > 0.0005) {
    float Rf = uDiscR + 0.25, disc = B * B - A * (C - Rf * Rf);
    if (disc > 0.0 && A > 1e-6) { float sq = sqrt(disc), s1 = max((-B - sq) / A, 0.0), s2 = min((-B + sq) / A, S);
      float ya = -0.03, yb = 3.4; if (abs(d.y) > 1e-5) { float ta = (ya - o.y) / d.y, tb = (yb - o.y) / d.y; s1 = max(s1, min(ta, tb)); s2 = min(s2, max(ta, tb)); } else if (o.y < ya || o.y > yb) s2 = s1;
      if (s2 > s1) { const float Hf = 0.52; float y1 = o.y + d.y * s1, y2 = o.y + d.y * s2;
        float tau = uFog * (abs(d.y) > 1e-3 ? Hf / d.y * (exp(-y1 / Hf) - exp(-y2 / Hf)) : exp(-y1 / Hf) * (s2 - s1));
        float Tf = exp(-max(tau, 0.0)); vec3 pm = o + d * (s1 + min((s2 - s1) * 0.4, 2.5)); vec3 Ls = uSunPos - pm; float ds = length(Ls);
        vec3 Lf = uSunCol / pow(max(ds, 0.8), 1.2) * (0.035 + 0.05 * pow(max(dot(d, Ls / ds), 0.0), 3.0)) + uMoonCol / pow(max(length(uMoonPos - pm), 0.8), 1.2) * 0.03 + uKeyCol * 0.05 + vec3(0.035, 0.06, 0.07);
        col += Lf * vec3(0.78, 0.95, 1.0) * (1.0 - Tf); T *= Tf; } }
  }
  // 3. the cloud sea, spilling over the rim
  if (uCover > 0.003) {
    float Rc = uDiscR + 2.0, disc = B * B - A * (C - Rc * Rc);
    if (disc > 0.0 && A > 1e-6) { float sq = sqrt(disc), s1 = max((-B - sq) / A, 0.0), s2 = min((-B + sq) / A, S);
      if (abs(d.y) > 1e-5) { float ta = (YB - o.y) / d.y, tb = (YT - o.y) / d.y; s1 = max(s1, min(ta, tb)); s2 = min(s2, max(ta, tb)); } else if (o.y < YB || o.y > YT) s2 = s1;
      if (s2 > s1) { float dsr = (s2 - s1) / float(STEPS), s = s1 + dsr * ign(gl_FragCoord.xy + uSeed * 7.0); vec3 cc = vec3(0.0); float Tc = 1.0;
        for (int i = 0; i < STEPS; i++) { vec3 p = o + d * s; float dn = dens(p, 1.0);
          if (dn > 0.003) { float hy = gH; vec3 Ls = uSunPos - p; float ds = length(Ls); Ls /= ds;
            float occ = dens(p + Ls * 0.2, 0.0) + dens(p + Ls * 0.52, 0.0) * 1.4; float sh = exp(-occ * 1.9) ; float cs = dot(d, Ls);
            vec3 L = uSunCol / pow(max(ds, 0.8), 1.2) * (sh * (0.10 + 0.2 * pow(max(cs, 0.0), 4.0)) + 0.02);
            vec3 Lm = uMoonPos - p; float dm = length(Lm); L += uMoonCol / pow(max(dm, 0.8), 1.2) * 0.085;
            L += uKeyCol * (0.05 + 0.2 * smoothstep(0.25, 1.0, 1.0 - hy * 0.5 + (p.y - 0.4) * 0.6) * exp(-dn * 1.2));
            L += mix(vec3(0.016, 0.03, 0.042), vec3(0.05, 0.075, 0.095), smoothstep(-0.6, 0.7, p.y));
            float a = 1.0 - exp(-dn * SIG * dsr); cc += Tc * a * L * (1.0 - 0.45 * exp(-dn * 5.0)); Tc *= 1.0 - a; if (Tc < 0.02) break; }
          s += dsr; }
        col += cc * T; T *= Tc; } }
  }
  gl_FragColor = vec4(col, T);
}`;

// ---------------- composite: AO + atmosphere over the scene ----------------
const COMP_FRAG = COMMON + /* glsl */`
uniform sampler2D tColor; uniform sampler2D tAO; uniform sampler2D tVol; uniform vec2 uVolRes; uniform float uAO;
void main(){
  vec3 c = texture2D(tColor, vUv).rgb; float d = texture2D(tDepth, vUv).r, z = linZ(d);
  if (d < 0.999999) { float ao = texture2D(tAO, vUv).r; c *= mix(1.0, ao, uAO * (1.0 - smoothstep(1.5, 5.0, luma(c)))); }
  vec2 lp = vUv * uVolRes - 0.5, f = fract(lp), b = (floor(lp) + 0.5) / uVolRes; vec4 acc = vec4(0.0); float w = 0.0;
  for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec2 uv = b + vec2(float(i), float(j)) / uVolRes; float zi = linZ(texture2D(tDepth, uv).r);
    float k = (i == 0 ? 1.0 - f.x : f.x) * (j == 0 ? 1.0 - f.y : f.y) / (0.015 + abs(zi - z) / min(zi, z)) + 1e-5; acc += texture2D(tVol, uv) * k; w += k; }
  acc /= w; gl_FragColor = vec4(c * acc.a + acc.rgb, 1.0);
}`;

// ---------------- depth of field ----------------
const DOFPRE_FRAG = COMMON + /* glsl */`
uniform sampler2D tColor; uniform vec2 uFullPx; uniform float uFocus; uniform float uCocK; uniform float uMaxCoc;
void main(){ vec3 acc = vec3(0.0); float w = 0.0, zmin = 1e9;
  for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec2 uv = vUv + (vec2(float(i), float(j)) - 0.5) * uFullPx; vec3 c = min(texture2D(tColor, uv).rgb, vec3(24.0)); float k = 1.0 / (1.0 + luma(c)); acc += c * k; w += k; zmin = min(zmin, linZ(texture2D(tDepth, uv).r)); }
  float coc = clamp(uCocK * (1.0 / uFocus - 1.0 / zmin), -uMaxCoc, uMaxCoc);
  gl_FragColor = vec4(acc / w, coc); }`;
const TILE_FRAG = /* glsl */`precision highp float; uniform sampler2D tPre; uniform vec2 uPx; varying vec2 vUv;
void main(){ float m = 0.0; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) m = max(m, -texture2D(tPre, vUv + (vec2(float(i), float(j)) * 2.0 - 3.0) * uPx).a); gl_FragColor = vec4(m, 0.0, 0.0, 1.0); }`;
const DILATE_FRAG = /* glsl */`precision highp float; uniform sampler2D tTile; uniform vec2 uPx; varying vec2 vUv;
void main(){ float m = 0.0; for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { float v = texture2D(tTile, vUv + vec2(float(i), float(j)) * uPx).r; m = max(m, v * (1.0 - 0.12 * length(vec2(float(i), float(j))))); } gl_FragColor = vec4(m, 0.0, 0.0, 1.0); }`;
const GATHER_FRAG = /* glsl */`precision highp float;
layout(location = 1) out highp vec4 oNear;
uniform sampler2D tPre; uniform sampler2D tTile; uniform vec2 uPx; uniform float uSeed; varying vec2 vUv;
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
const int N = 64;
void main(){
  vec4 c0 = texture(tPre, vUv); float cc = c0.a, nearR = texture(tTile, vUv).r, R = max(abs(cc), nearR);
  float n0 = smoothstep(1.0, 2.0, -cc);
  if (R < 0.7) { pc_fragColor = vec4(c0.rgb, 0.0); oNear = vec4(0.0); return; }
  float cR = mix(abs(cc), R, n0), rot = ign(gl_FragCoord.xy + uSeed * 3.0) * 6.2832;
  vec3 bg = c0.rgb * (1.0 - n0); float wb = 1.0 - n0; vec3 nr = vec3(0.0); float an = 0.0, area = R * R / float(N);
  for (int i = 0; i < N; i++) { float r = sqrt((float(i) + 0.5) / float(N)) * R, a = rot + float(i) * 2.39996; vec4 s = texture(tPre, vUv + vec2(cos(a), sin(a)) * r * uPx);
    float sc = s.a, n = smoothstep(1.0, 2.0, -sc), sr = abs(sc);
    float wn = n * smoothstep(r - 1.0, r + 1.0, sr) * area / max(sr * sr, 1.0); nr += s.rgb * wn; an += wn;
    float wbg = (1.0 - n) * smoothstep(r - 1.0, r + 1.0, min(sr, cR) + 0.5); bg += s.rgb * wbg; wb += wbg; }
  vec3 nc = nr / max(an, 1e-5); bg = wb > 1e-4 ? bg / wb : nc;
  pc_fragColor = vec4(bg, max(smoothstep(0.5, 1.5, abs(cc)), n0)); oNear = vec4(nc, clamp(an * 1.15, 0.0, 1.0));
}`;
const DOFCOMP_FRAG = /* glsl */`precision highp float; uniform sampler2D tColor; uniform sampler2D tBG; uniform sampler2D tNear; uniform vec2 uPx; varying vec2 vUv;
void main(){ vec3 c = texture2D(tColor, vUv).rgb; vec4 bg = vec4(0.0), nr = vec4(0.0);
  for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec2 uv = vUv + (vec2(float(i), float(j)) - 0.5) * 1.5 * uPx; bg += texture2D(tBG, uv); vec4 n = texture2D(tNear, uv); nr += vec4(n.rgb * n.a, n.a); }
  bg *= 0.25; nr *= 0.25; vec3 base = mix(c, bg.rgb, bg.a);
  gl_FragColor = vec4(base * (1.0 - nr.a) + nr.rgb, 1.0); }`;

// ---------------- camera motion blur ----------------
const MB_FRAG = COMMON + /* glsl */`
uniform sampler2D tColor; uniform mat4 uPrevVP; uniform vec2 uRes; uniform float uShutter;
void main(){
  float d = texture2D(tDepth, vUv).r; vec3 wp = (uCamWorld * vec4(viewPos(vUv, d), 1.0)).xyz; vec4 pc = uPrevVP * vec4(wp, 1.0); vec2 vel = (vUv - (pc.xy / pc.w * 0.5 + 0.5)) * uShutter;
  float len = length(vel * uRes), mx = 0.028 * uRes.x; if (pc.w <= 0.0) len = 0.0; if (len > mx) { vel *= mx / len; len = mx; }
  vec3 c = texture2D(tColor, vUv).rgb; if (len < 0.8) { gl_FragColor = vec4(c, 1.0); return; }
  float j = ign(gl_FragCoord.xy + uSeed * 5.0) - 0.5; vec3 acc = vec3(0.0);
  for (int i = 0; i < 16; i++) { float tt = (float(i) + 0.5 + j) / 16.0 - 0.5; acc += texture2D(tColor, vUv + vel * tt).rgb; }
  gl_FragColor = vec4(acc / 16.0, 1.0);
}`;

// ---------------- bloom ----------------
const BRIGHT_FRAG = /* glsl */`precision highp float; uniform sampler2D tColor; uniform vec2 uPx; varying vec2 vUv;
void main(){ vec3 acc = vec3(0.0); float w = 0.0; for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec3 c = min(texture2D(tColor, vUv + (vec2(float(i), float(j)) - 0.5) * uPx).rgb, vec3(30.0)); float l = dot(c, vec3(0.2126, 0.7152, 0.0722)), k = 1.0 / (1.0 + l * 0.25); acc += c * k; w += k; }
  vec3 c = acc / w; float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); float s = max(l - 0.85, 0.0); s = s * s / (s + 0.6); gl_FragColor = vec4(c * (s / max(l, 1e-4)), 1.0); }`;
const DOWN_FRAG = /* glsl */`precision highp float; uniform sampler2D tColor; uniform vec2 uPx; varying vec2 vUv;
void main(){ vec3 c = texture2D(tColor, vUv).rgb * 0.25; for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec2 o = (vec2(float(i), float(j)) * 2.0 - 1.0) * uPx; c += texture2D(tColor, vUv + o).rgb * 0.125 + texture2D(tColor, vUv + o * 2.0).rgb * 0.0625; } gl_FragColor = vec4(c, 1.0); }`;
const UP_FRAG = /* glsl */`precision highp float; uniform sampler2D tColor; uniform sampler2D tAdd; uniform vec2 uPx; uniform float uMix; varying vec2 vUv;
void main(){ vec3 c = vec3(0.0); for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) c += texture2D(tColor, vUv + vec2(float(i), float(j)) * uPx).rgb * (i == 0 ? 2.0 : 1.0) * (j == 0 ? 2.0 : 1.0); gl_FragColor = vec4(texture2D(tAdd, vUv).rgb + c / 16.0 * uMix, 1.0); }`;
const COPY_FRAG = /* glsl */`precision highp float; uniform sampler2D tColor; uniform float uK; varying vec2 vUv; void main(){ gl_FragColor = vec4(texture2D(tColor, vUv).rgb * uK, 1.0); }`;

// ---------------- final: bloom mix, exposure, tone curve, grade, vignette, grain ----------------
const FINAL_FRAG = /* glsl */`precision highp float;
uniform sampler2D tColor; uniform sampler2D tBloom; uniform float uExposure; uniform float uBloom; uniform float uSat; uniform float uContrast; uniform float uWarm; uniform float uVignette; uniform float uSeed; uniform float uAspect; varying vec2 vUv;
vec3 aces(vec3 x){ const mat3 m1 = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777); const mat3 m2 = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
  vec3 v = m1 * x; vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return clamp(m2 * (a / b), 0.0, 1.0); }
float hash(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
void main(){
  vec3 c = texture2D(tColor, vUv).rgb + texture2D(tBloom, vUv).rgb * uBloom;
  vec2 q = (vUv - 0.5) * vec2(uAspect, 1.0); float r2 = dot(q, q); c *= uExposure * (1.0 - uVignette * smoothstep(0.08, 1.05, r2));
  c *= vec3(1.0 + uWarm, 1.0, 1.0 - uWarm * 1.4);
  // filmic curve on a blend of per-channel and luminance-preserving paths keeps the mineral pigments saturated
  vec3 a = aces(c); float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); vec3 h = c * (dot(aces(vec3(l)), vec3(0.3333)) / max(l, 1e-5)); c = mix(a, clamp(h, 0.0, 1.0), 0.35);
  c = pow(c, vec3(1.0 / 2.2));
  float g = dot(c, vec3(0.2126, 0.7152, 0.0722)); c = mix(vec3(g), c, uSat);
  c = mix(c, c * c * (3.0 - 2.0 * c), uContrast - 1.0);
  // cool ink in the shadows, a trace of warmth in the highlights
  c += vec3(-0.006, 0.002, 0.010) * (1.0 - smoothstep(0.0, 0.35, g)) + vec3(0.010, 0.004, -0.008) * smoothstep(0.55, 1.0, g);
  float n1 = hash(gl_FragCoord.xy + uSeed * 17.0), n2 = hash(gl_FragCoord.xy * 1.37 + uSeed * 29.0 + 11.0);
  c += (n1 + n2 - 1.0) * (0.0085 * (1.0 - 0.6 * g) + 1.0 / 255.0);
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}`;

export class Pipeline {
  constructor(renderer, W, H, msaa, res) {
    const r = this.r = renderer; this.W = W; this.H = H; this.res = res;
    const HF = THREE.HalfFloatType, rt = (w, h, o = {}) => new THREE.WebGLRenderTarget(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)), { type: HF, depthBuffer: false, ...o });
    this.rtScene = new THREE.WebGLRenderTarget(W, H, { type: HF, samples: msaa, depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedIntType) });
    this.depth = this.rtScene.depthTexture; this.depth.minFilter = this.depth.magFilter = THREE.NearestFilter;
    const hw = Math.round(W / 2), hh = Math.round(H / 2), vs = H >= 1800 ? 4 : H >= 1000 ? 3 : 2;
    this.volW = Math.round(W / vs); this.volH = Math.round(H / vs);
    this.rtAO = rt(hw, hh, { type: THREE.UnsignedByteType }); this.rtAO2 = rt(hw, hh, { type: THREE.UnsignedByteType });
    this.rtVol = rt(this.volW, this.volH, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    this.rtA = rt(W, H); this.rtB = rt(W, H); this.rtAcc = rt(W, H);
    this.rtPre = rt(hw, hh); this.tw = Math.round(hw / 8); this.th = Math.round(hh / 8); this.rtTile = rt(this.tw, this.th); this.rtTile2 = rt(this.tw, this.th);
    this.rtGather = new THREE.WebGLRenderTarget(hw, hh, { type: HF, depthBuffer: false, count: 2 });
    this.bloom = []; let bw = hw, bh = hh; const levels = Math.max(3, Math.round(Math.log2(H / 1080)) + 6); for (let i = 0; i < levels; i++) { this.bloom.push({ d: rt(bw, bh), u: rt(bw, bh), w: bw, h: bh }); bw = Math.max(2, Math.round(bw / 2)); bh = Math.max(2, Math.round(bh / 2)); }
    this.hw = hw; this.hh = hh;
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), null); this.quad.frustumCulled = false; this.qscene = new THREE.Scene(); this.qscene.add(this.quad); this.qcam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const cam = this.camU = { tDepth: { value: this.depth }, uInvProj: { value: new THREE.Matrix4() }, uCamWorld: { value: new THREE.Matrix4() }, uNear: { value: 0.06 }, uFar: { value: 900 }, uSeed: { value: 0 } };
    const M = (frag, uniforms = {}, extra = {}) => new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, vertexShader: VERT, fragmentShader: frag, uniforms, ...extra });
    const U = (o) => { const u = {}; for (const k in o) u[k] = { value: o[k] }; return u; };
    this.mAO = M(AO_FRAG, { ...cam, ...U({ uRes: new THREE.Vector2(hw, hh), uFpx: 1, uRadius: 0.3 }) });
    this.mAOBlur = M(AOBLUR_FRAG, { ...cam, ...U({ tAO: this.rtAO.texture, uRes: new THREE.Vector2(hw, hh) }) });
    this.mVol = M(VOL_FRAG, { ...cam, ...U({ tCloud: res.cloudTex, tNoise: null, uCamPos: new THREE.Vector3(), uCover: 0, uFog: 0, uAir: 0.01, uDiscR: DISC_R, uKeyDir: new THREE.Vector3(0, 1, 0), uKeyCol: new THREE.Color(1, 1, 1) }),
      uTime: shared.uTime, uSunPos: shared.uSunPos, uSunCol: shared.uSunCol, uMoonPos: shared.uMoonPos, uMoonCol: shared.uMoonCol });
    this.mComp = M(COMP_FRAG, { ...cam, ...U({ tColor: this.rtScene.texture, tAO: this.rtAO2.texture, tVol: this.rtVol.texture, uVolRes: new THREE.Vector2(this.volW, this.volH), uAO: 0.8 }) });
    this.mPre = M(DOFPRE_FRAG, { ...cam, ...U({ tColor: this.rtA.texture, uFullPx: new THREE.Vector2(1 / W, 1 / H), uFocus: 10, uCocK: 0, uMaxCoc: 0.016 * H }) });
    this.mTile = M(TILE_FRAG, U({ tPre: this.rtPre.texture, uPx: new THREE.Vector2(1 / hw, 1 / hh) }));
    this.mDilate = M(DILATE_FRAG, U({ tTile: null, uPx: new THREE.Vector2(1 / this.tw, 1 / this.th) }));
    this.mGather = M(GATHER_FRAG, U({ tPre: this.rtPre.texture, tTile: this.rtTile.texture, uPx: new THREE.Vector2(1 / hw, 1 / hh), uSeed: 0 }));
    this.mDofComp = M(DOFCOMP_FRAG, U({ tColor: this.rtA.texture, tBG: this.rtGather.textures[0], tNear: this.rtGather.textures[1], uPx: new THREE.Vector2(1 / hw, 1 / hh) }));
    this.mMB = M(MB_FRAG, { ...cam, ...U({ tColor: this.rtB.texture, uPrevVP: new THREE.Matrix4(), uRes: new THREE.Vector2(W, H), uShutter: 1 }) });
    this.mBright = M(BRIGHT_FRAG, U({ tColor: null, uPx: new THREE.Vector2(1 / W, 1 / H) }));
    this.mDown = M(DOWN_FRAG, U({ tColor: null, uPx: new THREE.Vector2() })); this.mUp = M(UP_FRAG, U({ tColor: null, tAdd: null, uPx: new THREE.Vector2(), uMix: 1 }));
    this.mCopy = M(COPY_FRAG, U({ tColor: null, uK: 1 })); this.mAdd = M(COPY_FRAG, U({ tColor: null, uK: 1 }), { blending: THREE.AdditiveBlending, transparent: true });
    this.mFinal = M(FINAL_FRAG, U({ tColor: null, tBloom: this.bloom[0].u.texture, uExposure: 1, uBloom: 0.08, uSat: 1, uContrast: 1, uWarm: 0, uVignette: 0.3, uSeed: 0, uAspect: W / H }));
    this.pv = new THREE.Matrix4(); this.times = {}; this.debug = null;
  }
  pass(mat, target) { this.quad.material = mat; this.r.setRenderTarget(target); this.r.render(this.qscene, this.qcam); }
  // one sub-frame: everything up to (and including) camera motion blur, accumulated with weight k
  renderSub(scene, camera, prevCam, ctx, k = 1, first = true) {
    const r = this.r, t = ctx.t, L = lookAt(t), cu = this.camU, c = ctx.cam;
    r.shadowMap.autoUpdate = false; r.shadowMap.needsUpdate = true;
    if (ctx.world) ctx.world.preRender(scene, camera);
    r.setRenderTarget(this.rtScene); r.clear(); r.render(scene, camera);
    cu.uInvProj.value.copy(camera.projectionMatrixInverse); cu.uCamWorld.value.copy(camera.matrixWorld); cu.uNear.value = camera.near; cu.uFar.value = camera.far; cu.uSeed.value = (ctx.seed || 0) % 64;
    const fpx = this.H / (2 * Math.tan(camera.fov * Math.PI / 360));
    this.mAO.uniforms.uFpx.value = fpx / 2; this.pass(this.mAO, this.rtAO); this.pass(this.mAOBlur, this.rtAO2);
    const v = this.mVol.uniforms; v.tNoise.value = shared.uNoiseT.value; v.uCamPos.value.copy(camera.position); v.uCover.value = ctx.noClouds ? 0 : L.cover; v.uFog.value = L.fog; v.uAir.value = L.air;
    if (ctx.bodies) { v.uKeyDir.value.copy(ctx.bodies.key.position).normalize(); v.uKeyCol.value.copy(ctx.bodies.key.color).multiplyScalar(ctx.bodies.key.intensity); }
    this.pass(this.mVol, this.rtVol);
    this.mComp.uniforms.uAO.value = L.ao; this.pass(this.mComp, this.rtA);
    // depth of field
    const p = this.mPre.uniforms; p.uFocus.value = c.focus; p.uCocK.value = c.aperture * 0.0085 * fpx * 0.5 * (ctx.dofScale ?? 1); this.pass(this.mPre, this.rtPre);
    this.pass(this.mTile, this.rtTile2); this.mDilate.uniforms.tTile.value = this.rtTile2.texture; this.pass(this.mDilate, this.rtTile); this.mDilate.uniforms.tTile.value = this.rtTile.texture; this.pass(this.mDilate, this.rtTile2);
    this.mDilate.uniforms.tTile.value = this.rtTile2.texture; this.pass(this.mDilate, this.rtTile);
    this.mGather.uniforms.uSeed.value = cu.uSeed.value; this.pass(this.mGather, this.rtGather); this.pass(this.mDofComp, this.rtB);
    // motion blur by camera reprojection
    this.pv.multiplyMatrices(prevCam.projectionMatrix, prevCam.matrixWorldInverse); this.mMB.uniforms.uPrevVP.value.copy(this.pv); this.mMB.uniforms.uShutter.value = ctx.shutter ?? 1;
    if (k >= 0.999) { this.pass(this.mMB, this.rtA); this.hdr = this.rtA; }
    else { this.pass(this.mMB, this.rtA); r.autoClear = false; if (first) { r.setRenderTarget(this.rtAcc); r.setClearColor(0x000000, 1); r.clear(); }
      this.mAdd.uniforms.tColor.value = this.rtA.texture; this.mAdd.uniforms.uK.value = k; this.pass(this.mAdd, this.rtAcc); r.autoClear = true; this.hdr = this.rtAcc; }
    this.look = L;
  }
  finish(ctx) {
    const L = this.look, B = this.bloom, src = this.hdr;
    this.mBright.uniforms.tColor.value = src.texture; this.pass(this.mBright, B[0].d);
    for (let i = 1; i < B.length; i++) { this.mDown.uniforms.tColor.value = B[i - 1].d.texture; this.mDown.uniforms.uPx.value.set(1 / B[i - 1].w, 1 / B[i - 1].h); this.pass(this.mDown, B[i].d); }
    this.mCopy.uniforms.tColor.value = B[B.length - 1].d.texture; this.mCopy.uniforms.uK.value = 1; this.pass(this.mCopy, B[B.length - 1].u);
    for (let i = B.length - 2; i >= 0; i--) { const u = this.mUp.uniforms; u.tColor.value = B[i + 1].u.texture; u.tAdd.value = B[i].d.texture; u.uPx.value.set(1 / B[i + 1].w, 1 / B[i + 1].h); u.uMix.value = 1.15; this.pass(this.mUp, B[i].u); }
    const f = this.mFinal.uniforms; f.tColor.value = src.texture; f.uExposure.value = L.exposure * (ctx.exposureMul ?? 1); f.uBloom.value = L.bloom; f.uSat.value = L.sat; f.uContrast.value = L.contrast; f.uWarm.value = L.warm; f.uVignette.value = L.vignette; f.uSeed.value = (ctx.seed || 0) % 251;
    if (this.debug === 'ao') { this.mCopy.uniforms.tColor.value = this.rtAO2.texture; this.pass(this.mCopy, null); return; }
    this.pass(this.mFinal, null);
  }
}
