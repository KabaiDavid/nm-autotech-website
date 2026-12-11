import * as THREE from 'three';
import type { Materials } from './materials';
import { Part } from './Part';
import { bentTube, extrude, helix, lathe, ring, roundedBox, tube, zCylinder, quality } from './geometry';
import { buildEngine, type EngineRig } from './engine';

/**
 * Procedural utility ATV. World units are metres, ground at y = 0,
 * vehicle front towards +X. Proportions follow a typical 500–700 cc
 * utility quad: ~2.1 m long, ~1.2 m wide, 26" tyres.
 */

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

export const WHEEL_R = 0.33;
export const AXLE_FRONT = 0.66;
export const AXLE_REAR = -0.64;
export const TRACK = 0.47; // wheel centre |z|
export const ENGINE_POS = V(-0.03, 0.43, 0);
export const ENGINE_SCALE = 0.86;

export interface QuadRig {
  root: THREE.Group;
  parts: Part[];
  engine: EngineRig;
  wheels: THREE.Group[];
}

function mesh(geo: THREE.BufferGeometry, mat: THREE.Material, cast = true) {
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = cast;
  m.receiveShadow = true;
  return m;
}

/** A thin shell following a 2D centre-line (side profile), as moulded fenders are. */
function shellShape(centre: [number, number][], thickness: number) {
  const curve = new THREE.SplineCurve(centre.map(([x, y]) => new THREE.Vector2(x, y)));
  const n = 48;
  const outer: THREE.Vector2[] = [];
  const inner: THREE.Vector2[] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const p = curve.getPoint(t);
    const tan = curve.getTangent(t);
    const nrm = new THREE.Vector2(-tan.y, tan.x);
    outer.push(p.clone().addScaledVector(nrm, thickness / 2));
    inner.push(p.clone().addScaledVector(nrm, -thickness / 2));
  }
  const s = new THREE.Shape(outer);
  inner.reverse().forEach((p) => s.lineTo(p.x, p.y));
  s.closePath();
  return s;
}

function fenderShape(rear: boolean) {
  const k = rear ? -1 : 1;
  const line: [number, number][] = [
    [0.385, -0.03], [0.42, 0.16], [0.375, 0.33], [0.22, 0.425], [0.0, 0.45], [-0.25, 0.44], [-0.385, 0.34], [-0.45, 0.17], [-0.5, 0.02],
  ];
  return shellShape(line.map(([x, y]) => [x * k, y]), 0.032);
}

function wheel(m: Materials, side: 1 | -1) {
  const g = new THREE.Group();
  const tyre = mesh(
    lathe(
      [
        [0.21, -0.118], [0.25, -0.128], [0.29, -0.126], [0.318, -0.112], [0.33, -0.08], [0.332, -0.04],
        [0.332, 0.04], [0.33, 0.08], [0.318, 0.112], [0.29, 0.126], [0.25, 0.128], [0.21, 0.118],
      ],
      quality.segments,
    ),
    m.rubber,
  );
  g.add(tyre);
  // Chevron lugs — instanced.
  const n = 34;
  const lug = new THREE.InstancedMesh(roundedBox(0.042, 0.017, 0.066, 0.005, 1), m.rubber, n * 2);
  const mat = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const qa = new THREE.Quaternion();
  const qb = new THREE.Quaternion();
  let idx = 0;
  for (let row = 0; row < 2; row++) {
    for (let i = 0; i < n; i++) {
      const a = ((i + row * 0.5) / n) * Math.PI * 2;
      qa.setFromAxisAngle(V(0, 0, 1), a - Math.PI / 2);
      qb.setFromAxisAngle(V(0, 1, 0), row ? 0.42 : -0.42);
      q.copy(qa).multiply(qb);
      mat.compose(V(Math.cos(a) * 0.333, Math.sin(a) * 0.333, row ? 0.052 : -0.052), q, V(1, 1, 1));
      lug.setMatrixAt(idx++, mat);
    }
  }
  lug.castShadow = true;
  g.add(lug);
  // Rim: barrel + six-spoke face.
  g.add(mesh(ring(0.212, 0.198, 0.2), m.blackSteel));
  const face = new THREE.Shape();
  face.absarc(0, 0, 0.205, 0, Math.PI * 2, false);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    const h = new THREE.Path();
    const r0 = 0.07;
    const r1 = 0.185;
    h.moveTo(Math.cos(a - 0.38) * r0, Math.sin(a - 0.38) * r0);
    h.absarc(0, 0, r1, a - 0.36, a + 0.36, false);
    h.lineTo(Math.cos(a + 0.38) * r0, Math.sin(a + 0.38) * r0);
    h.closePath();
    face.holes.push(h);
  }
  const faceMesh = mesh(extrude(face, 0.014, 0.004, 48), m.blackSteel);
  faceMesh.position.z = side * 0.055;
  g.add(faceMesh);
  const hub = mesh(zCylinder(0.05, 0.1, 24), m.titanium);
  hub.position.z = side * 0.03;
  g.add(hub);
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const nut = mesh(zCylinder(0.009, 0.02, 6), m.polished, false);
    nut.position.set(Math.cos(a) * 0.032, Math.sin(a) * 0.032, side * 0.085);
    g.add(nut);
  }
  // Brake disc behind the face.
  const disc = mesh(ring(0.12, 0.05, 0.005), m.polished);
  disc.position.z = -side * 0.02;
  g.add(disc);
  return g;
}

export function buildQuad(m: Materials): QuadRig {
  const root = new THREE.Group();
  root.name = 'atv';
  const parts: Part[] = [];
  const part = (
    id: string,
    layer: 'body' | 'chassis',
    build: (g: THREE.Group) => void,
    opts: ConstructorParameters<typeof Part>[3] = {},
    pos?: THREE.Vector3,
  ) => {
    const g = new THREE.Group();
    build(g);
    if (pos) g.position.copy(pos);
    const p = new Part(id, layer, g, opts);
    parts.push(p);
    root.add(g);
    return p;
  };

  // ══ BODY ═══════════════════════════════════════════════════════════
  for (const [rear, x] of [[false, AXLE_FRONT], [true, AXLE_REAR]] as const) {
    for (const side of [-1, 1] as const) {
      part(
        `fender-${rear ? 'rear' : 'front'}-${side < 0 ? 'l' : 'r'}`,
        'body',
        (g) => {
          g.add(mesh(extrude(fenderShape(rear), 0.33, 0.014, 6), m.body));
        },
        {
          explode: V(rear ? -0.32 : 0.32, 0.42, side * 0.36),
          spin: new THREE.Euler(side * 0.18, 0, rear ? 0.1 : -0.1),
          delay: rear ? 0.15 : 0.05,
          label: !rear && side > 0 ? 'Body panels' : undefined,
        },
        V(x, WHEEL_R, side * (TRACK + 0.005)),
      );
    }
  }
  // Front hood / nose between fenders.
  part(
    'hood',
    'body',
    (g) => {
      const s = new THREE.Shape();
      s.moveTo(-0.02, 0.0);
      s.bezierCurveTo(0.2, 0.01, 0.42, -0.02, 0.56, -0.07);
      s.quadraticCurveTo(0.68, -0.11, 0.69, -0.2);
      s.lineTo(0.66, -0.31);
      s.lineTo(0.46, -0.33);
      s.quadraticCurveTo(0.2, -0.2, 0.02, -0.12);
      s.closePath();
      g.add(mesh(extrude(s, 0.5, 0.035, 20), m.body));
      // headlight lenses
      for (const z of [-0.17, 0.17]) {
        const lens = mesh(roundedBox(0.03, 0.045, 0.14, 0.012), m.lens, false);
        lens.position.set(0.705, -0.2, z);
        lens.rotation.z = 0.2;
        g.add(lens);
      }
      const grille = mesh(roundedBox(0.03, 0.09, 0.18, 0.01), m.bodyMatte);
      grille.position.set(0.69, -0.25, 0);
      g.add(grille);
    },
    { explode: V(0.38, 0.5, 0), spin: new THREE.Euler(0, 0, -0.16), delay: 0.0 },
    V(0.32, 0.82, 0),
  );
  part(
    'tank-cover',
    'body',
    (g) => {
      g.add(mesh(roundedBox(0.38, 0.12, 0.36, 0.05, 4), m.body));
      const cap = mesh(zCylinder(0.035, 0.02, 24), m.titanium);
      cap.rotation.x = Math.PI / 2;
      cap.position.set(0.04, 0.065, 0);
      g.add(cap);
    },
    { explode: V(0.08, 0.62, 0), delay: 0.1 },
    V(0.12, 0.86, 0),
  );
  part(
    'seat',
    'body',
    (g) => {
      const s = roundedBox(0.66, 0.11, 0.34, 0.05, 4);
      g.add(mesh(s, m.seat));
      const base = mesh(roundedBox(0.68, 0.04, 0.36, 0.015), m.bodyMatte);
      base.position.y = -0.06;
      g.add(base);
    },
    { explode: V(-0.3, 0.66, 0), spin: new THREE.Euler(0, 0, 0.12), delay: 0.12, label: 'Seat' },
    V(-0.36, 0.9, 0),
  );
  for (const side of [-1, 1] as const) {
    part(
      `side-panel-${side < 0 ? 'l' : 'r'}`,
      'body',
      (g) => {
        const s = new THREE.Shape();
        s.moveTo(-0.3, 0.04);
        s.lineTo(0.22, 0.02);
        s.lineTo(0.3, 0.16);
        s.lineTo(0.2, 0.33);
        s.lineTo(-0.4, 0.36);
        s.closePath();
        const geo = extrude(s, 0.022, 0.008, 8);
        g.add(mesh(geo, m.body));
        // vent slats
        for (let i = 0; i < 4; i++) {
          const slat = mesh(roundedBox(0.2, 0.012, 0.01, 0.004), m.bodyMatte, false);
          slat.position.set(-0.05, 0.12 + i * 0.045, side * 0.016);
          g.add(slat);
        }
      },
      { explode: V(0.0, 0.3, side * 0.42), delay: 0.2 },
      V(-0.02, 0.48, side * 0.27),
    );
    part(
      `footwell-${side < 0 ? 'l' : 'r'}`,
      'body',
      (g) => {
        g.add(mesh(roundedBox(0.62, 0.025, 0.24, 0.01), m.bodyMatte));
        // grip pegs
        const peg = new THREE.InstancedMesh(new THREE.BoxGeometry(0.02, 0.012, 0.02), m.titanium, 24);
        const mat = new THREE.Matrix4();
        let i = 0;
        for (let a = 0; a < 6; a++) for (let b = 0; b < 4; b++) {
          mat.makeTranslation(-0.25 + a * 0.1, 0.018, -0.08 + b * 0.055);
          peg.setMatrixAt(i++, mat);
        }
        g.add(peg);
      },
      { explode: V(0, -0.1, side * 0.4), delay: 0.25 },
      V(-0.02, 0.36, side * 0.43),
    );
  }
  // Racks.
  const rack = (len: number, width: number) => {
    const g = new THREE.Group();
    const hw = width / 2;
    const outline = [V(-len / 2, 0, -hw), V(len / 2, 0, -hw), V(len / 2, 0, hw), V(-len / 2, 0, hw), V(-len / 2, 0, -hw)];
    g.add(mesh(bentTube(outline, 0.014), m.blackSteel));
    for (let i = 1; i < 5; i++) {
      const x = -len / 2 + (i * len) / 5;
      g.add(mesh(bentTube([V(x, 0, -hw), V(x, 0, hw)], 0.008), m.blackSteel));
    }
    return g;
  };
  part('rack-front', 'body', (g) => g.add(rack(0.36, 0.72)), { explode: V(0.42, 0.55, 0), delay: 0.0 }, V(0.78, 0.86, 0));
  part('rack-rear', 'body', (g) => g.add(rack(0.42, 0.78)), { explode: V(-0.45, 0.55, 0), delay: 0.08 }, V(-0.86, 0.88, 0));
  // Handlebars & steering.
  part(
    'handlebar',
    'body',
    (g) => {
      g.add(mesh(tube([V(0.38, 0.5, 0), V(0.3, 0.78, 0), V(0.24, 1.02, 0)], 0.018, false, 16), m.frame));
      const bar = [V(0.18, 1.07, -0.4), V(0.2, 1.06, -0.25), V(0.25, 1.03, -0.1), V(0.25, 1.03, 0.1), V(0.2, 1.06, 0.25), V(0.18, 1.07, 0.4)];
      g.add(mesh(tube(bar, 0.013, false, 40), m.titanium));
      for (const z of [-0.36, 0.36]) {
        const grip = mesh(zCylinder(0.02, 0.12, 16), m.rubber);
        grip.position.set(0.18, 1.07, z);
        g.add(grip);
        const guard = mesh(roundedBox(0.1, 0.06, 0.12, 0.02), m.body);
        guard.position.set(0.26, 1.08, z);
        g.add(guard);
      }
      const pod = mesh(roundedBox(0.1, 0.06, 0.18, 0.02), m.body);
      pod.position.set(0.26, 1.06, 0);
      g.add(pod);
    },
    { explode: V(0.25, 0.55, 0), delay: 0.18, label: 'Steering' },
  );

  // ══ CHASSIS ════════════════════════════════════════════════════════
  part(
    'frame',
    'chassis',
    (g) => {
      for (const s of [-1, 1]) {
        const z = s * 0.16;
        const upper = [V(0.86, 0.5, z * 0.9), V(0.62, 0.66, z), V(0.28, 0.72, z), V(-0.3, 0.76, z), V(-0.75, 0.78, z), V(-0.98, 0.72, z * 0.9)];
        const lower = [V(0.82, 0.3, z * 0.8), V(0.5, 0.24, z), V(-0.1, 0.23, z), V(-0.62, 0.26, z), V(-0.9, 0.36, z * 0.9)];
        g.add(mesh(tube(upper, 0.02, false, 48), m.frame));
        g.add(mesh(tube(lower, 0.021, false, 48), m.frame));
        for (const [x0, x1] of [[0.62, 0.55], [0.2, 0.25], [-0.42, -0.36], [-0.82, -0.82]]) {
          g.add(mesh(bentTube([V(x0, 0.67 + (x0 < -0.5 ? 0.1 : 0), z), V(x1, 0.25, z)], 0.016), m.frame));
        }
      }
      for (const [x, y] of [[0.8, 0.32], [0.6, 0.66], [-0.1, 0.23], [-0.65, 0.78], [-0.88, 0.36]]) {
        g.add(mesh(bentTube([V(x, y, -0.16), V(x, y, 0.16)], 0.016), m.frame));
      }
      // bumper
      g.add(mesh(bentTube([V(0.86, 0.3, -0.2), V(1.02, 0.36, -0.2), V(1.04, 0.56, -0.16), V(1.04, 0.56, 0.16), V(1.02, 0.36, 0.2), V(0.86, 0.3, 0.2)], 0.02), m.blackSteel));
      // skid plate
      const skid = mesh(roundedBox(0.9, 0.012, 0.34, 0.006), m.titanium);
      skid.position.set(-0.05, 0.205, 0);
      g.add(skid);
    },
    { explode: V(0, -0.22, 0), delay: 0.2, label: 'Steel frame' },
  );
  // Suspension: double wishbones front, IRS rear.
  for (const [x, front] of [[AXLE_FRONT, true], [AXLE_REAR, false]] as const) {
    for (const side of [-1, 1] as const) {
      part(
        `suspension-${front ? 'f' : 'r'}-${side < 0 ? 'l' : 'r'}`,
        'chassis',
        (g) => {
          const hub = V(x, WHEEL_R, side * (TRACK - 0.12));
          const k = front ? 1 : -1;
          for (const [y0, y1] of [[0.27, WHEEL_R - 0.06], [0.42, WHEEL_R + 0.08]]) {
            g.add(mesh(bentTube([V(x + 0.12 * k, y0, side * 0.15), hub.clone().setY(y1), V(x - 0.12 * k, y0, side * 0.15)], 0.013), m.blackSteel));
          }
          // shock absorber
          const top = V(x - 0.06 * k, 0.72, side * 0.2);
          const bot = V(x, WHEEL_R - 0.02, side * (TRACK - 0.16));
          const shock = new THREE.Group();
          const len = top.distanceTo(bot);
          shock.add(mesh(new THREE.CylinderGeometry(0.018, 0.018, len * 0.55, 16), m.titanium));
          const sp = mesh(helix(0.032, len * 0.62, 9, 0.0055), m.darkSteel);
          sp.position.y = -len * 0.12;
          shock.add(sp);
          const rodm = mesh(new THREE.CylinderGeometry(0.008, 0.008, len, 10), m.polished);
          shock.add(rodm);
          shock.position.copy(top).add(bot).multiplyScalar(0.5);
          shock.quaternion.setFromUnitVectors(V(0, 1, 0), top.clone().sub(bot).normalize());
          g.add(shock);
          // upright / knuckle
          const knuckle = mesh(roundedBox(0.05, 0.18, 0.04, 0.012), m.castAlu);
          knuckle.position.copy(hub).setZ(side * (TRACK - 0.13));
          g.add(knuckle);
        },
        { explode: V(front ? 0.14 : -0.14, 0.05, side * 0.3), delay: 0.35, label: front && side > 0 ? 'Suspension' : undefined },
      );
    }
  }
  const wheels: THREE.Group[] = [];
  for (const [x, front] of [[AXLE_FRONT, true], [AXLE_REAR, false]] as const) {
    for (const side of [-1, 1] as const) {
      const p = part(
        `wheel-${front ? 'f' : 'r'}-${side < 0 ? 'l' : 'r'}`,
        'chassis',
        (g) => {
          const w = wheel(m, side);
          wheels.push(w);
          g.add(w);
        },
        { explode: V(front ? 0.32 : -0.32, 0.0, side * 0.5), spin: new THREE.Euler(0, side * 0.4, 0), delay: 0.3, label: front && side > 0 ? 'Wheels & tyres' : undefined },
        V(x, WHEEL_R, side * TRACK),
      );
      void p;
    }
  }
  // Drive shafts (front & rear prop shafts).
  part(
    'driveline',
    'chassis',
    (g) => {
      g.add(mesh(tube([V(-0.2, 0.32, 0.03), V(-0.62, WHEEL_R, 0.03)], 0.016, false, 8), m.polished));
      g.add(mesh(tube([V(0.12, 0.32, 0.03), V(0.64, WHEEL_R, 0.03)], 0.016, false, 8), m.polished));
      for (const x of [AXLE_FRONT, AXLE_REAR]) {
        const diff = mesh(lathe([[0.0, -0.06], [0.07, -0.05], [0.08, 0.0], [0.07, 0.05], [0.0, 0.06]], 24), m.castAlu);
        diff.position.set(x, WHEEL_R, 0.03);
        g.add(diff);
        g.add(mesh(bentTube([V(x, WHEEL_R, -TRACK + 0.12), V(x, WHEEL_R, TRACK - 0.12)], 0.014), m.polished));
      }
    },
    { explode: V(0, -0.15, -0.1), delay: 0.4, label: 'Driveline' },
  );

  // ══ ENGINE ═════════════════════════════════════════════════════════
  const engine = buildEngine(m);
  engine.group.position.copy(ENGINE_POS);
  engine.group.scale.setScalar(ENGINE_SCALE);
  root.add(engine.group);
  parts.push(...engine.parts);

  return { root, parts, engine, wheels };
}
