// 《一笔杭州》主场景（three.js，确定性逐帧渲染）
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { U, G0, patch, applyDepth, GLSL_COMMON } from './shaders.js';
import { FPS, M, GROW, COLOR_FRONT, EDGE_INK, keyLerp, DURATION } from './timeline.js';
import { sampleCamera, cameraAtZ } from './rig.js';
import * as W from './world.js';

const SUN = new THREE.Vector3(-0.55, 0.62, 0.48).normalize();
const sc = (r, g, b) => new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);

export function createWorld(renderer) {
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0xffffff, 0.003);
  const R = W.rng(20261213);
  const T = buildTerrain();
  const sampleH = makeSampler(T);

  // ------------------------------------------------------------------ 天空 & 光照
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { uSkyC: { value: 0 }, uFogColor: { value: new THREE.Color() } },
    vertexShader: `varying vec3 vD; void main(){ vD = normalize(position); vec4 p = modelViewMatrix*vec4(position,1.); gl_Position = projectionMatrix*p; gl_Position.z = gl_Position.w*0.99999; }`,
    fragmentShader: `uniform float uSkyC; uniform vec3 uFogColor; varying vec3 vD;
      void main(){ float h = clamp(vD.y, -0.1, 1.);
        vec3 zen = pow(vec3(0.50,0.66,0.84), vec3(2.2));
        vec3 c = mix(uFogColor, mix(uFogColor, zen, smoothstep(0.02, 0.55, h)), uSkyC);
        gl_FragColor = vec4(c, 1.); }`,
  });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(9000, 32, 16), skyMat); sky.renderOrder = -10; sky.frustumCulled = false;
  scene.add(sky);

  const hemi = new THREE.HemisphereLight(sc(0.78, 0.85, 0.97), sc(0.50, 0.46, 0.38), 1.25); scene.add(hemi);
  const sun = new THREE.DirectionalLight(sc(1.0, 0.93, 0.80), 2.6);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.05;
  scene.add(sun, sun.target);

  // 环境贴图（玻璃幕墙、水面反射用）
  {
    const envScene = new THREE.Scene();
    const m = new THREE.ShaderMaterial({ side: THREE.BackSide, vertexShader: `varying vec3 vD; void main(){ vD=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec3 vD; void main(){ float h=vD.y; vec3 hor=vec3(0.80,0.80,0.76), zen=vec3(0.22,0.38,0.62), gnd=vec3(0.18,0.20,0.18);
        vec3 c = h>0. ? mix(hor, zen, pow(h,0.6)) : mix(hor, gnd, pow(-h,0.4)); c += vec3(1.,0.9,0.7)*pow(max(dot(vD, normalize(vec3(-0.55,0.62,0.48))),0.),64.)*4.; gl_FragColor=vec4(c,1.);} ` });
    envScene.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), m));
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(envScene, 0.02).texture;
  }

  // ------------------------------------------------------------------ 地形（宣纸 → 山河）
  const terrainMat = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0, envMapIntensity: 0.35 }), 'terrain', {
    dur: GROW.mountainDur,
    fragHead: TERRAIN_FRAG_HEAD,
    colorFrag: TERRAIN_COLOR_FRAG,
    roughFrag: `if (vType > 6.5 || vType > 4.5 && vType < 5.5) roughnessFactor = 0.35;`,
    inkFrag: TERRAIN_INK_FRAG,
    key: 'terrain',
  });
  const terrain = applyDepth(new THREE.Mesh(T.geo, terrainMat)); terrain.frustumCulled = false; scene.add(terrain);

  // 外围宣纸（世界与原始宣纸相连）
  const paperMat = new THREE.ShaderMaterial({
    fog: true, uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {}]),
    vertexShader: `varying vec3 vWP; #include <fog_pars_vertex>
      void main(){ vec4 w = modelMatrix*vec4(position,1.); vWP=w.xyz; vec4 mvPosition = viewMatrix*w; gl_Position=projectionMatrix*mvPosition;
#include <fog_vertex>
}`.replace(/#include/g, '\n#include'),
    fragmentShader: (GLSL_COMMON + `varying vec3 vWP; #include <fog_pars_fragment>
      void main(){
        vec3 c = paperCol(vWP.xz, 1.0);
        // 山脉边缘化作水墨笔触（远离世界核心逐渐淡去）
        vec2 q = vec2(vWP.x/250., (vWP.z+790.)/800.);
        float dd = length(max(abs(q)-vec2(1.22,1.06),0.));
        float wash = smoothstep(0.5, 0.0, dd) * smoothstep(0.45, 0.8, fbm(vWP.xz*0.006 + 3.)) * 0.35 * smoothstep(0.0, 0.12, dd);
        float strokes = smoothstep(0.6, 0.72, fbm(vec2(vWP.x*0.012, vWP.z*0.0035))) * smoothstep(0.45, 0.05, dd) * 0.35 * smoothstep(0.02, 0.25, dd);
        // 河流延伸为墨线
        float rz = vWP.z + 1640.; float rx = vWP.x - 6. - 25.*sin(rz*0.004);
        float river = (1.-smoothstep(1.5, 5.5, abs(rx))) * smoothstep(0., -30., rz) * smoothstep(-900., -60., rz) * (0.6+0.4*vnoise(vec2(rz*0.05, rx)));
        float rx2 = vWP.z + 1000. + 8.*sin(vWP.x*0.01);
        float river2 = (1.-smoothstep(1.5, 5.0, abs(rx2))) * smoothstep(-310., -360., vWP.x) * smoothstep(-1100., -400., vWP.x);
        float ink = clamp(wash + strokes + river*0.85 + river2*0.8, 0., 0.9) * uEdgeInk;
        c = mix(c, INKC, ink);
        gl_FragColor = vec4(c, 1.);
        #include <fog_fragment>
      }`).replace(/#include/g, '\n#include'),
  });
  Object.assign(paperMat.uniforms, U);
  const pShape = new THREE.Shape(); pShape.moveTo(-6000, -6000); pShape.lineTo(6000, -6000); pShape.lineTo(6000, 6000); pShape.lineTo(-6000, 6000); pShape.closePath();
  const hole = new THREE.Path(); hole.moveTo(-300, -90); hole.lineTo(-300, 1670); hole.lineTo(300, 1670); hole.lineTo(300, -90); hole.closePath(); pShape.holes.push(hole);
  const paper = new THREE.Mesh(new THREE.ShapeGeometry(pShape).rotateX(-Math.PI / 2), paperMat);
  paper.position.y = G0 - 0.08; paper.renderOrder = -5; scene.add(paper);

  // ------------------------------------------------------------------ 水面（西湖/运河/钱塘江，实时反射）
  const water = makeWater(renderer);
  scene.add(water);

  // 瀑布（墨色液体 → 清水）
  {
    const g = new THREE.PlaneGeometry(13, 23, 20, 30); g.translate(0, 11.5, 0); g.rotateX(-0.12);
    const x0 = W.valleyX(W.CLIFF_Z);
    const m = patch(new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.25, side: THREE.DoubleSide, envMapIntensity: 0.8 }), 'static', {
      colorFrag: `{ float s = vnoise(vec2(vWP.x*2.2, vWP.y*0.35 + uTime*6.0)); float f = smoothstep(0.35,0.9,s); float foam = smoothstep(4.,0.,vWP.y);
         diffuseColor.rgb = mix(toLin(vec3(0.55,0.72,0.72)), vec3(1.), clamp(f*0.8+foam,0.,1.)); }`,
      inkFrag: `{ float s = vnoise(vec2(vWP.x*2.2, vWP.y*0.35 + uTime*6.0)); inkC = mix(paperCol(vWP.xz,1.), INKC, 0.55+0.4*smoothstep(0.2,0.8,s)); }`,
      key: 'fall',
    });
    const fall = new THREE.Mesh(g, m); fall.position.set(x0, -0.6, W.CLIFF_Z - 1.2); scene.add(fall);
    fall.visible = false; fall.userData.minT = 4.6;
    scene.userData.fall = fall;
  }

  // ------------------------------------------------------------------ 植被
  addTrees(scene, R, sampleH);

  // ------------------------------------------------------------------ 西湖地标：三潭印月 / 雷峰塔 / 小舟 / 柳
  addWestLake(scene, R, sampleH);

  // ------------------------------------------------------------------ 临安古城：民居、桥、阁、花窗
  addTown(scene, R, sampleH);

  // ------------------------------------------------------------------ 钱塘江：现代杭州
  addCity(scene, R, sampleH);

  // ------------------------------------------------------------------ 云雾
  const clouds = addClouds(scene, R);

  // ------------------------------------------------------------------ 墨滴
  const drop = new THREE.Mesh(new THREE.SphereGeometry(0.045, 32, 24), new THREE.MeshStandardMaterial({ color: 0x050505, roughness: 0.05, metalness: 0.2, envMapIntensity: 1.5 }));
  scene.add(drop);

  // ------------------------------------------------------------------ 每帧更新
  const camera = new THREE.PerspectiveCamera(30, 16 / 9, 0.01, 12000);
  const fogPaper = sc(0.93, 0.905, 0.84), fogHaze = sc(0.80, 0.84, 0.86), fogCloud = sc(0.94, 0.95, 0.96);
  const tmp = new THREE.Vector3();

  function update(t) {
    U.uTime.value = t;
    U.uColorFront.value = keyLerp(COLOR_FRONT, t);
    U.uEdgeInk.value = keyLerp(EDGE_INK, t);
    const c = sampleCamera(t);
    camera.position.set(...c.pos); camera.lookAt(...c.look); camera.fov = c.fov; camera.updateProjectionMatrix();
    camera.near = Math.max(0.005, Math.min(2.0, c.pos[1] * 0.02)); camera.far = 14000; camera.updateProjectionMatrix();

    // 摄影机处的上色程度 → 天空/雾色
    const camC = Math.min(1, Math.max(0, (c.pos[2] + 10 - U.uColorFront.value) / 120 + 0.5)) * (1 - 0.35 * U.uEdgeInk.value);
    const inCloud = keyLerp([[0, 0], [16.7, 0], [17.35, 1], [17.95, 1], [18.45, 0], [24.6, 0], [25.0, 0.2], [25.5, 0], [40, 0]], t);
    const fogCol = fogPaper.clone().lerp(fogHaze, camC).lerp(fogCloud, inCloud * 0.9);
    let dens = keyLerp([[0, 0.0], [1.0, 0.0], [2.2, 0.0035], [6, 0.0032], [9, 0.0036], [12, 0.0045], [15, 0.0038], [16.5, 0.003], [18.4, 0.0024], [22, 0.0028], [24.6, 0.0024], [26.2, 0.00045], [28.3, 0.00032]], t);
    dens += inCloud * 0.0015;
    scene.fog.color.copy(fogCol); scene.fog.density = dens;
    skyMat.uniforms.uSkyC.value = camC * (1 - inCloud); skyMat.uniforms.uFogColor.value.copy(fogCol);
    sky.position.copy(camera.position);
    water.material.uniforms.uFogColor.value.copy(fogCol); water.material.uniforms.uFogDensity.value = dens;
    for (const cl of clouds.mats) { cl.uniforms.uFogColor.value.copy(fogCol); cl.uniforms.uFogDensity.value = dens; }
    clouds.update(camera);

    // 光照：水墨阶段偏平和，上色后出现温暖阳光
    sun.intensity = 2.2 + 0.8 * camC; hemi.intensity = 1.15;
    // 阴影相机跟随视野
    const fwd = tmp.set(c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]).normalize();
    const reach = Math.min(700, Math.max(6, c.pos[1] * 2.2 + 25));
    const center = new THREE.Vector3(c.pos[0] + fwd.x * reach * 0.8, 0, c.pos[2] + fwd.z * reach * 0.8);
    if (c.pos[1] > 300) center.set(0, 0, -800);
    const ext = Math.min(1000, reach * 1.25);
    sun.target.position.copy(center); sun.position.copy(center).addScaledVector(SUN, 1500);
    const sc2 = sun.shadow.camera; sc2.left = -ext; sc2.right = ext; sc2.top = ext; sc2.bottom = -ext; sc2.near = 10; sc2.far = 3200; sc2.updateProjectionMatrix();

    // 墨滴下落（0.47s 落纸）
    const tl = M.dropLand - t;
    if (tl > 0) { const y = 0.085 * (tl / M.dropLand) ** 2 + 0.04; drop.visible = true; drop.position.set(0, G0 + y, 0); drop.scale.set(1, 1.35, 1); }
    else { const k = Math.min(1, -tl / 0.12); drop.visible = k < 1; drop.position.set(0, G0 + 0.02 * (1 - k), 0); drop.scale.set(1 + 2.5 * k, 0.6 * (1 - k) + 0.05, 1 + 2.5 * k); }
    scene.userData.fall.visible = t > 4.6;
  }
  return { scene, camera, update, sun };
}

// =============================================================================
// 地形构建
function buildTerrain() {
  const A = W.buildTerrainArrays();
  const { xs, zs, nx, nz, H, T, B } = A;
  const pos = new Float32Array(nx * nz * 3), col = new Float32Array(nx * nz * 3);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const k = j * nx + i; pos[k * 3] = xs[i]; pos[k * 3 + 1] = H[k]; pos[k * 3 + 2] = zs[j]; }
  const idx = new Uint32Array((nx - 1) * (nz - 1) * 6); let p = 0;
  for (let j = 0; j < nz - 1; j++) for (let i = 0; i < nx - 1; i++) { const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1; idx[p++] = a; idx[p++] = c; idx[p++] = b; idx[p++] = b; idx[p++] = c; idx[p++] = d; }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setIndex(new THREE.BufferAttribute(idx, 1));
  geo.computeVertexNormals();
  const nrm = geo.attributes.normal.array;
  const pal = {
    field: sc(0.60, 0.64, 0.44), forest: sc(0.20, 0.34, 0.18), qing: sc(0.17, 0.36, 0.38), rock: sc(0.46, 0.45, 0.39),
    shore: sc(0.56, 0.53, 0.42), bed: sc(0.20, 0.27, 0.22), town: sc(0.50, 0.50, 0.48), tea: sc(0.30, 0.46, 0.22),
    bank: sc(0.50, 0.47, 0.37), city: sc(0.46, 0.50, 0.42), stream: sc(0.22, 0.38, 0.40),
  };
  const cc = new THREE.Color();
  for (let k = 0; k < nx * nz; k++) {
    const h = H[k], t = T[k], ny = nrm[k * 3 + 1];
    switch (t) {
      case 1: { cc.copy(pal.forest).lerp(pal.qing, Math.min(1, Math.max(0, (h - 20) / 45))); cc.lerp(pal.rock, Math.min(1, Math.max(0, (0.78 - ny) * 3))); break; }
      case 2: cc.copy(h < 0 ? pal.bed : pal.shore); if (h > 1.2) cc.lerp(pal.forest, 0.6); break;
      case 3: cc.copy(pal.town); break;
      case 4: cc.copy(pal.tea); cc.lerp(pal.forest, Math.min(1, Math.max(0, (0.75 - ny) * 2))); break;
      case 5: cc.copy(pal.bank); break;
      case 6: cc.copy(pal.city); break;
      case 7: cc.copy(pal.stream); break;
      default: cc.copy(pal.field); if (h > 1.5) cc.lerp(pal.forest, 0.5);
    }
    col[k * 3] = cc.r; col[k * 3 + 1] = cc.g; col[k * 3 + 2] = cc.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.setAttribute('aType', new THREE.BufferAttribute(T, 1));
  geo.setAttribute('aBirth', new THREE.BufferAttribute(B, 1));
  return { geo, ...A };
}
function makeSampler(T) {
  const { xs, zs, nx, H } = T;
  const find = (arr, v) => { let a = 0, b = arr.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (arr[m] < v) a = m; else b = m; } return a; };
  return (x, z) => {
    const i = find(xs, x), j = find(zs, z); const fx = (x - xs[i]) / (xs[i + 1] - xs[i]), fz = (z - zs[j]) / (zs[j + 1] - zs[j]);
    const k = j * nx + i; const h0 = H[k] * (1 - fx) + H[k + 1] * fx, h1 = H[k + nx] * (1 - fx) + H[k + nx + 1] * fx;
    const r = W.heightAt(x, z);
    return { h: h0 * (1 - fz) + h1 * fz, type: r.type, birth: r.birth };
  };
}

const TERRAIN_FRAG_HEAD = /* glsl */`
float vX(float z){ return 7.*sin(z*0.021) + 3.*sin(z*0.055); }
// 主笔：墨滴之后沿山谷推进的一笔（后来成为溪流、瀑布与西湖）
float strokeInk(vec3 wp){
  float z = wp.z; if (z > 0.25 || z < -292.) return 0.;
  float front = -(uTime - ${M.strokeGo.toFixed(2)}) * 78.0 - 0.3*smoothstep(${(M.dropLand).toFixed(2)}, ${M.strokeGo.toFixed(2)}, uTime);
  float w = 0.06 + min(2.2, max(0., -z)*0.03);
  float d = abs(wp.x - vX(z));
  float body = 1. - smoothstep(w*0.55, w*1.05, d + (vnoise(vec2(z*0.9, d*3.))-0.5)*w*0.35);
  float dry = smoothstep(0.25, 0.6, vnoise(vec2(d/w*7., z*0.08 / (0.3+w))));
  float head = smoothstep(front - 0.5 - w, front + w*0.5, z);
  return body * head * (0.78 + 0.22*dry);
}
// 墨滴的毛细扩散（宣纸纤维方向的不规则晕染）
float blobInk(vec3 wp){
  float tt = uTime - ${M.dropLand.toFixed(2)}; if (tt < 0.) return 0.;
  vec2 p = wp.xz; float r = length(p); float a = atan(p.y, p.x);
  float R = 0.05 + 0.32*(1. - exp(-tt*3.2)) + 0.02*tt;
  float fib = fbm(vec2(a*5., r*10.))*0.55 + vnoise(p*vec2(160., 38.))*0.35 + vnoise(p*vec2(30.,150.))*0.25;
  float re = r / (R*(0.75 + 0.55*fib));
  float core = 1. - smoothstep(0.85, 1.0, re);
  float halo = (1. - smoothstep(1.0, 1.55, re)) * 0.28 * smoothstep(0.,0.6,tt);
  float ring = smoothstep(0.75, 0.97, re) * (1. - smoothstep(0.97, 1.02, re)) * 0.2;
  return clamp(core*0.92 + halo + ring, 0., 1.);
}
`;
const TERRAIN_COLOR_FRAG = /* glsl */`
{
  diffuseColor.rgb = mix(toLin(vec3(0.62,0.66,0.46)), diffuseColor.rgb, smoothstep(0.0, 0.35, vRise));
  float n = fbm3(vWP.xz*0.11); float n2 = vnoise(vWP.xz*1.7);
  diffuseColor.rgb *= 0.78 + 0.34*n + 0.1*n2;
  if (vType > 3.5 && vType < 4.5) { // 茶垄
    float row = 0.5 + 0.5*sin(vHgt*9.42 + fbm3(vWP.xz*0.05)*3.);
    diffuseColor.rgb *= mix(0.62, 1.1, smoothstep(0.2, 0.8, row)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(dot(diffuseColor.rgb, vec3(0.33))), 0.25);
  }
  if (vType > 5.5 && vType < 6.5) { // 城市道路网格
    vec2 g = abs(fract(vWP.xz/16.) - 0.5);
    float road = step(0.42, max(g.x, g.y)) * smoothstep(900., 200., length(cameraPosition - vWP));
    diffuseColor.rgb = mix(diffuseColor.rgb, toLin(vec3(0.32,0.33,0.34)), road*0.85);
  }
  if (vType > 2.5 && vType < 3.5) { // 青石路
    vec2 g = abs(fract(vWP.xz*vec2(0.9,0.45)) - 0.5);
    diffuseColor.rgb *= 0.85 + 0.15*step(0.06, min(g.x, g.y));
  }
  float st = strokeInk(vWP);
  diffuseColor.rgb = mix(diffuseColor.rgb, toLin(vec3(0.20,0.36,0.38)), st*0.85);
}
`;
const TERRAIN_INK_FRAG = /* glsl */`
{
  float drawn = smoothstep(vFront - 0.9, vFront - 0.2, uTime) * step(G0 + 2.0, vHgt);
  float cl = abs(fract(vHgt/(vHgt > 20. ? 6.0 : 2.2)) - 0.5);
  float contour = smoothstep(0.44, 0.49, cl) * (0.45 + 0.55*vnoise(vWP.xz*0.3));
  float cun = smoothstep(0.55, 0.8, vnoise(vec2(vWP.x*0.6, vWP.z*0.15) + vHgt*0.1)) * smoothstep(0.9, 0.6, vNW.y) * 0.4;
  inkC = mix(inkC, INKC, clamp(contour*0.75*drawn + cun, 0., 0.85));
  float flatP = smoothstep(0.96, 0.995, vNW.y) * (1. - smoothstep(G0 + 0.4, G0 + 2.5, vWP.y)) * step(vType, 0.5);
  inkC = mix(inkC, paperCol(vWP.xz, 1.0), flatP * 0.95);
  // 宣纸近景（微距）纤维
  inkC = mix(inkC, paperCol(vWP.xz, 0.12), smoothstep(6., 0.5, length(vWP.xz)) * (1. - smoothstep(G0+0.05, G0+0.3, vWP.y)) * 0.7);
  float ink = max(strokeInk(vWP), blobInk(vWP));
  if (vType > 4.5 && vType < 5.5) ink = max(ink, smoothstep(vFront - 0.1, vFront + 0.25, uTime) * (0.55 + 0.4*vnoise(vWP.xz*vec2(0.08,0.6))));
  inkC = mix(inkC, INKC, ink);
}
`;

// =============================================================================
function makeWater(renderer) {
  const shader = {
    uniforms: {
      color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null },
      uFogColor: { value: new THREE.Color() }, uFogDensity: { value: 0.003 },
    },
    vertexShader: `uniform mat4 textureMatrix; varying vec4 vUv; varying vec3 vWP;
      void main(){ vUv = textureMatrix*vec4(position,1.); vec4 w = modelMatrix*vec4(position,1.); vWP = w.xyz; gl_Position = projectionMatrix*viewMatrix*w; }`,
    fragmentShader: GLSL_COMMON + `
      uniform sampler2D tDiffuse; uniform vec3 uFogColor; uniform float uFogDensity; varying vec4 vUv; varying vec3 vWP;
      void main(){
        vec2 p = vWP.xz;
        float n1 = vnoise(p*0.35 + vec2(uTime*0.4, uTime*0.25)), n2 = vnoise(p*1.3 - vec2(uTime*0.6, -uTime*0.3)), n3 = vnoise(p*4.0 + uTime*0.9);
        vec2 dn = vec2(n1 - 0.5, n2 - 0.5)*0.7 + (n3-0.5)*0.25;
        vec3 V = normalize(cameraPosition - vWP);
        vec3 N = normalize(vec3(dn.x*0.18, 1., dn.y*0.18));
        float dist = length(cameraPosition - vWP);
        vec4 uv = vUv; uv.xy += dn * 0.06 * uv.w * clamp(8./(dist+2.), 0.05, 1.);
        vec3 refl = texture2DProj(tDiffuse, uv).rgb;
        float cosT = max(dot(N, V), 0.); float fres = 0.04 + 0.96*pow(1. - cosT, 5.);
        vec3 deep = toLin(vec3(0.16, 0.30, 0.28)), shallow = toLin(vec3(0.42,0.55,0.48));
        vec3 sunD = normalize(vec3(-0.55,0.62,0.48));
        float spec = pow(max(dot(reflect(-V, N), sunD), 0.), 400.) * 6.;
        vec3 real = mix(mix(deep, shallow, 0.3 + 0.3*n1), refl, clamp(fres*0.9 + 0.25, 0., 1.)) + spec*vec3(1.,0.9,0.75);
        // 墨色液体：浓黑、带光泽
        vec3 inkW = mix(INKC*1.5, refl*0.4, clamp(fres*0.4 + 0.05, 0., 1.)) + spec*0.2;
        float c = colorAmt(vWP);
        vec3 col = mix(inkW, real, c);
        float ff = 1. - exp(-uFogDensity*uFogDensity*dist*dist);
        gl_FragColor = vec4(mix(col, uFogColor, ff), 1.);
      }`,
  };
  const g = new THREE.PlaneGeometry(620, 1800);
  const w = new Reflector(g, { shader, textureWidth: 1024, textureHeight: 576, clipBias: 0.003, multisample: 0 });
  w.rotation.x = -Math.PI / 2; w.position.set(0, 0, -800);
  Object.assign(w.material.uniforms, { uTime: U.uTime, uColorFront: U.uColorFront, uEdgeInk: U.uEdgeInk, uInkGlobal: U.uInkGlobal });
  w.userData.isWater = true;
  return w;
}

// =============================================================================
function instanced(geo, mat, list, opts = {}) {
  const m = new THREE.InstancedMesh(geo, mat, list.length);
  const birth = new Float32Array(list.length), grow = new Float32Array(list.length * 3);
  const o = new THREE.Object3D(); const c = new THREE.Color();
  list.forEach((it, i) => {
    o.position.set(it.x, it.y, it.z); o.rotation.set(0, it.ry || 0, 0); o.scale.set(it.sx || 1, it.sy || 1, it.sz || 1); o.updateMatrix();
    m.setMatrixAt(i, o.matrix);
    if (it.color) m.setColorAt(i, it.color);
    birth[i] = it.birth ?? 0; grow[i * 3] = it.birth ?? 0; grow[i * 3 + 1] = it.dur ?? 1; grow[i * 3 + 2] = it.span ?? 1;
  });
  geo.setAttribute('aBirth', new THREE.InstancedBufferAttribute(birth, 1));
  geo.setAttribute('aGrow', new THREE.InstancedBufferAttribute(grow, 3));
  m.frustumCulled = false;
  applyDepth(m);
  if (opts.noShadow) m.castShadow = false;
  return m;
}
function withColor(geo, color) { const n = geo.attributes.position.count; const a = new Float32Array(n * 3); for (let i = 0; i < n; i++) { a[i * 3] = color.r; a[i * 3 + 1] = color.g; a[i * 3 + 2] = color.b; } geo.setAttribute('color', new THREE.BufferAttribute(a, 3)); return geo; }
function baseAt0(geo) { geo.computeBoundingBox(); geo.translate(0, -geo.boundingBox.min.y, 0); geo.computeBoundingBox(); return geo.boundingBox.max.y; }
function clean(geo) { const g = geo.index ? geo.toNonIndexed() : geo; for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'color'].includes(k)) g.deleteAttribute(k); return g; }
function merged(parts) { return mergeGeometries(parts.map(([g, c]) => withColor(clean(g), c))); }

// =============================================================================
const PATHS = []; for (let t = 1; t < 24.5; t += 0.05) PATHS.push(sampleCamera(t).pos);
function nearPath(x, z) { for (const p of PATHS) { const r = Math.max(6, Math.min(18, p[1] * 1.2)); if ((p[0] - x) ** 2 + (p[2] - z) ** 2 < r * r) return true; } return false; }
function addTrees(scene, R, sampleH) {
  const pine = mergeGeometries([clean(new THREE.CylinderGeometry(0.08, 0.12, 0.9, 5).translate(0, 0.45, 0)), clean(new THREE.ConeGeometry(0.75, 1.6, 7).translate(0, 1.3, 0)), clean(new THREE.ConeGeometry(0.55, 1.3, 7).translate(0, 2.0, 0))]);
  const broad = mergeGeometries([clean(new THREE.CylinderGeometry(0.08, 0.12, 0.9, 5).translate(0, 0.45, 0)), clean(new THREE.IcosahedronGeometry(0.85, 1).scale(1, 0.85, 1).translate(0, 1.5, 0))]);
  const pines = [], broads = [];
  const add = (x, z, scale, list) => {
    const s = sampleH(x, z); if (s.h < G0 + 0.3) return;
    const v = 0.75 + R() * 0.5;
    list.push({ x, y: s.h - 0.1, z, ry: R() * 6.28, sx: scale * v, sy: scale * v * (0.9 + R() * 0.4), sz: scale * v, birth: s.birth,
      color: sc(0.18 + R() * 0.08, 0.30 + R() * 0.12, 0.16 + R() * 0.06) });
  };
  for (let i = 0; i < 26000; i++) {
    const x = (R() - 0.5) * 560, z = 10 - R() * 1680;
    const r = W.heightAt(x, z);
    if (r.type !== 1 && !(r.type === 2 && r.h > 1.0) && !(r.type === 0 && r.h > 1.5)) continue;
    const scl = (z > -60 ? Math.max(0.04, -z / 60) * 1.0 : 1.0 + R() * 0.6) * (z > -300 ? 0.8 : 1);
    if (z > -3) continue;
    if (nearPath(x, z)) continue;
    add(x, z, scl, R() < 0.55 ? pines : broads);
  }
  // 茶山间零星树
  for (let i = 0; i < 700; i++) { const x = (R() - 0.5) * 300, z = -790 - R() * 190; if (R() < 0.6) add(x, z, 1.3, broads); }
  const mat = patch(new THREE.MeshStandardMaterial({ roughness: 0.85, envMapIntensity: 0.3 }), 'tree', { dur: GROW.mountainDur, key: 'tree', inkBoost: 1.1 });
  scene.add(instanced(pine, mat, pines), instanced(broad, mat, broads));
}

function willowGeo() {
  const parts = [[new THREE.CylinderGeometry(0.12, 0.2, 2.4, 6).translate(0, 1.2, 0).rotateZ(0.08), sc(0.30, 0.25, 0.20)],
    [new THREE.IcosahedronGeometry(1.4, 1).scale(1.2, 0.7, 1.2).translate(0, 3.0, 0), sc(0.45, 0.60, 0.25)]];
  for (let i = 0; i < 10; i++) { const a = i / 10 * 6.28; parts.push([new THREE.ConeGeometry(0.35, 2.4, 5).rotateX(Math.PI).translate(Math.cos(a) * 1.3, 1.9, Math.sin(a) * 1.3), sc(0.50, 0.66, 0.28)]); }
  return merged(parts);
}

function addWestLake(scene, R, sampleH) {
  const statMat = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.8, envMapIntensity: 0.4 }), 'reveal', { key: 'stat' });
  // 三潭印月：放在摄影机贴水掠过的右侧
  const lantern = merged([
    [new THREE.CylinderGeometry(0.35, 0.5, 1.6, 10).translate(0, 0.8, 0), sc(0.55, 0.55, 0.52)],
    [new THREE.SphereGeometry(0.75, 16, 12).scale(1, 0.85, 1).translate(0, 2.0, 0), sc(0.62, 0.62, 0.58)],
    [new THREE.CylinderGeometry(1.0, 0.9, 0.18, 16).translate(0, 2.75, 0), sc(0.40, 0.40, 0.38)],
    [new THREE.SphereGeometry(0.28, 10, 8).translate(0, 3.05, 0), sc(0.55, 0.55, 0.52)],
    [new THREE.ConeGeometry(0.16, 0.6, 8).translate(0, 3.5, 0), sc(0.45, 0.45, 0.42)],
  ]);
  const lspan = baseAt0(lantern);
  const lan = [8.25, 8.55, 8.85].map((tt, i) => { const c = sampleCamera(tt); return { x: c.pos[0] + [7.5, 10.5, 7.0][i], y: -1.2, z: c.pos[2] - [6, 4, 7][i], ry: i, sx: 1.1, sy: 1.1, sz: 1.1, birth: 6.0, dur: 1.0, span: lspan }; });
  scene.add(instanced(lantern, statMat, lan));

  // 雷峰塔（夕照山）
  const pg = []; let y = 0; const tiers = 5;
  pg.push([new THREE.CylinderGeometry(6.2, 6.8, 1.4, 8).translate(0, 0.7, 0), sc(0.55, 0.52, 0.48)]); y = 1.4;
  for (let i = 0; i < tiers; i++) {
    const r = 4.4 - i * 0.45, h = 3.2 - i * 0.15;
    pg.push([new THREE.CylinderGeometry(r * 0.96, r, h, 8).translate(0, y + h / 2, 0), sc(0.62, 0.30, 0.18)]);
    pg.push([new THREE.CylinderGeometry(r * 0.75, r + 1.6, 0.9, 8).translate(0, y + h + 0.3, 0), sc(0.16, 0.16, 0.18)]);
    pg.push([new THREE.CylinderGeometry(r + 1.6, r + 1.65, 0.18, 8).translate(0, y + h - 0.12, 0), sc(0.72, 0.58, 0.30)]);
    y += h + 0.75;
  }
  pg.push([new THREE.ConeGeometry(2.2, 2.4, 8).translate(0, y + 1.0, 0), sc(0.16, 0.16, 0.18)]);
  pg.push([new THREE.CylinderGeometry(0.12, 0.12, 3.5, 6).translate(0, y + 3.0, 0), sc(0.75, 0.60, 0.25)]);
  const pagoda = merged(pg); const pspan = baseAt0(pagoda);
  const lf = sampleH(62, -572);
  scene.add(instanced(pagoda, statMat, [{ x: 62, y: lf.h - 0.5, z: -572, ry: 0.3, sx: 1, sy: 1, sz: 1, birth: 5.2, dur: 1.6, span: pspan }]));
  // 保俶塔（北岸细塔）
  const bc = merged([[new THREE.CylinderGeometry(0.7, 1.4, 16, 6).translate(0, 8, 0), sc(0.62, 0.58, 0.52)], [new THREE.ConeGeometry(0.8, 3, 6).translate(0, 17.5, 0), sc(0.3, 0.3, 0.3)]]);
  const bspan = baseAt0(bc); const bh = sampleH(22, -286);
  scene.add(instanced(bc, statMat, [{ x: 22, y: bh.h - 0.3, z: -286, birth: 4.6, dur: 1.3, span: bspan }]));

  // 小舟（乌篷船）
  const boat = merged([
    [new THREE.BoxGeometry(1.2, 0.5, 5).translate(0, 0.25, 0), sc(0.30, 0.22, 0.16)],
    [new THREE.CylinderGeometry(0.7, 0.7, 2.2, 10, 1, true, -Math.PI / 2, Math.PI).rotateX(Math.PI / 2).translate(0, 0.5, -0.2), sc(0.10, 0.10, 0.11)],
  ]);
  const bts = baseAt0(boat);
  const boats = [[-2, -365], [18, -350], [30, -430], [-25, -470], [55, -470], [-22, -405], [CANAL_X_(), -660]].map(([x, z], i) => ({ x, y: -0.2, z, ry: R() * 3, birth: 6.0 + i * 0.2, dur: 0.8, span: bts }));
  scene.add(instanced(boat, statMat, boats));

  // 柳：苏堤、小瀛洲、近岸
  const wl = willowGeo(); const wspan = baseAt0(wl); const wills = [];
  for (let z = -305; z > -540; z -= 6.5) { const sx = -52 + 6 * Math.sin(z * 0.02); const h = sampleH(sx, z).h; wills.push({ x: sx + (R() - 0.5) * 2, y: h - 0.2, z, ry: R() * 6, sx: 1 + R() * 0.3, sy: 1 + R() * 0.3, sz: 1 + R() * 0.3, birth: 6.2 + (-z - 300) / 160, dur: 1.0, span: wspan }); }
  for (let i = 0; i < 14; i++) { const a = i / 14 * 6.28; const x = 26 + Math.cos(a) * 9, z = -392 + Math.sin(a) * 7; wills.push({ x, y: G0, z, ry: R() * 6, birth: 6.3, dur: 1.0, span: wspan }); }
  for (let i = 0; i < 40; i++) { const x = -40 + R() * 90, z = -546 - R() * 6; const h = sampleH(x, z).h; if (h > 0.2) wills.push({ x, y: h - 0.2, z, ry: R() * 6, birth: 9.9 + R() * 0.5, dur: 1.0, span: wspan }); }
  for (let z = -560; z > -700; z -= 9) for (const s of [-1, 1]) wills.push({ x: W.CANAL_X + s * 6.6, y: G0, z: z + R() * 3, ry: R() * 6, sx: 0.8, sy: 0.8, sz: 0.8, birth: 10.2 + (-z - 560) / 100, dur: 0.9, span: wspan });
  scene.add(instanced(wl, statMat, wills));
}
function CANAL_X_() { return W.CANAL_X; }

// =============================================================================
function roofGeo() { // 微翘的双坡屋顶：宽 1、高 1、长 1
  const s = new THREE.Shape();
  s.moveTo(-0.62, -0.05); s.quadraticCurveTo(-0.25, 0.25, 0, 1); s.quadraticCurveTo(0.25, 0.25, 0.62, -0.05); s.lineTo(0.55, 0.06); s.quadraticCurveTo(0.2, 0.35, 0, 0.86); s.quadraticCurveTo(-0.2, 0.35, -0.55, 0.06); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: 1.1, bevelEnabled: false, curveSegments: 8 }).translate(0, 0, -0.55);
  return g;
}
function addTown(scene, R, sampleH) {
  const wallMat = patch(new THREE.MeshStandardMaterial({ color: sc(0.92, 0.91, 0.88), roughness: 0.9, envMapIntensity: 0.3 }), 'reveal', {
    key: 'wall',
    colorFrag: `{ float hc = abs(vNW.x) > 0.5 ? vWP.z : vWP.x; float w = fract(hc/2.4);
      float win = step(0.3, w)*step(w, 0.7)*step(0.38, vLocalY)*step(vLocalY, 0.78);
      vec2 lat = abs(fract(vec2(hc*5., vWP.y*5.)) - 0.5); float l = step(0.38, max(lat.x, lat.y));
      diffuseColor.rgb = mix(diffuseColor.rgb, mix(toLin(vec3(0.42,0.27,0.17)), toLin(vec3(0.20,0.13,0.09)), l), win);
      diffuseColor.rgb = mix(diffuseColor.rgb, toLin(vec3(0.45,0.45,0.44)), step(vLocalY, 0.08));
      diffuseColor.rgb *= 0.9 + 0.1*vnoise(vWP.xz*3. + vWP.y*2.); }`,
  });
  const roofMat = patch(new THREE.MeshStandardMaterial({ color: sc(0.17, 0.18, 0.20), roughness: 0.75, envMapIntensity: 0.5 }), 'reveal', {
    key: 'roof', colorFrag: `diffuseColor.rgb *= 0.8 + 0.3*step(0.5, fract((abs(vNW.x)>0.4? vWP.z : vWP.x)*3.3));`,
  });
  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
  const walls = [], roofs = [];
  // 笔锋：沿湖南岸 → 沿运河推进
  const strokeStart = [-6, -548];
  const SPEED = 95;
  const birthAt = (x, z) => {
    const d1 = Math.hypot(x - strokeStart[0], z - strokeStart[1]);
    const alongCanal = Math.abs(W.CANAL_X - strokeStart[0]) + Math.max(0, -548 - z) + Math.max(0, Math.abs(x - W.CANAL_X) - 8) * 0.9;
    return GROW.townStart + Math.min(d1, alongCanal) / SPEED + R() * 0.15;
  };
  const house = (x, z, ry, w, d, h) => {
    if (sampleH(x, z).h < 0.15) return;
    const b = birthAt(x, z);
    walls.push({ x, y: G0 - 0.05, z, ry, sx: w, sy: h, sz: d, birth: b, dur: 0.7, span: 1 });
    roofs.push({ x, y: G0 - 0.05 + h - 0.05, z, ry, sx: w * 1.15, sy: h * 0.62, sz: d * 1.1, birth: b + 0.45, dur: 0.55, span: 1 });
  };
  // 运河两岸连续民居（摄影机侧向跟随）
  for (const side of [-1, 1]) { let z = -556; while (z > -708) { const d = 4 + R() * 2.5; if (!(z < -626 && z > -638)) house(W.CANAL_X + side * 10.5, z - d / 2, Math.PI / 2, 6 + R() * 1.5, d - 0.3, 2.8 + R() * 1.4); z -= d + 0.3; } }
  // 街巷
  for (let gx = -130; gx < 35; gx += 9) for (let gz = -556; gz > -772; gz -= 8) {
    const x = gx + (R() - 0.5) * 2, z = gz + (R() - 0.5) * 2;
    if (Math.abs(x - W.CANAL_X) < 16) continue;
    if (Math.hypot(x - W.TOWER.x, z - W.TOWER.z) < 18) continue;
    if (z < -765) continue;
    if (R() < 0.18) continue;
    house(x, z, R() < 0.5 ? 0 : Math.PI / 2, 4 + R() * 2.5, 4.5 + R() * 2.5, 2.6 + R() * 1.8);
  }
  // 沿湖岸一列
  for (let x = -110; x < 30; x += 6.5) { const z = -553 - R() * 3; if (Math.abs(x - W.CANAL_X) > 9) house(x, z, 0, 5, 4.5, 3 + R()); }
  scene.add(instanced(box, wallMat, walls), instanced(roofGeo(), roofMat, roofs));

  const stoneMat = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, envMapIntensity: 0.3 }), 'reveal', { key: 'stone',
    colorFrag: `diffuseColor.rgb *= 0.85 + 0.2*vnoise(vWP.xy*vec2(2.,4.) + vWP.z) ;` });

  // 拱桥：拱洞精确放在摄影机穿越处
  {
    const c = cameraAtZ(-634, 10.8, 12.2); const [cx, cy] = c.pos;
    const r = Math.max(3.4, cy + 1.7);
    const s = new THREE.Shape(); const W2 = r + 5;
    s.moveTo(-W2, -2); s.lineTo(-W2, 0.8); s.quadraticCurveTo(0, r * 1.25 + 1.6, W2, 0.8); s.lineTo(W2, -2); s.lineTo(r, -2);
    s.absarc(0, -2 + 0.0, r, 0, Math.PI, false); s.lineTo(-W2, -2);
    const g = new THREE.ExtrudeGeometry(s, { depth: 4.2, bevelEnabled: false, curveSegments: 28 }).translate(0, 0, -2.1);
    const geo = merged([[g, sc(0.62, 0.61, 0.57)]]); const span = baseAt0(geo);
    scene.add(instanced(geo, stoneMat, [{ x: cx, y: -2.0, z: -634, ry: 0, birth: 10.5, dur: 0.9, span }]));
  }
  // 楼阁（螺旋上升的中心）
  {
    const parts = []; let y = 0;
    parts.push([new THREE.BoxGeometry(11, 1.6, 11).translate(0, 0.8, 0), sc(0.60, 0.58, 0.54)]); y = 1.6;
    const tiers = [[7.2, 3.8], [6.2, 3.4], [5.2, 3.0], [4.2, 2.7]];
    for (const [w, h] of tiers) {
      parts.push([new THREE.BoxGeometry(w, h, w).translate(0, y + h / 2, 0), sc(0.66, 0.30, 0.20)]);
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) parts.push([new THREE.CylinderGeometry(0.22, 0.22, h, 6).translate(sx * w * 0.5, y + h / 2, sz * w * 0.5), sc(0.55, 0.12, 0.08)]);
      parts.push([new THREE.BoxGeometry(w + 0.3, 0.5, w + 0.3).translate(0, y + h * 0.42, 0), sc(0.85, 0.80, 0.70)]);
      parts.push([new THREE.CylinderGeometry(w * 0.45, w * 0.95, 1.6, 4, 1).rotateY(Math.PI / 4).translate(0, y + h + 0.7, 0), sc(0.14, 0.15, 0.17)]);
      y += h + 1.4;
    }
    parts.push([new THREE.ConeGeometry(2.6, 2.6, 4).rotateY(Math.PI / 4).translate(0, y + 1.4, 0), sc(0.14, 0.15, 0.17)]);
    parts.push([new THREE.SphereGeometry(0.45, 10, 8).translate(0, y + 3.2, 0), sc(0.80, 0.62, 0.25)]);
    const geo = merged(parts); const span = baseAt0(geo);
    scene.add(instanced(geo, stoneMat, [{ x: W.TOWER.x, y: G0 + 1.4, z: W.TOWER.z, ry: 0.2, birth: 10.9, dur: 1.5, span }]));
  }
  // 花窗（圆洞门）墙：洞口中心精确放在摄影机路径上
  {
    const c = cameraAtZ(W.WALL_Z, 14.0, 15.8); const [cx, cy] = c.pos;
    const r = 3.3, cyc = Math.max(r + 0.2, cy);
    const top = cyc + r + 1.4;
    const s = new THREE.Shape(); s.moveTo(-70, 0); s.lineTo(70, 0); s.lineTo(70, top); s.lineTo(-70, top); s.closePath();
    const hole = new THREE.Path(); hole.absarc(0, cyc, r, 0, Math.PI * 2, true); s.holes.push(hole);
    const g = new THREE.ExtrudeGeometry(s, { depth: 0.9, bevelEnabled: false, curveSegments: 48 }).translate(0, 0, -0.45);
    const ring = new THREE.TorusGeometry(r, 0.22, 10, 48).translate(0, cyc, 0);
    const cap = new THREE.BoxGeometry(141, 0.5, 1.8).translate(0, top + 0.2, 0);
    const geo = merged([[g, sc(0.93, 0.92, 0.89)], [ring, sc(0.35, 0.36, 0.38)], [cap, sc(0.15, 0.16, 0.18)]]); const span = baseAt0(geo);
    scene.add(instanced(geo, stoneMat, [{ x: cx, y: G0 - 0.05, z: W.WALL_Z, birth: 11.8, dur: 1.2, span }]));
  }
}

// =============================================================================
function addCity(scene, R, sampleH) {
  const glassMat = patch(new THREE.MeshStandardMaterial({ roughness: 0.18, metalness: 0.75, envMapIntensity: 1.25 }), 'reveal', {
    key: 'glass',
    colorFrag: `{ float d = (vFront - vLocalY);  // 主体结构 → 外立面 → 玻璃幕墙
      float hc = abs(vNW.x) > 0.5 ? vWP.z : vWP.x; if (abs(vNW.y) > 0.5) hc = vWP.x + vWP.z;
      vec2 g = abs(fract(vec2(hc/1.6, vWP.y/1.25)) - 0.5);
      float frame = step(0.42, max(g.x*0.9, g.y));
      float glassStage = smoothstep(0.06, 0.22, d);
      vec3 concrete = toLin(vec3(0.62,0.62,0.60));
      vec3 glass = diffuseColor.rgb * (0.85 + 0.25*vnoise(vec2(floor(hc/1.6), floor(vWP.y/1.25))));
      vec3 fr = toLin(vec3(0.75,0.77,0.78));
      diffuseColor.rgb = mix(mix(concrete, fr, frame), mix(glass, fr, frame), glassStage);
      ybGlass = glassStage * (1. - frame); }`,
    fragHead: `float ybGlass = 0.;`,
    roughFrag: `roughnessFactor = mix(0.75, 0.08, ybGlass);`,
    metalFrag: `metalnessFactor = mix(0.05, 0.85, ybGlass);`,
  });
  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
  const cyl = new THREE.CylinderGeometry(0.5, 0.5, 1, 20).translate(0, 0.5, 0);
  const boxes = [], cyls = [];
  const glassCols = [sc(0.35, 0.52, 0.62), sc(0.42, 0.58, 0.60), sc(0.60, 0.64, 0.66), sc(0.30, 0.44, 0.55), sc(0.62, 0.58, 0.50)];
  const cityBirth = (z) => GROW.cityStart + Math.min(1, Math.max(0, (-z - 1060) / 480)) * (GROW.cityEnd - GROW.cityStart - GROW.buildingDur) + R() * 0.35;
  const LM = { sphere: null, theatre: null, lotus: null };
  const zS = -1222, zT = -1262, zL = -1305;
  LM.sphere = [W.riverX(zS) + W.RIVER_HALF + 22, zS];
  LM.theatre = [W.riverX(zT) + W.RIVER_HALF + 18, zT];
  LM.lotus = [W.riverX(zL) - W.RIVER_HALF - 48, zL];
  const free = (x, z, r) => !(Math.hypot(x - LM.sphere[0], z - LM.sphere[1]) < 20 + r || Math.hypot(x - LM.theatre[0], z - LM.theatre[1]) < 20 + r || Math.hypot(x - LM.lotus[0], z - LM.lotus[1]) < 42 + r);
  for (let z = -1075; z > -1600; z -= 15) {
    for (const side of [1, -1]) {
      const edge = W.riverX(z) + side * (W.RIVER_HALF + 9);
      for (let k = 0; k < 14; k++) {
        const x = edge + side * (k * 15 + R() * 4);
        if (Math.abs(x) > 240) break;
        const zz = z + (R() - 0.5) * 5;
        const w = 6 + R() * 6, dpt = 6 + R() * 6;
        if (!free(x, zz, w)) continue;
        if (Math.abs(zz + 1470) < 10 && k < 3) continue;
        const cbd = side > 0 ? Math.exp(-(((zz + 1255) / 120) ** 2)) * Math.exp(-k / 6) : Math.exp(-(((zz + 1420) / 140) ** 2)) * Math.exp(-k / 5) * 0.6;
        let h = 8 + R() * 14 + cbd * (35 + R() * 45);
        if (R() < 0.25) h *= 0.5;
        const birth = cityBirth(zz) + k * 0.06, dur = GROW.buildingDur * (0.7 + h / 120);
        const color = glassCols[Math.floor(R() * glassCols.length)];
        if (R() < 0.22 && h > 25) cyls.push({ x, y: G0 - 0.1, z: zz, sx: w, sy: h, sz: w, birth, dur, color });
        else boxes.push({ x, y: G0 - 0.1, z: zz, ry: (R() - 0.5) * 0.25, sx: w, sy: h, sz: dpt, birth, dur, color });
        // 塔冠/裙房
        if (h > 45 && R() < 0.6) boxes.push({ x, y: G0 - 0.1, z: zz, ry: 0, sx: w * 1.8, sy: 6, sz: dpt * 1.8, birth: birth - 0.2, dur: 0.8, color: glassCols[2] });
      }
    }
  }
  scene.add(instanced(box, glassMat, boxes), instanced(cyl, glassMat, cyls));

  // 杭州国际会议中心：金色球体
  const goldMat = patch(new THREE.MeshStandardMaterial({ color: sc(0.86, 0.66, 0.30), roughness: 0.22, metalness: 0.9, envMapIntensity: 1.3 }), 'reveal', {
    key: 'gold', colorFrag: `{ vec3 n = normalize(vWP - vec3(${LM.sphere[0].toFixed(2)}, 13.0, ${LM.sphere[1].toFixed(2)})); float a = atan(n.z, n.x); float b = asin(clamp(n.y,-1.,1.));
      vec2 g = abs(fract(vec2(a*14./3.1416, b*10./3.1416)) - 0.5); diffuseColor.rgb *= 0.75 + 0.3*step(0.08, min(g.x, g.y)); }`,
  });
  {
    const podium = new THREE.CylinderGeometry(20, 21, 4, 48).translate(0, 2, 0);
    const sphere = new THREE.SphereGeometry(10, 48, 32).translate(0, 13, 0);
    const geo = mergeGeometries([clean(podium), clean(sphere)]); const span = baseAt0(geo);
    scene.add(instanced(geo, goldMat, [{ x: LM.sphere[0], y: G0 - 0.1, z: LM.sphere[1], birth: 18.75, dur: 1.5, span }]));
  }
  // 杭州大剧院：弯月形玻璃壳
  {
    const shell = new THREE.SphereGeometry(14, 48, 24, Math.PI * 0.08, Math.PI * 0.84, 0, Math.PI / 2).scale(1.0, 0.85, 1.5).rotateY(Math.PI / 2);
    const geo = mergeGeometries([clean(shell), clean(new THREE.CylinderGeometry(13, 13.5, 1.2, 40).translate(0, 0.6, 0))]); const span = baseAt0(geo);
    scene.add(instanced(geo, glassMat, [{ x: LM.theatre[0], y: G0 - 0.1, z: LM.theatre[1], birth: 18.95, dur: 1.5, span, color: sc(0.72, 0.76, 0.78) }]));
  }
  // 奥体中心“大莲花”：28 片花瓣
  {
    const petals = []; const NP = 28;
    for (let i = 0; i < NP; i++) {
      const a = i / NP * Math.PI * 2;
      const p = new THREE.SphereGeometry(1, 16, 12, 0, Math.PI, 0, Math.PI).scale(5.5, 15, 3.2).rotateX(-0.25)
        .translate(0, 13, 0).rotateZ(0).rotateX(0);
      p.rotateY(-a + Math.PI / 2); p.translate(Math.cos(a) * 30, 0, Math.sin(a) * 30);
      petals.push(clean(p));
      const p2 = new THREE.SphereGeometry(1, 12, 10, 0, Math.PI, 0, Math.PI).scale(4, 10, 2.5).rotateX(-0.35).translate(0, 8, 0);
      p2.rotateY(-a - Math.PI / NP + Math.PI / 2); p2.translate(Math.cos(a + Math.PI / NP) * 33, 0, Math.sin(a + Math.PI / NP) * 33);
      petals.push(clean(p2));
    }
    petals.push(clean(new THREE.CylinderGeometry(27, 31, 3, 56).translate(0, 1.5, 0)));
    const geo = mergeGeometries(petals); const span = baseAt0(geo);
    const lotusMat = patch(new THREE.MeshStandardMaterial({ color: sc(0.86, 0.88, 0.90), roughness: 0.3, metalness: 0.55, envMapIntensity: 1.1 }), 'reveal', { key: 'lotus',
      colorFrag: `diffuseColor.rgb *= 0.85 + 0.2*step(0.45, fract(vWP.y*1.2 + atan(vWP.z - ${LM.lotus[1].toFixed(1)}, vWP.x - ${LM.lotus[0].toFixed(1)})*9.));` });
    scene.add(instanced(geo, lotusMat, [{ x: LM.lotus[0], y: G0 - 0.1, z: LM.lotus[1], birth: 19.4, dur: 1.8, span }]));
  }
  // 钱塘江斜拉桥
  {
    const zB = -1470, xB = W.riverX(zB);
    const parts = [[new THREE.BoxGeometry(W.RIVER_HALF * 2 + 40, 1.0, 7).translate(0, 7.5, 0), sc(0.70, 0.70, 0.68)]];
    for (const px of [-22, 22]) {
      parts.push([new THREE.BoxGeometry(1.6, 34, 1.6).translate(px, 17, -4), sc(0.85, 0.85, 0.83)]);
      parts.push([new THREE.BoxGeometry(1.6, 34, 1.6).translate(px, 17, 4), sc(0.85, 0.85, 0.83)]);
      parts.push([new THREE.BoxGeometry(1.8, 1.5, 9.6).translate(px, 31, 0), sc(0.85, 0.85, 0.83)]);
      parts.push([new THREE.CylinderGeometry(2.0, 2.4, 7, 12).translate(px, 3.5 - 4, 0), sc(0.6, 0.6, 0.58)]);
      for (let k = 1; k <= 7; k++) for (const s of [-1, 1]) for (const zz of [-3.4, 3.4]) {
        const ax = px, ay = 30 - k * 1.2, bx = px + s * k * 2.6, by = 8;
        const len = Math.hypot(bx - ax, by - ay); // 自塔向下的拉索
        const g = new THREE.CylinderGeometry(0.06, 0.06, len, 4); g.translate(0, -len / 2, 0); g.rotateZ(Math.atan2(bx - ax, ay - by)); g.translate(ax, ay, zz);
        parts.push([g, sc(0.9, 0.9, 0.9)]);
      }
    }
    const geo = merged(parts); const span = baseAt0(geo);
    const bm = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0.2 }), 'reveal', { key: 'bridge' });
    scene.add(instanced(geo, bm, [{ x: xB, y: -4.1, z: zB, birth: 19.6, dur: 1.6, span }]));
  }
}

// =============================================================================
function addClouds(scene, R) {
  const list = [];
  const push = (x, y, z, s, a = 1) => list.push({ x, y, z, s, a, r: R() });
  // 山间云雾（开场隆起时）
  for (let i = 0; i < 40; i++) push((R() - 0.5) * 220, 10 + R() * 30, -40 - R() * 240, 30 + R() * 50, 0.45);
  // 茶山云层（16.6–18.2 穿越）
  for (let i = 0; i < 34; i++) push(-70 + R() * 140, 20 + R() * 34, -890 - R() * 120, 16 + R() * 22, 0.6);
  // 最终升空：两侧掠过
  for (let i = 0; i < 22; i++) { const tt = 24.7 + R() * 1.1; const c = sampleCamera(tt); const side = R() < 0.5 ? -1 : 1; push(c.pos[0] + side * (25 + R() * 40) + (R() - 0.5) * 20, c.pos[1] + (R() - 0.5) * 40, c.pos[2] + (R() - 0.5) * 50, 35 + R() * 40, 0.85); }
  // 全景薄雾带
  

  const geo = new THREE.PlaneGeometry(1, 1);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, fog: false,
    uniforms: { uFogColor: { value: new THREE.Color() }, uFogDensity: { value: 0 }, uTime: U.uTime, uColorFront: U.uColorFront, uEdgeInk: U.uEdgeInk, uInkGlobal: U.uInkGlobal },
    vertexShader: `attribute vec4 aC; varying vec2 vUv; varying float vA; varying vec3 vWP; varying float vR; varying float vDist;
      void main(){ vUv = uv; vec4 mv = viewMatrix * vec4(aC.xyz, 1.); float s = aC.w; mv.xy += position.xy * s;
        vWP = aC.xyz; vR = fract(aC.x*0.137 + aC.z*0.071); vDist = -mv.z; gl_Position = projectionMatrix * mv; vA = 1.; }`,
    fragmentShader: GLSL_COMMON + `uniform vec3 uFogColor; uniform float uFogDensity; varying vec2 vUv; varying float vA; varying vec3 vWP; varying float vR; varying float vDist;
      void main(){ vec2 p = vUv - 0.5; float r = length(p)*2.;
        float n = fbm(p*3. + vR*17. + uTime*0.03);
        float a = smoothstep(1.0, 0.2, r + (n-0.5)*0.9);
        a *= smoothstep(6.0, 30.0, vDist) * 0.5;
        float c = colorAmt(vWP);
        vec3 lit = mix(vec3(0.90,0.91,0.93), vec3(1.0,0.98,0.94), smoothstep(0.3,0.7,n));
        vec3 inkc = mix(paperCol(vWP.xz,1.), toLin(vec3(0.6,0.6,0.62)), smoothstep(0.55,0.95,r + (n-0.5)*0.6)*0.5);
        vec3 col = mix(inkc, lit, c);
        float ff = 1. - exp(-uFogDensity*uFogDensity*vDist*vDist);
        gl_FragColor = vec4(mix(col, uFogColor, ff), a); }`,
  });
  const ig = new THREE.InstancedBufferGeometry(); ig.index = geo.index; ig.attributes.position = geo.attributes.position; ig.attributes.uv = geo.attributes.uv;
  const aC = new Float32Array(list.length * 4); ig.setAttribute('aC', new THREE.InstancedBufferAttribute(aC, 4)); ig.instanceCount = list.length;
  const mesh = new THREE.Mesh(ig, mat); mesh.frustumCulled = false; mesh.renderOrder = 5; scene.add(mesh);
  // 外加：各段需要淡入淡出的透明度 a 编码进尺寸外的通道（此处按距离排序以减少透明叠加瑕疵）
  const order = list.map((_, i) => i); const v = new THREE.Vector3();
  function update(camera) {
    const cp = camera.position;
    order.sort((a, b) => { const A = list[a], B = list[b]; return ((B.x - cp.x) ** 2 + (B.y - cp.y) ** 2 + (B.z - cp.z) ** 2) - ((A.x - cp.x) ** 2 + (A.y - cp.y) ** 2 + (A.z - cp.z) ** 2); });
    order.forEach((idx, i) => { const c = list[idx]; aC[i * 4] = c.x; aC[i * 4 + 1] = c.y; aC[i * 4 + 2] = c.z; aC[i * 4 + 3] = c.s * Math.sqrt(c.a); });
    ig.attributes.aC.needsUpdate = true;
  }
  return { update, mats: [mat] };
}
