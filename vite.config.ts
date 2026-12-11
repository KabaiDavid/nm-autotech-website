import { defineConfig, type Plugin } from 'vite';
import { existsSync } from 'node:fs';
import media from './src/content/media.json' with { type: 'json' };
import vehicle from './src/content/vehicle.json' with { type: 'json' };

type MediaEntry = { width: number; height: number; widths: number[]; lqip: string };
const manifest = media as Record<string, MediaEntry>;

/**
 * Replaces `<img data-media="name" alt="…" sizes="…" [data-eager] [class="…"]>`
 * in index.html with a responsive <picture> (AVIF → WebP → JPEG) built from
 * the manifest written by scripts/optimize-images.mjs.
 */
function responsiveMedia(): Plugin {
  return {
    name: 'nm-responsive-media',
    transformIndexHtml(html) {
      return html.replace(/<img\s+data-media="([^"]+)"([^>]*)>/g, (_m, name: string, rest: string) => {
        const entry = manifest[name];
        if (!entry) throw new Error(`Unknown media "${name}"`);
        const attr = (key: string) => rest.match(new RegExp(`${key}="([^"]*)"`))?.[1];
        const alt = attr('alt') ?? '';
        const sizes = attr('sizes') ?? '100vw';
        const cls = attr('class');
        const eager = /\bdata-eager\b/.test(rest);
        const set = (ext: string) => entry.widths.map((w) => `/media/${name}-${w}.${ext} ${w}w`).join(', ');
        const largest = entry.widths[entry.widths.length - 1];
        return [
          `<picture>`,
          `<source type="image/avif" srcset="${set('avif')}" sizes="${sizes}">`,
          `<source type="image/webp" srcset="${set('webp')}" sizes="${sizes}">`,
          `<img src="/media/${name}-${largest}.jpg" srcset="${set('jpg')}" sizes="${sizes}"`,
          ` width="${entry.width}" height="${entry.height}" alt="${alt}"`,
          cls ? ` class="${cls}"` : '',
          ` style="background-image:url(${entry.lqip})"`,
          eager ? ` loading="eager" fetchpriority="high"` : ` loading="lazy"`,
          ` decoding="async">`,
          `</picture>`,
        ].join('');
      });
    },
  };
}

/**
 * The scanned vehicle replaces the procedural illustration only when both
 * optimised GLBs exist (npm run model). NM_SCAN=0 forces the illustration.
 */
const scanAvailable =
  process.env.NM_SCAN !== '0' &&
  existsSync(`public${vehicle.asset.desktop}`) &&
  existsSync(`public${vehicle.asset.mobile}`);

export default defineConfig({
  plugins: [responsiveMedia()],
  define: { __SCAN_AVAILABLE__: JSON.stringify(scanAvailable) },
  build: {
    target: 'es2020',
    cssMinify: true,
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks: (id) => {
          if (/node_modules\/three\/examples\/jsm\/(loaders|libs)\//.test(id)) return 'three-gltf';
          if (id.includes('node_modules/three')) return 'three';
          if (id.includes('node_modules/gsap') || id.includes('node_modules/lenis')) return 'motion';
        },
      },
    },
  },
});
