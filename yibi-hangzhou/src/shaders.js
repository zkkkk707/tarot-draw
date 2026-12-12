// 公共 GLSL：噪声、宣纸、水墨化、上色前沿 + 对 three.js 标准材质的注入补丁
import * as THREE from 'three';

export const U = {           // 全局共享 uniform（每帧由 scene.js 更新）
  uTime: { value: 0 },
  uColorFront: { value: 60 },
  uEdgeInk: { value: 0 },
  uInkGlobal: { value: 0 },  // 额外的整体水墨感（终幕用）
};
export const G0 = 0.4;      // 宣纸地面基准高度
export const EMH = 95.0;    // 山体“出纸”深度

export const GLSL_COMMON = /* glsl */`
uniform float uTime; uniform float uColorFront; uniform float uEdgeInk; uniform float uInkGlobal;
#define G0 ${G0.toFixed(3)}
#define EMH ${EMH.toFixed(3)}
float h21(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
float vnoise(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.-2.*f);
  return mix(mix(h21(i),h21(i+vec2(1,0)),u.x), mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x), u.y); }
float fbm(vec2 p){ float s=0., a=.5; for(int i=0;i<5;i++){ s+=a*vnoise(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5;} return s; }
float fbm3(vec2 p){ float s=0., a=.5; for(int i=0;i<3;i++){ s+=a*vnoise(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5;} return s; }
vec3 toLin(vec3 c){ return pow(c, vec3(2.2)); }
vec3 paperCol(vec2 xz, float scale){
  vec3 base = toLin(vec3(0.935,0.905,0.835));
  float fib = vnoise(xz*vec2(38.,9.)/scale)*.5 + vnoise(xz*vec2(7.,41.)/scale)*.5;
  float bl = fbm3(xz*0.9/scale);
  return base * (0.95 + 0.04*fib + 0.035*bl);
}
const vec3 INKC = vec3(0.012,0.012,0.016);
float edgeMask(vec3 wp){
  vec2 c = vec2(wp.x/250., (wp.z + 790.)/800.);
  float d = length(max(abs(c) - vec2(0.62,0.9), 0.)) * 3.6;
  d += (fbm3(wp.xz*0.006)-0.5)*0.9;
  return smoothstep(0.05, 0.75, d);
}
float colorAmt(vec3 wp){
  float c = smoothstep(uColorFront - 45., uColorFront + 45., wp.z + (fbm3(wp.xz*0.02)-0.5)*40.);
  c *= 1. - uEdgeInk * edgeMask(wp);
  return clamp(c * (1. - uInkGlobal), 0., 1.);
}
// 水墨渲染：用真实光照的亮度决定墨色浓淡（阴影→浓墨），轮廓处加重
vec3 inkStyle(vec3 lit, vec3 alb, float rim, vec3 wp, float paperScale){
  float lum = dot(lit, vec3(0.3,0.59,0.11)); float la = max(dot(alb, vec3(0.3,0.59,0.11)), 0.02);
  float shade = lum / la;
  float tone = clamp(1.0 - shade/1.15, 0., 1.)*0.8 + clamp(0.45 - la, 0., 1.)*0.9;
  tone = pow(clamp(tone,0.,1.), 1.35)*0.92;
  float brush = fbm3(wp.xz*0.35 + wp.y*0.2);
  tone = clamp(tone*(0.8+0.45*brush) + pow(rim, 3.0)*0.55, 0., 0.97);
  return mix(paperCol(wp.xz, paperScale), INKC, tone);
}
`;

function smootherstepGLSL() {
  return `float sstep5(float x){ x=clamp(x,0.,1.); return x*x*x*(x*(x*6.-15.)+10.); }`;
}

/**
 * 给 MeshStandardMaterial 注入：生长（地形出纸 / 树木随地形 / 建筑自下而上揭示）+ 水墨化
 * mode: 'terrain' | 'tree' | 'reveal' | 'static'
 * opts.frag: 额外片元代码（在水墨化前执行，可修改 diffuseColor 等）
 */
export function patch(mat, mode, opts = {}) {
  const defs = { terrain: 'YB_TERRAIN', tree: 'YB_TREE', reveal: 'YB_REVEAL', static: 'YB_STATIC' }[mode];
  const dur = (opts.dur ?? 1.3).toFixed(3);
  const vtxHead = `
#define ${defs}
${GLSL_COMMON}
${smootherstepGLSL()}
varying vec3 vWP; varying float vLocalY; varying float vFront; varying float vHgt; varying float vType; varying vec3 vNW; varying float vRise;
#if defined(YB_TERRAIN) || defined(YB_TREE)
attribute float aBirth;
#endif
#ifdef YB_TERRAIN
attribute float aType;
#endif
#ifdef YB_REVEAL
attribute vec3 aGrow; // birth, dur, span
#endif
`;
  const begin = `
vec3 transformed = vec3(position);
float ybOff = 0.0; vRise = 1.0; vLocalY = 0.0; vFront = 2.0; vHgt = position.y; vType = 0.0;
#ifdef YB_TERRAIN
{ float e = sstep5((uTime - aBirth)/${dur}); float H = position.y;
  transformed.y = H > G0 ? max(G0, H - (1.0-e)*((H-G0)*1.1 + 2.0)) : G0 + (H-G0)*e; vType = aType; vFront = aBirth;
  vRise = H > G0 + 0.05 ? clamp((transformed.y - G0)/(H - G0), 0., 1.) : e; }
#endif
#ifdef YB_TREE
{ vec3 ib = (instanceMatrix * vec4(0.,0.,0.,1.)).xyz; float e = sstep5((uTime - aBirth)/${dur}); float H = ib.y;
  float gy = H > G0 ? max(G0, H - (1.0-e)*((H-G0)*1.1 + 2.0)) : G0 + (H-G0)*e;
  float tg = smoothstep(0.55, 1.0, e); transformed *= max(tg, 0.0005); ybOff = gy - H; vHgt = H; }
#endif
#ifdef YB_REVEAL
{ vLocalY = position.y / aGrow.z; float k = clamp((uTime - aGrow.x)/aGrow.y, 0., 1.);
  vFront = k <= 0. ? -1. : sstep5(k)*1.04 - 0.02; }
#endif
`;
  const beginNormal = `
vec3 objectNormal = vec3(normal);
#ifdef USE_TANGENT
vec3 objectTangent = vec3( tangent.xyz );
#endif
#ifdef YB_TERRAIN
{ float e = sstep5((uTime - aBirth)/${dur}); float H = position.y;
  float yy = H > G0 ? max(G0, H - (1.0-e)*((H-G0)*1.1 + 2.0)) : G0 + (H-G0)*e;
  if (H > G0 && yy <= G0 + 0.001) objectNormal = vec3(0.,1.,0.);
  else objectNormal = normalize(mix(vec3(0.,1.,0.), normal, H > G0 ? clamp((yy-G0)/(H-G0),0.,1.) : e)); }
#endif
`;
  const project = `
vec4 wpos4 = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
wpos4 = instanceMatrix * wpos4;
#endif
wpos4 = modelMatrix * wpos4;
wpos4.y += ybOff;
vWP = wpos4.xyz;
#ifdef USE_INSTANCING
vNW = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * objectNormal);
#else
vNW = normalize(mat3(modelMatrix) * objectNormal);
#endif
vec4 mvPosition = viewMatrix * wpos4;
gl_Position = projectionMatrix * mvPosition;
`;
  const fragHead = `
#define ${defs}
${GLSL_COMMON}
varying vec3 vWP; varying float vLocalY; varying float vFront; varying float vHgt; varying float vType; varying vec3 vNW; varying float vRise;
uniform float uForceColor; uniform float uPaperScale; uniform float uInkBoost;
${opts.fragHead || ''}
`;
  const revealDiscard = `
#ifdef YB_REVEAL
if (vLocalY > vFront) discard;
#endif
`;
  const fragInk = `
{
#ifdef YB_REVEAL
  float band = 1.0 - smoothstep(0.0, 0.035, vFront - vLocalY);
#else
  float band = 0.0;
#endif
  vec3 realC = outgoingLight;
  float rim = 1.0 - abs(dot(normal, normalize(vViewPosition)));
  vec3 inkC = inkStyle(realC*uInkBoost, diffuseColor.rgb, rim, vWP, uPaperScale);
  ${opts.inkFrag || ''}
  float cA = max(colorAmt(vWP), uForceColor);
  outgoingLight = mix(inkC, realC, cA);
  outgoingLight = mix(outgoingLight, INKC, band*0.92);
}
#include <opaque_fragment>`;

  mat.userData.ybUniforms = { uForceColor: { value: opts.forceColor ?? 0 }, uPaperScale: { value: opts.paperScale ?? 1 }, uInkBoost: { value: opts.inkBoost ?? 1 }, ...(opts.uniforms || {}) };
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, mat.userData.ybUniforms);
    sh.vertexShader = vtxHead + sh.vertexShader
      .replace('#include <begin_vertex>', begin)
      .replace('#include <beginnormal_vertex>', beginNormal)
      .replace('#include <project_vertex>', project)
      .replace('#include <worldpos_vertex>', 'vec4 worldPosition = wpos4;');
    sh.fragmentShader = fragHead + sh.fragmentShader
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n' + revealDiscard)
      .replace('#include <color_fragment>', '#include <color_fragment>\n' + (opts.colorFrag || ''))
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + (opts.roughFrag || ''))
      .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\n' + (opts.metalFrag || ''))
      .replace('#include <opaque_fragment>', fragInk);
  };
  mat.customProgramCacheKey = () => mode + (opts.key || '') + (opts.colorFrag || '').length + (opts.inkFrag || '').length + (opts.metalFrag || '').length;

  // 阴影深度材质需同样的顶点位移/揭示
  const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
  depth.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, mat.userData.ybUniforms);
    sh.vertexShader = vtxHead + sh.vertexShader
      .replace('#include <begin_vertex>', begin)
      .replace('#include <beginnormal_vertex>', '')
      .replace('#include <project_vertex>', `vec3 objectNormal = vec3(0.,1.,0.);\n` + project);
    sh.fragmentShader = `#define ${defs}\nvarying float vLocalY; varying float vFront;\n` + sh.fragmentShader
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n' + revealDiscard);
  };
  depth.customProgramCacheKey = () => 'd' + mode + (opts.key || '');
  mat.userData.depth = depth;
  return mat;
}

export function applyDepth(mesh) {
  if (mesh.material.userData.depth) mesh.customDepthMaterial = mesh.material.userData.depth;
  mesh.castShadow = true; mesh.receiveShadow = true;
  return mesh;
}
