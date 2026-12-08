// Bronze and jade-landscape surface model, built on three's physical material (PBR, IBL, shadows)
// with procedural engraving, gold inlay, patina and terrain displacement injected into the shader.
import * as THREE from 'three';
import { EXTENT, WATER_Y } from './terrain.js';

export const shared = {
  uAtlas: { value: null }, uPat: { value: null }, uNoiseT: { value: null },
  uTerA: { value: null }, uTerC: { value: null }, uTerX: { value: null },
  uTime: { value: 0 }, uExtent: { value: EXTENT },
  uSunPos: { value: new THREE.Vector3() }, uSunCol: { value: new THREE.Color() },
  uMoonPos: { value: new THREE.Vector3() }, uMoonCol: { value: new THREE.Color() },
  uPix: { value: 1 },
};

const VERT_PARS = /* glsl */`
varying vec3 vObjP; varying vec3 vObjN; varying vec3 vWPos;
#ifdef PLATE
attribute float aDisp; attribute float aFace;
uniform sampler2D uTerA; uniform sampler2D uTerX; uniform float uTime; uniform float uExtent;
varying float vFace; varying vec2 vTuv; varying vec3 vNx; varying vec3 vNy; varying vec3 vNz;
#endif
`;
const VERT_DISPLACE = /* glsl */`
#ifdef PLATE
{
  vec2 tuv = position.xz / (2.0 * uExtent) + 0.5;
  if (aDisp > 0.5) {
    vec4 ta = textureLod(uTerA, tuv, 0.0); float du = textureLod(uTerX, tuv, 0.0).r * 2.0;
    float g = clamp((uTime - ta.a) / max(du, 0.05), 0.0, 1.0); g = g * g * g * (g * (g * 6.0 - 15.0) + 10.0);
    transformed.y += ta.r * g;
  }
}
#endif
`;
const VERT_MAIN = /* glsl */`
vObjP = position; vObjN = normal;
${VERT_DISPLACE}
#ifdef PLATE
  vTuv = position.xz / (2.0 * uExtent) + 0.5; vFace = aFace;
  vNx = normalMatrix * vec3(1.0, 0.0, 0.0); vNy = normalMatrix * vec3(0.0, 1.0, 0.0); vNz = normalMatrix * vec3(0.0, 0.0, 1.0);
#endif
#ifdef USE_INSTANCING
  vWPos = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;
#else
  vWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
#endif
`;

const FRAG_PARS = /* glsl */`
uniform sampler2D uAtlas; uniform sampler2D uPat; uniform sampler2D uNoiseT;
uniform vec4 uRing;   // rIn, rOut, yMin, yMax in object space
uniform vec4 uRowA;   // glyph row (or -2 = fret band, -1 = none), repeats, v0, v1
uniform vec4 uRowB;
uniform vec4 uTicks;  // count, v0, v1, -
uniform vec4 uEdge;   // fret cells across side faces, underside mode (1 = star chart + ribs), -, -
uniform vec4 uStyle;  // patina, gild, tarnish, relief depth
uniform vec3 uSunPos; uniform vec3 uSunCol; uniform vec3 uMoonPos; uniform vec3 uMoonCol;
varying vec3 vObjP; varying vec3 vObjN; varying vec3 vWPos;
#ifdef PLATE
uniform sampler2D uTerA; uniform sampler2D uTerC; uniform sampler2D uTerX; uniform float uTime;
varying float vFace; varying vec2 vTuv; varying vec3 vNx; varying vec3 vNy; varying vec3 vNz;
#endif

float gBand(vec4 row, float ang, float v, float r, float fp, out float relief) {
  relief = 0.0; if (row.x < -1.5 + 0.0 && row.x > -2.5) {
    float vv = (v - row.z) / (row.w - row.z); if (vv <= 0.0 || vv >= 1.0) return 0.0;
    float bw = (row.w - row.z) * (uRing.y - uRing.x); float k = max(1.0, row.y); float cells = floor(6.2831853 * r / bw * k + 0.5);
    float lod = log2(max(fp / (bw / k) * 128.0, 1.0));
    relief = textureLod(uPat, vec2(ang * cells * 0.25, vv * k * 0.25), lod).r; return 0.0;
  }
  if (row.x < -0.5) return 0.0;
  float vv = (v - row.z) / (row.w - row.z); if (vv <= 0.0 || vv >= 1.0) return 0.0;
  float texel = (row.w - row.z) * (uRing.y - uRing.x) / 128.0; float lod = log2(max(fp / texel, 1.0));
  return textureLod(uAtlas, vec2(ang * row.y, (row.x + mix(0.96, 0.04, vv)) / 8.0), lod).r;
}
float gLine(float v, float c, float w, float dv) { return 1.0 - smoothstep(w, w + dv * 1.5, abs(v - c)); }

// returns (relief 0..1, gold inlay mask, groove)
vec3 bronzePattern(vec3 p, vec3 n, float fp) {
  float ang = atan(p.z, p.x) * 0.15915494 + 0.5; float r = max(length(p.xz), 1e-3);
  float relief = 0.0, inlay = 0.0, groove = 0.0;
  if (abs(n.y) > 0.6) {
    float v = (r - uRing.x) / (uRing.y - uRing.x); float dv = fp / (uRing.y - uRing.x); float du = fp / (6.2831853 * r);
    if (n.y > 0.0 || uEdge.y < 0.5) {
      float a2 = n.y > 0.0 ? ang : 1.0 - ang;
      float fadeL = 1.0 - smoothstep(0.012, 0.05, dv);
      groove = max(max(gLine(v, 0.045, 0.006, dv), gLine(v, 0.955, 0.006, dv)), max(gLine(v, uTicks.z + 0.02, 0.004, dv), gLine(v, uRowA.w + 0.018, 0.004, dv))) * fadeL;
      if (uTicks.x > 0.5) {
        float N = uTicks.x; float c = abs(fract(a2 * N + 0.5) - 0.5); float idx = floor(a2 * N + 0.5);
        float len = mod(idx, 10.0) < 0.5 ? 1.0 : (mod(idx, 5.0) < 0.5 ? 0.72 : 0.45);
        float aa = du * N; float m = 1.0 - smoothstep(0.1 - aa, 0.1 + aa, c);
        float vv = (v - uTicks.y) / (uTicks.z - uTicks.y); float inb = step(0.0, vv) * step(vv, 1.0);
        m *= step(vv, len) * inb; m = mix(m, 0.16 * inb * step(vv, 0.6), smoothstep(0.12, 0.3, aa));
        inlay = max(inlay, m);
      }
      float rl; inlay = max(inlay, gBand(uRowA, a2, v, r, fp, rl)); relief = max(relief, rl);
      inlay = max(inlay, gBand(uRowB, a2, v, r, fp, rl)); relief = max(relief, rl);
    } else {
      // underside: star chart between radial ribs and concentric stiffeners
      float cells = floor(6.2831853 * r / 0.9 + 0.5); float lod = log2(max(fp / 0.9 * 512.0, 1.0));
      inlay = textureLod(uPat, vec2(ang * cells, v * (uRing.y - uRing.x) / 0.9), lod).g * 0.9;
      float ribs = 1.0 - smoothstep(0.035, 0.035 + du * 24.0 * 1.5 + 0.01, abs(fract(ang * 24.0) - 0.5));
      relief = max(ribs, max(gLine(v, 0.08, 0.05, dv), gLine(v, 0.92, 0.05, dv))); inlay *= 1.0 - relief;
    }
  } else {
    float v = (p.y - uRing.z) / (uRing.w - uRing.z); float th = uRing.w - uRing.z; float dv = fp / th;
    if (uEdge.x > 0.5) {
      float cells = floor(6.2831853 * r / th * uEdge.x + 0.5); float vv = (v - 0.16) / 0.68;
      float lod = log2(max(fp / (th * 0.68) * 128.0, 1.0));
      if (vv > 0.0 && vv < 1.0) relief = textureLod(uPat, vec2(ang * cells * 0.25, vv * 0.25), lod).r;
      groove = max(gLine(v, 0.1, 0.02, dv), gLine(v, 0.9, 0.02, dv)) * (1.0 - smoothstep(0.03, 0.12, dv));
    }
  }
  return vec3(relief, inlay, groove);
}
float bronzeHeight(vec3 pat) { return (pat.x * 1.0 - pat.y * 0.35 - pat.z * 0.8); }
vec3 gPerturb(vec3 P, vec3 N, float h0, float hx, float hy, float fd) {
  vec3 dPdx = dFdx(P), dPdy = dFdy(P); vec3 R1 = cross(dPdy, N), R2 = cross(N, dPdx); float det = dot(dPdx, R1) * fd;
  vec3 grad = sign(det) * ((hx - h0) * R1 + (hy - h0) * R2); return normalize(abs(det) * N - grad);
}
`;

const FRAG_SURFACE = /* glsl */`
{
  vec3 on = normalize(vObjN); float fp = max(length(dFdx(vObjP)), length(dFdy(vObjP)));
  vec3 pat0 = bronzePattern(vObjP, on, fp);
  vec4 nA = texture2D(uNoiseT, vObjP.xz * 0.11 + vObjP.yy * vec2(0.13, 0.07));
  vec4 nB = texture2D(uNoiseT, vObjP.xz * 1.9 + vObjP.yy * vec2(1.3, 0.9) + 0.37);
  float tarn = smoothstep(0.2, 0.85, nA.r * 0.7 + nB.a * 0.3) * uStyle.z;
  vec3 bz = mix(vec3(0.66, 0.40, 0.17), vec3(0.34, 0.185, 0.085), tarn);
  bz = mix(bz, vec3(0.95, 0.70, 0.33), uStyle.y);
  float rough = mix(0.30, 0.50, tarn) + (nB.g - 0.5) * 0.2 + (nB.a - 0.5) * 0.1;
  // cast relief: raised fret polished, ground between collects dark oxide
  float hasRelief = step(0.001, pat0.x) + pat0.z;
  bz *= mix(1.0, mix(0.5, 1.12, pat0.x), clamp(hasRelief, 0.0, 1.0) * 0.8 * (1.0 - uStyle.y * 0.6));
  rough += pat0.x * -0.06 + pat0.z * 0.2;
  // verdigris gathers in recesses and broad stains
  float pm = smoothstep(0.60, 0.86, nA.b * 0.62 + nB.r * 0.3 + pat0.z * 0.34 + uStyle.x * 0.22) * 0.85;
  // gold inlay (错金) for scales and inscriptions
  float gi = smoothstep(0.25, 0.6, pat0.y);
  vec3 col = mix(bz, vec3(1.0, 0.74, 0.34), gi * 0.94); rough = mix(rough, 0.27 + (nB.g - 0.5) * 0.1, gi);
  col = mix(col, vec3(0.105, 0.27, 0.205) * (0.7 + 0.6 * nB.b), pm * 0.9); rough = mix(rough, 0.86, pm);
  float metal = 1.0 - pm * 0.92;
  diffuseColor.rgb = col; roughnessFactor = clamp(rough, 0.12, 1.0); metalnessFactor = metal;
#ifdef PLATE
  gLand = 0.0; gThin = 0.0;
  if (vFace < 0.5) {
    vec4 tA = texture2D(uTerA, vTuv); vec4 tX = texture2D(uTerX, vTuv); vec4 tC = texture2D(uTerC, vTuv);
    float g = clamp((uTime - tA.a) / max(tX.r * 2.0, 0.05), 0.0, 1.0); g = g * g * g * (g * (g * 6.0 - 15.0) + 10.0);
    vec4 mn = texture2D(uNoiseT, vWPos.xz * 1.3); vec4 mf = texture2D(uNoiseT, vWPos.xz * 7.1 + 0.21);
    float land = smoothstep(0.0, 0.3, g - 0.3 * mn.r) * (1.0 - tX.a);
    float hgt = tA.r * g; float wet = (1.0 - smoothstep(${(WATER_Y - 0.004).toFixed(4)}, ${(WATER_Y + 0.03).toFixed(4)}, hgt)) * step(0.2, g);
    float slope = length(tA.gb) * g;
    // carved strata show on steep faces
    float strata = smoothstep(0.3, 0.5, abs(fract(hgt * 9.0 + mn.b * 3.2 + mf.b * 0.5) - 0.5)) * smoothstep(0.8, 2.2, slope) * (0.4 + 0.6 * mn.r);
    vec3 lc = tC.rgb * (0.80 + 0.3 * mn.g + 0.2 * (mf.g - 0.5)) * mix(1.0, 0.78, strata) * mix(1.0, 0.5, wet);
    float lr = mix(0.62, 0.42, tX.g) + (mn.b - 0.5) * 0.16 + (mf.r - 0.5) * 0.12; lr = mix(lr, 0.16, wet);
    float gold = tC.a * smoothstep(0.5, 1.0, g);
    lc = mix(lc, vec3(0.92, 0.66, 0.26), gold); lr = mix(lr, 0.38, gold);
    diffuseColor.rgb = mix(diffuseColor.rgb, lc, land); roughnessFactor = mix(roughnessFactor, lr, land); metalnessFactor = mix(metalnessFactor, gold * 0.55, land);
    gLand = land; gThin = tX.g; gGrad = vec3(tA.g * g, tA.b * g, g);
  }
#endif
  gPat = pat0; gFp = fp;
}
`;
const FRAG_NORMAL = /* glsl */`
{
  vec3 on = normalize(vObjN);
#ifdef PLATE
  if (vFace < 0.5) {
    // landscape normal from the baked gradient plus two octaves of fine grain
    vec2 e = vec2(0.012, 0.0);
    float m0 = texture2D(uNoiseT, vWPos.xz * 2.3).a, mx = texture2D(uNoiseT, vWPos.xz * 2.3 + e.xy).a, mz = texture2D(uNoiseT, vWPos.xz * 2.3 + e.yx).a;
    vec2 e2 = vec2(0.004, 0.0); float f0 = texture2D(uNoiseT, vWPos.xz * 9.0).g, fx = texture2D(uNoiseT, vWPos.xz * 9.0 + e2.xy).g, fz = texture2D(uNoiseT, vWPos.xz * 9.0 + e2.yx).g;
    vec2 micro = (vec2(mx - m0, mz - m0) * 3.4 + vec2(fx - f0, fz - f0) * 2.6) * gLand * smoothstep(0.0, 0.6, length(gGrad.xy) + 0.2);
    vec3 nl = normalize(vec3(-gGrad.x - micro.x, 1.0, -gGrad.y - micro.y));
    normal = normalize(vNx * nl.x + vNy * nl.y + vNz * nl.z) * faceDirection;
  }
  float bumpAmt = 1.0 - gLand;
#else
  float bumpAmt = 1.0;
#endif
  if (bumpAmt > 0.01 && gFp < 0.06) {
    vec3 px = vObjP + dFdx(vObjP), py = vObjP + dFdy(vObjP);
    float h0 = bronzeHeight(gPat), hx = bronzeHeight(bronzePattern(px, on, gFp)), hy = bronzeHeight(bronzePattern(py, on, gFp));
    float fade = bumpAmt * (1.0 - smoothstep(0.02, 0.06, gFp));
    normal = gPerturb(-vViewPosition, normal, h0 * uStyle.w * fade, hx * uStyle.w * fade, hy * uStyle.w * fade, faceDirection);
  }
}
`;
const FRAG_SSS = /* glsl */`
#ifdef PLATE
if (gLand > 0.0) {
  // jade: light wraps around and bleeds through thin ridges
  vec3 Nw = normalize(inverseTransformDirection(normal, viewMatrix)); vec3 Vw = normalize(cameraPosition - vWPos);
  vec3 Ls = uSunPos - vWPos; float ds = length(Ls); Ls /= ds; float att = 1.0 / pow(max(ds, 0.6), 1.2);
  float wrap = max(0.0, (dot(Nw, Ls) + 0.55) / 1.55) - max(0.0, dot(Nw, Ls)) * 0.6;
  float back = pow(clamp(dot(Vw, -normalize(Ls + Nw * 0.45)), 0.0, 1.0), 4.0);
  vec3 tint = diffuseColor.rgb * (1.0 - metalnessFactor) * 1.25 + vec3(0.006, 0.02, 0.014);
  vec3 sss = uSunCol * att * tint * (wrap * 0.30 + back * (0.3 + 1.6 * gThin));
  vec3 Lm = uMoonPos - vWPos; float dm = length(Lm); Lm /= dm;
  sss += uMoonCol / pow(max(dm, 0.6), 1.2) * tint * max(0.0, (dot(Nw, Lm) + 0.5) / 1.5) * 0.12;
  reflectedLight.directDiffuse += sss * gLand * 0.3183;
}
#endif
`;

function inject(mat, defines) {
  mat.defines = Object.assign(mat.defines || {}, defines);
  mat.onBeforeCompile = (sh) => {
    for (const k in mat.userData.uniforms) sh.uniforms[k] = mat.userData.uniforms[k];
    for (const k in shared) sh.uniforms[k] = shared[k];
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + VERT_PARS).replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERT_MAIN);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\n' + FRAG_PARS + '\nvec3 gPat; float gFp; float gLand; float gThin; vec3 gGrad;\n')
      .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\n' + FRAG_SURFACE)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + FRAG_NORMAL)
      .replace('#include <clearcoat_normal_fragment_begin>', '#include <clearcoat_normal_fragment_begin>\n#ifdef USE_CLEARCOAT\nclearcoatNormal = normal;\n#endif\n')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n#ifdef PLATE\n#ifdef USE_CLEARCOAT\nmaterial.clearcoat *= gLand;\n#endif\n#endif\n')
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + FRAG_SSS);
  };
  mat.customProgramCacheKey = () => 'bronze' + JSON.stringify(defines);
  return mat;
}

// ring: {rIn, rOut, yMin, yMax}; rows: [row, repeats, v0, v1]
export function bronze({ ring = [0, 1, 0, 1], rowA = [-1, 1, 0, 0], rowB = [-1, 1, 0, 0], ticks = [0, 0, 0, 0], edge = [1, 0, 0, 0], patina = 0.55, gild = 0, tarnish = 1, relief = 0.012, plate = false, envMapIntensity = 1 } = {}) {
  const m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, metalness: 1, roughness: 0.45, envMapIntensity, clearcoat: plate ? 0.3 : 0, clearcoatRoughness: 0.3 });
  m.userData.uniforms = {
    uRing: { value: new THREE.Vector4(...ring) }, uRowA: { value: new THREE.Vector4(...rowA) }, uRowB: { value: new THREE.Vector4(...rowB) },
    uTicks: { value: new THREE.Vector4(...ticks) }, uEdge: { value: new THREE.Vector4(...edge) }, uStyle: { value: new THREE.Vector4(patina, gild, tarnish, relief) },
  };
  return inject(m, plate ? { PLATE: 1 } : {});
}

// depth / distance materials that follow the terrain displacement (for shadow maps)
export function plateShadowMaterials() {
  const patch = (m) => { m.onBeforeCompile = (sh) => { for (const k of ['uTerA', 'uTerX', 'uTime', 'uExtent']) sh.uniforms[k] = shared[k];
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n#define PLATE 1\nattribute float aDisp; uniform sampler2D uTerA; uniform sampler2D uTerX; uniform float uTime; uniform float uExtent;\n')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERT_DISPLACE); }; m.customProgramCacheKey = () => 'plateShadow'; return m; };
  return { depth: patch(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking })), distance: patch(new THREE.MeshDistanceMaterial()) };
}
