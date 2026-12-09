// Sun, moon and the lighting rig.
import * as THREE from 'three';
import { DEG, mulberry32, makeNoise, sstep, ssstep, EV } from './core.js';
import { SUN_R, MOON_R, sunPos, moonPos, sunIgnite } from './rig.js';
import { shared, bronze } from './materials.js';
import { latheBand } from './armillary.js';

const SUN_VERT = /* glsl */`varying vec3 vP; varying vec3 vN; varying vec3 vV; void main(){ vP = position; vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position, 1.0); vV = -mv.xyz; gl_Position = projectionMatrix * mv; }`;
const SUN_FRAG = /* glsl */`
uniform float uIgnite; uniform float uTime; uniform float uPower; uniform sampler2D uNoiseT; uniform sampler2D uPat;
varying vec3 vP; varying vec3 vN; varying vec3 vV;
void main(){
  vec3 n = normalize(vN); float mu = max(dot(n, normalize(vV)), 0.0); vec3 p = normalize(vP);
  vec2 uv = vec2(atan(p.z, p.x) * 0.15915494 + 0.5, acos(clamp(p.y, -1.0, 1.0)) * 0.31830989);
  float n1 = texture2D(uNoiseT, uv * vec2(3.0, 1.5) + vec2(uTime * 0.010, 0.0)).r;
  float n2 = texture2D(uNoiseT, uv * vec2(9.0, 4.5) - vec2(uTime * 0.016, uTime * 0.007)).g;
  float gran = n1 * 0.62 + n2 * 0.38;
  float cracks = smoothstep(0.5, 0.63, gran);
  float fret = texture2D(uPat, uv * vec2(10.0, 5.0)).b * smoothstep(0.08, 0.2, uv.y) * smoothstep(0.92, 0.8, uv.y);
  vec3 ember = vec3(1.0, 0.30, 0.05) * (0.35 + 4.2 * cracks);
  // molten gold: deep amber body, brighter convection cells, a hot rim
  vec3 full = mix(vec3(1.0, 0.33, 0.045) * 0.9, vec3(1.0, 0.60, 0.17) * 2.3, smoothstep(0.28, 0.78, gran));
  vec3 col = mix(ember * 0.55, full, uIgnite);
  col *= mix(1.0, 0.62, fret * 0.8);
  col *= 0.70 + 0.30 * pow(mu, 0.6);
  col += vec3(1.0, 0.52, 0.16) * pow(1.0 - mu, 2.2) * 1.5 * uIgnite;
  gl_FragColor = vec4(col * uPower, 1.0);
}`;

function moonMaps() {
  const W = 1024, H = 512, c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); const img = g.createImageData(W, H); const nz = makeNoise(314);
  const b = document.createElement('canvas'); b.width = W; b.height = H; const gb = b.getContext('2d'); const bimg = gb.createImageData(W, H); const rnd = mulberry32(8);
  const craters = []; for (let i = 0; i < 90; i++) { const u = rnd() * 6.2832, v = Math.acos(2 * rnd() - 1); craters.push([Math.sin(v) * Math.cos(u), Math.cos(v), Math.sin(v) * Math.sin(u), 0.03 + rnd() * rnd() * 0.16]); }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const th = x / W * 6.2832, ph = y / H * Math.PI, px = Math.sin(ph) * Math.cos(th), py = Math.cos(ph), pz = Math.sin(ph) * Math.sin(th);
    const mare = sstep(nz.fbm3(px * 1.6 + 3, py * 1.6, pz * 1.6, 4), 0.02, 0.22), fine = nz.fbm3(px * 9, py * 9, pz * 9, 3);
    let v = 0.9 - 0.34 * mare + 0.07 * fine, h = 0.5 - 0.12 * mare + 0.08 * fine;
    for (const C of craters) { const d = Math.acos(Math.min(1, px * C[0] + py * C[1] + pz * C[2])) / C[3]; if (d < 1.3) { h += (d < 1 ? -0.22 * (1 - d * d) : 0) + 0.16 * Math.exp(-Math.pow((d - 1) * 7, 2)); v += 0.05 * Math.exp(-Math.pow((d - 1) * 6, 2)); } }
    const o = (y * W + x) * 4; img.data[o] = 255 * v * 0.97; img.data[o + 1] = 255 * v; img.data[o + 2] = 255 * Math.min(1, v * 1.04); img.data[o + 3] = 255;
    const hb = Math.max(0, Math.min(255, h * 255)); bimg.data[o] = bimg.data[o + 1] = bimg.data[o + 2] = hb; bimg.data[o + 3] = 255;
  }
  g.putImageData(img, 0, 0); gb.putImageData(bimg, 0, 0);
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.wrapS = THREE.RepeatWrapping; const bump = new THREE.CanvasTexture(b); bump.wrapS = THREE.RepeatWrapping;
  return { map, bump };
}

function thinRing(r, w, th, mat, ticks = 60) { const g = latheBand([[r - w / 2, -th / 2], [r - w / 2, th / 2], [r + w / 2, th / 2], [r + w / 2, -th / 2]], 160); const m = new THREE.Mesh(g, mat); m.castShadow = false; m.receiveShadow = true; return m; }

export function buildBodies(scene) {
  // ---- sun ----
  const sunU = { uIgnite: { value: 0.1 }, uTime: shared.uTime, uPower: { value: 1 }, uNoiseT: shared.uNoiseT, uPat: shared.uPat };
  const sun = new THREE.Mesh(new THREE.SphereGeometry(SUN_R, 96, 64), new THREE.ShaderMaterial({ uniforms: sunU, vertexShader: SUN_VERT, fragmentShader: SUN_FRAG }));
  const sunGroup = new THREE.Group(); sunGroup.add(sun); scene.add(sunGroup);
  const giltRing = (r) => bronze({ ring: [r - 0.035, r + 0.035, -0.012, 0.012], ticks: [72, 0.15, 0.85, 0], patina: 0.05, gild: 0.95, tarnish: 0.2, relief: 0.004, edge: [0, 0, 0, 0] });
  const sr1 = thinRing(0.78, 0.07, 0.024, giltRing(0.78)), sr2 = thinRing(0.9, 0.05, 0.02, giltRing(0.9)); sunGroup.add(sr1, sr2);
  const sunLight = new THREE.PointLight(0xffe6c4, 1, 0, 1.2); sunLight.castShadow = true; sunLight.shadow.mapSize.set(1024, 1024); sunLight.shadow.camera.near = 1.05; sunLight.shadow.camera.far = 40; sunLight.shadow.bias = -0.0025; sunLight.shadow.normalBias = 0.03; sunLight.shadow.radius = 2.5;
  sunGroup.add(sunLight);
  // ---- moon ----
  const mm = moonMaps();
  const moonMat = new THREE.MeshPhysicalMaterial({ map: mm.map, bumpMap: mm.bump, bumpScale: 1.6, roughness: 0.5, metalness: 0, clearcoat: 0.35, clearcoatRoughness: 0.35, emissive: new THREE.Color(0.42, 0.52, 0.72), emissiveMap: mm.map, emissiveIntensity: 0.0, envMapIntensity: 0.6 });
  const moon = new THREE.Mesh(new THREE.SphereGeometry(MOON_R, 80, 56), moonMat); moon.castShadow = false; moon.receiveShadow = false;
  const moonGroup = new THREE.Group(); moonGroup.add(moon); scene.add(moonGroup);
  const silver = bronze({ ring: [0.565, 0.615, -0.01, 0.01], ticks: [56, 0.15, 0.85, 0], patina: 0.0, gild: 0, tarnish: 0, relief: 0.003, edge: [0, 0, 0, 0] }); silver.color.set(0.82, 0.86, 0.95);
  const mr = thinRing(0.59, 0.05, 0.02, silver); moonGroup.add(mr);
  const moonLight = new THREE.PointLight(0xa9c4ff, 1, 0, 1.2); moonGroup.add(moonLight);
  // ---- studio rig: a cool key from above-front and a steel-blue rim from behind ----
  const key = new THREE.DirectionalLight(0xfff1e0, 1); key.position.set(9, 19, 14); key.castShadow = true; key.shadow.mapSize.set(4096, 4096);
  const sc = key.shadow.camera; sc.left = -12; sc.right = 12; sc.top = 12; sc.bottom = -12; sc.near = 4; sc.far = 50; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.02; key.shadow.radius = 3;
  scene.add(key, key.target);
  const rim = new THREE.DirectionalLight(0x6f9fe0, 1); rim.position.set(-12, 4, -14); scene.add(rim, rim.target);

  function update(t) {
    const s = sunPos(t), m = moonPos(t), ig = sunIgnite(t);
    sunGroup.position.set(s[0], s[1], s[2]); moonGroup.position.set(m[0], m[1], m[2]);
    sun.rotation.y = t * 0.11; sunU.uIgnite.value = ig; sunU.uPower.value = 0.75 + 0.5 * ig;
    sr1.rotation.set(0.5 + t * 0.21, t * 0.13, 0.3); sr2.rotation.set(-0.9 + t * 0.17, 0.4, 1.1 - t * 0.15);
    const ringVis = sstep(t, EV.OPEN + 0.6, EV.OPEN + 2.0); sr1.scale.setScalar(0.72 + 0.28 * ringVis); sr2.scale.setScalar(0.64 + 0.36 * ringVis);
    const sunI = 6 + 9 * ssstep(t, EV.OPEN - 0.1, EV.OPEN + 2.2) + 6 * ssstep(t, 6.2, 9.2); sunLight.intensity = sunI;
    const split = sstep(t, 4.3, 5.6);
    moon.rotation.y = 1.2 + t * 0.05; mr.rotation.set(1.1 + t * 0.12, 0.2, 0.5 + t * 0.1); mr.visible = split > 0.02; mr.scale.setScalar(0.7 + 0.3 * split);
    moonMat.emissiveIntensity = 0.5 * split; moonLight.intensity = 4.5 * split;
    key.intensity = 0.55 + 0.5 * sstep(t, EV.DROP, EV.FINAL) + 0.25 * sstep(t, EV.FINAL, EV.END);
    rim.intensity = 0.9 - 0.3 * sstep(t, EV.OPEN, EV.DROP);
    shared.uSunPos.value.set(s[0], s[1], s[2]); shared.uSunCol.value.copy(sunLight.color).multiplyScalar(sunI);
    shared.uMoonPos.value.set(m[0], m[1], m[2]); shared.uMoonCol.value.copy(moonLight.color).multiplyScalar(moonLight.intensity);
  }
  return { sunGroup, moonGroup, sunLight, moonLight, key, rim, update };
}

// Dark studio environment for image-based lighting: bronze needs something elegant to reflect.
export function buildEnvironment(renderer) {
  const s = new THREE.Scene();
  s.add(new THREE.Mesh(new THREE.SphereGeometry(60, 32, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.012, 0.016, 0.028), side: THREE.BackSide })));
  const panel = (w, h, pos, col, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(col[0] * k, col[1] * k, col[2] * k), side: THREE.DoubleSide })); m.position.set(...pos); m.lookAt(0, 0, 0); s.add(m); };
  panel(26, 26, [4, 30, 6], [0.82, 0.9, 1.0], 2.6);          // overhead softbox
  panel(5, 34, [-30, 4, 12], [1.0, 0.62, 0.3], 5.0);         // warm strip
  panel(6, 30, [26, 8, -22], [0.45, 0.65, 1.0], 6.0);        // cool rim strip
  panel(40, 4, [0, -26, 4], [0.9, 0.7, 0.45], 1.2);          // low bounce
  const rnd = mulberry32(5); for (let i = 0; i < 14; i++) { const a = rnd() * 6.283, e = (rnd() - 0.3) * 1.4; panel(1.6, 1.6, [Math.cos(a) * Math.cos(e) * 34, Math.sin(e) * 34, Math.sin(a) * Math.cos(e) * 34], [1, 0.93, 0.82], 26); }
  const pm = new THREE.PMREMGenerator(renderer); const tex = pm.fromScene(s, 0.035).texture; pm.dispose(); return tex;
}
