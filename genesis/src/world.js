// The living part of the miniature world: water with planar reflections, waterfalls, pines, pavilions.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { mulberry32, makeNoise, clamp, lerp, smoother, sstep, ssstep, EV, FPS } from './core.js';
import { shared } from './materials.js';
import { EXTENT, WATER_Y, RIVER, CASCADE, polyDist } from './terrain.js';
import { DISC_R } from './rig.js';
import { cameraAt } from './camera.js';

function makeSampler(terrain) {
  const { N, A, X } = terrain, step = 2 * EXTENT / N;
  const bil = (arr, ch, x, z) => { const fx = clamp((x + EXTENT) / step - 0.5, 0, N - 1.001), fz = clamp((z + EXTENT) / step - 0.5, 0, N - 1.001), i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j, o = (j * N + i) * 4 + ch;
    return lerp(lerp(arr[o], arr[o + 4], u), lerp(arr[o + N * 4], arr[o + N * 4 + 4], u), v); };
  const H = (x, z) => bil(A, 0, x, z), start = (x, z) => bil(A, 3, x, z), dur = (x, z) => bil(X, 0, x, z) / 255 * 2;
  const growth = (x, z, t) => smoother((t - start(x, z)) / Math.max(dur(x, z), 0.05));
  return { H, start, dur, growth, heightAt: (x, z, t) => H(x, z) * growth(x, z, t), water: (x, z) => bil(X, 2, x, z) / 255, thin: (x, z) => bil(X, 1, x, z) / 255, slope: (x, z) => Math.hypot(bil(A, 1, x, z), bil(A, 2, x, z)) };
}

// ---------------- pines ----------------
function pineGeometry(seed, detail = 2) {
  const rnd = mulberry32(seed), nz = makeNoise(seed), parts = [];
  const paint = (g, fn) => { const p = g.attributes.position, c = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { const col = fn(p.getX(i), p.getY(i), p.getZ(i)); c[i * 3] = col[0]; c[i * 3 + 1] = col[1]; c[i * 3 + 2] = col[2]; } g.setAttribute('color', new THREE.BufferAttribute(c, 3)); g.deleteAttribute('uv'); return g.index ? g.toNonIndexed() : g; };
  // leaning, tapering trunk
  const lean = [(rnd() - 0.5) * 0.3, (rnd() - 0.5) * 0.3], bend = [(rnd() - 0.5) * 0.25, (rnd() - 0.5) * 0.25];
  const axis = (h) => [lean[0] * h + bend[0] * Math.sin(h * 3.1), h, lean[1] * h + bend[1] * Math.sin(h * 2.6 + 1)];
  const trunk = new THREE.CylinderGeometry(1, 1, 1, detail > 1 ? 7 : 5, detail > 1 ? 6 : 3, true); { const p = trunk.attributes.position; for (let i = 0; i < p.count; i++) { const h = p.getY(i) + 0.5, r = lerp(0.05, 0.012, h), a = axis(h * 0.96); p.setXYZ(i, a[0] + p.getX(i) * r, a[1], a[2] + p.getZ(i) * r); } trunk.computeVertexNormals(); }
  parts.push(paint(trunk, (x, y) => [0.16 - 0.05 * y, 0.085, 0.05]));
  // layered needle pads, the way pines are drawn in Song painting
  const tiers = detail > 1 ? 6 + Math.floor(rnd() * 3) : 4 + Math.floor(rnd() * 2);
  for (let i = 0; i < tiers; i++) {
    const f = i / (tiers - 1), h = 0.4 + 0.58 * f, R = 0.4 * (1 - 0.62 * f) * (0.85 + 0.3 * rnd()), pads = i === tiers - 1 ? 1 : 2 + Math.floor(rnd() * 2), a0 = rnd() * 6.283;
    for (let k = 0; k < pads; k++) {
      const a = a0 + k * 6.283 / pads + (rnd() - 0.5) * 0.8, off = pads === 1 ? 0 : R * (0.35 + 0.3 * rnd()), c = axis(h), pr = R * (0.55 + 0.3 * rnd());
      const g = new THREE.IcosahedronGeometry(1, detail), p = g.attributes.position, tx = (rnd() - 0.5) * 0.5, tz = (rnd() - 0.5) * 0.5, thick = 0.085 + 0.05 * rnd();
      for (let v = 0; v < p.count; v++) { let x = p.getX(v), y = p.getY(v), z = p.getZ(v); const n = 1 + 0.42 * nz.n3(x * 2.3 + i * 3, y * 2.3 + k, z * 2.3) + 0.16 * nz.n3(x * 6 + k, y * 6, z * 6 + i); x *= pr * n; z *= pr * 0.8 * n;
        y = y * thick * (y > 0 ? 1.6 : 0.55) * n - 0.11 * Math.hypot(x, z) + tx * x + tz * z; p.setXYZ(v, c[0] + Math.cos(a) * off + x, c[1] + y, c[2] + Math.sin(a) * off + z); }
      g.computeVertexNormals();
      const base = c[1]; parts.push(paint(g, (x, y, z) => { const up = clamp((y - base) / 0.08 + 0.5, 0, 1), s = 0.7 + 0.35 * rnd(); return [0.012 * s + 0.022 * up, (0.05 + 0.105 * up) * s, (0.04 + 0.05 * up) * s]; }));
    }
  }
  const g = mergeGeometries(parts); g.computeBoundingSphere(); return g;
}

// ---------------- classical architecture ----------------
function roofGeometry(n, R, h, up, sx = 1) {
  const seg = n * 12, rows = 10, pos = [], idx = [], w = Math.PI / n;
  for (let j = 0; j <= rows; j++) { const s = j / rows; for (let i = 0; i <= seg; i++) { const th = i / seg * Math.PI * 2, a = ((th % (2 * w)) + 2 * w) % (2 * w) - w, rho = Math.cos(w) / Math.cos(a), corner = Math.pow(Math.abs(a) / w, 2.4);
    const rad = R * s * rho, y = h * (0.7 * Math.pow(1 - s, 2.3) + 0.3 * (1 - s)) + up * corner * s * s * s; pos.push(Math.cos(th + w) * rad * sx, y, Math.sin(th + w) * rad); } }
  for (let j = 0; j < rows; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + seg + 1; idx.push(a, a + 1, b, b, a + 1, b + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
}
function buildingKit() {
  const roof = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(0.02, 0.11, 0.13), roughness: 0.32, metalness: 0, clearcoat: 0.7, clearcoatRoughness: 0.2, side: THREE.DoubleSide });
  const gold = new THREE.MeshStandardMaterial({ color: new THREE.Color(1.0, 0.72, 0.3), roughness: 0.3, metalness: 1 });
  const wood = new THREE.MeshStandardMaterial({ color: new THREE.Color(0.42, 0.035, 0.02), roughness: 0.45, metalness: 0 });
  const stone = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(0.72, 0.78, 0.72), roughness: 0.42, metalness: 0, clearcoat: 0.3, clearcoatRoughness: 0.3 });
  const mesh = (g, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; return o; };
  const finial = (h) => new THREE.LatheGeometry([[0, 0], [0.11, 0.0], [0.13, 0.08], [0.06, 0.16], [0.1, 0.3], [0.05, 0.42], [0.07, 0.52], [0.02, 0.7], [0, 1]].map(p => new THREE.Vector2(p[0] * h, p[1] * h)), 16);
  const ridges = (grp, n, R, h, up, y, sx = 1) => { const w = Math.PI / n; for (let i = 0; i < n; i++) { const th = (i + 0.5) * 2 * w + w - w, pts = []; for (let j = 0; j <= 8; j++) { const s = j / 8, rad = R * s; pts.push(new THREE.Vector3(Math.cos(i * 2 * w) * rad * sx, y + h * (0.7 * Math.pow(1 - s, 2.3) + 0.3 * (1 - s)) + up * s * s * s + 0.006, Math.sin(i * 2 * w) * rad)); }
    grp.add(mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 10, R * 0.03, 5), gold)); } };
  function pavilion(n = 6) { // unit: eave radius 1
    const g = new THREE.Group();
    g.add(mesh(new THREE.CylinderGeometry(1.0, 1.06, 0.12, n), stone, 0, 0.06, 0), mesh(new THREE.CylinderGeometry(0.84, 0.88, 0.1, n), stone, 0, 0.17, 0));
    for (let i = 0; i < n; i++) { const a = (i + 0.5) * Math.PI * 2 / n + Math.PI / n - Math.PI / n; g.add(mesh(new THREE.CylinderGeometry(0.045, 0.05, 0.78, 8), wood, Math.cos(i * 2 * Math.PI / n) * 0.66, 0.61, Math.sin(i * 2 * Math.PI / n) * 0.66)); }
    g.add(mesh(new THREE.CylinderGeometry(0.72, 0.72, 0.07, n, 1, true), wood, 0, 0.97, 0));
    const r1 = mesh(roofGeometry(n, 1.18, 0.5, 0.2), roof, 0, 0.98, 0); r1.rotation.y = -Math.PI / n; g.add(r1); ridges(g, n, 1.18, 0.5, 0.2, 0.98);
    g.add(mesh(new THREE.CylinderGeometry(0.34, 0.36, 0.2, n), wood, 0, 1.36, 0));
    const r2 = mesh(roofGeometry(n, 0.66, 0.42, 0.14), roof, 0, 1.44, 0); r2.rotation.y = -Math.PI / n; g.add(r2); ridges(g, n, 0.66, 0.42, 0.14, 1.44);
    g.add(mesh(finial(0.42), gold, 0, 1.84, 0)); g.userData.height = 2.3; return g;
  }
  function pagoda() { // unit: base radius 1
    const g = new THREE.Group(); let y = 0.0, r = 1.0; g.add(mesh(new THREE.CylinderGeometry(1.25, 1.32, 0.18, 8), stone, 0, 0.09, 0)); y = 0.18;
    for (let k = 0; k < 5; k++) { const bh = 0.62 - k * 0.05; g.add(mesh(new THREE.CylinderGeometry(r * 0.6, r * 0.64, bh, 8), k % 2 ? stone : wood, 0, y + bh / 2, 0)); y += bh;
      const rf = mesh(roofGeometry(8, r * 1.12, 0.26, 0.12), roof, 0, y, 0); rf.rotation.y = -Math.PI / 8; g.add(rf); ridges(g, 8, r * 1.12, 0.26, 0.12, y); y += 0.2; r *= 0.84; }
    g.add(mesh(finial(0.8), gold, 0, y + 0.02, 0)); g.userData.height = y + 0.85; return g;
  }
  function hall() { // unit: half width 1
    const g = new THREE.Group(); const box = (w, h, d, m, y) => g.add(mesh(new THREE.BoxGeometry(w, h, d), m, 0, y, 0));
    box(2.5, 0.14, 1.7, stone, 0.07); box(2.2, 0.1, 1.45, stone, 0.19);
    for (const x of [-0.95, -0.32, 0.32, 0.95]) for (const z of [-0.55, 0.55]) g.add(mesh(new THREE.CylinderGeometry(0.05, 0.055, 0.62, 8), wood, x, 0.55, z));
    box(1.75, 0.5, 0.9, wood, 0.52); box(2.05, 0.07, 1.25, wood, 0.86);
    const r1 = mesh(roofGeometry(4, 1.0, 0.42, 0.2, 1.62), roof, 0, 0.88, 0); r1.rotation.y = -Math.PI / 4; g.add(r1);
    box(1.2, 0.2, 0.62, wood, 1.2); const r2 = mesh(roofGeometry(4, 0.6, 0.4, 0.14, 1.75), roof, 0, 1.28, 0); r2.rotation.y = -Math.PI / 4; g.add(r2);
    g.add(mesh(new THREE.CylinderGeometry(0.035, 0.035, 1.3, 6), gold, 0, 1.69, 0)); g.children[g.children.length - 1].rotation.z = Math.PI / 2; g.userData.height = 1.8; return g;
  }
  return { pavilion, pagoda, hall };
}

// ---------------- falling water ----------------
function ribbonGeometry(center, width, nS = 80, nU = 6, bulge = 0.25) {
  const pos = [], uv = [], len = [], idx = []; let acc = 0, prev = null;
  for (let i = 0; i <= nS; i++) { const s = i / nS, c = center(s), c2 = center(Math.min(1, s + 0.01)), tan = new THREE.Vector3().subVectors(c2, c).normalize(); if (i === nS) tan.subVectors(c, center(s - 0.01)).normalize();
    const side = new THREE.Vector3().crossVectors(tan, new THREE.Vector3(0, 1, 0)); if (side.lengthSq() < 1e-4) side.set(1, 0, 0); side.normalize(); const nrm = new THREE.Vector3().crossVectors(side, tan).normalize();
    if (prev) acc += c.distanceTo(prev); prev = c.clone(); const w = width(s);
    for (let j = 0; j <= nU; j++) { const u = j / nU * 2 - 1; pos.push(c.x + side.x * u * w / 2 + nrm.x * bulge * w * (1 - u * u), c.y + side.y * u * w / 2 + nrm.y * bulge * w * (1 - u * u), c.z + side.z * u * w / 2 + nrm.z * bulge * w * (1 - u * u)); uv.push(j / nU, s); len.push(acc); } }
  for (let i = 0; i < nS; i++) for (let j = 0; j < nU; j++) { const a = i * (nU + 1) + j, b = a + nU + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setAttribute('aLen', new THREE.Float32BufferAttribute(len, 1)); g.setIndex(idx); return g;
}
const FALL_FRAG = /* glsl */`
uniform sampler2D uNoiseT; uniform float uTime; uniform float uFront; uniform float uOpacity; uniform vec3 uLight; uniform float uSpray; uniform float uSpeed;
varying vec2 vUv; varying float vLen;
void main(){
  float s = vUv.y, u = vUv.x; if (s > uFront) discard;
  float streak = texture2D(uNoiseT, vec2(u * 1.3, vLen * 0.10 - uTime * 0.42 * uSpeed)).r;
  float fine = texture2D(uNoiseT, vec2(u * 5.0, vLen * 0.42 - uTime * 1.05 * uSpeed)).g;
  float body = smoothstep(0.3, 0.72, streak * 0.6 + fine * 0.5);
  float edge = smoothstep(0.0, 0.22, u) * smoothstep(1.0, 0.78, u);
  float spray = smoothstep(0.25, 1.0, s) * uSpray;
  float a = edge * smoothstep(0.0, 0.025, s) * (1.0 - smoothstep(uFront - 0.1, uFront, s));
  a *= mix(mix(0.5, 0.95, body), body * body, spray) * (1.0 - 0.9 * smoothstep(0.35, 1.0, s) * uSpray);
  gl_FragColor = vec4(uLight * (0.5 + 0.7 * body), a * uOpacity);
}`;

const WATER_FRAG = /* glsl */`
uniform sampler2D uTerA; uniform sampler2D uTerX; uniform sampler2D uNoiseT; uniform sampler2D tRefl; uniform mat4 uReflM; uniform float uHasRefl;
uniform float uTime; uniform float uExtent; uniform vec3 uSunPos; uniform vec3 uSunCol; uniform vec3 uMoonPos; uniform vec3 uMoonCol; uniform vec3 uAmbient;
varying vec3 vW;
void main(){
  vec2 tuv = vW.xz / (2.0 * uExtent) + 0.5; vec4 tA = texture2D(uTerA, tuv); vec4 tX = texture2D(uTerX, tuv);
  float g = clamp((uTime - tA.a) / max(tX.r * 2.0, 0.05), 0.0, 1.0); g = g * g * g * (g * (g * 6.0 - 15.0) + 10.0);
  float depth = ${WATER_Y.toFixed(4)} - tA.r * g; if (depth <= 0.0005 || tX.b < 0.02) discard;
  // ripples: slow cross-chop on the lake, directional drift where the river runs
  float river = smoothstep(1.9, 2.6, vW.x) * step(0.0, vW.x);
  vec2 fl = mix(vec2(0.012, 0.007), vec2(0.34, 0.07), river) * uTime;
  vec2 e = vec2(0.006, 0.0); vec2 p1 = vW.xz * 1.1 - fl, p2 = vW.xz * 3.3 * vec2(1.0, 1.25) - fl * 2.1 + 0.4;
  float h0 = texture2D(uNoiseT, p1).r + 0.45 * texture2D(uNoiseT, p2).g, hx = texture2D(uNoiseT, p1 + e.xy).r + 0.45 * texture2D(uNoiseT, p2 + e.xy * 2.0).g, hz = texture2D(uNoiseT, p1 + e.yx).r + 0.45 * texture2D(uNoiseT, p2 + e.yx * 2.0).g;
  vec3 n = normalize(vec3(-(hx - h0) * mix(0.9, 1.3, river), 1.0, -(hz - h0) * mix(0.9, 1.3, river)));
  vec3 V = normalize(cameraPosition - vW); float nv = max(dot(n, V), 0.0); float fres = 0.02 + 0.98 * pow(1.0 - nv, 5.0);
  vec4 rc = uReflM * vec4(vW + vec3(n.x, 0.0, n.z) * 0.55, 1.0); vec3 refl = texture2D(tRefl, clamp(rc.xy / rc.w, 0.001, 0.999)).rgb * uHasRefl;
  refl = mix(vec3(0.012, 0.016, 0.03), refl, uHasRefl);
  vec3 Ls = uSunPos - vW; float ds = length(Ls); Ls /= ds; vec3 sunE = uSunCol / pow(max(ds, 0.6), 1.2);
  vec3 Lm = uMoonPos - vW; float dm = length(Lm); Lm /= dm; vec3 moonE = uMoonCol / pow(max(dm, 0.6), 1.2);
  float shallow = exp(-depth * 22.0);
  vec3 body = mix(vec3(0.010, 0.060, 0.070), vec3(0.05, 0.22, 0.19), shallow) * (sunE * max(Ls.y, 0.0) * 0.5 + moonE * max(Lm.y, 0.0) * 0.5 + uAmbient);
  float spS = min(pow(max(dot(n, normalize(Ls + V)), 0.0), 800.0) * 3.0, 0.55), spM = min(pow(max(dot(n, normalize(Lm + V)), 0.0), 600.0) * 3.0, 0.6);
  float spark = smoothstep(0.72, 0.93, texture2D(uNoiseT, vW.xz * 13.0 + fl * 2.6).r);
  vec3 col = body * (1.0 - fres) + refl * fres * 0.92 + sunE * spS * (0.16 + 0.9 * spark) + moonE * spM * (0.2 + 0.8 * spark);
  // a pale line where water meets stone
  float foam = (1.0 - smoothstep(0.0, 0.014, depth)) * (0.5 + 0.5 * texture2D(uNoiseT, vW.xz * 6.0 + fl).b);
  col = mix(col, vec3(0.75, 0.82, 0.8) * (sunE * 0.2 + uAmbient * 3.0), foam * 0.5);
  float alpha = clamp(mix(0.5, 0.97, 1.0 - exp(-depth * 34.0)) + fres * 0.5 + foam * 0.2, 0.0, 1.0) * smoothstep(0.0005, 0.006, depth);
  gl_FragColor = vec4(col, alpha);
}`;

export function buildWorld(scene, terrain, renderer) {
  const root = new THREE.Group(); root.name = 'world'; scene.add(root); const S = makeSampler(terrain), rnd = mulberry32(77), nz = makeNoise(5);
  const W = renderer.domElement.width, H = renderer.domElement.height;

  // ---- water ----
  const waterU = { uTerA: shared.uTerA, uTerX: shared.uTerX, uNoiseT: shared.uNoiseT, tRefl: { value: null }, uReflM: { value: new THREE.Matrix4() }, uHasRefl: { value: 0 }, uTime: shared.uTime, uExtent: shared.uExtent,
    uSunPos: shared.uSunPos, uSunCol: shared.uSunCol, uMoonPos: shared.uMoonPos, uMoonCol: shared.uMoonCol, uAmbient: { value: new THREE.Color(0.05, 0.06, 0.08) } };
  const wg = new THREE.CircleGeometry(DISC_R + 0.14, 256); wg.rotateX(-Math.PI / 2);
  const water = new THREE.Mesh(wg, new THREE.ShaderMaterial({ uniforms: waterU, transparent: true, depthWrite: true,
    vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`, fragmentShader: WATER_FRAG }));
  water.position.y = WATER_Y; water.renderOrder = 5; water.visible = false; root.add(water);
  const rtRefl = new THREE.WebGLRenderTarget(Math.round(W / 2), Math.round(H / 2), { type: THREE.HalfFloatType }); waterU.tRefl.value = rtRefl.texture;
  const vcam = new THREE.PerspectiveCamera(), clipPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(WATER_Y - 0.004));
  const bias = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);

  // ---- waterfalls ----
  const fallMat = (o) => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { uNoiseT: shared.uNoiseT, uTime: shared.uTime, uFront: { value: 0 }, uOpacity: { value: 1 }, uLight: { value: new THREE.Color(1, 1, 1) }, uSpray: { value: o.spray }, uSpeed: { value: o.speed } },
    vertexShader: `attribute float aLen; varying vec2 vUv; varying float vLen; void main(){ vUv = uv; vLen = aLen; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`, fragmentShader: FALL_FRAG });
  // the river leaves the world through a spout in the rim and falls into the void
  const a = RIVER[RIVER.length - 2], b = RIVER[RIVER.length - 1], dl = Math.hypot(b[0] - a[0], b[1] - a[1]), dir = [(b[0] - a[0]) / dl, (b[1] - a[1]) / dl];
  let mouth = [a[0], a[1]]; for (let i = 0; i < 200; i++) { const p = [a[0] + dir[0] * i * 0.005, a[1] + dir[1] * i * 0.005]; if (Math.hypot(p[0], p[1]) > DISC_R + 0.06) { mouth = p; break; } }
  const FALL_T = 1.9, rimCenter = (s) => { const tau = s * FALL_T; return new THREE.Vector3(mouth[0] + dir[0] * 1.15 * tau, WATER_Y - 0.5 * 4.6 * tau * tau, mouth[1] + dir[1] * 1.15 * tau); };
  const rimFall = new THREE.Mesh(ribbonGeometry(rimCenter, (s) => 0.13 + 0.42 * s, 120, 8, 0.22), fallMat({ spray: 1, speed: 1 })); rimFall.renderOrder = 7; rimFall.visible = false; rimFall.frustumCulled = false; root.add(rimFall);
  // mountain cascade feeding the lake
  const cpts = []; { let acc = [0]; for (let i = 1; i < CASCADE.length; i++) acc.push(acc[i - 1] + Math.hypot(CASCADE[i][0] - CASCADE[i - 1][0], CASCADE[i][1] - CASCADE[i - 1][1]));
    for (let i = 0; i <= 60; i++) { const d = i / 60 * acc[acc.length - 1]; let k = 0; while (k < acc.length - 2 && d > acc[k + 1]) k++; const f = (d - acc[k]) / (acc[k + 1] - acc[k]); const x = lerp(CASCADE[k][0], CASCADE[k + 1][0], f), z = lerp(CASCADE[k][1], CASCADE[k + 1][1], f); cpts.push(new THREE.Vector3(x, Math.max(S.H(x, z), WATER_Y) + 0.014, z)); } }
  const ccurve = new THREE.CatmullRomCurve3(cpts);
  const cascade = new THREE.Mesh(ribbonGeometry((s) => ccurve.getPoint(clamp(s, 0, 1)), (s) => 0.045 + 0.035 * s, 100, 4, 0.12), fallMat({ spray: 0.35, speed: 0.55 })); cascade.renderOrder = 6; cascade.visible = false; root.add(cascade);

  // ---- pines ----
  const pineGeos = [pineGeometry(11, 1), pineGeometry(23, 1), pineGeometry(37, 2)], pineMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, metalness: 0, envMapIntensity: 0.7 });
  // needle texture: object-space noise breaks the pads into tufts so that close pines do not read as smooth blobs
  pineMat.onBeforeCompile = (sh) => { sh.uniforms.uNoiseT = shared.uNoiseT;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vPineP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvPineP = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vPineP; uniform sampler2D uNoiseT;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        { vec3 q = vPineP; float n1 = texture2D(uNoiseT, q.xz * 2.6 + q.y * 3.1).r, n2 = texture2D(uNoiseT, q.xz * 9.0 + q.y * 7.7 + 0.37).g, n3 = texture2D(uNoiseT, vec2(atan(q.z, q.x) * 1.9, q.y * 14.0)).b;
          float tuft = smoothstep(0.25, 0.75, n1 * 0.55 + n2 * 0.45); diffuseColor.rgb *= mix(0.32, 1.45, tuft) * (0.8 + 0.4 * n3); diffuseColor.rgb += vec3(0.02, 0.035, 0.0) * smoothstep(0.7, 0.95, n2); }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = clamp(roughnessFactor + (texture2D(uNoiseT, vPineP.xz * 9.0 + vPineP.y * 7.7 + 0.37).g - 0.5) * 0.4, 0.3, 1.0);'); };
  const path = []; for (let t = 9.0; t < 11.5; t += 0.03) path.push(cameraAt(t).pos);
  const sites = Object.values(terrain.sites), trees = [[], [], []];
  const tryAdd = (x, z, s, variant) => { const h = S.H(x, z); for (const P of path) if (Math.hypot(P[0] - x, P[2] - z) < 0.2 + s * 0.42 && h + s * 1.02 > P[1] - 0.2) return false; trees[variant].push({ x, z, h, s, rot: rnd() * 6.283, tilt: (rnd() - 0.5) * 0.12 }); return true; };
  for (let i = 0; i < 7000; i++) {
    const r = Math.sqrt(rnd()) * (DISC_R - 0.4), a = rnd() * 6.283, x = r * Math.cos(a), z = r * Math.sin(a), h = S.H(x, z);
    if (h < 0.035 || h > 2.4 || S.water(x, z) > 0.03 || S.slope(x, z) > 2.0) continue;
    if (sites.some((st) => Math.hypot(x - st.x, z - st.z) < st.r * 1.05)) continue;
    const grove = sstep(nz.fbm2(x * 0.9 + 7, z * 0.9, 3), -0.08, 0.2), ridge = sstep(S.thin(x, z), 0.52, 0.66), low = 1 - sstep(h, 0.3, 1.3);
    if (rnd() > 0.1 + 0.55 * grove * low + 0.3 * ridge) continue;
    tryAdd(x, z, (0.085 + 0.1 * rnd()) * (1 - 0.35 * sstep(h, 0.6, 2.0)), Math.floor(rnd() * 2));
  }
  // hero pines beside the flight path and the pavilions
  for (const [x, z, s] of [[-1.16, 2.6, 0.22], [-0.78, 2.3, 0.17], [0.75, 1.55, 0.2], [0.25, 3.05, 0.26], [-1.75, 1.35, 0.3], [-3.0, 2.55, 0.4], [-3.3, 3.5, 0.36], [1.25, 3.0, 0.22], [2.5, 3.5, 0.38], [1.9, 1.75, 0.3], [-2.75, 0.32, 0.3], [1.9, -0.85, 0.3], [5.45, 0.7, 0.26]]) trees[2].push({ x, z, h: S.H(x, z), s, rot: rnd() * 6.283, tilt: (rnd() - 0.5) * 0.1 });
  const pines = pineGeos.map((g, i) => { const m = new THREE.InstancedMesh(g, pineMat, trees[i].length); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.visible = false; root.add(m); return m; });
  for (const list of trees) for (const T of list) { T.start = S.start(T.x, T.z); T.dur = Math.max(S.dur(T.x, T.z), 0.05); }

  // ---- pavilions ----
  const kit = buildingKit(), st = terrain.sites, buildings = [];
  const place = (obj, site, scale, yaw) => { obj.scale.setScalar(scale); obj.rotation.y = yaw; obj.position.set(site.x, 0, site.z); obj.visible = false; root.add(obj); buildings.push({ obj, site, h: obj.userData.height * scale, start: S.start(site.x, site.z), dur: S.dur(site.x, site.z) }); };
  place(kit.pavilion(6), st.islandPavilion, 0.115, 0.4); place(kit.hall(), st.hall, 0.2, 0.55); place(kit.pagoda(), st.pagoda, 0.085, 0.2); place(kit.pavilion(4), st.cliffPavilion, 0.1, 0.9);

  const o = new THREE.Object3D(); let frozen = false;
  function update(t) {
    const on = t > 8.1;
    water.visible = t > 8.35;
    // pines ride up with the land and unfurl once it has mostly risen
    if (on && !(frozen && t > 12.2)) {
      for (let v = 0; v < 3; v++) { const list = trees[v], m = pines[v]; m.visible = true;
        for (let i = 0; i < list.length; i++) { const T = list[i], g = smoother((t - T.start) / T.dur), sp = ssstep(t, T.start + 0.5 * T.dur, T.start + T.dur + 0.55);
          o.position.set(T.x, T.h * g - 0.012, T.z); o.rotation.set(T.tilt, T.rot, 0); o.scale.set(T.s * (0.25 + 0.75 * sp) * Math.min(1, sp * 4), T.s * sp, T.s * (0.25 + 0.75 * sp) * Math.min(1, sp * 4)); o.updateMatrix(); m.setMatrixAt(i, o.matrix); }
        m.instanceMatrix.needsUpdate = true; }
      frozen = t > 12.2;
    } else if (!on) for (const m of pines) m.visible = false;
    // pavilions rise out of their shelves like stage machinery
    for (const B of buildings) { const g = smoother((t - B.start) / B.dur), rise = ssstep(t, B.start + 0.45 * B.dur, B.start + B.dur + 0.75); B.obj.visible = rise > 0.001; B.obj.position.y = B.site.y * g - (1 - rise) * B.h * 1.04 - 0.004; }
    // waterfalls
    const front = clamp((t - 10.78) * 0.62, 0, 1.2); rimFall.visible = front > 0.001; rimFall.material.uniforms.uFront.value = front;
    cascade.visible = t > 9.3; cascade.material.uniforms.uFront.value = clamp((t - 9.3) * 1.3, 0, 1.2); cascade.material.uniforms.uOpacity.value = 0.85;
    const sunE = shared.uSunCol.value, k = 0.007; rimFall.material.uniforms.uLight.value.setRGB(0.2 + sunE.r * k, 0.24 + sunE.g * k, 0.3 + sunE.b * k); cascade.material.uniforms.uLight.value.setRGB(0.3 + sunE.r * k * 2.2, 0.34 + sunE.g * k * 2.2, 0.38 + sunE.b * k * 2.2);
  }
  // planar reflection of everything above the water line
  const cp = new THREE.Vector3(), tg = new THREE.Vector3(), upv = new THREE.Vector3(), nrm = new THREE.Vector3(0, 1, 0), rot = new THREE.Matrix4();
  function preRender(scene, camera) {
    if (!water.visible) { waterU.uHasRefl.value = 0; return; }
    cp.setFromMatrixPosition(camera.matrixWorld); rot.extractRotation(camera.matrixWorld);
    tg.set(0, 0, -1).applyMatrix4(rot).add(cp); upv.set(0, 1, 0).applyMatrix4(rot);
    const mir = (v) => { v.y = 2 * WATER_Y - v.y; return v; };
    vcam.position.copy(mir(cp.clone())); upv.y = -upv.y; vcam.up.copy(upv); vcam.lookAt(mir(tg.clone()));
    vcam.fov = camera.fov; vcam.aspect = camera.aspect; vcam.near = camera.near; vcam.far = camera.far; vcam.updateProjectionMatrix(); vcam.updateMatrixWorld(true);
    waterU.uReflM.value.copy(bias).multiply(vcam.projectionMatrix).multiply(vcam.matrixWorldInverse);
    const wv = water.visible, rv = rimFall.visible, cv = cascade.visible; water.visible = rimFall.visible = cascade.visible = false;
    const prevClip = renderer.clippingPlanes; renderer.clippingPlanes = [clipPlane];
    renderer.setRenderTarget(rtRefl); renderer.clear(); renderer.render(scene, vcam);
    renderer.clippingPlanes = prevClip; water.visible = wv; rimFall.visible = rv; cascade.visible = cv; waterU.uHasRefl.value = 1;
  }
  return { root, water, rimFall, update, preRender, sampler: S, mouth, counts: trees.map(l => l.length) };
}
