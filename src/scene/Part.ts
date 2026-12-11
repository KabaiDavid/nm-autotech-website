import * as THREE from 'three';

export type Layer = 'body' | 'chassis' | 'engine';

/**
 * A separable component of the model. The scene timeline moves `object`
 * from its assembled transform towards `explode` / `spin` and drives the
 * opacity of its (cloned) materials and optional ghost edges.
 */
export class Part {
  readonly object: THREE.Group;
  readonly basePosition = new THREE.Vector3();
  readonly baseQuaternion = new THREE.Quaternion();
  readonly explode: THREE.Vector3;
  readonly spin: THREE.Euler;
  readonly materials: THREE.Material[] = [];
  edges: THREE.LineSegments | null = null;
  /** 0..1 — when within its layer's phase this part starts moving. */
  delay: number;
  label?: string;
  focus?: string;
  private opacity = 1;
  private edgeOpacity = 0;
  private casting = true;

  constructor(
    public readonly id: string,
    public readonly layer: Layer,
    object: THREE.Group,
    opts: { explode?: THREE.Vector3; spin?: THREE.Euler; delay?: number; label?: string; focus?: string } = {},
  ) {
    this.object = object;
    this.object.name = id;
    this.explode = opts.explode ?? new THREE.Vector3();
    this.spin = opts.spin ?? new THREE.Euler();
    this.delay = opts.delay ?? 0;
    this.label = opts.label;
    this.focus = opts.focus;
  }

  /** Clone materials so this part can fade independently, and remember the rest pose. */
  finalize(withEdges: boolean, edgeMaterial?: THREE.LineBasicMaterial) {
    this.basePosition.copy(this.object.position);
    this.baseQuaternion.copy(this.object.quaternion);
    const cache = new Map<THREE.Material, THREE.Material>();
    const edgeGeoms: THREE.BufferGeometry[] = [];
    this.object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const src = mesh.material as THREE.Material;
      let m = cache.get(src);
      if (!m) {
        m = src.clone();
        cache.set(src, m);
        this.materials.push(m);
      }
      mesh.material = m;
      if (withEdges && !(mesh as THREE.InstancedMesh).isInstancedMesh) {
        const e = new THREE.EdgesGeometry(mesh.geometry, 28);
        mesh.updateMatrix();
        e.applyMatrix4(this.relativeMatrix(mesh));
        edgeGeoms.push(e);
      }
    });
    if (withEdges && edgeMaterial && edgeGeoms.length) {
      const merged = mergeLineGeometries(edgeGeoms);
      this.edges = new THREE.LineSegments(merged, edgeMaterial.clone());
      this.edges.visible = false;
      this.edges.renderOrder = 2;
      this.object.add(this.edges);
    }
  }

  private relativeMatrix(mesh: THREE.Object3D) {
    const m = new THREE.Matrix4();
    let o: THREE.Object3D | null = mesh;
    const chain: THREE.Object3D[] = [];
    while (o && o !== this.object) {
      chain.unshift(o);
      o = o.parent;
    }
    for (const c of chain) {
      c.updateMatrix();
      m.multiply(c.matrix);
    }
    return m;
  }

  setOpacity(value: number) {
    const v = Math.max(0, Math.min(1, value));
    if (Math.abs(v - this.opacity) < 0.002) return;
    this.opacity = v;
    const transparent = v < 0.999;
    for (const m of this.materials) {
      if (m.transparent !== transparent) {
        m.transparent = transparent;
        m.depthWrite = !transparent || v > 0.6;
        m.needsUpdate = true;
      }
      m.opacity = v;
    }
    this.syncVisibility();
  }

  setEdgeOpacity(value: number) {
    if (!this.edges) return;
    const v = Math.max(0, Math.min(1, value));
    if (Math.abs(v - this.edgeOpacity) < 0.002) return;
    this.edgeOpacity = v;
    (this.edges.material as THREE.LineBasicMaterial).opacity = v;
    this.syncVisibility();
  }

  private syncVisibility() {
    const meshesVisible = this.opacity > 0.01;
    const casts = this.opacity > 0.55;
    if (casts !== this.casting) {
      this.casting = casts;
      this.object.traverse((o) => {
        if ((o as THREE.Mesh).isMesh) o.castShadow = casts;
      });
    }
    this.object.children.forEach((c) => {
      if (c !== this.edges) c.visible = meshesVisible;
    });
    if (this.edges) this.edges.visible = this.edgeOpacity > 0.01;
    this.object.visible = meshesVisible || this.edgeOpacity > 0.01;
  }

  /** Apply explode amount t (0 = assembled, 1 = fully separated). */
  pose(t: number, scale = 1) {
    this.object.position.copy(this.basePosition).addScaledVector(this.explode, t * scale);
    if (this.spin.x || this.spin.y || this.spin.z) {
      _e.set(this.spin.x * t, this.spin.y * t, this.spin.z * t);
      _q.setFromEuler(_e);
      this.object.quaternion.copy(this.baseQuaternion).multiply(_q);
    }
  }

  worldCenter(target: THREE.Vector3) {
    _box.setFromObject(this.object, false);
    return _box.getCenter(target);
  }
}

const _e = new THREE.Euler();
const _q = new THREE.Quaternion();
const _box = new THREE.Box3();

function mergeLineGeometries(geoms: THREE.BufferGeometry[]) {
  let count = 0;
  for (const g of geoms) count += g.getAttribute('position').count;
  const arr = new Float32Array(count * 3);
  let off = 0;
  for (const g of geoms) {
    const a = g.getAttribute('position').array as Float32Array;
    arr.set(a, off);
    off += a.length;
    g.dispose();
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(arr, 3));
  return out;
}
