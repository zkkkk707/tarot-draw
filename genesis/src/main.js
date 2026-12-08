// 《天地初开》 Genesis of the Cosmos — scene assembly and deterministic per-frame rendering.
import * as THREE from 'three';
import { FPS, FRAMES, EV, DEG, sstep, ssstep, lerp } from './core.js';
import { cameraAt } from './camera.js';
import { plateAngle, midAngle, NPLATES, TWEAK } from './rig.js';
if (new URLSearchParams(location.search).has('mid')) TWEAK.mid = +new URLSearchParams(location.search).get('mid');
import { shared } from './materials.js';
import { makeAtlas, makePatterns, makeNoiseTexture, makeCloudVolume } from './textures.js';
import { buildArmillary } from './armillary.js';
import { buildBodies, buildEnvironment } from './bodies.js';
import { buildSky } from './sky.js';
import { buildWorld } from './world.js';
import { Pipeline } from './post.js';

const q = new URLSearchParams(location.search);
const W = +q.get('w') || 1280, H = +q.get('h') || 720, MSAA = q.has('msaa') ? +q.get('msaa') : 4;
const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.NoToneMapping; renderer.info.autoReset = false;
const gl = renderer.getContext();

async function loadTerrain() {
  const meta = await (await fetch('./assets/terrain.json')).json(); const N = meta.N;
  const [A, C, X] = await Promise.all(['A', 'C', 'X'].map(async (k) => (await fetch(`./assets/terrain_${k}.bin`)).arrayBuffer()));
  const mk = (data, type, cs) => { const t = new THREE.DataTexture(data, N, N, THREE.RGBAFormat, type); t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.generateMipmaps = false; if (cs) t.colorSpace = cs; t.needsUpdate = true; return t; };
  const fa = new Float32Array(A);
  shared.uTerA.value = mk(fa, THREE.FloatType); shared.uTerC.value = mk(new Uint8Array(C), THREE.UnsignedByteType, THREE.SRGBColorSpace); shared.uTerX.value = mk(new Uint8Array(X), THREE.UnsignedByteType);
  return { N, A: fa, X: new Uint8Array(X), sites: meta.sites };
}

async function init() {
  try { await document.fonts.load('64px "Noto Serif SC"'); } catch (e) { /* falls back to the system CJK face */ }
  shared.uAtlas.value = makeAtlas(); shared.uPat.value = makePatterns(); shared.uNoiseT.value = makeNoiseTexture(512); shared.uPix.value = H / 1080;
  const terrain = await loadTerrain();
  const scene = new THREE.Scene(); scene.environment = buildEnvironment(renderer); scene.environmentIntensity = 1;
  const camera = new THREE.PerspectiveCamera(35, W / H, 0.06, 900);
  const arm = buildArmillary(); scene.add(arm.root);
  const bodies = buildBodies(scene);
  const sky = buildSky(scene);
  const world = buildWorld(scene, terrain, renderer);
  const pipe = new Pipeline(renderer, W, H, MSAA, { cloudTex: makeCloudVolume(64) });
  const up = new THREE.Vector3(), fwd = new THREE.Vector3(), tgt = new THREE.Vector3();

  function setCamera(cam, t) {
    const c = cameraAt(t); cam.position.set(c.pos[0], c.pos[1], c.pos[2]); tgt.set(c.tgt[0], c.tgt[1], c.tgt[2]);
    cam.up.set(0, 1, 0); cam.lookAt(tgt); if (c.roll) { fwd.subVectors(tgt, cam.position).normalize(); cam.rotateZ(c.roll); }
    cam.fov = c.fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); return c;
  }
  const prevCam = new THREE.PerspectiveCamera(35, W / H, 0.06, 900);
  const SHUTTER = 0.5 / FPS;                                    // 180-degree shutter
  // fast mechanism moves get true multi-sample motion blur; otherwise camera reprojection is enough
  function subframes(t) { let w = 0; for (let k = 0; k < NPLATES; k++) w = Math.max(w, Math.abs(plateAngle(k, t + 0.004) - plateAngle(k, t - 0.004)) / 0.008 / DEG);
    w = Math.max(w, Math.abs(midAngle(t + 0.004) - midAngle(t - 0.004)) / 0.008 / DEG * 0.8); let n = w > 260 ? 6 : w > 110 ? 4 : w > 42 ? 2 : 1;
    const a = cameraAt(t - 0.004), b = cameraAt(t + 0.004), da = [0, 1, 2].map(i => a.tgt[i] - a.pos[i]), db = [0, 1, 2].map(i => b.tgt[i] - b.pos[i]);
    const turn = Math.acos(Math.min(1, (da[0] * db[0] + da[1] * db[1] + da[2] * db[2]) / Math.hypot(...da) / Math.hypot(...db))) / 0.008 / DEG;
    if (turn > 150) n = Math.max(n, 2); return n; }
  const URLOPTS = {}; for (const k of ['noClouds', 'dofScale', 'shutter', 'exposureMul', 'sub']) if (q.has(k)) URLOPTS[k] = +q.get(k);
  function renderFrame(f, opts = URLOPTS) {
    const T = f / FPS, n = opts.sub ?? subframes(T);
    for (let i = 0; i < n; i++) {
      const t = T + ((i + 0.5) / n - 0.5) * SHUTTER; shared.uTime.value = t;
      arm.update(t); bodies.update(t); world.update(t);
      const c = setCamera(camera, t); sky.update(camera); setCamera(prevCam, t - SHUTTER / n);
      scene.environmentIntensity = 0.55 + 0.35 * sstep(t, EV.DROP, EV.FINAL);
      pipe.renderSub(scene, camera, prevCam, { t, cam: c, bodies, world, seed: f * 7 + i, ...opts }, 1 / n, i === 0);
    }
    pipe.finish({ seed: f, ...opts });
    return n;
  }
  window.film = { renderFrame, FRAMES, FPS, W, H, scene, camera, renderer, pipe, arm, bodies, world };
  window.readFrame = () => { const px = new Uint8Array(W * H * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, px); return px; };
  // offline rendering: frames leave the page as raw RGBA over a WebSocket (far quicker than HTTP for 33 MB frames)
  if (q.has('ws')) { const sock = new WebSocket(`ws://127.0.0.1:${q.get('ws')}/?worker=${q.get('worker') || 0}`); sock.binaryType = 'arraybuffer'; await new Promise((res, rej) => { sock.onopen = res; sock.onerror = rej; });
    const px = new Uint8Array(W * H * 4);
    window.sendFrame = async (f) => { const n = renderFrame(f); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, px); sock.send(px); while (sock.bufferedAmount > 0) await new Promise((r) => setTimeout(r, 2)); return n; }; }
  renderFrame(+q.get('f') || 0);
  window.ready = true;
}
init().catch((e) => { console.error(e); window.initError = String(e && e.stack || e); });
