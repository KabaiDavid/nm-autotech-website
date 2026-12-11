import * as THREE from 'three';
import type { Materials } from './materials';
import { Part } from './Part';
import {
  circlePath,
  extrude,
  finStack,
  gear,
  helix,
  lathe,
  mergeGeometries,
  ring,
  roundedBox,
  tube,
  zCylinder,
  quality,
} from './geometry';

/**
 * Procedural single-cylinder ATV engine (CVT drive, as found in most
 * utility quads). Local origin = crankshaft axis, X forward, Y up, Z to the
 * vehicle's left→right. All measurements are plausible, not a specific model.
 */

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

export const CRANK_THROW = 0.035;
export const ROD_LENGTH = 0.16;

export interface EngineRig {
  group: THREE.Group;
  parts: Part[];
  crank: THREE.Group;
  rod: THREE.Group;
  piston: THREE.Group;
  drivePulley: THREE.Group;
  drivenPulley: THREE.Group;
  flywheel: THREE.Group;
  /** Sets crank angle (radians) and updates rod/piston kinematics. */
  setCrankAngle(theta: number, pistonLift: number, rodLift: number): void;
}

function mesh(geo: THREE.BufferGeometry, mat: THREE.Material, cast = true) {
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = cast;
  m.receiveShadow = true;
  return m;
}

function bearing(m: Materials, outer: number, inner: number, width: number) {
  const g = new THREE.Group();
  const race = outer - inner;
  g.add(mesh(ring(outer, outer - race * 0.28, width), m.polished, false));
  g.add(mesh(ring(inner + race * 0.28, inner, width), m.polished, false));
  const balls = Math.max(7, Math.round((outer + inner) * 90));
  const ball = new THREE.InstancedMesh(new THREE.SphereGeometry(race * 0.24, 10, 8), m.polished, balls);
  const mid = (outer + inner) / 2;
  const mat = new THREE.Matrix4();
  for (let i = 0; i < balls; i++) {
    const a = (i / balls) * Math.PI * 2;
    mat.makeTranslation(Math.cos(a) * mid, Math.sin(a) * mid, 0);
    ball.setMatrixAt(i, mat);
  }
  g.add(ball);
  return g;
}

function crankcaseShape() {
  const s = new THREE.Shape();
  const pts = [
    V(0.15, -0.05, 0), V(0.1, -0.14, 0), V(-0.02, -0.175, 0), V(-0.16, -0.17, 0),
    V(-0.25, -0.11, 0), V(-0.275, 0.0, 0), V(-0.23, 0.09, 0), V(-0.11, 0.13, 0),
    V(0.0, 0.135, 0), V(0.1, 0.12, 0), V(0.155, 0.04, 0),
  ];
  s.moveTo(pts[0].x, pts[0].y);
  s.splineThru([...pts.slice(1), pts[0]].map((p) => new THREE.Vector2(p.x, p.y)));
  s.holes.push(circlePath(0, 0, 0.036), circlePath(-0.14, -0.02, 0.026), circlePath(-0.155, -0.1, 0.022));
  return s;
}

function counterweightShape() {
  const s = new THREE.Shape();
  s.absarc(0, 0, 0.078, Math.PI + 0.55, -0.55, false);
  s.absarc(0, CRANK_THROW, 0.024, -0.25, Math.PI + 0.25, false);
  s.closePath();
  return s;
}

function camLobeShape(r: number, lift: number) {
  const s = new THREE.Shape();
  const n = 40;
  for (let i = 0; i <= n; i++) {
    const a = (i / n) * Math.PI * 2;
    const nose = Math.pow(Math.max(0, Math.cos(a - Math.PI / 2)), 6) * lift;
    const rr = r + nose;
    const x = Math.cos(a) * rr;
    const y = Math.sin(a) * rr;
    if (i === 0) s.moveTo(x, y);
    else s.lineTo(x, y);
  }
  return s;
}

function stadium(c1: THREE.Vector2, r1: number, c2: THREE.Vector2, r2: number, pad: number) {
  // Convex hull of two circles (outer outline of a belt / CVT cover).
  const s = new THREE.Shape();
  const d = c2.clone().sub(c1);
  const ang = Math.atan2(d.y, d.x);
  const R1 = r1 + pad;
  const R2 = r2 + pad;
  const beta = Math.acos((R1 - R2) / d.length());
  s.absarc(c1.x, c1.y, R1, ang + beta, ang - beta + Math.PI * 2, false);
  s.absarc(c2.x, c2.y, R2, ang - beta, ang + beta, false);
  s.closePath();
  return s;
}

export function buildEngine(m: Materials): EngineRig {
  const group = new THREE.Group();
  group.name = 'engine';
  const parts: Part[] = [];
  const add = (p: Part) => {
    parts.push(p);
    group.add(p.object);
    return p;
  };
  const part = (
    id: string,
    build: (g: THREE.Group) => void,
    opts: ConstructorParameters<typeof Part>[3] = {},
    pos?: THREE.Vector3,
  ) => {
    const g = new THREE.Group();
    build(g);
    if (pos) g.position.copy(pos);
    return add(new Part(id, 'engine', g, opts));
  };

  // ── Crankcase halves ────────────────────────────────────────────────
  const caseGeo = extrude(crankcaseShape(), 0.115, 0.006, 24);
  const flange = extrude(
    (() => {
      const s = crankcaseShape();
      s.holes = [];
      const inner = crankcaseShape();
      inner.holes = [];
      return s;
    })(),
    0.008,
    0.002,
    24,
  );
  flange.scale(1.025, 1.025, 1);
  const bossGeo = zCylinder(0.012, 0.134, 16);
  const bossPts: [number, number][] = [[0.12, -0.08], [0.02, -0.165], [-0.14, -0.16], [-0.255, -0.04], [-0.17, 0.11], [0.06, 0.125], [0.14, 0.03]];
  for (const side of [-1, 1] as const) {
    part(
      side < 0 ? 'crankcase-left' : 'crankcase-right',
      (g) => {
        g.add(mesh(caseGeo, m.castAlu));
        const f = mesh(flange, m.alu);
        f.position.z = -side * 0.056;
        g.add(f);
        for (const [x, y] of bossPts) {
          const b = mesh(bossGeo, m.castAlu);
          b.position.set(x, y, 0);
          g.add(b);
        }
      },
      {
        explode: V(0, 0, side * 0.24),
        delay: 0.05,
        label: side < 0 ? 'Crankcase — left half' : 'Crankcase — right half',
      },
      V(0, 0, side * 0.0625),
    );
  }

  // ── Main bearings ───────────────────────────────────────────────────
  const bearingSpecs: [number, number, number, number][] = [
    [0, 0, 0.036, 0.018],
    [-0.14, -0.02, 0.026, 0.012],
    [-0.155, -0.1, 0.022, 0.011],
  ];
  for (const side of [-1, 1] as const) {
    part(
      `bearings-${side < 0 ? 'left' : 'right'}`,
      (g) => {
        for (const [x, y, o, i] of bearingSpecs) {
          const b = bearing(m, o, i, 0.016);
          b.position.set(x, y, 0);
          g.add(b);
        }
      },
      { explode: V(0, 0, side * 0.27), delay: 0.12, label: side > 0 ? 'Main bearings' : undefined, focus: 'crank' },
      V(0, 0, side * 0.112),
    );
  }

  // ── Crankshaft ──────────────────────────────────────────────────────
  const crank = new THREE.Group();
  {
    const shaft = mesh(zCylinder(0.017, 0.3), m.polished);
    crank.add(shaft);
    const cw = extrude(counterweightShape(), 0.02, 0.003, 32);
    for (const z of [-0.03, 0.03]) {
      const w = mesh(cw, m.darkSteel);
      w.position.z = z;
      crank.add(w);
    }
    const pin = mesh(zCylinder(0.0135, 0.05), m.polished);
    pin.position.y = CRANK_THROW;
    crank.add(pin);
    // splined ends
    for (const z of [-0.17, 0.17]) {
      const sp = mesh(zCylinder(0.012, 0.05, 12), m.darkSteel);
      sp.position.z = z;
      crank.add(sp);
    }
    // timing sprocket
    const spr = mesh(gear({ teeth: 16, radius: 0.022, depth: 0.008, bore: 0.012 }), m.darkSteel);
    spr.position.z = 0.095;
    crank.add(spr);
  }
  const crankPart = add(
    new Part('crankshaft', 'engine', (() => {
      const g = new THREE.Group();
      g.add(crank);
      return g;
    })(), { explode: V(0.0, -0.04, 0), delay: 0.25, label: 'Crankshaft', focus: 'crank' }),
  );
  void crankPart;

  // ── Connecting rod ──────────────────────────────────────────────────
  const rod = new THREE.Group();
  {
    const big = mesh(ring(0.026, 0.0135, 0.016), m.polished);
    rod.add(big);
    const small = mesh(ring(0.013, 0.007, 0.014), m.polished);
    small.position.y = ROD_LENGTH;
    rod.add(small);
    const beam = new THREE.Shape();
    beam.moveTo(-0.016, 0.018);
    beam.lineTo(-0.008, ROD_LENGTH - 0.01);
    beam.lineTo(0.008, ROD_LENGTH - 0.01);
    beam.lineTo(0.016, 0.018);
    beam.closePath();
    rod.add(mesh(extrude(beam, 0.01, 0.002, 4), m.polished));
  }
  const rodHolder = new THREE.Group();
  rodHolder.add(rod);
  add(new Part('conrod', 'engine', rodHolder, { explode: V(0, 0.1, 0), delay: 0.32, label: 'Connecting rod', focus: 'piston' }));

  // ── Piston ──────────────────────────────────────────────────────────
  const piston = new THREE.Group();
  {
    const prof = [
      new THREE.Vector2(0.0, 0.032),
      new THREE.Vector2(0.044, 0.032),
      new THREE.Vector2(0.048, 0.028),
      new THREE.Vector2(0.048, -0.004),
      new THREE.Vector2(0.047, -0.032),
      new THREE.Vector2(0.043, -0.034),
      new THREE.Vector2(0.041, -0.03),
    ];
    const body = new THREE.Mesh(new THREE.LatheGeometry(prof, quality.segments), m.alu);
    body.castShadow = true;
    (body.material as THREE.MeshPhysicalMaterial).side = THREE.DoubleSide;
    piston.add(body);
    for (const y of [0.024, 0.015, 0.006]) {
      const r = mesh(new THREE.TorusGeometry(0.0482, 0.0018, 6, quality.segments), m.blackSteel, false);
      r.rotation.x = Math.PI / 2;
      r.position.y = y;
      piston.add(r);
    }
    const pinGeo = zCylinder(0.0075, 0.088, 16);
    piston.add(mesh(pinGeo, m.polished));
  }
  const pistonHolder = new THREE.Group();
  pistonHolder.add(piston);
  add(new Part('piston', 'engine', pistonHolder, { explode: V(0, 0.2, 0), delay: 0.38, label: 'Piston & rings', focus: 'piston' }));

  // ── Cylinder (air-cooled, finned) ───────────────────────────────────
  part(
    'cylinder',
    (g) => {
      const fins = mesh(finStack(0.19, 0.17, 8, 0.0175, 0.0055, 0.012), m.castAlu);
      g.add(fins);
      g.add(mesh(roundedBox(0.15, 0.14, 0.145, 0.014), m.castAlu));
      const liner = new THREE.Mesh(
        new THREE.CylinderGeometry(0.05, 0.05, 0.141, quality.segments, 1, true),
        m.polished,
      );
      (liner.material as THREE.MeshPhysicalMaterial).side = THREE.DoubleSide;
      g.add(liner);
    },
    { explode: V(0, 0.32, 0), delay: 0.45, label: 'Cylinder', focus: 'piston' },
    V(0, 0.2, 0),
  );

  // ── Head gasket ─────────────────────────────────────────────────────
  part(
    'head-gasket',
    (g) => {
      const s = new THREE.Shape();
      s.moveTo(-0.09, -0.08);
      s.lineTo(0.09, -0.08);
      s.lineTo(0.09, 0.08);
      s.lineTo(-0.09, 0.08);
      s.closePath();
      s.holes.push(circlePath(0, 0, 0.051));
      for (const [x, z] of [[0.072, 0.065], [-0.072, 0.065], [0.072, -0.065], [-0.072, -0.065]]) s.holes.push(circlePath(x, z, 0.006));
      const geo = extrude(s, 0.003, 0.0, 32);
      geo.rotateX(Math.PI / 2);
      g.add(mesh(geo, m.gasket, false));
    },
    { explode: V(0, 0.39, 0), delay: 0.5 },
    V(0, 0.272, 0),
  );

  // ── Cylinder head ───────────────────────────────────────────────────
  part(
    'cylinder-head',
    (g) => {
      g.add(mesh(roundedBox(0.18, 0.06, 0.16, 0.012), m.castAlu));
      const fins = mesh(finStack(0.205, 0.185, 3, 0.017, 0.005, 0.012), m.castAlu);
      fins.position.y = -0.008;
      g.add(fins);
      // ports
      const ex = mesh(tube([V(0.08, -0.01, 0), V(0.12, -0.02, 0), V(0.15, -0.05, 0)], 0.018), m.castAlu);
      g.add(ex);
      const inl = mesh(zCylinder(0.02, 0.04, 20), m.castAlu);
      inl.rotation.y = Math.PI / 2;
      inl.position.set(-0.11, 0.005, 0);
      g.add(inl);
      // cam caps
      for (const x of [-0.04, 0.04]) {
        for (const z of [-0.05, 0.05]) {
          const cap = mesh(roundedBox(0.028, 0.016, 0.022, 0.004), m.alu);
          cap.position.set(x, 0.036, z);
          g.add(cap);
        }
      }
    },
    { explode: V(0, 0.45, 0), delay: 0.55, label: 'Cylinder head', focus: 'cams' },
    V(0, 0.304, 0),
  );

  // ── Valves & springs ────────────────────────────────────────────────
  part(
    'valves',
    (g) => {
      const stem = new THREE.CylinderGeometry(0.0028, 0.0028, 0.09, 8);
      const head = lathe([[0.0, 0.0], [0.016, 0.0], [0.017, -0.002], [0.004, -0.012]], 24);
      head.rotateX(-Math.PI / 2);
      const spring = helix(0.01, 0.034, 5, 0.0014);
      for (const x of [-0.04, 0.04]) {
        for (const z of [-0.022, 0.022]) {
          const v = new THREE.Group();
          v.add(mesh(stem, m.polished, false));
          const h = mesh(head, m.polished, false);
          h.position.y = -0.045;
          v.add(h);
          const s = mesh(spring, m.darkSteel, false);
          s.position.y = 0.022;
          v.add(s);
          v.position.set(x, 0, z);
          g.add(v);
        }
      }
    },
    { explode: V(0, 0.555, 0), delay: 0.6, label: 'Valves & springs', focus: 'cams' },
    V(0, 0.3, 0),
  );

  // ── Camshafts ───────────────────────────────────────────────────────
  part(
    'camshafts',
    (g) => {
      const lobe = extrude(camLobeShape(0.012, 0.007), 0.012, 0.001, 8);
      for (const x of [-0.04, 0.04]) {
        const c = new THREE.Group();
        c.add(mesh(zCylinder(0.0075, 0.17, 16), m.polished));
        for (const z of [-0.022, 0.022]) {
          const l = mesh(lobe, m.polished);
          l.position.z = z;
          l.rotation.z = x > 0 ? 0.6 : -0.9;
          c.add(l);
        }
        for (const z of [-0.05, 0.05]) {
          const j = mesh(zCylinder(0.011, 0.014, 20), m.polished);
          j.position.z = z;
          c.add(j);
        }
        const spr = mesh(gear({ teeth: 30, radius: 0.034, depth: 0.007, bore: 0.008, holes: 4, holeRadius: 0.006, holeOrbit: 0.018 }), m.darkSteel);
        spr.position.z = 0.095;
        c.add(spr);
        c.position.x = x;
        g.add(c);
      }
    },
    { explode: V(0, 0.65, 0), delay: 0.66, label: 'Camshafts', focus: 'cams' },
    V(0, 0.345, 0),
  );

  // ── Timing chain & guide ────────────────────────────────────────────
  part(
    'timing-chain',
    (g) => {
      const loop = [
        V(0.0, -0.025, 0), V(0.024, -0.004, 0), V(0.05, 0.16, 0), V(0.074, 0.33, 0), V(0.064, 0.372, 0),
        V(0.04, 0.381, 0), V(0.012, 0.37, 0), V(0.0, 0.352, 0), V(-0.012, 0.37, 0), V(-0.04, 0.381, 0),
        V(-0.064, 0.372, 0), V(-0.074, 0.33, 0), V(-0.05, 0.16, 0), V(-0.024, -0.004, 0),
      ];
      const curve = new THREE.CatmullRomCurve3(loop, true, 'centripetal');
      const n = 120;
      const links = new THREE.InstancedMesh(new THREE.BoxGeometry(0.0085, 0.004, 0.008), m.darkSteel, n);
      const mat = new THREE.Matrix4();
      const q = new THREE.Quaternion();
      const up = V(1, 0, 0);
      for (let i = 0; i < n; i++) {
        const t = i / n;
        const p = curve.getPointAt(t);
        const tan = curve.getTangentAt(t);
        q.setFromUnitVectors(up, tan);
        mat.compose(p, q, V(1, 1, 1));
        links.setMatrixAt(i, mat);
      }
      links.castShadow = true;
      g.add(links);
      const guide = mesh(roundedBox(0.012, 0.26, 0.012, 0.004), m.polymer);
      guide.position.set(-0.078, 0.18, 0);
      guide.rotation.z = -0.08;
      g.add(guide);
    },
    { explode: V(0.0, 0.27, 0.2), delay: 0.62, label: 'Timing chain', focus: 'cams' },
    V(0, 0, 0.095),
  );

  // ── Valve cover ─────────────────────────────────────────────────────
  part(
    'valve-cover',
    (g) => {
      g.add(mesh(roundedBox(0.17, 0.035, 0.15, 0.014), m.alu));
      const plug = new THREE.Group();
      plug.add(mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.05, 16), m.ceramic));
      const hex = mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.012, 6), m.polished);
      hex.position.y = -0.03;
      plug.add(hex);
      plug.position.set(0.05, 0.035, 0);
      plug.rotation.z = -0.35;
      g.add(plug);
    },
    { explode: V(0, 0.77, 0), delay: 0.72, label: 'Valve cover & spark plug' },
    V(0, 0.388, 0),
  );

  // ── Gearbox ─────────────────────────────────────────────────────────
  const gearPairs: [number, number, number][] = [
    [0.03, 0.051, -0.085],
    [0.038, 0.043, -0.055],
    [0.026, 0.055, -0.025],
    [0.045, 0.036, 0.005],
    [0.034, 0.047, 0.035],
  ];
  part(
    'mainshaft',
    (g) => {
      g.add(mesh(zCylinder(0.011, 0.3, 20), m.polished));
      gearPairs.forEach(([r, , z]) => {
        const gg = mesh(gear({ teeth: Math.round(r * 700), radius: r, depth: 0.012, bore: 0.011 }), m.darkSteel);
        gg.position.z = z;
        g.add(gg);
      });
    },
    { explode: V(-0.2, 0.06, -0.06), delay: 0.2, label: 'Gearbox main shaft', focus: 'gearbox' },
    V(-0.14, -0.02, 0),
  );
  part(
    'countershaft',
    (g) => {
      g.add(mesh(zCylinder(0.01, 0.28, 20), m.polished));
      gearPairs.forEach(([, r, z]) => {
        const gg = mesh(gear({ teeth: Math.round(r * 700), radius: r, depth: 0.012, bore: 0.01, holes: r > 0.045 ? 5 : 0, holeRadius: 0.006 }), m.darkSteel);
        gg.position.z = z;
        g.add(gg);
      });
      const out = mesh(gear({ teeth: 14, radius: 0.024, depth: 0.014, bore: 0.01 }), m.blackSteel);
      out.position.z = -0.13;
      g.add(out);
    },
    { explode: V(-0.26, -0.12, 0.06), delay: 0.24, label: 'Countershaft', focus: 'gearbox' },
    V(-0.155, -0.1, 0),
  );
  part(
    'shift-drum',
    (g) => {
      g.add(mesh(zCylinder(0.019, 0.14, 24), m.polished));
      for (const z of [-0.04, 0.0, 0.04]) {
        const gr = mesh(new THREE.TorusGeometry(0.019, 0.0026, 6, 32), m.darkSteel, false);
        gr.position.z = z;
        g.add(gr);
      }
      const forkShape = new THREE.Shape();
      forkShape.absarc(0, 0, 0.04, Math.PI * 0.15, Math.PI * 0.85, false);
      forkShape.absarc(0, 0, 0.032, Math.PI * 0.85, Math.PI * 0.15, true);
      forkShape.closePath();
      const fork = extrude(forkShape, 0.005, 0.001, 12);
      for (const z of [-0.04, 0.04]) {
        const f = mesh(fork, m.darkSteel);
        f.position.set(-0.07, 0.03, z);
        f.rotation.z = 0.5;
        g.add(f);
      }
    },
    { explode: V(0.02, -0.24, 0), delay: 0.28, label: 'Shift drum & forks', focus: 'gearbox' },
    V(-0.05, -0.125, 0),
  );

  // ── Magneto side: stator, flywheel, cover ───────────────────────────
  part(
    'stator',
    (g) => {
      g.add(mesh(ring(0.05, 0.022, 0.02), m.darkSteel));
      const n = 12;
      const coil = new THREE.InstancedMesh(roundedBox(0.026, 0.017, 0.024, 0.006, 2), m.copper, n);
      const mat = new THREE.Matrix4();
      const q = new THREE.Quaternion();
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        q.setFromAxisAngle(V(0, 0, 1), a);
        mat.compose(V(Math.cos(a) * 0.062, Math.sin(a) * 0.062, 0), q, V(1, 1, 1));
        coil.setMatrixAt(i, mat);
      }
      coil.castShadow = true;
      g.add(coil);
    },
    { explode: V(0, 0.02, -0.3), delay: 0.35, label: 'Stator', focus: 'magneto' },
    V(0, 0, -0.165),
  );
  const flywheel = new THREE.Group();
  {
    const bowl = mesh(
      lathe([[0.02, -0.028], [0.086, -0.028], [0.09, -0.022], [0.09, 0.024], [0.084, 0.024], [0.084, -0.02], [0.02, -0.02]], quality.segments),
      m.darkSteel,
    );
    flywheel.add(bowl);
    const face = mesh(ring(0.084, 0.02, 0.004), m.polished);
    face.position.z = -0.029;
    flywheel.add(face);
    const starter = mesh(gear({ teeth: 48, radius: 0.06, depth: 0.008, bore: 0.02 }), m.blackSteel);
    starter.position.z = 0.032;
    flywheel.add(starter);
  }
  const flyHolder = new THREE.Group();
  flyHolder.add(flywheel);
  flyHolder.position.set(0, 0, -0.17);
  add(new Part('flywheel', 'engine', flyHolder, { explode: V(0, 0.02, -0.47), delay: 0.3, label: 'Flywheel rotor', focus: 'magneto' }));
  part(
    'magneto-cover',
    (g) => {
      const s = new THREE.Shape();
      s.absarc(0, 0, 0.108, 0, Math.PI * 2, false);
      const geo = extrude(s, 0.04, 0.01, 48);
      g.add(mesh(geo, m.castAlu));
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2;
        const b = mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.01, 6), m.polished, false);
        b.rotation.x = Math.PI / 2;
        b.position.set(Math.cos(a) * 0.1, Math.sin(a) * 0.1, -0.026);
        g.add(b);
      }
      const rib = mesh(ring(0.06, 0.05, 0.012), m.alu);
      rib.position.z = -0.026;
      g.add(rib);
    },
    { explode: V(0, 0.03, -0.66), delay: 0.0, label: 'Magneto cover' },
    V(0, 0, -0.215),
  );

  // ── CVT side: clutch, pulleys, belt, cover ──────────────────────────
  part(
    'clutch',
    (g) => {
      for (let i = 0; i < 7; i++) {
        const d = mesh(ring(0.044 - (i % 2) * 0.004, 0.018, 0.0035), i % 2 ? m.polished : m.blackSteel, false);
        d.position.z = i * 0.0055;
        g.add(d);
      }
      const basket = mesh(gear({ teeth: 52, radius: 0.052, depth: 0.012, bore: 0.03, holes: 6, holeRadius: 0.004, holeOrbit: 0.041 }), m.darkSteel);
      basket.position.z = -0.012;
      g.add(basket);
      const springs = helix(0.006, 0.02, 4, 0.0012);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + 0.4;
        const sp = mesh(springs, m.polished, false);
        sp.rotation.x = Math.PI / 2;
        sp.position.set(Math.cos(a) * 0.026, Math.sin(a) * 0.026, 0.04);
        g.add(sp);
      }
    },
    { explode: V(0, -0.02, 0.36), delay: 0.25, label: 'Clutch pack', focus: 'cvt' },
    V(-0.14, -0.02, 0.135),
  );
  const drivePulley = new THREE.Group();
  {
    const cone = lathe([[0.012, 0.0], [0.07, 0.016], [0.072, 0.019], [0.012, 0.022]], quality.segments);
    const a = mesh(cone, m.alu);
    a.position.z = -0.006;
    const b = mesh(cone, m.alu);
    b.rotation.y = Math.PI;
    b.position.z = 0.006;
    drivePulley.add(a, b);
    const vanes = new THREE.InstancedMesh(new THREE.BoxGeometry(0.004, 0.026, 0.012), m.castAlu, 12);
    const mat = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    for (let i = 0; i < 12; i++) {
      const ang = (i / 12) * Math.PI * 2;
      q.setFromAxisAngle(V(0, 0, 1), ang);
      mat.compose(V(Math.cos(ang) * 0.05, Math.sin(ang) * 0.05, 0.034), q, V(1, 1, 1));
      vanes.setMatrixAt(i, mat);
    }
    drivePulley.add(vanes);
  }
  const driveHolder = new THREE.Group();
  driveHolder.add(drivePulley);
  driveHolder.position.set(0, 0, 0.2);
  add(new Part('drive-pulley', 'engine', driveHolder, { explode: V(0.06, 0.02, 0.44), delay: 0.15, label: 'CVT drive pulley', focus: 'cvt' }));

  const drivenPulley = new THREE.Group();
  {
    const cone = lathe([[0.016, 0.0], [0.082, 0.018], [0.084, 0.021], [0.016, 0.024]], quality.segments);
    const a = mesh(cone, m.alu);
    a.position.z = -0.006;
    const b = mesh(cone, m.alu);
    b.rotation.y = Math.PI;
    b.position.z = 0.006;
    drivenPulley.add(a, b);
    const spring = mesh(helix(0.028, 0.05, 5, 0.003), m.darkSteel);
    spring.rotation.x = Math.PI / 2;
    spring.position.z = 0.05;
    drivenPulley.add(spring);
    const bell = mesh(lathe([[0.02, -0.03], [0.088, -0.03], [0.09, -0.026], [0.09, 0.0], [0.086, 0.0], [0.086, -0.026], [0.02, -0.026]], quality.segments), m.darkSteel);
    bell.position.z = -0.03;
    drivenPulley.add(bell);
  }
  const drivenHolder = new THREE.Group();
  drivenHolder.add(drivenPulley);
  drivenHolder.position.set(-0.31, -0.02, 0.2);
  add(new Part('driven-pulley', 'engine', drivenHolder, { explode: V(-0.08, 0.0, 0.46), delay: 0.18, label: 'CVT driven pulley & clutch bell', focus: 'cvt' }));

  part(
    'drive-belt',
    (g) => {
      const c1 = new THREE.Vector2(0, 0);
      const c2 = new THREE.Vector2(-0.31, -0.02);
      const outline = stadium(c1, 0.05, c2, 0.068, 0);
      const pts = outline.getSpacedPoints(160).map((p) => V(p.x, p.y, 0));
      pts.pop();
      const geo = tube(pts, 0.009, true, 200);
      geo.scale(1, 1, 1.5);
      g.add(mesh(geo, m.rubber));
    },
    { explode: V(0, 0.01, 0.6), delay: 0.12, label: 'Drive belt', focus: 'cvt' },
    V(0, 0, 0.2),
  );

  part(
    'cvt-cover',
    (g) => {
      const s = stadium(new THREE.Vector2(0, 0), 0.1, new THREE.Vector2(-0.31, -0.02), 0.115, 0);
      g.add(mesh(extrude(s, 0.07, 0.014, 48), m.castAlu));
      const vent = mesh(zCylinder(0.03, 0.03, 24), m.blackSteel);
      vent.position.set(0.02, 0.06, 0.04);
      g.add(vent);
      const ribGeo = roundedBox(0.3, 0.008, 0.01, 0.003);
      for (const y of [-0.04, 0.0, 0.04]) {
        const r = mesh(ribGeo, m.alu, false);
        r.position.set(-0.16, y - 0.01, 0.046);
        g.add(r);
      }
    },
    { explode: V(0, 0.04, 0.82), delay: 0.0, label: 'CVT cover' },
    V(0, 0, 0.238),
  );

  // ── Exhaust header & intake ─────────────────────────────────────────
  part(
    'exhaust',
    (g) => {
      const path = [V(0.15, 0.255, 0), V(0.2, 0.2, 0.0), V(0.22, 0.05, 0.04), V(0.18, -0.12, 0.09), V(0.02, -0.2, 0.12), V(-0.3, -0.18, 0.13)];
      g.add(mesh(tube(path, 0.019, false, 80), m.heat));
      const flange = mesh(ring(0.03, 0.019, 0.008), m.polished);
      flange.position.set(0.15, 0.255, 0);
      flange.rotation.y = Math.PI / 2;
      flange.rotation.x = 0.8;
      g.add(flange);
    },
    { explode: V(0.32, 0.06, 0.12), delay: 0.0, label: 'Exhaust header' },
  );
  part(
    'intake',
    (g) => {
      const path = [V(-0.13, 0.31, 0), V(-0.19, 0.33, 0), V(-0.25, 0.37, 0)];
      g.add(mesh(tube(path, 0.022, false, 24), m.rubber));
      const body = mesh(roundedBox(0.06, 0.07, 0.07, 0.01), m.alu);
      body.position.set(-0.29, 0.385, 0);
      g.add(body);
    },
    { explode: V(-0.3, 0.27, 0), delay: 0.05, label: 'Intake & throttle body' },
  );

  // ── Kinematics ──────────────────────────────────────────────────────
  const pin = new THREE.Vector2();
  const setCrankAngle = (theta: number, pistonLift: number, rodLift: number) => {
    crank.rotation.z = -theta;
    pin.set(Math.sin(theta) * CRANK_THROW, Math.cos(theta) * CRANK_THROW);
    const yPiston = pin.y + Math.sqrt(ROD_LENGTH * ROD_LENGTH - pin.x * pin.x);
    piston.position.set(0, yPiston + pistonLift, 0);
    // Rod: big end follows pin (offset by its own explode lift), small end aims at piston pin.
    const bigY = pin.y + rodLift;
    rod.position.set(pin.x, bigY, 0);
    const dx = -pin.x;
    const dy = yPiston + pistonLift - bigY;
    rod.rotation.z = Math.atan2(-dx, dy);
    const len = Math.hypot(dx, dy);
    rod.scale.set(1, Math.max(0.6, Math.min(1, len / ROD_LENGTH)), 1);
    drivePulley.rotation.z = -theta;
    drivenPulley.rotation.z = -theta * 0.62;
    flywheel.rotation.z = -theta;
  };
  setCrankAngle(0, 0, 0);

  return { group, parts, crank, rod, piston, drivePulley, drivenPulley, flywheel, setCrankAngle };
}

export { bearing };
// keep tree-shaking honest for helpers only used here
void mergeGeometries;
