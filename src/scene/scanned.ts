import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { Part } from './Part';
import type { CamKey, VehicleRig } from './rig';
import { scanAsset, scanFocusSlots, scanParts } from '../content/vehicle';

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

/**
 * Loads the scanned vehicle (GLB, metres, +X forward, +Y up, origin on the
 * ground between the axles — see docs/3d-scan-spec.md) and turns the named
 * nodes listed in vehicle.json into explodable Parts.
 */
export async function loadScannedVehicle(opts: { mobile: boolean; onProgress?: (f: number) => void }): Promise<VehicleRig> {
  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  const url = opts.mobile ? scanAsset.mobile : scanAsset.desktop;
  const gltf = await loader.loadAsync(url, (e) => {
    if (e.total) opts.onProgress?.(e.loaded / e.total);
  });

  const root = new THREE.Group();
  root.name = 'scanned-vehicle';
  const scene = gltf.scene;
  root.add(scene);
  root.updateMatrixWorld(true);

  // Shared material treatment: shadows, env response, texture filtering.
  const maxAniso = opts.mobile ? 4 : 8;
  scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const m of mats as THREE.MeshStandardMaterial[]) {
      if (!m.isMeshStandardMaterial) continue;
      m.envMapIntensity = 0.9;
      for (const t of [m.map, m.normalMap, m.roughnessMap, m.metalnessMap, m.aoMap]) if (t) t.anisotropy = maxAniso;
    }
  });

  const parts: Part[] = [];
  const wheels: THREE.Object3D[] = [];
  const claimed = new Set<THREE.Object3D>();
  const box = new THREE.Box3();
  const centre = new THREE.Vector3();

  const makePart = (id: string, nodes: THREE.Object3D[], spec: (typeof scanParts)[number] | null) => {
    box.makeEmpty();
    for (const n of nodes) box.expandByObject(n);
    box.getCenter(centre);
    // Part group sits at the part's centre so labels, spin and wheel
    // rotation all pivot there.
    const group = new THREE.Group();
    group.position.copy(centre);
    root.add(group);
    group.updateMatrixWorld(true);
    let holder: THREE.Object3D = group;
    if (spec?.wheel) {
      const pivot = new THREE.Group();
      group.add(pivot);
      pivot.updateMatrixWorld(true);
      wheels.push(pivot);
      holder = pivot;
    }
    for (const n of nodes) holder.attach(n); // keeps world transform
    const explode = spec ? V(...spec.explode) : V(0, 0, 0);
    if (spec?.lateral) explode.z = Math.abs(explode.z) * Math.sign(centre.z || 1);
    const layer = spec?.layer ?? 'chassis';
    return new Part(id, layer, group, { explode, delay: spec?.delay ?? 0, label: spec?.label, focus: spec?.focus });
  };

  const missing: string[] = [];
  for (const spec of scanParts) {
    const node = scene.getObjectByName(spec.node);
    if (!node) {
      if (!spec.optional) missing.push(spec.node);
      continue;
    }
    claimed.add(node);
    parts.push(makePart(spec.node, [node], spec));
  }
  if (missing.length) console.warn(`[scan] required nodes missing: ${missing.join(', ')}`);

  // Anything the manifest does not name stays with the frame (no explode).
  const leftovers: THREE.Object3D[] = [];
  scene.traverse((o) => {
    if (!(o as THREE.Mesh).isMesh) return;
    for (let a: THREE.Object3D | null = o; a; a = a.parent) if (claimed.has(a)) return;
    leftovers.push(o);
  });
  if (leftovers.length) {
    console.info(`[scan] ${leftovers.length} unnamed meshes kept with the frame`);
    parts.push(makePart('unassigned', leftovers, null));
  }

  return {
    kind: 'scan',
    root,
    parts,
    wheels,
    focusSlots: scanFocusSlots.filter((s) => parts.some((p) => p.focus === s.focus)),
    primary: new Set(['body_headlights', 'body_seat', 'body_handlebar', 'body_rear_rack', 'frame', 'wheel_fr', 'brake_fr', 'susp_front_r', 'shock_front_r', 'engine', 'cvt_cover', 'exhaust', 'radiator']),
    approach: new Set(['body_headlights', 'body_front_fascia', 'body_front_bumper', 'susp_front_r', 'shock_front_r', 'brake_fr']),
    mobilePrimary: new Set(['body_seat', 'wheel_fr', 'susp_front_r', 'engine', 'cvt_cover']),
    componentCount: parts.filter((p) => p.id !== 'unassigned').length,
    edges: false,
    cameraKeys: (focusKeys: CamKey[]) => [
      // 1 · complete vehicle, three-quarter front
      { p: 0.0, pos: V(3.9, 1.35, 4.4), target: V(0.05, 0.55, 0), fov: 27, shift: 0.13 },
      { p: 0.07, pos: V(3.5, 1.2, 4.0), target: V(0.1, 0.55, 0), fov: 27, shift: 0.08 },
      // 2 · approach the front: fascia, headlights, A-arms, shocks
      { p: 0.16, pos: V(3.35, 1.05, 2.55), target: V(0.6, 0.52, 0.05), fov: 28, shift: -0.12 },
      { p: 0.25, pos: V(2.85, 0.72, 1.95), target: V(0.72, 0.42, 0.25), fov: 29, shift: -0.12 },
      // 3 · engine reveal: panels lift, camera rises over the engine
      { p: 0.335, pos: V(2.9, 2.2, 3.7), target: V(0.05, 0.62, 0), fov: 30, shift: 0.14 },
      { p: 0.42, pos: V(2.35, 2.55, 3.55), target: V(0.0, 0.7, 0), fov: 31, shift: 0.15 },
      // 4 · exploded overview
      { p: 0.5, pos: V(3.6, 2.6, 4.7), target: V(0.0, 0.75, 0), fov: 32, shift: 0.13 },
      { p: 0.6, pos: V(4.1, 2.85, 4.4), target: V(0.0, 0.8, 0), fov: 32, shift: 0.14 },
      // 5 · component inspection (computed)
      ...focusKeys,
      // 6 · reassembly → complete vehicle again
      { p: 0.925, pos: V(3.5, 1.7, 4.3), target: V(0.05, 0.3, 0), fov: 29, shift: 0.0 },
      { p: 1.0, pos: V(3.9, 1.75, 4.6), target: V(0.05, 0.12, 0), fov: 28, shift: 0.0 },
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
