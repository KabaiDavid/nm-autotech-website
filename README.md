# NM AUTOTECH — website

Cinematic single-page site for NM AUTOTECH (ATV, quad and motorcycle mechanical work), designed and built by AUREVIA.

- Vite + TypeScript (no framework)
- Three.js real-time scene: a procedurally modelled quad and single-cylinder CVT engine that is disassembled, exploded, annotated and reassembled as you scroll
- GSAP ScrollTrigger + Lenis for scroll choreography
- The six NM AUTOTECH workshop photographs, encoded to AVIF / WebP / JPEG in several widths with blurred placeholders

## Commands

```bash
npm install
npm run dev        # local dev server (http://localhost:5173)
npm run build      # type-check + production build into dist/
npm run preview    # serve dist/ on http://localhost:4173
npm run images     # re-encode photos from assets-src/photos (needs sharp)
```

`dist/` is a fully static site and can be served by any static host.

### Deploying to Cloudflare Pages

This is a static Pages site. It is **not** a Worker, so never use `npx wrangler deploy`.

Dashboard (Workers & Pages → Create → **Pages** → Import an existing Git repository):

| Setting | Value |
| --- | --- |
| Framework preset | None |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Root directory | *(leave empty — repository root)* |
| Production branch | the branch that contains this code |

Node 22 is pinned with `.nvmrc`. `wrangler.toml` declares `pages_build_output_dir = "./dist"`, and `public/_headers` sets the cache headers.

From a terminal (API token with **Account › Cloudflare Pages › Edit**):

```bash
npm run build
npx wrangler pages deploy        # reads wrangler.toml → dist/, project "nm-autotech"
```

## Editing content

| What | Where |
| --- | --- |
| Phone, email, address, map link, opening hours, social links | `src/content/site.ts` (`contact`, `socials`) |
| Services list | `src/content/site.ts` (`services`) |
| Engine component descriptions (scroll focus cards) | `src/content/components.ts` |
| Hotspots on the engine flat-lay photo | `src/content/flatlay.ts` (positions in % of the image) |
| Section copy | `index.html` |
| Photos | replace files in `assets-src/photos/`, keep the file names, run `npm run images` |

Every contact field is `null` until it is filled in. While it is `null` the page shows a visible "to be confirmed" placeholder, and the field is left out of the structured data (JSON-LD). Nothing is made up.

## Items that need the client's confirmation

1. **Contact details.** No phone, email, address, hours or social links were supplied, so all of them are placeholders.
2. **Services.** The six services in `site.ts` are drafts based on what the photographs show (engine teardown, cylinder head, CVT/clutch, stator/ignition). They are all flagged `confirmed: false` and show a "To be confirmed" tag. Set `confirmed: true` once the client approves each one, and remove or rewrite the rest.
3. **Contact form.** No form backend is connected. Once `contact.email` is set the form opens the visitor's mail app with the message filled in. Until then it says plainly that the message was not sent and offers to copy it. To receive submissions directly, connect a form service (for example Cloudflare Pages Functions, Formspree or Basin) in `src/ui/contactForm.ts`.
4. **Wordmark.** The "NM" mark in the navigation and the favicon is a provisional typographic mark. Replace it with the official logo if there is one.

## Notes on the 3D scene

- The quad and engine are an illustrative model built in code. They are **not** a scan or CAD model of a specific vehicle, and the page labels the scene as such. The photographs are shown as photographs.
- Scene state is a pure function of scroll position, so scrolling backwards reverses everything exactly.
- Rendering quality adapts: pixel ratio and then shadows are reduced if the frame rate drops. Rendering pauses when the scene is off-screen.
- With `prefers-reduced-motion`, or when WebGL is not available, a static photographic hero and the plain content are shown instead.

## Structure

```
index.html              page markup (sections 01–09)
src/main.ts             boot, smooth scroll, chapters, nav, menu, loader
src/scene/              Three.js stage, quad, engine, materials, geometry helpers
src/ui/                 content rendering, contact form, flat-lay hotspots, reveals
src/content/            editable content + generated media manifest
src/styles/main.css     design system and layout
scripts/optimize-images.mjs   photo pipeline (sharp)
assets-src/photos/      original photographs
public/media/           generated responsive images (committed so builds don't need sharp)
```
