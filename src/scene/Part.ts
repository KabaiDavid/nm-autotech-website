import * as THREE from 'three';

/** When in the scroll sequence a part separates (see Stage.applyPose). */
export type Layer = 'body' | 'chassis' | 'engine';

/**
 * Context parts during an inspection are drawn as an "x-ray": a cheap
 * unlit shader, brighter where the surface turns away from the camera.
 * Drawing them with their own PBR materials at low opacity looked much the
 * same but cost about three times the frame time (transparent overdraw).
 */
/** Camera-to-subject distance, shared by every x-ray (set by the Stage each frame). */
export const xraySubjectDistance = { value: 4 };
const XRAY = new THREE.ShaderMaterial({
  transparent: true,
  depthWrite: false,
  uniforms: { uOpacity: { value: 0 }, uColor: { value: new THREE.Color(0xb4bec9) }, uSubject: xraySubjectDistance },
  vertexShader: /* glsl */ `
    varying vec3 vN;
    varying vec3 vV;
    varying float vDepth;
    void main() {
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      vN = normalize(normalMatrix * normal);
      vV = normalize(-mv.xyz);
      vDepth = -mv.z;
      gl_Position = projectionMatrix * mv;
    }`,
  fragmentShader: /* glsl */ `
    uniform float uOpacity;
    uniform vec3 uColor;
    uniform float uSubject;
    varying vec3 vN;
    varying vec3 vV;
    varying float vDepth;
    void main() {
      float rim = 1.0 - abs(dot(normalize(vN), normalize(vV)));
      // whatever sits well in front of the inspected parts steps back
      float clear = smoothstep(uSubject * 0.4, uSubject * 0.85, vDepth);
      gl_FragColor = vec4(uColor, uOpacity * clear * (0.1 + 0.9 * rim * rim));
      #include <colorspace_fragment>
    }`,
});
/** Overall strength of the x-ray (its alpha at grazing angles). */
const XRAY_STRENGTH = 0.22;
/** Between these opacities the part cross-fades from its own materials to the x-ray. */
const SWAP_LOW = 0.25;
const SWAP_HIGH = 0.55;

/**
 * One component of the vehicle model. The scene timeline moves `object`
 * from its assembled position towards `explode`, and fades it into an
 * x-ray when another component is being inspected.
 */
export class Part {
  readonly object: THREE.Object3D;
  readonly basePosition = new THREE.Vector3();
  readonly explode: THREE.Vector3;
  readonly materials: THREE.Material[] = [];
  /** The part's own meshes (not their x-ray twins). */
  readonly meshes: THREE.Mesh[] = [];
  /** 0..1 — when within its layer's phase this part starts moving. */
  delay: number;
  label?: string;
  focus?: string;
  private opacity = 1;
  private casting = true;
  private xray?: THREE.ShaderMaterial;
  private twins: THREE.Mesh[] = [];

  constructor(
    public readonly id: string,
    public readonly layer: Layer,
    object: THREE.Object3D,
    opts: { explode?: THREE.Vector3; delay?: number; label?: string; focus?: string } = {},
  ) {
    this.object = object;
    this.explode = opts.explode ?? new THREE.Vector3();
    this.delay = opts.delay ?? 0;
    this.label = opts.label;
    this.focus = opts.focus;
  }

  /** Clone materials so this part can fade independently, add its x-ray twins, remember the rest pose. */
  finalize() {
    this.basePosition.copy(this.object.position);
    const cache = new Map<THREE.Material, THREE.Material>();
    this.object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh) this.meshes.push(mesh);
    });
    this.xray = XRAY.clone();
    this.xray.uniforms.uSubject = xraySubjectDistance; // shared, not copied
    for (const mesh of this.meshes) {
      const src = mesh.material as THREE.Material;
      let m = cache.get(src);
      if (!m) {
        m = src.clone();
        // remember the authored blend state: lenses are transparent by design
        m.userData.baseTransparent = src.transparent;
        m.userData.baseOpacity = (src as THREE.MeshStandardMaterial).opacity ?? 1;
        cache.set(src, m);
        this.materials.push(m);
      }
      mesh.material = m;
      // a sibling, not a child: hiding the mesh must not hide its twin
      const twin = new THREE.Mesh(mesh.geometry, this.xray);
      twin.name = `${mesh.name}_xray`;
      twin.position.copy(mesh.position);
      twin.quaternion.copy(mesh.quaternion);
      twin.scale.copy(mesh.scale);
      twin.visible = false;
      twin.castShadow = twin.receiveShadow = false;
      mesh.parent!.add(twin);
      this.twins.push(twin);
    }
  }

  setOpacity(value: number) {
    const v = Math.max(0, Math.min(1, value));
    if (Math.abs(v - this.opacity) < 0.002) return;
    this.opacity = v;
    // own materials above SWAP_HIGH, x-ray below SWAP_LOW, both in between
    const solid = v >= SWAP_HIGH ? v : v <= SWAP_LOW ? 0 : (v * (v - SWAP_LOW)) / (SWAP_HIGH - SWAP_LOW);
    const ghost = v >= SWAP_HIGH ? 0 : v <= SWAP_LOW ? 1 : (SWAP_HIGH - v) / (SWAP_HIGH - SWAP_LOW);
    const fading = solid < 0.999;
    for (const m of this.materials) {
      const transparent = fading || m.userData.baseTransparent;
      if (m.transparent !== transparent) {
        m.transparent = transparent;
        m.needsUpdate = true;
      }
      m.depthWrite = m.userData.baseTransparent ? false : !fading || solid > 0.6;
      m.opacity = solid * m.userData.baseOpacity;
    }
    const showSolid = solid > 0.01;
    for (const mesh of this.meshes) mesh.visible = showSolid;
    this.xray!.uniforms.uOpacity.value = ghost * XRAY_STRENGTH * Math.min(1, v / 0.08);
    const showGhost = ghost > 0.01 && v > 0.001;
    for (const twin of this.twins) twin.visible = showGhost;
    const casts = solid > 0.55;
    if (casts !== this.casting) {
      this.casting = casts;
      for (const mesh of this.meshes) mesh.castShadow = casts;
    }
  }

  /** Apply explode amount t (0 = assembled, 1 = fully separated). */
  pose(t: number) {
    this.object.position.copy(this.basePosition).addScaledVector(this.explode, t);
  }

  worldCenter(target: THREE.Vector3) {
    this.object.updateWorldMatrix(true, false);
    _box.makeEmpty();
    for (const mesh of this.meshes) _box.expandByObject(mesh, false);
    return _box.getCenter(target);
  }
}

const _box = new THREE.Box3();
