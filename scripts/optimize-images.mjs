// Converts the original NM AUTOTECH photographs (assets-src/photos) into
// responsive AVIF / WebP / JPEG renditions in public/media and writes a
// manifest that the Vite HTML plugin uses to emit <picture> markup.
//
// Usage: npm run images
import { readdir, mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import sharp from 'sharp';

const SRC = path.resolve('assets-src/photos');
const OUT = path.resolve('public/media');
const MANIFEST = path.resolve('src/content/media.json');
const WIDTHS = [480, 800, 1200, 1600];

// A restrained, shared grade so photos shot under different light sit
// together in the graphite palette. Kept deliberately mild: the parts
// must stay authentic.
const grade = (img) =>
  img.modulate({ saturation: 0.78, brightness: 0.98 }).linear(1.06, -6);

await mkdir(OUT, { recursive: true });
const files = (await readdir(SRC)).filter((f) => /\.(jpe?g|png)$/i.test(f)).sort();
const manifest = {};

for (const file of files) {
  const name = file.replace(/\.[^.]+$/, '');
  const input = sharp(path.join(SRC, file)).rotate();
  const meta = await input.metadata();
  const widths = WIDTHS.filter((w) => w <= meta.width);
  if (!widths.includes(meta.width) && meta.width < WIDTHS.at(-1)) widths.push(meta.width);

  for (const w of widths) {
    const base = grade(sharp(path.join(SRC, file)).rotate().resize({ width: w }));
    await base.clone().avif({ quality: 52, effort: 6 }).toFile(path.join(OUT, `${name}-${w}.avif`));
    await base.clone().webp({ quality: 74 }).toFile(path.join(OUT, `${name}-${w}.webp`));
    await base.clone().jpeg({ quality: 78, mozjpeg: true, progressive: true }).toFile(path.join(OUT, `${name}-${w}.jpg`));
  }
  // Tiny blurred preview used as the low-quality placeholder.
  const lqip = await grade(sharp(path.join(SRC, file)).rotate().resize({ width: 24 }))
    .blur(1.2)
    .webp({ quality: 40 })
    .toBuffer();

  manifest[name] = {
    width: meta.width,
    height: meta.height,
    widths,
    lqip: `data:image/webp;base64,${lqip.toString('base64')}`,
  };
  console.log(`✓ ${name}  ${meta.width}×${meta.height}  → ${widths.join(', ')}`);
}

// Open Graph image from the workshop bench photograph.
await grade(sharp(path.join(SRC, 'workshop-bench.jpg')).resize(1200, 630, { fit: 'cover', position: 'centre' }))
  .jpeg({ quality: 80, mozjpeg: true })
  .toFile(path.resolve('public/og-image.jpg'));

await writeFile(MANIFEST, JSON.stringify(manifest, null, 2) + '\n');
console.log(`Manifest → ${path.relative(process.cwd(), MANIFEST)}`);
