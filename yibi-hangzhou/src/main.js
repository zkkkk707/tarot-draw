// 渲染入口：确定性逐帧渲染（时间 = 帧号 / FPS），供 render.mjs 驱动，也可在浏览器中实时预览
import * as THREE from 'three';
import { createWorld } from './scene.js';
import { FPS, TOTAL_FRAMES, keyLerp } from './timeline.js';
import { U } from './shaders.js';

const params = new URLSearchParams(location.search);
const W = +(params.get('w') || 1280), H = +(params.get('h') || 720);
const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;

const world = createWorld(renderer);
const msaa = +(params.get('msaa') ?? 4);
const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: msaa });

// 后期：ACES 色调映射、宣纸颗粒、暗角、轻微的东方暖调
const post = new THREE.ShaderMaterial({
  uniforms: { tSrc: { value: rt.texture }, uTime: { value: 0 }, uRes: { value: new THREE.Vector2(W, H) }, uInk: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`,
  fragmentShader: `uniform sampler2D tSrc; uniform float uTime; uniform vec2 uRes; varying vec2 vUv;
    vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14), 0., 1.); }
    float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
    void main(){
      vec3 c = texture2D(tSrc, vUv).rgb;
      c = aces(c * 1.05);
      c = pow(c, vec3(1./2.2));
      c = mix(c, c * vec3(1.015, 1.0, 0.975), 0.6);
      vec2 q = vUv - 0.5; float vig = 1. - dot(q, q) * 0.42; c *= vig;
      float g = h(vUv * uRes + fract(uTime*7.31)*100.) - 0.5; c += g * 0.018;
      gl_FragColor = vec4(c, 1.);
    }`,
  depthTest: false, depthWrite: false,
});
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), post); const postScene = new THREE.Scene(); postScene.add(quad); const postCam = new THREE.OrthographicCamera();

function renderAt(t) {
  world.update(t);
  world.camera.aspect = W / H; world.camera.updateProjectionMatrix();
  renderer.setRenderTarget(rt); renderer.render(world.scene, world.camera);
  renderer.setRenderTarget(null); post.uniforms.uTime.value = t; renderer.render(postScene, postCam);
}
window.YB = {
  world, renderAt,
  FPS, TOTAL_FRAMES,
  renderFrame(i) { renderAt(i / FPS); return true; },
  grab(q = 0.95) { return canvas.toDataURL('image/jpeg', q); },
  grabPNG() { return canvas.toDataURL('image/png'); },
  ready: false,
};
// 预热：编译所有着色器
renderAt(0.5); renderAt(20); renderAt(27); renderAt(0);
window.YB.ready = true;

if (params.get('play')) { // 浏览器实时预览：?play=1
  const audio = new Audio('audio/source.m4a'); const t0 = performance.now();
  document.body.onclick = () => audio.play();
  const loop = () => { const t = audio.paused ? (performance.now() - t0) / 1000 % 28.257 : audio.currentTime; renderAt(t); requestAnimationFrame(loop); }; loop();
}
