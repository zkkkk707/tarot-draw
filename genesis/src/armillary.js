// Geometry of the armillary sphere (浑天仪): outer rings, the six gimbal plates that become the world disc,
// and their hardware. Everything is real modelled geometry; fine engraving comes from the bronze shader.
import * as THREE from 'three';
import { RINGS, PLATE_R, PLATE_TH, NPLATES, POLE, ringQuat, plateQuat, assemblyQuat, QP, midAngle } from './rig.js';
import { bronze, plateShadowMaterials } from './materials.js';
import { ROW } from './textures.js';

// Faceted lathe: every profile edge gets its own flat normal, so chamfers and beads read as machined metal.
export function latheBand(profile, segs = 512, arc = Math.PI * 2) {
  const n = profile.length, pos = [], nor = [], idx = [];
  let cx = 0, cy = 0; for (const p of profile) { cx += p[0] / n; cy += p[1] / n; }
  for (let e = 0; e < n; e++) {
    const a = profile[e], b = profile[(e + 1) % n]; let nr = b[1] - a[1], ny = -(b[0] - a[0]); const l = Math.hypot(nr, ny) || 1; nr /= l; ny /= l;
    if (nr * ((a[0] + b[0]) / 2 - cx) + ny * ((a[1] + b[1]) / 2 - cy) < 0) { nr = -nr; ny = -ny; }
    const base = pos.length / 3;
    for (let j = 0; j <= segs; j++) { const th = (j / segs) * arc, c = Math.cos(th), s = Math.sin(th); pos.push(a[0] * c, a[1], a[0] * s, b[0] * c, b[1], b[0] * s); nor.push(nr * c, ny, nr * s, nr * c, ny, nr * s); }
    // winding chosen so the geometric normal agrees with the profile normal
    const A = new THREE.Vector3(a[0], a[1], 0), B = new THREE.Vector3(b[0], b[1], 0), D = new THREE.Vector3(a[0] * Math.cos(0.01), a[1], a[0] * Math.sin(0.01));
    const gn = new THREE.Vector3().subVectors(B, A).cross(new THREE.Vector3().subVectors(D, A)); const flip = gn.x * nr + gn.y * ny < 0;
    for (let j = 0; j < segs; j++) { const p = base + j * 2; if (flip) idx.push(p, p + 2, p + 1, p + 1, p + 2, p + 3); else idx.push(p, p + 1, p + 2, p + 1, p + 3, p + 2); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setIndex(idx); return g;
}
// rectangular band profile with chamfered edges and raised beads on both faces
function bandProfile(rIn, rOut, th, { c = 0.014, bead = 0.07, step = 0.012 } = {}) {
  const w = rOut - rIn, b = Math.min(0.09, Math.max(0.03, bead * w)), h = th / 2, d = step;
  return [[rIn, -h + c], [rIn, h - c], [rIn + c, h], [rIn + b, h], [rIn + b + d, h - d], [rOut - b - d, h - d], [rOut - b, h], [rOut - c, h], [rOut, h - c],
    [rOut, -h + c], [rOut - c, -h], [rOut - b, -h], [rOut - b - d, -h + d], [rIn + b + d, -h + d], [rIn + b, -h], [rIn + c, -h]];
}
const reps = (rMid, bandH) => Math.max(1, Math.round(2 * Math.PI * rMid * 128 / (4096 * bandH)));

const RING_STYLE = {
  horizon: { ticks: 360, rowA: 'mansions', fret: true, edge: 1 },
  meridianA: { ticks: 365, rowA: 'stars', edge: 1 }, meridianB: { ticks: 365, rowA: 'stars', edge: 1 },
  equatorFixed: { ticks: 360, rowA: 'terms', edge: 1 },
  colure: { ticks: 180, rowA: 'stems', edge: 1 },
  ecliptic: { ticks: 365, rowA: 'mansions', edge: 1 },
  equatorMoving: { ticks: 240, rowA: 'branches', edge: 2 },
  innerA: { ticks: 180, rowA: 'stars', edge: 1 }, innerB: { ticks: 180, rowA: 'stars', edge: 1 },
};
const PLATE_STYLE = [
  { a: 'trigram', b: 'stems' }, { a: 'branches', b: 'terms' }, { a: 'hexagram', b: 'mansions' },
  { a: 'jiazi', b: 'hexagram' }, { a: 'terms', b: 'mansions' }, { a: 'stars', b: 'jiazi' },
];

function domeGeometry(r = 0.05, h = 0.6) { const g = new THREE.SphereGeometry(r, 12, 6, 0, Math.PI * 2, 0, Math.PI / 2); g.scale(1, h, 1); return g; }

export function buildArmillary() {
  const root = new THREE.Group(); root.name = 'armillary';
  const rings = {}; const plain = bronze({ patina: 0.5, relief: 0 }); const gilt = bronze({ patina: 0.1, gild: 0.85, tarnish: 0.4, relief: 0 });
  // ---------- outer rings ----------
  for (const R of RINGS) {
    const st = RING_STYLE[R.name], w = R.rOut - R.rIn, rMid = (R.rIn + R.rOut) / 2, wide = w > 0.6;
    const zA = wide ? [0.36, 0.66] : [0.42, 0.88], zT = wide ? [0.1, 0.3] : [0.12, 0.36];
    const mat = bronze({
      ring: [R.rIn, R.rOut, -R.th / 2, R.th / 2], ticks: [st.ticks, zT[0], zT[1], 0],
      rowA: [ROW[st.rowA], reps(rMid, (zA[1] - zA[0]) * w), zA[0], zA[1]], rowB: st.fret ? [-2, 1, 0.72, 0.9] : [-1, 1, 0, 0], edge: [st.edge, 0, 0, 0], patina: 0.6,
    });
    const mesh = new THREE.Mesh(latheBand(bandProfile(R.rIn, R.rOut, R.th), 720), mat); mesh.castShadow = mesh.receiveShadow = true;
    const holder = new THREE.Group(); holder.name = R.name; mesh.position.y = R.off || 0; holder.add(mesh); root.add(holder); rings[R.name] = holder;
    // studs (乳钉) along the outer bead
    const nStud = Math.round(rMid * 2 * Math.PI / 0.52 / 4) * 4, studs = new THREE.InstancedMesh(domeGeometry(Math.min(0.045, w * 0.07)), gilt, nStud * 2); const o = new THREE.Object3D();
    for (let i = 0; i < nStud; i++) for (const s of [1, -1]) { const a = (i + 0.5) / nStud * Math.PI * 2; o.position.set(Math.cos(a) * (R.rOut - 0.045 - w * 0.01), (R.off || 0) + s * R.th / 2, Math.sin(a) * (R.rOut - 0.045 - w * 0.01)); o.rotation.set(s > 0 ? 0 : Math.PI, 0, 0); o.updateMatrix(); studs.setMatrixAt(i * 2 + (s > 0 ? 0 : 1), o.matrix); }
    studs.castShadow = true; studs.receiveShadow = true; holder.add(studs);
  }
  // ---------- hardware: polar pivots, meridian spacers, joint clamps ----------
  const hw = new THREE.Group(); root.add(hw);
  const pivotProfile = [[0, -0.62], [0.11, -0.62], [0.11, -0.5], [0.2, -0.46], [0.2, -0.3], [0.13, -0.26], [0.13, 0.26], [0.2, 0.3], [0.2, 0.46], [0.11, 0.5], [0.11, 0.7], [0.16, 0.74], [0.16, 0.82], [0.07, 0.9], [0, 0.92]];
  const pivotGeo = new THREE.LatheGeometry(pivotProfile.map(p => new THREE.Vector2(p[0], p[1])), 40);
  for (const s of [1, -1]) { const m = new THREE.Mesh(pivotGeo, bronze({ patina: 0.35, gild: 0.35, relief: 0 })); m.position.set(POLE[0] * 9.26 * s, POLE[1] * 9.26 * s, POLE[2] * 9.26 * s); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(...POLE).multiplyScalar(s)); m.castShadow = m.receiveShadow = true; hw.add(m);
    // inner axle stub reaching down to the innermost rings
    const ax = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 2.5, 20), plain); ax.position.set(POLE[0] * 8.0 * s, POLE[1] * 8.0 * s, POLE[2] * 8.0 * s); ax.quaternion.copy(m.quaternion); ax.castShadow = true; hw.add(ax); }
  // spacers bolting the two meridian rings together
  const spacer = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.06, 0.06, 0.44, 14), gilt, 36); { const o = new THREE.Object3D(); for (let i = 0; i < 36; i++) { const a = (i + 0.5) / 36 * Math.PI * 2; o.position.set(0, Math.cos(a) * 9.26, Math.sin(a) * 9.26); o.rotation.set(0, 0, Math.PI / 2); o.updateMatrix(); spacer.setMatrixAt(i, o.matrix); } }
  spacer.castShadow = true; hw.add(spacer);
  // clamps where the meridian rings cross the horizon ring (north and south points)
  const clampGeo = new THREE.BoxGeometry(0.9, 0.5, 0.34); const clampMat = bronze({ patina: 0.4, relief: 0 });
  for (const s of [1, -1]) { const c = new THREE.Mesh(clampGeo, clampMat); c.position.set(0, 0, s * 9.55); c.castShadow = c.receiveShadow = true; hw.add(c); }
  // east / west trunnions carrying the plate axle on the inner double ring
  const trunnions = new THREE.Group(); root.add(trunnions);
  for (const s of [1, -1]) { const t = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.62, 24), gilt); t.rotation.z = Math.PI / 2; t.position.set(s * 6.86, 0, 0); t.castShadow = true; trunnions.add(t);
    const cap = new THREE.Mesh(new THREE.SphereGeometry(0.15, 20, 12), gilt); cap.position.set(s * 7.2, 0, 0); cap.castShadow = true; trunnions.add(cap); }

  // ---------- gimbal plates (the world disc) ----------
  const plates = [], shadowMats = plateShadowMaterials();
  for (let k = 0; k < NPLATES; k++) {
    const r0 = PLATE_R[k], r1 = PLATE_R[k + 1], w = r1 - r0, rm = (r0 + r1) / 2, st = PLATE_STYLE[k];
    const mat = bronze({ plate: true, ring: [r0, r1, -PLATE_TH, 0], ticks: [Math.round(rm * 2 * Math.PI / 0.105 / 10) * 10, 0.1, 0.24, 0],
      rowA: [ROW[st.a], reps(rm, 0.28 * w), 0.3, 0.58], rowB: [ROW[st.b], reps(rm, 0.26 * w), 0.66, 0.92], edge: [1, 1, 0, 0], patina: 0.45, relief: 0.01 });
    const mesh = new THREE.Mesh(plateGeometry(r0, r1), mat); mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false;
    mesh.customDepthMaterial = shadowMats.depth; mesh.customDistanceMaterial = shadowMats.distance;
    const holder = new THREE.Group(); holder.add(mesh); holder.name = 'plate' + k; root.add(holder); plates.push(holder);
    // hinge knuckles under the seams on the axle
    if (k < NPLATES - 1) for (const s of [1, -1]) { const h = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.3, 16), gilt); h.rotation.z = Math.PI / 2; h.position.set(s * (r1 - 0.12), -PLATE_TH - 0.05, 0); h.castShadow = true; holder.add(h); }
  }
  // the cup under the innermost plate in which the primordial ember rests (咸池)
  const cupProfile = []; for (let i = 0; i <= 24; i++) { const a = (96 + (180 - 96) * i / 24) * Math.PI / 180; cupProfile.push([Math.sin(a) * 0.72, Math.cos(a) * 0.72]); } for (let i = 24; i >= 0; i--) { const a = (96 + (180 - 96) * i / 24) * Math.PI / 180; cupProfile.push([Math.sin(a) * 0.655, Math.cos(a) * 0.655]); }
  const cup = new THREE.Mesh(new THREE.LatheGeometry(cupProfile.map(p => new THREE.Vector2(Math.max(p[0], 0.0005), p[1])), 96), bronze({ patina: 0.15, gild: 0.9, tarnish: 0.35, relief: 0 })); cup.castShadow = cup.receiveShadow = true; plates[0].add(cup);

  const q = new THREE.Quaternion();
  function update(t) {
    for (const R of RINGS) { const a = ringQuat(R.name, t); rings[R.name].quaternion.set(a[0], a[1], a[2], a[3]); }
    for (let k = 0; k < NPLATES; k++) { const a = plateQuat(k, t); plates[k].quaternion.set(a[0], a[1], a[2], a[3]); }
    const a = assemblyQuat(t); trunnions.quaternion.set(a[0], a[1], a[2], a[3]);
  }
  return { root, rings, plates, update };
}

// Annular plate: densely tessellated top (it will be displaced into mountains), walls that stretch with it, flat underside.
export function plateGeometry(r0, r1) {
  const nr = Math.ceil((r1 - r0) / 0.0165), nt = Math.min(1408, Math.max(512, Math.round(2 * Math.PI * r1 / 0.03 / 64) * 64));
  const pos = [], nor = [], disp = [], face = [], idx = [];
  const push = (x, y, z, nx, ny, nz, d, f) => { pos.push(x, y, z); nor.push(nx, ny, nz); disp.push(d); face.push(f); };
  // top
  for (let i = 0; i <= nr; i++) { const r = r0 + (r1 - r0) * i / nr; for (let j = 0; j <= nt; j++) { const a = j / nt * Math.PI * 2; push(r * Math.cos(a), 0, r * Math.sin(a), 0, 1, 0, 1, 0); } }
  for (let i = 0; i < nr; i++) for (let j = 0; j < nt; j++) { const a = i * (nt + 1) + j, b = a + nt + 1; idx.push(a, a + 1, b, b, a + 1, b + 1); }
  // walls
  for (const [r, s] of [[r0, -1], [r1, 1]]) { const base = pos.length / 3;
    for (let j = 0; j <= nt; j++) { const a = j / nt * Math.PI * 2, c = Math.cos(a), sn = Math.sin(a); push(r * c, 0, r * sn, s * c, 0, s * sn, 1, 1); push(r * c, -PLATE_TH, r * sn, s * c, 0, s * sn, 0, 1); }
    for (let j = 0; j < nt; j++) { const p = base + j * 2; if (s > 0) idx.push(p, p + 2, p + 1, p + 1, p + 2, p + 3); else idx.push(p, p + 1, p + 2, p + 1, p + 3, p + 2); } }
  // underside
  { const base = pos.length / 3, nb = nt / 2; for (const r of [r0, r1]) for (let j = 0; j <= nb; j++) { const a = j / nb * Math.PI * 2; push(r * Math.cos(a), -PLATE_TH, r * Math.sin(a), 0, -1, 0, 0, 2); }
    for (let j = 0; j < nb; j++) { const a = base + j, b = a + nb + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('aDisp', new THREE.Float32BufferAttribute(disp, 1)); g.setAttribute('aFace', new THREE.Float32BufferAttribute(face, 1)); g.setIndex(idx);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), r1 + 3); return g;
}
