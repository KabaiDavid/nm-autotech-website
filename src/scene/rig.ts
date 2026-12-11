import * as THREE from 'three';
import type { Part } from './Part';
import type { FocusSlot } from '../content/components';
import { focusSlots as illustrationSlots } from '../content/components';
import { buildQuad } from './quad';
import { createMaterials } from './materials';
import { quality } from './geometry';

export interface CamKey {
  p: number;
  pos: THREE.Vector3;
  target: THREE.Vector3;
  fov: number;
  shift: number;
}

/**
 * Everything the Stage needs from a vehicle. Two implementations:
 * - 'illustration': the procedural quad + single-cylinder engine (rig.ts)
 * - 'scan': a 3D scan of a real vehicle loaded from GLB (scanned.ts)
 */
export interface VehicleRig {
  kind: 'illustration' | 'scan';
  root: THREE.Group;
  parts: Part[];
  /** Wheel pivots, spun about their local Z axis (the axle). */
  wheels: THREE.Object3D[];
  focusSlots: FocusSlot[];
  /** Part ids labelled in the exploded overview (others only appear with their focus slot). */
  primary: Set<string>;
  mobilePrimary: Set<string>;
  /** On mobile, only these engine-layer parts get labels at all (undefined = all). */
  mobileKeep?: Set<string>;
  /** Scan only: parts labelled while the camera approaches the front. */
  approach?: Set<string>;
  /** Number shown in the "NN components" headline. */
  componentCount: number;
  /** Camera path; focus keys are computed by the Stage and spliced in. */
  cameraKeys(focusKeys: CamKey[]): CamKey[];
  /** Per-frame animation beyond explode (e.g. crank kinematics). */
  tick?(p: number, time: number): void;
  /** Ghost edges for fading layers (illustration only; scans are too dense). */
  edges: boolean;
  dispose?(): void;
}

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

export function createIllustrationRig(opts: { mobile: boolean }): VehicleRig {
  quality.segments = opts.mobile ? 32 : 56;
  const quad = buildQuad(createMaterials());
  return {
    kind: 'illustration',
    root: quad.root,
    parts: quad.parts,
    wheels: quad.wheels,
    focusSlots: illustrationSlots,
    primary: new Set(['valve-cover', 'camshafts', 'cylinder-head', 'cylinder', 'piston', 'crankshaft', 'magneto-cover', 'cvt-cover', 'drive-belt', 'shift-drum']),
    mobilePrimary: new Set(['camshafts', 'cylinder-head', 'cylinder', 'piston', 'crankshaft']),
    mobileKeep: new Set(['crankcase-right', 'crankshaft', 'piston', 'cylinder', 'cylinder-head', 'camshafts', 'drive-pulley', 'mainshaft', 'flywheel', 'timing-chain', 'conrod', 'countershaft', 'shift-drum', 'stator', 'drive-belt', 'driven-pulley', 'clutch', 'valves', 'bearings-right']),
    componentCount: quad.parts.filter((p) => p.layer === 'engine').length,
    edges: true,
    tick(p, time) {
      quad.engine.setCrankAngle(p * Math.PI * 2 * 9 + time * 0.35, 0, 0);
    },
    cameraKeys: (focusKeys) => [
      { p: 0.0, pos: V(3.7, 1.3, 4.3), target: V(0.0, 0.5, 0), fov: 27, shift: 0.13 },
      { p: 0.07, pos: V(3.2, 1.1, 3.8), target: V(0.0, 0.5, 0), fov: 27, shift: 0.08 },
      { p: 0.16, pos: V(0.8, 0.78, 4.4), target: V(0.0, 0.5, 0), fov: 27, shift: -0.14 },
      { p: 0.25, pos: V(-2.6, 1.15, 3.6), target: V(0.0, 0.52, 0), fov: 28, shift: -0.12 },
      { p: 0.335, pos: V(-1.2, 2.7, 4.2), target: V(0.0, 0.6, 0), fov: 30, shift: 0.12 },
      { p: 0.42, pos: V(1.9, 2.1, 3.4), target: V(-0.03, 0.62, 0), fov: 31, shift: 0.12 },
      { p: 0.5, pos: V(1.95, 1.5, 2.3), target: V(-0.05, 0.76, 0.0), fov: 32, shift: 0.13 },
      { p: 0.6, pos: V(2.3, 1.62, 2.1), target: V(-0.05, 0.86, 0.02), fov: 32, shift: 0.14 },
      ...focusKeys,
      { p: 0.925, pos: V(1.45, 1.05, 1.7), target: V(-0.03, 0.55, 0), fov: 30, shift: 0.0 },
      { p: 1.0, pos: V(0.15, 3.45, 0.95), target: V(-0.03, 0.2, 0.42), fov: 30, shift: 0.0 },
    ],
  };
}
