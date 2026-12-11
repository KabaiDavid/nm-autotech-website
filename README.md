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
npm run model      # validate + optimise the 3D scan GLB (see below)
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

## The 3D vehicle: illustration now, scan when delivered

The site supports two vehicles in the same scroll sequence:

| Mode | When | What |
| --- | --- | --- |
| Illustration | default | Procedurally modelled quad with a single-cylinder engine. Labelled on the page as an illustration, not a specific vehicle. |
| Scan | once `public/models/outlander-xtp-1000r.glb` and `-mobile.glb` exist | A 3D scan of a real **2025+ Can-Am Outlander XT-P 1000R**. All its assemblies explode (bodywork, wheels, brakes, suspension, frame, driveline, engine, CVT, intake, exhaust, radiator). The inspection cards pair assemblies with NM AUTOTECH workshop photographs, and a BRP trademark notice appears in the footer. |

The switch happens at build time (`__SCAN_AVAILABLE__` in `vite.config.ts`); `NM_SCAN=0 npm run build` forces the illustration. In illustration mode, the scan code is left out of the bundle.

**Getting the scan in:** give `docs/3d-scan-spec.md` to the scanning service. It sets out the capture plan, the coordinate system, the node names the site needs, the PBR texture maps, the budgets, the acceptance checks and the rights. When the GLB arrives:

```bash
cp delivery.glb assets-src/models/outlander-xtp-1000r.glb   # git-ignored
npm run model     # rejects wrong axes/units/missing nodes; writes desktop + mobile GLBs
npm run build
```

The pipeline (glTF-Transform + meshoptimizer + sharp) simplifies to 1.5 M / 450 k triangles, converts textures to WebP at 2048 / 1024 px, applies Meshopt compression and enforces size caps (20 / 8 MiB, safely under Cloudflare Pages' 25 MiB file limit).

`scripts/test/make-scan-fixture.mjs` writes a crude box-and-torus GLB that follows the same contract. It exists only to test the pipeline and the scan mode, and must never be deployed.

Other notes:
- Scene state is a pure function of scroll position, so scrolling backwards reverses everything exactly.
- Rendering quality adapts: pixel ratio and then shadows are reduced if the frame rate drops. Rendering pauses when the scene is off-screen.
- With `prefers-reduced-motion`, or when WebGL is not available, a static photographic hero and the plain content are shown instead.

## Structure

```
index.html              page markup (sections 01–09)
src/main.ts             boot, smooth scroll, chapters, nav, menu, loader
src/scene/              Three.js stage, vehicle rigs (illustration / scan), quad, engine, materials
src/content/vehicle.*   scan manifest: node names, explode vectors, labels, focus cards, copy
docs/3d-scan-spec.md    capture & delivery specification for the scanning service
src/ui/                 content rendering, contact form, flat-lay hotspots, reveals
src/content/            editable content + generated media manifest
src/styles/main.css     design system and layout
scripts/optimize-images.mjs   photo pipeline (sharp)
scripts/model.mjs       scan GLB validation + optimisation
assets-src/photos/      original photographs
public/media/           generated responsive images (committed so builds don't need sharp)
```
