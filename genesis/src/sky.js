// Ink-black space: a barely-there nebula wash and a handful of stars with true depth.
import * as THREE from 'three';
import { mulberry32 } from './core.js';
import { shared } from './materials.js';

export function buildSky(scene) {
  const bg = new THREE.Mesh(new THREE.SphereGeometry(400, 48, 24), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, uniforms: { uNoiseT: shared.uNoiseT, uLift: { value: 1 } },
    vertexShader: `varying vec3 vD; void main(){ vD = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `uniform sampler2D uNoiseT; uniform float uLift; varying vec3 vD;
      void main(){ vec3 d = normalize(vD); vec2 uv = vec2(atan(d.z, d.x) * 0.15915 + 0.5, d.y * 0.5 + 0.5);
        float n = texture2D(uNoiseT, uv * vec2(2.0, 1.2)).r, n2 = texture2D(uNoiseT, uv * vec2(5.0, 3.0) + 0.3).b;
        float neb = smoothstep(0.42, 0.85, n * 0.7 + n2 * 0.4);
        vec3 col = vec3(0.0035, 0.0045, 0.008) + vec3(0.010, 0.016, 0.034) * neb + vec3(0.016, 0.009, 0.004) * smoothstep(0.5, 0.9, n2) * (1.0 - neb);
        col += vec3(0.004, 0.006, 0.011) * smoothstep(-0.6, 0.7, d.y);
        gl_FragColor = vec4(col * uLift, 1.0); }` }));
  bg.renderOrder = -10; bg.frustumCulled = false; scene.add(bg);
  // stars: few, scattered through real depth so that they parallax against each other as the camera travels
  const N = 340, rnd = mulberry32(2026), pos = new Float32Array(N * 3), col = new Float32Array(N * 3), size = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const u = rnd() * 6.2832, v = Math.acos(2 * rnd() - 1), d = 26 + Math.pow(rnd(), 1.6) * 150;
    pos[i * 3] = Math.sin(v) * Math.cos(u) * d; pos[i * 3 + 1] = Math.cos(v) * d; pos[i * 3 + 2] = Math.sin(v) * Math.sin(u) * d;
    const tcol = rnd(), b = 0.5 + Math.pow(rnd(), 4) * 5; col[i * 3] = (0.8 + 0.2 * tcol) * b; col[i * 3 + 1] = (0.85 + 0.05 * tcol) * b; col[i * 3 + 2] = (1.0 - 0.3 * tcol) * b; size[i] = 0.75 + Math.pow(rnd(), 3) * 1.6;
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.BufferAttribute(col, 3)); g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  const stars = new THREE.Points(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uPix: shared.uPix },
    vertexShader: `attribute float aSize; attribute vec3 color; varying vec3 vC; uniform float uPix; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vC = color; gl_PointSize = aSize * uPix * (2.2 + 60.0 / max(-mv.z, 8.0)); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying vec3 vC; void main(){ vec2 d = gl_PointCoord - 0.5; float r = length(d) * 2.0; float a = exp(-r * r * 5.0) * (1.0 - smoothstep(0.85, 1.0, r)); gl_FragColor = vec4(vC * a, 1.0); }` }));
  stars.frustumCulled = false; scene.add(stars);
  return { bg, stars, update(cam) { bg.position.copy(cam.position); } };
}
