#!/usr/bin/env node
/**
 * Web optimisation of the Blender model (blender/build.py writes the raw
 * export to build/canam-outlander-1000r.raw.glb).
 *
 *   npm run model                        # raw GLB → public/models/canam-outlander-1000r.glb
 *   npm run model -- in.glb --out dir    # explicit input / output directory
 *   npm run model -- in.glb --check      # contract checks only, write nothing
 *
 * 1. Contract: one VEHICLE root with the ten group nodes; every component
 *    node carries its extras (label, origin, exploded position, assembly
 *    relationship, provenance); unique names; metres; vehicle faces +X with
 *    +Y up and right-hand wheels on +Z; overall size matches BRP's figures.
 * 2. Repair: zero-length tangents (degenerate UVs on a few faces) are
 *    replaced by a unit vector perpendicular to the normal.
 * 3. Optimise: dedup, prune (named nodes and extras kept), textures to WebP
 *    at 256 px (tiling detail maps), meshopt quantisation and
 *    EXT_meshopt_compression. Hierarchy, names and transforms are untouched.
 * 4. Verify: Khronos glTF validator (no errors, no warnings), size cap.
 */
import { readFile, mkdir, stat } from 'node:fs/promises';
import path from 'node:path';
import { NodeIO, Logger, getBounds } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRTextureTransform } from '@gltf-transform/extensions';
import { dedup, prune, textureCompress, meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import validator from 'gltf-validator';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const args = process.argv.slice(2);
const checkOnly = args.includes('--check');
const outIdx = args.indexOf('--out');
const outDir = outIdx >= 0 ? path.resolve(args[outIdx + 1]) : path.join(root, 'public/models');
const input = path.resolve(
  args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--out') ?? path.join(root, 'build/canam-outlander-1000r.raw.glb'),
);
const OUT_NAME = 'canam-outlander-1000r.glb';
const MAX_MIB = 16; // Cloudflare Pages rejects files over 25 MiB; keep well clear for the page weight

// BRP 2025 Outlander XT-P 1000R: 2,246 × 1,231 × 1,245 mm (L × W × H)
const BRP = { length: 2.246, width: 1.231, height: 1.245 };
const GROUPS = ['BODY', 'CHASSIS', 'FRONT_SUSPENSION', 'REAR_SUSPENSION', 'WHEELS', 'ENGINE', 'TRANSMISSION', 'DRIVETRAIN', 'EXHAUST', 'ELECTRICAL'];
const EXTRAS = ['component', 'label', 'group', 'layer', 'delay', 'focus', 'origin', 'exploded', 'explode', 'mounts_to', 'joint', 'source'];

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO()
  .setLogger(new Logger(Logger.Verbosity.ERROR))
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const errors = [];
const fmt = (n) => n.toLocaleString('en-GB');
const triCount = (scene) => {
  let t = 0;
  scene.traverse((n) => {
    for (const prim of n.getMesh()?.listPrimitives() ?? []) {
      const idx = prim.getIndices();
      t += Math.floor((idx ? idx.getCount() : prim.getAttribute('POSITION').getCount()) / 3);
    }
  });
  return t;
};

// ── 1 · Contract ──────────────────────────────────────────────────────
console.log(`\n▸ ${path.relative(root, input)}`);
const doc = await io.read(input);
const scene = doc.getRoot().getDefaultScene() ?? doc.getRoot().listScenes()[0];
const byName = new Map();
for (const n of doc.getRoot().listNodes()) {
  const name = n.getName();
  if (!name) errors.push('unnamed node');
  else if (byName.has(name)) errors.push(`duplicate node name "${name}"`);
  byName.set(name, n);
}
for (const m of doc.getRoot().listMeshes()) if (!m.getName()) errors.push('unnamed mesh');

const tops = scene.listChildren();
const vehicle = tops.length === 1 && tops[0].getName() === 'VEHICLE' ? tops[0] : null;
if (!vehicle) errors.push(`scene must have the single root VEHICLE (found ${tops.map((n) => n.getName()).join(', ')})`);
const groups = vehicle ? vehicle.listChildren().map((n) => n.getName()) : [];
for (const g of GROUPS) if (!groups.includes(g)) errors.push(`group node ${g} missing under VEHICLE`);

const components = [];
for (const g of vehicle?.listChildren() ?? []) {
  for (const c of g.listChildren()) {
    const x = c.getExtras();
    const missing = EXTRAS.filter((k) => !(k in x));
    if (missing.length) errors.push(`${c.getName()}: extras missing ${missing.join(', ')}`);
    if (x.component !== c.getName()) errors.push(`${c.getName()}: extras.component is "${x.component}"`);
    if (x.group !== g.getName()) errors.push(`${c.getName()}: extras.group "${x.group}" but parent ${g.getName()}`);
    if (!c.listChildren().some((m) => m.getMesh())) errors.push(`${c.getName()}: no mesh`);
    const sum = [0, 1, 2].map((i) => x.origin?.[i] + x.explode?.[i]);
    if (x.exploded && sum.some((v, i) => Math.abs(v - x.exploded[i]) > 1e-3)) errors.push(`${c.getName()}: origin + explode ≠ exploded`);
    const t = c.getTranslation();
    if (x.origin && t.some((v, i) => Math.abs(v - x.origin[i]) > 1e-3)) errors.push(`${c.getName()}: node is not at its assembled origin`);
    components.push(c);
  }
}
const ids = new Set(components.map((c) => c.getName()));
for (const c of components) {
  for (const m of String(c.getExtras().mounts_to || '').split(',').filter(Boolean)) {
    if (!ids.has(m)) errors.push(`${c.getName()}: mounts_to unknown component "${m}"`);
  }
}

const b = getBounds(scene);
const dims = { length: b.max[0] - b.min[0], height: b.max[1] - b.min[1], width: b.max[2] - b.min[2] };
console.log(`  bounds ${dims.length.toFixed(3)} × ${dims.width.toFixed(3)} × ${dims.height.toFixed(3)} m (L × W × H) · BRP ${BRP.length} × ${BRP.width} × ${BRP.height}`);
for (const k of ['length', 'width', 'height']) {
  const dev = (dims[k] - BRP[k]) / BRP[k];
  if (Math.abs(dev) > 0.02) errors.push(`${k} ${dims[k].toFixed(3)} m is ${(dev * 100).toFixed(1)} % off BRP's ${BRP[k]} m`);
}
if (Math.abs(b.min[1]) > 0.005) errors.push(`lowest point at y = ${b.min[1].toFixed(4)} m; tyres must stand on y = 0`);
const centre = (name) => {
  const n = byName.get(name);
  if (!n) return null;
  const nb = getBounds(n);
  return [0, 1, 2].map((i) => (nb.min[i] + nb.max[i]) / 2);
};
const [fl, fr, rl, rr] = ['wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr'].map(centre);
if (fl && fr && rl && rr) {
  const fx = (fl[0] + fr[0]) / 2, rx = (rl[0] + rr[0]) / 2;
  if (fx <= rx) errors.push('front wheels must be ahead of the rear wheels on +X');
  if (!(fr[2] > 0 && fl[2] < 0)) errors.push('right-hand wheels must be on +Z');
  console.log(`  wheelbase ${(fx - rx).toFixed(3)} m (BRP 1.342) · origin ${((fx + rx) / 2).toFixed(3)} m from mid-wheelbase`);
} else errors.push('wheel nodes missing');

const materials = doc.getRoot().listMaterials();
const textures = doc.getRoot().listTextures();
console.log(`  ${components.length} components in ${groups.length} groups · ${byName.size} nodes · ${doc.getRoot().listMeshes().length} meshes · ${fmt(triCount(scene))} triangles · ${materials.length} materials · ${textures.length} textures`);
errors.forEach((e) => console.log(`  ✖ ${e}`));
if (errors.length) {
  console.log(`\n✖ ${errors.length} contract problem(s): fix the Blender build first.\n`);
  process.exit(1);
}
console.log('  ✔ contract');
if (checkOnly) process.exit(0);

// ── 2 · Repair degenerate tangents ────────────────────────────────────
let repaired = 0;
for (const mesh of doc.getRoot().listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    const tan = prim.getAttribute('TANGENT');
    const nor = prim.getAttribute('NORMAL');
    if (!tan || !nor) continue;
    const t = [0, 0, 0, 0], n = [0, 0, 0];
    for (let i = 0; i < tan.getCount(); i++) {
      tan.getElement(i, t);
      if (Math.hypot(t[0], t[1], t[2]) > 0.5) continue;
      nor.getElement(i, n);
      const a = Math.abs(n[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0];
      const d = a[0] * n[0] + a[1] * n[1] + a[2] * n[2];
      const v = [a[0] - n[0] * d, a[1] - n[1] * d, a[2] - n[2] * d];
      const l = Math.hypot(...v);
      tan.setElement(i, [v[0] / l, v[1] / l, v[2] / l, 1]);
      repaired++;
    }
  }
}
console.log(`\n▸ optimise\n  repaired ${repaired} zero-length tangents`);

// ── UVs into [0, 1] so they can be quantised ──────────────────────────
// Box-projected UVs are world position / texel scale, so small parts far
// from the origin sit at UV ±50, and glTF only quantises texture
// coordinates inside [0, 1]. Two exact steps:
//  a) every material's textures tile (REPEAT), so each primitive's UVs are
//     shifted by a whole number of texture periods to sit around 0;
//  b) every TEXCOORD_0 goes through one affine map uv' = (uv − min) / range,
//     and the inverse is folded into each material's KHR_texture_transform.
// Every texel lands where it did; 16-bit storage then keeps UV error far
// below a texel.
const textureInfos = (mat) => {
  const slots = [mat.getBaseColorTextureInfo(), mat.getMetallicRoughnessTextureInfo(), mat.getNormalTextureInfo(),
    mat.getOcclusionTextureInfo(), mat.getEmissiveTextureInfo()];
  for (const ext of mat.listExtensions()) {
    for (const k of Object.getOwnPropertyNames(Object.getPrototypeOf(ext))) {
      if (/^get\w+TextureInfo$/.test(k)) slots.push(ext[k]());
    }
  }
  return slots.filter(Boolean); // a slot without a texture has no TextureInfo
};
{
  const uvs = new Set();
  const owner = new Map(); // accessor -> material (shift only when unambiguous)
  for (const mesh of doc.getRoot().listMeshes()) for (const prim of mesh.listPrimitives()) {
    const a = prim.getAttribute('TEXCOORD_0');
    if (prim.getAttribute('TEXCOORD_1')) throw new Error(`${mesh.getName()}: second UV set not expected`);
    if (!a) continue;
    uvs.add(a);
    owner.set(a, owner.has(a) && owner.get(a) !== prim.getMaterial() ? null : prim.getMaterial());
  }
  let shifted = 0;
  const e = [0, 0];
  for (const [a, mat] of owner) {
    if (!mat) continue;
    const ts = textureInfos(mat).map((info) => info.getExtension('KHR_texture_transform'));
    const scale = (t) => (t ? t.getScale() : [1, 1]);
    const s0 = scale(ts[0]);
    if (!ts.length || ts.some((t) => (t ? t.getRotation() : 0) !== 0 || scale(t)[0] !== s0[0] || scale(t)[1] !== s0[1])) continue;
    const period = [1 / s0[0], 1 / s0[1]];
    const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
    for (let i = 0; i < a.getCount(); i++) {
      a.getElement(i, e);
      for (const k of [0, 1]) { lo[k] = Math.min(lo[k], e[k]); hi[k] = Math.max(hi[k], e[k]); }
    }
    const shift = [0, 1].map((k) => Math.round((lo[k] + hi[k]) / 2 / period[k]) * period[k]);
    if (!shift[0] && !shift[1]) continue;
    for (let i = 0; i < a.getCount(); i++) {
      a.getElement(i, e);
      a.setElement(i, [e[0] - shift[0], e[1] - shift[1]]);
    }
    shifted++;
  }
  console.log(`  ${shifted} UV sets moved by whole texture periods`);

  // b) per material: one affine map into [0, 1] for all its UV sets, the
  //    inverse folded into its texture transforms. Materials whose UVs span
  //    so much that 16 bits would cost more than a third of a texel keep
  //    float UVs (glTF-Transform then leaves them unquantised).
  const TEX = 256;
  const tt = doc.createExtension(KHRTextureTransform);
  const byMat = new Map();
  for (const [a, mat] of owner) if (mat) (byMat.get(mat) ?? byMat.set(mat, []).get(mat)).push(a);
  let mapped = 0, kept = 0, worst = 0;
  for (const [mat, list] of byMat) {
    const infos = textureInfos(mat);
    if (!infos.length) continue;
    const min = [Infinity, Infinity], max = [-Infinity, -Infinity];
    for (const a of list) for (let i = 0; i < a.getCount(); i++) {
      a.getElement(i, e);
      for (const k of [0, 1]) { min[k] = Math.min(min[k], e[k]); max[k] = Math.max(max[k], e[k]); }
    }
    const range = [Math.max(max[0] - min[0], 1e-6), Math.max(max[1] - min[1], 1e-6)];
    const tiles = Math.max(...infos.map((info) => Math.max(...(info.getExtension('KHR_texture_transform')?.getScale() ?? [1, 1]))));
    // worst-case rounding error = half a quantisation step, in texels
    const errTexels = (Math.max(...range) / 65535 / 2) * tiles * TEX;
    // normal maps carry the fine detail; ORM-only materials vary smoothly
    const limit = mat.getNormalTexture() ? 0.5 : 2.0;
    if (process.env.UV_DEBUG) console.log(`    ${mat.getName().padEnd(26)} span ${Math.max(...range).toFixed(1).padStart(5)} · ${tiles.toFixed(2)} tiles/unit · ±${errTexels.toFixed(2)} texel${errTexels > limit ? ' → float' : ''}`);
    if (errTexels > limit) { kept++; continue; }
    worst = Math.max(worst, errTexels);
    for (const a of list) for (let i = 0; i < a.getCount(); i++) {
      a.getElement(i, e);
      a.setElement(i, [(e[0] - min[0]) / range[0], (e[1] - min[1]) / range[1]]);
    }
    for (const info of infos) {
      const t = info.getExtension('KHR_texture_transform') ?? tt.createTransform();
      const sc = t.getScale(), o = t.getOffset(), r = t.getRotation();
      // uv_out = offset + Rot(scale ⊙ uv) with uv = range ⊙ uv' + min;
      // glTF rotation matrix (row-major): [cos, sin; −sin, cos]
      const sm = [sc[0] * min[0], sc[1] * min[1]];
      const c = Math.cos(r), sn = Math.sin(r);
      t.setOffset([o[0] + c * sm[0] + sn * sm[1], o[1] - sn * sm[0] + c * sm[1]]);
      t.setScale([sc[0] * range[0], sc[1] * range[1]]);
      info.setExtension('KHR_texture_transform', t);
    }
    mapped++;
  }
  console.log(`  UVs of ${mapped} materials mapped into [0, 1] (16-bit rounding ≤ ±${worst.toFixed(2)} texel); ${kept} keep float UVs`);
}

// ── 3 · Optimise ──────────────────────────────────────────────────────
await doc.transform(
  // meshes stay separate (each keeps its name); identical buffers and materials merge
  dedup({ propertyTypes: ['Accessor', 'Material', 'Texture'] }),
  prune({ keepLeaves: true, keepAttributes: false, keepExtras: true }),
  // Tiling detail maps (≈0.2 mm per texel at 256 px): data textures stay
  // near-lossless so the RGB channels do not bleed into each other.
  textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [256, 256], slots: /^normalTexture$/, nearLossless: true, quality: 60 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [256, 256], slots: /^(?!normalTexture$).*/, quality: 85 }),
  // Quantised geometry: 14-bit positions, 16-bit UVs (mapped into [0, 1]
  // above) and 8-bit normals/tangents — side-by-side renders against
  // 10-bit normals differ by < 0.05 grey levels on average, for 22% less data.
  meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizeNormal: 8, quantizeTexcoord: 16 }),
);
await mkdir(outDir, { recursive: true });
const out = path.join(outDir, OUT_NAME);
await io.write(out, doc);

// ── 4 · Verify ────────────────────────────────────────────────────────
const bytes = await readFile(out);
const report = await validator.validateBytes(new Uint8Array(bytes), { maxIssues: 1000 });
const { numErrors, numWarnings, numInfos, messages } = report.issues;
const counts = {};
for (const m of messages) counts[m.code] = (counts[m.code] || 0) + 1;
const mib = (await stat(out)).size / 2 ** 20;
console.log(`  ${path.relative(root, out)} · ${mib.toFixed(2)} MiB · ${fmt(report.info.totalTriangleCount)} triangles · ${fmt(report.info.totalVertexCount)} vertices · ${report.info.drawCallCount} draw calls`);
console.log(`  extensions: ${report.info.extensionsUsed.join(', ')}`);
console.log(`  glTF validator: ${numErrors} errors · ${numWarnings} warnings · ${numInfos} infos ${Object.keys(counts).length ? JSON.stringify(counts) : ''}`);
const fail = numErrors > 0 || numWarnings > 0 || mib > MAX_MIB;
if (mib > MAX_MIB) console.log(`  ✖ over the ${MAX_MIB} MiB cap`);
console.log(fail ? '\n✖ optimised model rejected\n' : '\n✔ done\n');
process.exit(fail ? 1 : 0);
