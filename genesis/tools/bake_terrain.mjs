// Bakes the landscape once (erosion is slow) and stores the maps for the browser renderer.
import fs from 'node:fs'; import path from 'node:path'; import { bakeTerrain, bakeMaps } from '../src/terrain.js';
const dir = path.join(path.dirname(new URL(import.meta.url).pathname), '..', 'assets'); fs.mkdirSync(dir, { recursive: true });
const T = bakeTerrain(1024), M = bakeMaps(T);
fs.writeFileSync(path.join(dir, 'terrain_A.bin'), Buffer.from(M.A.buffer)); fs.writeFileSync(path.join(dir, 'terrain_C.bin'), Buffer.from(M.C.buffer)); fs.writeFileSync(path.join(dir, 'terrain_X.bin'), Buffer.from(M.X.buffer));
fs.writeFileSync(path.join(dir, 'terrain.json'), JSON.stringify({ N: T.N, sites: T.sites, scale: T.scale }));
console.log('terrain baked', T.N, JSON.stringify(T.sites));
