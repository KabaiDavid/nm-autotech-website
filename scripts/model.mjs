#!/usr/bin/env node
/**
 * Scanned-vehicle pipeline: validate a delivered GLB against the scan spec
 * (docs/3d-scan-spec.md + src/content/vehicle.json), then write optimised
 * desktop and mobile GLBs to public/models/.
 *
 *   npm run model                      # uses asset.source from vehicle.json
 *   npm run model -- path/to/scan.glb  # explicit input
 *   npm run model -- scan.glb --check  # validate only, write nothing
 *   npm run model -- scan.glb --out dir
 *
 * Exits non-zero if the delivery breaks the contract (missing required
 * nodes, wrong axes/scale, or optimised files over the size caps).
 */
import { readFile, mkdir, stat } from 'node:fs/promises';
import path from 'node:path';
import { NodeIO, getBounds } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, weld, simplify, textureCompress, meshopt, resample } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const manifest = JSON.parse(await readFile(path.join(root, 'src/content/vehicle.json'), 'utf8'));
const args = process.argv.slice(2);
const checkOnly = args.includes('--check');
const outIdx = args.indexOf('--out');
const outDir = outIdx >= 0 ? path.resolve(args[outIdx + 1]) : path.join(root, 'public/models');
const input = path.resolve(args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--out') ?? path.join(root, manifest.asset.source));

await MeshoptEncoder.ready;
await MeshoptSimplifier.ready;
await MeshoptDecoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const errors = [];
const warnings = [];
const fmt = (n) => n.toLocaleString('en-GB');

// ── Validate ──────────────────────────────────────────────────────────
console.log(`\n▸ Validating ${path.relative(root, input)}`);
const doc = await io.read(input);
const scene = doc.getRoot().getDefaultScene() ?? doc.getRoot().listScenes()[0];
const nodesByName = new Map();
for (const n of doc.getRoot().listNodes()) {
  const name = n.getName();
  if (!name) continue;
  if (nodesByName.has(name)) errors.push(`duplicate node name "${name}"`);
  nodesByName.set(name, n);
}

const triCount = (node) => {
  let t = 0;
  node.traverse((n) => {
    const mesh = n.getMesh();
    if (!mesh) return;
    for (const prim of mesh.listPrimitives()) {
      const idx = prim.getIndices();
      const pos = prim.getAttribute('POSITION');
      t += Math.floor((idx ? idx.getCount() : pos ? pos.getCount() : 0) / 3);
    }
  });
  return t;
};

const b = getBounds(scene);
const dims = { length: b.max[0] - b.min[0], height: b.max[1] - b.min[1], width: b.max[2] - b.min[2] };
console.log(`  bounds (m): length ${dims.length.toFixed(3)} · width ${dims.width.toFixed(3)} · height ${dims.height.toFixed(3)} · ground y ${b.min[1].toFixed(3)}`);
for (const [k, [lo, hi]] of Object.entries(manifest.asset.expectedDimensions).filter(([k]) => !k.startsWith('$'))) {
  if (dims[k] < lo || dims[k] > hi) errors.push(`${k} ${dims[k].toFixed(3)} m is outside ${lo}–${hi} m: wrong units or axes?`);
}
if (Math.abs(b.min[1]) > 0.02) errors.push(`lowest point is at y=${b.min[1].toFixed(3)} m; tyres must rest on y=0`);

const centreOf = (name) => {
  const n = nodesByName.get(name);
  if (!n) return null;
  const nb = getBounds(n);
  return [0, 1, 2].map((i) => (nb.min[i] + nb.max[i]) / 2);
};
const fl = centreOf('wheel_fl'), fr = centreOf('wheel_fr'), rl = centreOf('wheel_rl'), rr = centreOf('wheel_rr');
if (fl && fr && rl && rr) {
  const frontX = (fl[0] + fr[0]) / 2, rearX = (rl[0] + rr[0]) / 2;
  if (frontX <= rearX) errors.push('front wheels are not ahead of rear wheels on +X (vehicle must face +X)');
  if (!(fr[2] > 0 && fl[2] < 0)) errors.push('right-side wheels must be on +Z, left-side on −Z');
  const mid = (frontX + rearX) / 2;
  if (Math.abs(mid) > 0.03) errors.push(`origin is ${mid.toFixed(3)} m from the midpoint between axles (must be within 0.03 m)`);
  console.log(`  wheelbase ${(frontX - rearX).toFixed(3)} m · front track ${(fr[2] - fl[2]).toFixed(3)} m · rear track ${(rr[2] - rl[2]).toFixed(3)} m`);
}

const expected = new Set(manifest.parts.map((p) => p.node));
let named = 0;
for (const p of manifest.parts) {
  const n = nodesByName.get(p.node);
  if (!n) {
    (p.optional ? warnings : errors).push(`${p.optional ? 'optional' : 'required'} node "${p.node}" not found`);
    continue;
  }
  named++;
  const t = triCount(n);
  if (t === 0) errors.push(`node "${p.node}" contains no geometry`);
}
for (const name of nodesByName.keys()) {
  const n = nodesByName.get(name);
  if (expected.has(name) || !n.getMesh()) continue;
  // Child meshes of a named part are fine; only top-level strays matter.
  const parentNamed = doc.getRoot().listNodes().some((p) => expected.has(p.getName()) && p.listChildren().includes(n));
  if (!parentNamed) warnings.push(`unlisted mesh node "${name}" will stay with the frame`);
}

const textures = doc.getRoot().listTextures();
const materials = doc.getRoot().listMaterials();
const noNormal = materials.filter((m) => !m.getNormalTexture()).map((m) => m.getName() || '(unnamed)');
if (!textures.length) errors.push('no textures: the scan must ship baked PBR texture maps');
if (noNormal.length) warnings.push(`materials without normal map: ${noNormal.join(', ')}`);
const totalTris = triCount(scene);
console.log(`  ${named}/${manifest.parts.length} manifest nodes · ${fmt(totalTris)} triangles · ${materials.length} materials · ${textures.length} textures`);
for (const t of textures.slice(0, 40)) {
  const size = t.getSize();
  console.log(`    texture ${t.getName() || t.getURI() || '(embedded)'} ${size ? size.join('×') : '?'} ${t.getMimeType()}`);
}

warnings.forEach((w) => console.log(`  ⚠ ${w}`));
errors.forEach((e) => console.log(`  ✖ ${e}`));
if (errors.length) {
  console.log(`\n✖ ${errors.length} problem(s): fix the delivery before optimising.\n`);
  process.exit(1);
}
console.log('  ✔ contract checks passed');
if (checkOnly) process.exit(0);

// ── Optimise ──────────────────────────────────────────────────────────
const { budgets } = manifest.asset;
const variants = [
  { name: path.basename(manifest.asset.desktop), tris: budgets.desktopTriangles, tex: budgets.desktopTexture, maxMiB: budgets.desktopMaxMiB },
  { name: path.basename(manifest.asset.mobile), tris: budgets.mobileTriangles, tex: budgets.mobileTexture, maxMiB: budgets.mobileMaxMiB },
];
await mkdir(outDir, { recursive: true });
let failed = false;
for (const v of variants) {
  const d = await io.read(input); // fresh copy per variant
  const ratio = Math.min(1, v.tris / totalTris);
  const steps = [dedup(), prune({ keepLeaves: true, keepAttributes: false }), resample()];
  if (ratio < 1) steps.push(weld(), simplify({ simplifier: MeshoptSimplifier, ratio, error: 0.0004, lockBorder: true }));
  steps.push(
    // Normal maps keep more fidelity than colour/ORM maps.
    textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [v.tex, v.tex], slots: /^normalTexture$/, quality: 92 }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [v.tex, v.tex], slots: /^(?!normalTexture$).*/, quality: 82 }),
    meshopt({ encoder: MeshoptEncoder, level: 'medium' }),
  );
  await d.transform(...steps);
  const out = path.join(outDir, v.name);
  await io.write(out, d);
  const bytes = (await stat(out)).size;
  const mib = bytes / 1024 / 1024;
  const ok = mib <= v.maxMiB;
  if (!ok) failed = true;
  console.log(`  ${ok ? '✔' : '✖'} ${path.relative(root, out)} · ${fmt(triCount(d.getRoot().listScenes()[0]))} triangles · textures ≤${v.tex}px · ${mib.toFixed(2)} MiB (cap ${v.maxMiB})`);
}
if (failed) {
  console.log('\n✖ Over the size cap (Cloudflare Pages rejects files over 25 MiB). Lower the budgets in vehicle.json.\n');
  process.exit(1);
}
console.log('\n✔ Done. Rebuild (npm run build) to switch the site to the scan.\n');
