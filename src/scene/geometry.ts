import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

/** Geometry helpers for the procedural ATV and engine. All dimensions in metres. */

export const quality = { segments: 48 };

export function roundedBox(w: number, h: number, d: number, r = 0.01, seg = 3) {
  return new RoundedBoxGeometry(w, h, d, seg, Math.min(r, w / 2, h / 2, d / 2));
}

/** Spur gear centred on the origin, axis along Z. */
export function gear(opts: {
  teeth: number;
  radius: number;
  depth: number;
  toothHeight?: number;
  bore?: number;
  holes?: number;
  holeRadius?: number;
  holeOrbit?: number;
}) {
  const { teeth, radius, depth } = opts;
  const th = opts.toothHeight ?? radius * 0.09;
  const root = radius - th;
  const shape = new THREE.Shape();
  const step = (Math.PI * 2) / teeth;
  for (let i = 0; i < teeth; i++) {
    const a = i * step;
    const pts: [number, number][] = [
      [root, a],
      [root, a + step * 0.12],
      [radius, a + step * 0.3],
      [radius, a + step * 0.55],
      [root, a + step * 0.73],
    ];
    pts.forEach(([r, ang], j) => {
      const x = Math.cos(ang) * r;
      const y = Math.sin(ang) * r;
      if (i === 0 && j === 0) shape.moveTo(x, y);
      else shape.lineTo(x, y);
    });
  }
  shape.closePath();
  if (opts.bore) {
    const h = new THREE.Path();
    h.absarc(0, 0, opts.bore, 0, Math.PI * 2, true);
    shape.holes.push(h);
  }
  if (opts.holes && opts.holeRadius) {
    const orbit = opts.holeOrbit ?? (root + (opts.bore ?? 0)) / 2;
    for (let i = 0; i < opts.holes; i++) {
      const a = (i / opts.holes) * Math.PI * 2;
      const h = new THREE.Path();
      h.absarc(Math.cos(a) * orbit, Math.sin(a) * orbit, opts.holeRadius, 0, Math.PI * 2, true);
      shape.holes.push(h);
    }
  }
  const g = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: Math.min(0.002, depth * 0.2),
    bevelSize: Math.min(0.0015, th * 0.2),
    bevelSegments: 1,
    curveSegments: 6,
  });
  g.translate(0, 0, -depth / 2);
  return g;
}

/** A disc/ring (annulus) with thickness, axis along Z. */
export function ring(outer: number, inner: number, depth: number, seg = quality.segments) {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, outer, 0, Math.PI * 2, false);
  if (inner > 0) {
    const h = new THREE.Path();
    h.absarc(0, 0, inner, 0, Math.PI * 2, true);
    shape.holes.push(h);
  }
  const g = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: Math.min(0.0015, depth * 0.25),
    bevelSize: Math.min(0.0015, (outer - inner) * 0.2),
    bevelSegments: 1,
    curveSegments: seg,
  });
  g.translate(0, 0, -depth / 2);
  return g;
}

/** Cylinder whose axis is along Z. */
export function zCylinder(r: number, len: number, seg = quality.segments, rTop = r) {
  const g = new THREE.CylinderGeometry(rTop, r, len, seg, 1);
  g.rotateX(Math.PI / 2);
  return g;
}

/** Revolved profile (pairs of [radius, z]) around the Z axis. */
export function lathe(profile: [number, number][], seg = quality.segments) {
  const g = new THREE.LatheGeometry(
    profile.map(([r, z]) => new THREE.Vector2(r, z)),
    seg,
  );
  g.rotateX(Math.PI / 2);
  return g;
}

/** Air-cooling fins: a stack of rounded plates along Y. */
export function finStack(w: number, d: number, count: number, pitch: number, thickness: number, r = 0.01) {
  const parts: THREE.BufferGeometry[] = [];
  for (let i = 0; i < count; i++) {
    const p = roundedBox(w, thickness, d, r, 2);
    p.translate(0, i * pitch, 0);
    parts.push(p);
  }
  const g = mergeGeometries(parts)!;
  g.translate(0, (-(count - 1) * pitch) / 2, 0);
  return g;
}

export function tube(points: THREE.Vector3[], radius: number, closed = false, tubular = 64) {
  const curve = new THREE.CatmullRomCurve3(points, closed, 'catmullrom', 0.2);
  return new THREE.TubeGeometry(curve, tubular, radius, 10, closed);
}

/** Polyline tube with crisp corners (for racks and bars). */
export function bentTube(points: THREE.Vector3[], radius: number) {
  const curve = new THREE.CurvePath<THREE.Vector3>();
  for (let i = 0; i < points.length - 1; i++) curve.add(new THREE.LineCurve3(points[i], points[i + 1]));
  return new THREE.TubeGeometry(curve as unknown as THREE.Curve<THREE.Vector3>, points.length * 6, radius, 8, false);
}

export function helix(radius: number, height: number, turns: number, wire: number) {
  const pts: THREE.Vector3[] = [];
  const n = Math.ceil(turns * 24);
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const a = t * turns * Math.PI * 2;
    pts.push(new THREE.Vector3(Math.cos(a) * radius, t * height - height / 2, Math.sin(a) * radius));
  }
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), n, wire, 6, false);
}

/** Extrude a 2D outline in XY by `depth` along Z (centred). */
export function extrude(shape: THREE.Shape, depth: number, bevel = 0.008, curveSegments = 16) {
  const g = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: bevel > 0,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelSegments: 3,
    curveSegments,
  });
  g.translate(0, 0, -depth / 2);
  return g;
}

export function circlePath(x: number, y: number, r: number) {
  const p = new THREE.Path();
  p.absarc(x, y, r, 0, Math.PI * 2, true);
  return p;
}

export { mergeGeometries };
