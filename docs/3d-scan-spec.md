# 3D scan specification — Can-Am Outlander XT-P 1000R

**Client:** NM AUTOTECH · **Studio:** AUREVIA
**Purpose:** a photoreal, scroll-driven 3D presentation on the NM AUTOTECH website. The visitor sees the complete vehicle, the camera approaches the front, the body panels lift away to reveal the engine, every assembly separates into an exploded view, selected assemblies are inspected, and the vehicle reassembles.

Every part shown on the site must come from **the same physical vehicle**. Do not substitute parts or geometry from other vehicles, trims, model years or library models.

---

## 1. Vehicle identification (record before scanning)

| Field | Value |
| --- | --- |
| Make / model | Can-Am Outlander XT-P 1000R |
| Generation | 2025+ (current generation) |
| Model year | _from the VIN_ |
| VIN | _record_ |
| Colour | _record_ |
| Non-factory accessories or modifications | _list every one; remove them before scanning or flag them_ |

The model year and colour go into `src/content/vehicle.json` and appear on the site ("3D scan · 2025 Can-Am Outlander XT-P 1000R").

## 2. Coordinate system (mandatory)

- glTF 2.0 binary (`.glb`), **metres**, 1 unit = 1 m, real-world scale.
- **+Y up**, **+X = vehicle front**, **+Z = vehicle right side** (the rider's right).
- **Origin:** on the ground plane, on the vehicle centreline, midway between the front and rear axle centres.
- Tyres rest on y = 0. Steering straight ahead, no rider, factory ride height, tyres at the recommended pressure.
- Every removed part is delivered **in its installed position** in this coordinate system. The site moves parts outward from there; it does not position them.

## 3. Capture plan

The exploded view shows each assembly from every side, so removed parts must be complete on all sides, not just their visible outer faces.

| State | What is captured |
| --- | --- |
| A — complete vehicle | The whole vehicle on a level floor, all sides including the underside where reachable. This is the registration reference for everything else. |
| B — bodywork | Each body part removed one at a time and scanned on all sides: bumpers, fascia/grille, headlight units, hood, racks, fenders, side panels, footwells, seat, handlebar with controls, instrument display. |
| C — wheels and brakes | Each wheel and tyre off and scanned complete. Brake discs and calipers exposed and scanned. |
| D — suspension | A-arms and shocks removed and scanned on all sides. |
| E — engine and systems | Engine (as one assembly), CVT cover, CVT pulleys and belt (cover off), intake, exhaust, radiator, fuel tank. The engine may be scanned in the frame; surfaces hidden by the frame are closed by the artist and listed in the report (section 8). |
| F — driveline | Front and rear differentials, prop shafts, CV axles. |
| G — frame | The bare frame, or the frame in situ with all removable parts off. |

No engine internals are required. The site shows engine internals only as NM AUTOTECH's own workshop photographs.

**Capture method:** structured-light or laser scanning for geometry, plus photogrammetry or cross-polarised photography for colour. Black and glossy plastics, chrome and glass need a self-vanishing scanning spray. Photograph the colour **before** spraying.

**Registration:** register every state to state A (targets or in-situ partial scans) so that each part lands exactly where it sits on the vehicle.

## 4. Geometry

- Accuracy: ≤ 0.5 mm overall; ≤ 0.2 mm on visible mechanical detail (calipers, shocks, A-arm joints, fasteners).
- Clean and retopologise: no scan noise, floating fragments, holes or self-intersections. Close parts where possible.
- Deliver a **web master** of at most **3,000,000 triangles** in total, with the detail spent where the camera goes: front fascia, headlights, front suspension, front-right wheel and brake, engine, CVT. Our pipeline derives the desktop version (1.5 M triangles) and the mobile version (450 k).
- Also deliver the full-resolution scan data (section 7).

## 5. Materials and textures

- glTF metallic-roughness PBR:
  - **baseColor** — sRGB, de-lit: no baked lighting, shadows or reflections.
  - **ORM** — packed: occlusion in R, roughness in G, metallic in B.
  - **normal** — tangent space, OpenGL (+Y).
- Separate materials, each with measured roughness and metallic values:
  - each body plastic colour and finish (gloss or textured);
  - tyre rubber;
  - painted / powder-coated frame;
  - cast and machined aluminium;
  - steel, fasteners and chrome;
  - seat vinyl, including grain in the normal map;
  - headlight lenses (transmission or alpha);
  - LED emitters (emissive map);
  - decals, baked into baseColor.
- Textures at 4096 px for the main body and engine sets and 2048 px elsewhere, with non-overlapping UVs and consistent texel density. Our pipeline converts them to WebP at 2048 px (desktop) and 1024 px (mobile).
- No animations, cameras or lights in the file.

## 6. Node names (the contract)

One top-level node per row below, named **exactly** as listed, directly under the scene root. Child meshes inside a node are fine. Left and right parts are separate nodes. Anything not listed stays fixed with the frame. Optional nodes are configuration-dependent; leave them out if the vehicle doesn't have the part.

| Node | Layer | Label on site | Status |
| --- | --- | --- | --- |
| `body_front_bumper` | body | Front bumper | required |
| `body_front_fascia` | body | Front fascia & grille | required |
| `body_headlights` | body | LED headlights | required |
| `body_hood` | body | — | required |
| `body_front_rack` | body | Front rack | required |
| `body_fender_front_l` | body | — | required |
| `body_fender_front_r` | body | Front fenders | required |
| `body_side_panel_l` | body | — | required |
| `body_side_panel_r` | body | Side panels | required |
| `body_footwell_l` | body | — | required |
| `body_footwell_r` | body | Footwells | required |
| `body_seat` | body | Seat | required |
| `body_fender_rear_l` | body | — | required |
| `body_fender_rear_r` | body | Rear fenders | required |
| `body_rear_rack` | body | Rear rack | required |
| `body_rear_bumper` | body | Rear bumper | required |
| `body_handlebar` | body | Handlebar & controls | required |
| `body_dash` | body | Instrument display | optional |
| `body_winch` | body | Winch | optional |
| `frame` | chassis | Frame | required |
| `steering` | chassis | — | optional |
| `susp_front_l` | chassis | — | required |
| `susp_front_r` | chassis | Front A-arms | required |
| `shock_front_l` | chassis | — | required |
| `shock_front_r` | chassis | Front shocks | required |
| `susp_rear_l` | chassis | — | required |
| `susp_rear_r` | chassis | Rear suspension arms | required |
| `shock_rear_l` | chassis | — | required |
| `shock_rear_r` | chassis | Rear shocks | required |
| `wheel_fl` | chassis | — | required |
| `wheel_fr` | chassis | Wheels & tyres | required |
| `wheel_rl` | chassis | — | required |
| `wheel_rr` | chassis | — | required |
| `brake_fl` | chassis | — | required |
| `brake_fr` | chassis | Brake disc & caliper | required |
| `brake_rl` | chassis | — | optional |
| `brake_rr` | chassis | — | optional |
| `axle_front_l` | chassis | — | required |
| `axle_front_r` | chassis | Front drive axles | required |
| `axle_rear_l` | chassis | — | required |
| `axle_rear_r` | chassis | Rear drive axles | required |
| `diff_front` | chassis | Front differential | required |
| `diff_rear` | chassis | Rear final drive | required |
| `propshaft_front` | chassis | — | required |
| `propshaft_rear` | chassis | Prop shafts | required |
| `engine` | engine | Rotax V-twin engine | required |
| `cvt_cover` | engine | CVT cover | required |
| `cvt` | engine | CVT pulleys & belt | optional |
| `intake` | engine | Air intake | required |
| `exhaust` | engine | Exhaust | required |
| `radiator` | engine | Radiator | required |
| `fuel_tank` | engine | Fuel tank | optional |

Wheel nodes (`wheel_*`) contain only the wheel and tyre: they rotate about the axle on the site. Brake discs and calipers belong in `brake_*`.

## 7. Delivery

1. `outlander-xtp-1000r.glb` — web master, built to sections 2–6.
2. Full-resolution source data (OBJ or FBX plus textures).
3. Reference photographs of the scanned vehicle: at least 8 angles around it plus the front three-quarter views, taken at ≥ 24 MP with a colour checker in frame.
4. A measurement sheet with hand-measured overall length, width, height, wheelbase and front and rear track.
5. A report listing every surface that was reconstructed or closed rather than scanned.

## 8. Acceptance

- `npm run model -- outlander-xtp-1000r.glb --check` passes. It checks the axes, the ground plane, the origin between the axles, the dimensions, the required nodes and the presence of textures.
- Wheelbase, track and overall dimensions in the file match the measurement sheet to within ± 5 mm.
- Side-by-side renders at the reference-photo angles show no visible differences in silhouette, proportions, front design, wheels, suspension or engine position.
- The reconstruction report is complete.

## 9. Rights

- Full, perpetual, worldwide rights for commercial use of the scan data and all derivatives on the NM AUTOTECH website and its marketing, assigned to the client. The vendor does not resell or republish the data.
- Can-Am, Outlander and Rotax are trademarks of BRP. The site states that NM AUTOTECH is independent and not affiliated with BRP.

## 10. Integration (for the developer)

```bash
mkdir -p assets-src/models            # git-ignored: raw deliveries stay out of the repo
cp outlander-xtp-1000r.glb assets-src/models/
npm run model                         # validates, then writes public/models/*.glb
# fill vehicle.modelYear / vin / colour in src/content/vehicle.json
npm run build                         # the site switches to the scan automatically
```

After that, tune the explode offsets and labels in `src/content/vehicle.json` and the camera path in `src/scene/scanned.ts` against the real model, and fill the focus-card spec rows in `src/content/vehicle.ts` from BRP's published specification for that model year.
