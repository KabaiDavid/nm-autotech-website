import type * as THREE from 'three';
import type { Part } from './Part';
import type { FocusSlot } from '../content/vehicle';

/** A screen rectangle in CSS pixels, relative to the stage viewport. */
export interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/**
 * Composition the Stage works out for the current viewport: fit these
 * components, seen from `view`, into the screen area the chapter's copy
 * leaves free (see StageOptions.area).
 */
export interface FrameSpec {
  chapter: string;
  /** Direction from the subject towards the camera (normalised at runtime). */
  view: [number, number, number];
  /** Component ids to fit; with neither this nor `focus`, the whole vehicle. */
  parts?: string[];
  /** Fit the components of this inspection slot (seen from their side of the vehicle). */
  focus?: string;
  /** Room kept free on each side of the subject (fraction of the area's width), e.g. for labels. */
  margin?: number;
  /** Scroll progress whose pose is framed (default: the key's own). */
  pose?: number;
}

export interface CamKey {
  p: number;
  fov: number;
  /** Hand-placed camera, used when there is no `frame`. */
  pos?: THREE.Vector3;
  target?: THREE.Vector3;
  /** Hand-placed sideways lens shift on landscape screens (fraction of the width, + moves the subject right). */
  shift?: number;
  frame?: FrameSpec;
}

/** Everything the Stage needs from the vehicle (see model.ts). */
export interface VehicleRig {
  root: THREE.Group;
  parts: Part[];
  focusSlots: FocusSlot[];
  /** Part ids labelled in the exploded overview. */
  primary: Set<string>;
  mobilePrimary: Set<string>;
  /** Part ids labelled while the camera approaches the front. */
  approach: Set<string>;
  /** Part ids labelled while their inspection slot is shown. */
  focusLabels: Set<string>;
  /** Number shown in the "NN components" headline. */
  componentCount: number;
  /** Camera path; focus keys are made by the Stage and spliced in. */
  cameraKeys(focusKeys: CamKey[]): CamKey[];
  dispose(): void;
}
