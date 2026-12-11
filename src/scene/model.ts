import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { Part, type Layer } from './Part';
import type { CamKey, VehicleRig } from './rig';
import { approachClose, approachLabels, approachWide, focusSlots, mobileOverviewLabels, modelAsset, overviewLabels } from '../content/vehicle';

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

/** Node extras written by blender/outlander/explode.py (glTF axes, metres). */
interface ComponentExtras {
  component: string;
  label: string;
  group: string;
  layer: 'outer' | 'approach' | 'engine';
  delay: number;
  focus: string;
  focus_label?: boolean;
  origin: [number, number, number];
  exploded: [number, number, number];
  explode: [number, number, number];
  mounts_to: string;
  joint: string;
  source: string;
}

const LAYERS: Record<ComponentExtras['layer'], Layer> = { outer: 'body', approach: 'chassis', engine: 'engine' };

const isGzip = (b: ArrayBuffer) => b.byteLength > 2 && new Uint8Array(b, 0, 2).every((v, i) => v === [0x1f, 0x8b][i]);
const isGlb = (b: ArrayBuffer) => b.byteLength > 12 && new DataView(b).getUint32(0, true) === 0x46546c67; // 'glTF'

/** Downloads a file, reporting progress when the size is known. */
async function download(url: string, onProgress?: (f: number) => void): Promise<ArrayBuffer> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const total = Number(res.headers.get('content-length')) || 0;
  if (!res.body || !total || !onProgress) return res.arrayBuffer();
  const reader = res.body.getReader();
  const chunks: Uint8Array[] = [];
  let loaded = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    loaded += value.byteLength;
    onProgress(Math.min(1, loaded / total));
  }
  const out = new Uint8Array(loaded);
  let at = 0;
  for (const c of chunks) {
    out.set(c, at);
    at += c.byteLength;
  }
  return out.buffer;
}

/**
 * The host does not compress GLB responses, so the build writes a gzip copy
 * (`<model>.glb.gz`, about 40 % smaller, scripts/compress-models.mjs) that is
 * inflated here. The plain GLB is the fallback: in development, in browsers
 * without DecompressionStream, or if the copy is missing or not a GLB.
 */
async function fetchModel(onProgress?: (f: number) => void): Promise<ArrayBuffer> {
  if (!import.meta.env.DEV && typeof DecompressionStream === 'function') {
    try {
      let bytes = await download(`${modelAsset}.gz`, onProgress);
      // a server may already have inflated it (Content-Encoding: gzip)
      if (isGzip(bytes)) bytes = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
      if (isGlb(bytes)) return bytes;
      console.warn(`${modelAsset}.gz is not a gzipped GLB; loading the plain GLB.`);
    } catch (err) {
      console.warn(`${modelAsset}.gz could not be loaded; loading the plain GLB.`, err);
    }
  }
  return download(modelAsset, onProgress);
}

/**
 * Loads the Blender model (metres; +X forward, +Y up, +Z vehicle right;
 * origin on the ground midway between the axles) and turns every component
 * node — VEHICLE › group › component — into an explodable Part driven by
 * the data in its extras.
 */
export async function loadVehicleModel(opts: { mobile: boolean; onProgress?: (f: number) => void }): Promise<VehicleRig> {
  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  const gltf = await loader.parseAsync(await fetchModel(opts.onProgress), modelAsset.slice(0, modelAsset.lastIndexOf('/') + 1));

  const root = new THREE.Group();
  root.name = 'vehicle-model';
  root.add(gltf.scene);
  root.updateMatrixWorld(true);

  const maxAniso = opts.mobile ? 4 : 8;
  gltf.scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = !opts.mobile;
    mesh.receiveShadow = !opts.mobile;
    for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as THREE.MeshStandardMaterial[]) {
      if (!m.isMeshStandardMaterial) continue;
      for (const t of [m.map, m.normalMap, m.roughnessMap, m.metalnessMap]) if (t) t.anisotropy = maxAniso;
    }
  });

  const parts: Part[] = [];
  const focusLabels = new Set<string>();
  gltf.scene.traverse((o) => {
    const x = o.userData as Partial<ComponentExtras>;
    if (!x.component || !x.explode) return;
    parts.push(
      new Part(x.component, LAYERS[x.layer ?? 'engine'] ?? 'engine', o, {
        explode: V(...x.explode),
        delay: x.delay ?? 0,
        label: x.label,
        focus: x.focus || undefined,
      }),
    );
    if (x.focus && x.focus_label) focusLabels.add(x.component);
  });
  if (!parts.length) throw new Error('model has no component nodes (extras missing)');

  return {
    root,
    parts,
    focusSlots: focusSlots.filter((s) => parts.some((p) => p.focus === s.focus)),
    primary: new Set(overviewLabels),
    mobilePrimary: new Set(mobileOverviewLabels),
    approach: new Set(approachLabels),
    focusLabels,
    componentCount: parts.length,
    cameraKeys: (focusKeys: CamKey[]) => [
      // 1 · complete vehicle, three-quarter front (the hero title crosses it by design)
      { p: 0.0, pos: V(3.9, 1.4, 4.4), target: V(0.05, 0.56, 0), fov: 27, shift: 0.13 },
      { p: 0.07, pos: V(3.5, 1.25, 4.0), target: V(0.1, 0.56, 0), fov: 27, shift: 0.08 },
      // 2 · approach the front: fascia, headlights, A-arms, shocks (copy on the right)
      { p: 0.16, fov: 28, frame: { chapter: 'machine', view: [2.7, 0.55, 2.4], parts: approachWide, margin: 0.06 } },
      { p: 0.25, fov: 29, frame: { chapter: 'machine', view: [2.1, 0.35, 1.7], parts: approachClose, margin: 0.1 } },
      // 3 · engine reveal: panels lift, camera rises over the engine (copy on the left)
      { p: 0.335, fov: 30, frame: { chapter: 'surface', view: [2.85, 1.6, 3.7], margin: 0.02 } },
      { p: 0.42, fov: 31, frame: { chapter: 'surface', view: [2.35, 1.9, 3.55], margin: 0.02 } },
      // 4 · exploded overview
      { p: 0.5, fov: 32, frame: { chapter: 'exploded', view: [3.7, 1.9, 4.8], margin: 0.06 } },
      { p: 0.6, fov: 32, frame: { chapter: 'exploded', view: [4.2, 2.1, 4.5], margin: 0.08 } },
      // 5 · component inspection (one framed key per slot)
      ...focusKeys,
      // 6 · reassembly → complete vehicle again, above the closing copy
      { p: 0.925, fov: 29, frame: { chapter: 'reassembly', view: [3.45, 1.3, 4.3], margin: 0.04, pose: 1 } },
      { p: 1.0, fov: 28, frame: { chapter: 'reassembly', view: [3.85, 1.5, 4.6], margin: 0.06, pose: 1 } },
    ],
    dispose() {
      root.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh) return;
        mesh.geometry.dispose();
      });
    },
  };
}
