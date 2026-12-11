# NM AUTOTECH — website

Cinematic single-page site for NM AUTOTECH (ATV, quad and motorcycle mechanical work), designed and built by AUREVIA.

- Vite + TypeScript (no framework)
- Three.js real-time scene: a Blender model of a 2025 Can-Am Outlander XT-P 1000R, built as 99 separate components, that is disassembled, exploded, annotated and reassembled as you scroll
- GSAP ScrollTrigger + Lenis for scroll choreography
- The six NM AUTOTECH workshop photographs, encoded to AVIF / WebP / JPEG in several widths with blurred placeholders

## Commands

```bash
npm install
npm run dev        # local dev server (http://localhost:5173)
npm run build      # type-check + production build into dist/
npm run preview    # serve dist/ on http://localhost:4173
npm run images     # re-encode photos from assets-src/photos (needs sharp)
npm run model      # validate + optimise the Blender export into public/models (see below)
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
| Inspection cards, which components are labelled when | `src/content/vehicle.ts` |
| Component names, labels, explode directions, assembly relationships | the Blender model (`blender/outlander/`, see below) |
| Hotspots on the engine flat-lay photo | `src/content/flatlay.ts` (positions in % of the image) |
| Section copy | `index.html` |
| Photos | replace files in `assets-src/photos/`, keep the file names, run `npm run images` |

Every contact field is `null` until it is filled in. While it is `null` the page shows a visible "to be confirmed" placeholder, and the field is left out of the structured data (JSON-LD). Nothing is made up.

## Items that need the client's confirmation

1. **Contact details.** No phone, email, address, hours or social links were supplied, so all of them are placeholders.
2. **Services.** The six services in `site.ts` are drafts based on what the photographs show (engine teardown, cylinder head, CVT/clutch, stator/ignition). They are all flagged `confirmed: false` and show a "To be confirmed" tag. Set `confirmed: true` once the client approves each one, and remove or rewrite the rest.
3. **Contact form.** No form backend is connected. Once `contact.email` is set the form opens the visitor's mail app with the message filled in. Until then it says plainly that the message was not sent and offers to copy it. To receive submissions directly, connect a form service (for example Cloudflare Pages Functions, Formspree or Basin) in `src/ui/contactForm.ts`.
4. **Wordmark.** The "NM" mark in the navigation and the favicon is a provisional typographic mark. Replace it with the official logo if there is one.

## The 3D vehicle

A **visual reconstruction** of the 2025 Can-Am Outlander XT-P 1000R, modelled in Blender from BRP's published specification and BRP's studio photographs. It is **not factory CAD** and the site says so (stage caption and footer).

| | |
| --- | --- |
| Source | `blender/build.py` + `blender/outlander/*.py` (every part is built by code, so it can be rebuilt and audited) |
| Blender file | `blender/canam-outlander-1000r.blend` — live modifiers, PBR materials, textures in `blender/textures/`, explode drivers (set `VEHICLE["explode"]` from 0 to 1) |
| Hierarchy | `blender/canam-outlander-1000r.hierarchy.json` — every component's group, label, assembled and exploded position, what it mounts to and how, and its source |
| Web model | `public/models/canam-outlander-1000r.glb` — glTF 2.0, 6.2 MiB |
| Renders | `blender/renders/` — Cycles renders of the model: assembled (front and rear) and fully exploded |
| Size | 99 components in 10 groups, 275 meshes, 506,395 triangles, 29 PBR materials |

**Hierarchy** (`VEHICLE` › group › component › meshes): `BODY`, `CHASSIS`, `FRONT_SUSPENSION`, `REAR_SUSPENSION`, `WHEELS`, `ENGINE`, `TRANSMISSION`, `DRIVETRAIN`, `EXHAUST`, `ELECTRICAL`. Each component node carries its data as glTF extras: `component`, `label`, `group`, `origin`, `exploded`, `explode`, `mounts_to`, `joint`, `source`. The site reads these to drive the exploded view, so there is no second copy of the vehicle data in the front end.

**Accuracy.** Each component is tagged with where its geometry comes from:

- `BRP`: published data. Overall length, width and height, wheelbase, tyre sizes, 14 in beadlock wheels, 214 mm brake discs, the 999 cc Rotax V-twin, pDrive CVT, Visco-4Lok, 3,500 lb winch, rack capacity.
- `REF`: measured from BRP's studio photographs, calibrated on the published wheelbase (about ±10–20 mm). This covers the body panels, racks, bumpers, lights, track widths and suspension layout.
- `REP`: representative, because BRP does not publish it. This covers the engine internals (bore, stroke and V-angle are not published), frame tube routing, suspension pivot points, and the CVT and driveline internals.

Measured against BRP: 2,255 × 1,232 × 1,242 mm against 2,246 × 1,231 × 1,245 mm (L × W × H), with the wheelbase exact at 1,342 mm. Brand decals and logos are deliberately left off (they are trademarks). The wiring harness, ECU, fuel tank and most small fasteners are not modelled. Factory-exact (1:1) geometry would need BRP CAD data or a 3D scan of a real vehicle, plus engine data that BRP does not publish.

**Rebuilding** (developed and tested with Blender 5.3):

```bash
blender -b --factory-startup --python blender/build.py --                  # .blend + hierarchy + raw GLB (about 10–15 s)
blender -b --factory-startup --python blender/build.py -- --no-save --no-export --check report.json   # geometry QA
blender -b --factory-startup --python blender/build.py -- --no-save --no-export --render out/ --views hero,exploded --explode 1
npm run model                                                              # optimise + validate → public/models
```

The geometry QA lists every place where two meshes touch. It flags any contact that is not a designed mount (a bolt face, a seam, a hose clipped to the frame) and any part that touches nothing, and it checks mesh hygiene. The current model has 118 designed contacts, no unexpected ones and no floating parts.

`npm run model` (glTF-Transform + meshoptimizer + sharp) does the following:
- checks the contract: unique names, the 10 groups, the extras on every component, origin + explode = exploded, BRP dimensions within 2 %, ground at y = 0, and +X forward / +Y up / +Z right;
- repairs degenerate tangents;
- remaps UVs into [0, 1] so they can be quantised;
- converts the tiling detail textures to WebP;
- applies Meshopt compression with quantised geometry: 14-bit positions, 16-bit UVs, 8-bit normals (side-by-side renders against 10-bit normals were indistinguishable);
- runs the Khronos glTF validator, failing on any error or warning.

The validator reports one info: it cannot decode `EXT_meshopt_compression`, which three.js loads through `MeshoptDecoder`. Textures are WebP rather than KTX2 because Blender's KTX2 export writes no mip levels, which makes tiling detail maps shimmer.

**On the page** (`src/scene/`):
- `model.ts` loads the GLB and turns every component node into an explodable part. Cloudflare does not compress `model/gltf-binary` responses, so `npm run build` also writes a gzip copy, `dist/models/canam-outlander-1000r.glb.gz` (about 6.2 → 3.8 MiB, `scripts/compress-models.mjs`). The browser downloads the copy and inflates it with `DecompressionStream`, and falls back to the plain GLB in development, in browsers without that API, or if the copy is missing.
- `Stage.ts` runs the scroll sequence: approach the front, lift the bodywork, the exploded overview, five inspection slots, then reassembly.
- Camera keys with a `frame` are composed per viewport. `frame.ts` fits the named components into the screen area that the chapter's copy leaves free, so the framing holds from phones to wide screens.
- Labels point away from the vehicle, stay clear of the copy and the progress rail, and step aside rather than overlap.

Other notes:
- Scene state is a pure function of scroll position, so scrolling backwards reverses everything exactly.
- Rendering quality adapts: pixel ratio and then shadows are reduced if the frame rate drops. Rendering pauses when the scene is off-screen.
- With `prefers-reduced-motion`, the sequence still follows the scroll, but smooth scrolling, camera drift and the intro animation are switched off.
- If WebGL is unavailable, or the model cannot be loaded, a static photographic hero (the workshop) and the plain content are shown instead. No substitute vehicle is drawn.

## Structure

```
index.html              page markup (sections 01–09)
src/main.ts             boot, smooth scroll, chapters, nav, menu, loader, screen layout for the 3D framing
src/scene/              Three.js stage, model loader, parts, camera framing
src/content/vehicle.ts  inspection cards and label sets for the 3D vehicle
src/ui/                 content rendering, contact form, flat-lay hotspots, reveals
src/content/            editable content + generated media manifest
src/styles/main.css     design system and layout
blender/                the vehicle model: build script, modules, textures, .blend, hierarchy JSON, renders
scripts/optimize-images.mjs   photo pipeline (sharp)
scripts/model.mjs       GLB validation + optimisation (Blender export → public/models)
scripts/compress-models.mjs  gzip copy of the GLB for transport (runs in npm run build)
assets-src/photos/      original photographs
public/media/           generated responsive images (committed so builds don't need sharp)
public/models/          the optimised vehicle GLB
```
