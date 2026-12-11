// Cloudflare Pages does not compress model/gltf-binary responses, so the GLB
// would travel uncompressed. After `vite build`, write a gzip copy next to
// each GLB in dist/models/; src/scene/model.ts downloads that copy and
// inflates it in the browser (DecompressionStream), with the plain GLB as the
// fallback. Generated at build time so the copy always matches the GLB.
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { constants, gzipSync } from 'node:zlib';

const dir = new URL('../dist/models/', import.meta.url);
if (!existsSync(dir)) process.exit(0);
const mib = (n) => (n / 1048576).toFixed(2);
for (const name of readdirSync(dir).filter((f) => f.endsWith('.glb'))) {
  const glb = readFileSync(new URL(name, dir));
  const gz = gzipSync(glb, { level: constants.Z_BEST_COMPRESSION });
  writeFileSync(new URL(`${name}.gz`, dir), gz);
  console.log(`models/${name}.gz  ${mib(glb.length)} MiB → ${mib(gz.length)} MiB`);
}
