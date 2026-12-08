// Numerical sanity check of the choreography: speed/acceleration continuity and clearance to every solid.
import { FPS, FRAMES, EV, v3 } from '../src/core.js'; import { cameraAt } from '../src/camera.js'; import { clearance, sunPos, moonPos, plateAngle } from '../src/rig.js';
import { bakeTerrain, sampler } from '../src/terrain.js';
const T = bakeTerrain(1024), S = sampler(T);
let worst = { d: 1e9 }, maxAcc = 0, maxJerk = 0, rows = [], prevV = null, prevA = null, maxYaw = 0, prevDir = null;
for (let f = 0; f < FRAMES; f++) {
  const t = f / FPS, c = cameraAt(t), c2 = cameraAt(t + 1 / FPS);
  const vel = v3.mul(v3.sub(c2.pos, c.pos), FPS), speed = v3.len(vel);
  const acc = prevV ? v3.len(v3.mul(v3.sub(vel, prevV), FPS)) : 0; const jerk = prevA !== null ? Math.abs(acc - prevA) * FPS : 0; prevV = vel; prevA = acc;
  const dir = v3.norm(v3.sub(c.tgt, c.pos)); const yaw = prevDir ? Math.acos(Math.min(1, v3.dot(dir, prevDir))) * FPS * 57.2958 : 0; prevDir = dir;
  const cl = clearance(c.pos, t);
  // terrain clearance: lowest gap within a small disc around the camera
  let tc = 1e9; const r = Math.hypot(c.pos[0], c.pos[2]);
  if (r < 6.7 && t > EV.DROP) for (let a = 0; a < 8; a++) for (const rr of [0, 0.12, 0.25]) { const x = c.pos[0] + rr * Math.cos(a * 0.785), z = c.pos[2] + rr * Math.sin(a * 0.785); tc = Math.min(tc, c.pos[1] - Math.max(S.heightAt(x, z, t), -0.026) - (rr > 0 ? 0 : 0)); }
  const d = Math.min(cl.d, tc); if (d < worst.d) worst = { d, t, name: tc < cl.d ? 'terrain' : cl.name };
  maxAcc = Math.max(maxAcc, acc); maxJerk = Math.max(maxJerk, jerk); maxYaw = Math.max(maxYaw, yaw);
  rows.push({ t, speed, acc, yaw, cl: cl.d, name: cl.name, tc, pos: c.pos, fov: c.fov, focus: c.focus, lookElev: Math.asin(dir[1]) * 57.2958 });
}
console.log('  t     speed   acc   yaw°/s  clear(struct)        terrain  lookElev  fov  focus   pos');
for (const r of rows) if (Math.round(r.t * 60) % (+process.argv[2] || 12) === 0) console.log(`${r.t.toFixed(2).padStart(5)} ${r.speed.toFixed(2).padStart(6)} ${r.acc.toFixed(1).padStart(6)} ${r.yaw.toFixed(0).padStart(5)}   ${r.cl.toFixed(2).padStart(5)} ${r.name.padEnd(13)} ${(r.tc > 100 ? '  -  ' : r.tc.toFixed(2)).padStart(6)}  ${r.lookElev.toFixed(0).padStart(5)}  ${r.fov.toFixed(0)}  ${r.focus.toFixed(1).padStart(5)}  [${r.pos.map(x => x.toFixed(2)).join(', ')}]`);
console.log('\nworst clearance', worst.d.toFixed(3), 'at t =', worst.t.toFixed(3), worst.name, '| max accel', maxAcc.toFixed(1), '| max yaw rate', maxYaw.toFixed(0), 'deg/s');
const close = rows.filter(r => Math.min(r.cl, r.tc) < 0.45); if (close.length) console.log('frames under 0.45 clearance:', close.map(r => `${r.t.toFixed(2)}:${Math.min(r.cl, r.tc).toFixed(2)}${r.tc < r.cl ? 'T' : r.name}`).join(' '));
// sun / moon vs plates
let sm = 1e9, smt = 0; for (let f = 0; f < FRAMES; f++) { const t = f / FPS; for (const [P, R, nm] of [[sunPos(t), 0.55, 'sun'], [moonPos(t), 0.42, 'moon']]) { const c = clearance(P, t, false); if (c.d - R < sm) { sm = c.d - R; smt = t + ' ' + nm + ' vs ' + c.name; } } }
console.log('sun/moon min gap to structure:', sm.toFixed(3), 'at', smt);
