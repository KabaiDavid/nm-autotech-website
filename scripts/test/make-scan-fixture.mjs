#!/usr/bin/env node
/**
 * TEST FIXTURE ONLY — writes a crude stand-in GLB that follows the scan
 * contract (node names, metres, +X forward, +Y up, +Z right, origin between
 * the axles) so the pipeline and the scan mode can be tested before the
 * real scan exists. Boxes and tori; it is not a vehicle model and must
 * never be deployed.
 *
 *   node scripts/test/make-scan-fixture.mjs <out.glb>
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import sharp from 'sharp';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../..');
const manifest = JSON.parse(await readFile(path.join(root, 'src/content/vehicle.json'), 'utf8'));
const out = process.argv[2];
if (!out) throw new Error('usage: make-scan-fixture.mjs <out.glb>');

// [cx, cy, cz, sx, sy, sz]; *_l mirrors *_r on Z.
const L = {
  body_front_bumper: [1.02, 0.45, 0, 0.12, 0.2, 0.9], body_front_fascia: [0.88, 0.7, 0, 0.18, 0.25, 0.7],
  body_headlights: [0.93, 0.82, 0, 0.08, 0.08, 0.6], body_hood: [0.6, 0.9, 0, 0.4, 0.1, 0.6],
  body_front_rack: [0.62, 0.99, 0, 0.5, 0.04, 0.8], body_fender_front_r: [0.62, 0.8, 0.47, 0.6, 0.06, 0.3],
  body_side_panel_r: [0.0, 0.7, 0.3, 0.5, 0.25, 0.04], body_footwell_r: [-0.05, 0.33, 0.42, 0.6, 0.04, 0.25],
  body_seat: [-0.2, 0.92, 0, 0.75, 0.12, 0.32], body_fender_rear_r: [-0.62, 0.8, 0.47, 0.6, 0.06, 0.3],
  body_rear_rack: [-0.68, 0.99, 0, 0.55, 0.04, 0.85], body_rear_bumper: [-1.05, 0.5, 0, 0.1, 0.15, 0.9],
  body_handlebar: [0.3, 1.15, 0, 0.1, 0.05, 0.85], body_dash: [0.36, 1.1, 0, 0.08, 0.08, 0.18],
  body_winch: [1.0, 0.32, 0, 0.12, 0.1, 0.3], frame: [0, 0.5, 0, 1.9, 0.3, 0.4], steering: [0.38, 0.85, 0, 0.06, 0.5, 0.06],
  susp_front_r: [0.65, 0.33, 0.27, 0.3, 0.05, 0.3], shock_front_r: [0.6, 0.56, 0.3, 0.06, 0.35, 0.06],
  susp_rear_r: [-0.65, 0.33, 0.27, 0.3, 0.05, 0.3], shock_rear_r: [-0.6, 0.56, 0.3, 0.06, 0.35, 0.06],
  brake_fr: [0.65, 0.33, 0.37, 0.22, 0.22, 0.03], brake_rr: [-0.65, 0.33, 0.37, 0.22, 0.22, 0.03],
  axle_front_r: [0.65, 0.33, 0.2, 0.06, 0.06, 0.28], axle_rear_r: [-0.65, 0.33, 0.2, 0.06, 0.06, 0.28],
  diff_front: [0.65, 0.33, 0, 0.18, 0.18, 0.18], diff_rear: [-0.65, 0.33, 0, 0.18, 0.18, 0.18],
  propshaft_front: [0.33, 0.36, 0, 0.5, 0.05, 0.05], propshaft_rear: [-0.33, 0.36, 0, 0.5, 0.05, 0.05],
  engine: [0.0, 0.58, 0, 0.5, 0.45, 0.42], cvt_cover: [0.0, 0.52, -0.27, 0.5, 0.35, 0.08], cvt: [0.0, 0.52, -0.22, 0.4, 0.3, 0.04],
  intake: [0.25, 0.97, 0, 0.3, 0.12, 0.3], exhaust: [-0.6, 0.75, 0.2, 0.5, 0.1, 0.1], radiator: [0.78, 0.62, 0, 0.06, 0.3, 0.4],
  fuel_tank: [-0.05, 0.86, 0, 0.3, 0.12, 0.3],
};
const WHEELS = { wheel_fl: [0.65, -0.5], wheel_fr: [0.65, 0.5], wheel_rl: [-0.65, -0.5], wheel_rr: [-0.65, 0.5] };
const lookup = (name) => {
  if (L[name]) return L[name];
  const m = name.match(/^(.*)_l$/);
  if (m && L[`${m[1]}_r`]) { const r = L[`${m[1]}_r`]; return [r[0], r[1], -r[2], r[3], r[4], r[5]]; }
  if (name === 'brake_fl' || name === 'brake_rl') { const r = L[name.replace(/l$/, 'r')]; return [r[0], r[1], -r[2], r[3], r[4], r[5]]; }
  return null;
};

const doc = new Document();
const buffer = doc.createBuffer();

async function tex(name, r, g, b, normal = false) {
  const size = 512;
  const px = Buffer.alloc(size * size * 3);
  for (let i = 0; i < size * size; i++) {
    const n = (Math.random() - 0.5) * (normal ? 10 : 18);
    px[i * 3] = normal ? 128 + n : Math.max(0, Math.min(255, r + n));
    px[i * 3 + 1] = normal ? 128 - n : Math.max(0, Math.min(255, g + n));
    px[i * 3 + 2] = normal ? 255 : Math.max(0, Math.min(255, b + n));
  }
  const png = await sharp(px, { raw: { width: size, height: size, channels: 3 } }).png().toBuffer();
  return doc.createTexture(name).setImage(png).setMimeType('image/png');
}
const normalTex = await tex('normal', 0, 0, 0, true);
const mat = async (name, rgb, metal, rough) =>
  doc.createMaterial(name).setBaseColorTexture(await tex(`${name}-albedo`, ...rgb)).setNormalTexture(normalTex).setMetallicFactor(metal).setRoughnessFactor(rough);
const mats = {
  body: await mat('fixture-plastic', [40, 44, 50], 0.0, 0.45),
  chassis: await mat('fixture-steel', [30, 30, 32], 0.6, 0.5),
  engine: await mat('fixture-alu', [150, 152, 156], 0.9, 0.35),
  tyre: await mat('fixture-rubber', [18, 18, 18], 0.0, 0.9),
};

function prim(positions, normals, uvs, indices, material) {
  const acc = (type, arr) => doc.createAccessor().setType(type).setArray(arr).setBuffer(buffer);
  return doc.createPrimitive()
    .setAttribute('POSITION', acc('VEC3', new Float32Array(positions)))
    .setAttribute('NORMAL', acc('VEC3', new Float32Array(normals)))
    .setAttribute('TEXCOORD_0', acc('VEC2', new Float32Array(uvs)))
    .setIndices(acc('SCALAR', new Uint32Array(indices)))
    .setMaterial(material);
}
function box([sx, sy, sz], material) {
  const P = [], N = [], U = [], I = [];
  const faces = [[0, 1, 2, 1], [0, 1, 2, -1], [1, 2, 0, 1], [1, 2, 0, -1], [2, 0, 1, 1], [2, 0, 1, -1]];
  const half = [sx / 2, sy / 2, sz / 2];
  for (const [a, b, c, s] of faces) {
    const base = P.length / 3;
    for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const p = [0, 0, 0];
      p[c] = s * half[c]; p[a] = u * half[a]; p[b] = v * half[b] * s;
      P.push(...p);
      const n = [0, 0, 0]; n[c] = s; N.push(...n);
      U.push((u + 1) / 2, (v + 1) / 2);
    }
    I.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }
  return prim(P, N, U, I, material);
}
function torus(R, r, seg, tube, material) {
  // Axle along Z.
  const P = [], N = [], U = [], I = [];
  for (let i = 0; i <= seg; i++) {
    const u = (i / seg) * Math.PI * 2;
    for (let j = 0; j <= tube; j++) {
      const v = (j / tube) * Math.PI * 2;
      const cx = Math.cos(u), cy = Math.sin(u);
      P.push((R + r * Math.cos(v)) * cx, (R + r * Math.cos(v)) * cy, r * Math.sin(v) * 1.4);
      N.push(Math.cos(v) * cx, Math.cos(v) * cy, Math.sin(v));
      U.push(i / seg * 8, j / tube);
    }
  }
  for (let i = 0; i < seg; i++) for (let j = 0; j < tube; j++) {
    const a = i * (tube + 1) + j, b = a + tube + 1;
    I.push(a, b, a + 1, b, b + 1, a + 1);
  }
  return prim(P, N, U, I, material);
}

const scene = doc.createScene('fixture');
for (const part of manifest.parts) {
  const node = doc.createNode(part.node);
  if (part.wheel) {
    const [x, z] = WHEELS[part.node];
    node.setTranslation([x, 0.33, z]).setMesh(doc.createMesh(part.node).addPrimitive(torus(0.24, 0.09, 520, 200, mats.tyre)));
  } else {
    const l = lookup(part.node);
    if (!l) throw new Error(`no fixture layout for ${part.node}`);
    node.setTranslation([l[0], l[1], l[2]]).setMesh(doc.createMesh(part.node).addPrimitive(box([l[3], l[4], l[5]], mats[part.layer])));
  }
  scene.addChild(node);
}
doc.getRoot().setDefaultScene(scene);
await new NodeIO().write(out, doc);
console.log(`fixture written: ${out}`);
