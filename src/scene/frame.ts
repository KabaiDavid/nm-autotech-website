import * as THREE from 'three';

const UP = new THREE.Vector3(0, 1, 0);

/** Vertical field of view for a viewport: narrow screens keep the horizontal view of a 3:2 screen. */
export function verticalFov(fov: number, aspect: number) {
  const minAspect = 1.5;
  if (aspect >= minAspect) return fov;
  const portrait = aspect < 1;
  const half = Math.tan(THREE.MathUtils.degToRad(fov) / 2) * (minAspect / aspect) * (portrait ? 0.72 : 1);
  return Math.min(78, THREE.MathUtils.radToDeg(2 * Math.atan(half)));
}

/** Rectangle in normalised device coordinates (x right, y up, both −1..1). */
export interface NdcRect {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

/**
 * Frames a set of points (component bounding-box corners) from direction
 * `dir`: finds the closest camera distance at which their perspective
 * projection fits the rectangle, then the lens shift that centres them in
 * it. The camera keeps looking at `centre`, so moving between framed
 * views never swings the subject off its own axis.
 */
export function frameIn(points: THREE.Vector3[], centre: THREE.Vector3, dir: THREE.Vector3, vfovDeg: number, aspect: number, rect: NdcRect) {
  const back = dir.clone().normalize();
  const fwd = back.clone().negate();
  const right = new THREE.Vector3().crossVectors(fwd, UP).normalize();
  const up = new THREE.Vector3().crossVectors(right, fwd);
  const tv = Math.tan(THREE.MathUtils.degToRad(vfovDeg) / 2);
  const th = tv * aspect;
  const rel = points.map((q) => {
    const v = q.clone().sub(centre);
    return [v.dot(right), v.dot(up), v.dot(back)] as const;
  });
  const extent = (d: number) => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const [x, y, z] of rel) {
      const depth = d - z;
      if (depth < 0.08) return null;
      const X = x / (depth * th);
      const Y = y / (depth * tv);
      x0 = Math.min(x0, X); x1 = Math.max(x1, X);
      y0 = Math.min(y0, Y); y1 = Math.max(y1, Y);
    }
    return { x0, x1, y0, y1 };
  };
  const w = rect.x1 - rect.x0;
  const h = rect.y1 - rect.y0;
  let lo = 0.1;
  let hi = 40;
  for (let i = 0; i < 48; i++) {
    const mid = (lo + hi) / 2;
    const e = extent(mid);
    if (e && e.x1 - e.x0 <= w && e.y1 - e.y0 <= h) hi = mid;
    else lo = mid;
  }
  const e = extent(hi)!;
  return {
    pos: centre.clone().addScaledVector(back, hi),
    target: centre.clone(),
    distance: hi,
    shift: ((rect.x0 + rect.x1) / 2 - (e.x0 + e.x1) / 2) / 2,
    lift: ((rect.y0 + rect.y1) / 2 - (e.y0 + e.y1) / 2) / 2,
  };
}
