import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { createMaterials } from './materials';
import { buildQuad, type QuadRig } from './quad';
import { quality } from './geometry';
import type { Part } from './Part';
import { focusSlots } from '../content/components';
import { clamp, lerp, smoothstep, bell, easeInOutCubic } from '../utils/math';

/**
 * The cinematic stage: one WebGL scene whose entire state is a pure
 * function of scroll progress `p` (0–1). Scrolling backwards therefore
 * reverses everything exactly.
 */

export interface StageOptions {
  canvas: HTMLCanvasElement;
  labelLayer: HTMLElement;
  mobile: boolean;
  reducedMotion: boolean;
}

/** Timeline anchors (fractions of the pinned scroll distance). */
export const T = {
  heroEnd: 0.07,
  machine: [0.08, 0.26] as const,
  surface: [0.28, 0.46] as const,
  exploded: [0.47, 0.61] as const,
  focus: [0.62, 0.885] as const,
  reassembly: [0.885, 1.0] as const,
};

interface CamKey {
  p: number;
  pos: THREE.Vector3;
  target: THREE.Vector3;
  fov: number;
  shift: number;
}

const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

/** Labels shown in the exploded overview; the rest appear with their focus slot. */
const MOBILE_PRIMARY = new Set(['camshafts', 'cylinder-head', 'cylinder', 'piston', 'crankshaft']);
const PRIMARY = new Set(['valve-cover', 'camshafts', 'cylinder-head', 'cylinder', 'piston', 'crankshaft', 'magneto-cover', 'cvt-cover', 'drive-belt', 'shift-drum']);

export class Stage {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(28, 1, 0.05, 60);
  readonly rig: QuadRig;
  private opts: StageOptions;
  private keys: CamKey[] = [];
  private labels: { part: Part; el: HTMLElement; layer: 'outer' | 'engine'; primary: boolean }[] = [];
  private key!: THREE.SpotLight;
  private rim!: THREE.DirectionalLight;
  private rim2!: THREE.DirectionalLight;
  private scan!: THREE.PointLight;
  private fill!: THREE.HemisphereLight;
  private pool!: THREE.Mesh;
  private grid!: THREE.Mesh;
  private beam!: THREE.Mesh;
  private dust!: THREE.Points;
  private bgA = new THREE.Color(0x050607);
  private bgB = new THREE.Color(0x0a0c0f);
  private bg = new THREE.Color();
  private progress = 0;
  private intro = 0;
  private running = false;
  private visible = true;
  private raf = 0;
  private clock = new THREE.Timer();
  private frameTimes: number[] = [];
  private pixelRatio: number;
  private width = 1;
  private height = 1;
  /** Current focus slot index (or -1) — read by the DOM overlay. */
  focusIndex = -1;
  focusWeight = 0;

  constructor(opts: StageOptions) {
    this.opts = opts;
    quality.segments = opts.mobile ? 32 : 56;
    this.renderer = new THREE.WebGLRenderer({
      canvas: opts.canvas,
      antialias: !opts.mobile,
      alpha: false,
      powerPreference: 'high-performance',
      stencil: false,
    });
    this.pixelRatio = Math.min(window.devicePixelRatio || 1, opts.mobile ? 1.6 : 1.75);
    this.renderer.setPixelRatio(this.pixelRatio);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = !opts.mobile;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.32;
    pmrem.dispose();
    this.scene.background = this.bg.copy(this.bgA);
    this.scene.fog = new THREE.Fog(0x050607, 4.5, 12);

    const materials = createMaterials();
    this.rig = buildQuad(materials);
    this.scene.add(this.rig.root);

    const edgeMat = new THREE.LineBasicMaterial({ color: 0xc9ced4, transparent: true, opacity: 0, depthWrite: false });
    for (const part of this.rig.parts) part.finalize(part.layer !== 'engine' && !opts.mobile, edgeMat);

    this.buildEnvironment();
    this.buildLabels();
    this.buildCameraKeys();
  }

  // ── Environment ─────────────────────────────────────────────────────
  private buildEnvironment() {
    const { mobile } = this.opts;
    this.fill = new THREE.HemisphereLight(0x9aa4b2, 0x050505, 0.25);
    this.scene.add(this.fill);

    this.key = new THREE.SpotLight(0xf3f1ec, 40, 14, Math.PI / 8, 0.85, 1.4);
    this.key.position.set(1.6, 5.2, 2.4);
    this.key.target.position.set(0, 0.4, 0);
    this.key.castShadow = !mobile;
    this.key.shadow.mapSize.set(2048, 2048);
    this.key.shadow.bias = -0.0002;
    this.key.shadow.normalBias = 0.02;
    this.key.shadow.radius = 4;
    this.scene.add(this.key, this.key.target);

    this.rim = new THREE.DirectionalLight(0xb9c6d6, 2.2);
    this.rim.position.set(-4, 2.2, -3.5);
    this.rim2 = new THREE.DirectionalLight(0xdfe5ec, 1.1);
    this.rim2.position.set(3.5, 1.2, -4);
    this.scene.add(this.rim, this.rim2);

    this.scan = new THREE.PointLight(0xffffff, 0, 3.2, 1.6);
    this.scan.position.set(1.5, 0.9, 1.2);
    this.scene.add(this.scan);

    // Floor
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(14, 64),
      new THREE.MeshStandardMaterial({ color: 0x060708, roughness: 0.92, metalness: 0.1, envMapIntensity: 0.15 }),
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    this.scene.add(floor);

    // Light pool + contact shadow (cheap, works without shadow maps too).
    this.pool = new THREE.Mesh(
      new THREE.PlaneGeometry(9, 9),
      new THREE.MeshBasicMaterial({ map: radialTexture('rgba(210,216,224,0.35)', 'rgba(210,216,224,0)'), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.2 }),
    );
    this.pool.rotation.x = -Math.PI / 2;
    this.pool.position.y = 0.002;
    this.scene.add(this.pool);
    const contact = new THREE.Mesh(
      new THREE.PlaneGeometry(2.9, 1.7),
      new THREE.MeshBasicMaterial({ map: radialTexture('rgba(0,0,0,0.85)', 'rgba(0,0,0,0)'), transparent: true, depthWrite: false }),
    );
    contact.rotation.x = -Math.PI / 2;
    contact.position.y = 0.004;
    contact.name = 'contact-shadow';
    this.scene.add(contact);

    // Technical floor grid that fades in for the exploded view.
    this.grid = new THREE.Mesh(
      new THREE.PlaneGeometry(8, 8),
      new THREE.MeshBasicMaterial({ map: gridTexture(), transparent: true, depthWrite: false, opacity: 0 }),
    );
    this.grid.rotation.x = -Math.PI / 2;
    this.grid.position.y = 0.006;
    this.scene.add(this.grid);

    // Volumetric key-light cone (additive, view-dependent falloff).
    const beamMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
      uniforms: { uOpacity: { value: 0.0 } },
      vertexShader: `
        varying float vH; varying vec3 vN; varying vec3 vV;
        void main(){
          vH = uv.y;
          vec4 wp = modelMatrix * vec4(position,1.0);
          vN = normalize(mat3(modelMatrix) * normal);
          vV = normalize(cameraPosition - wp.xyz);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }`,
      fragmentShader: `
        uniform float uOpacity; varying float vH; varying vec3 vN; varying vec3 vV;
        void main(){
          float edge = pow(abs(dot(normalize(vN), normalize(vV))), 1.6);
          float fall = pow(vH, 1.7);
          gl_FragColor = vec4(vec3(0.86,0.88,0.92), edge * fall * uOpacity);
        }`,
    });
    this.beam = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 2.1, 5.4, 48, 1, true), beamMat);
    this.beam.position.set(0.3, 2.7, 0.3);
    this.scene.add(this.beam);

    // Dust motes drifting through the beam.
    const count = mobile ? 160 : 420;
    const pos = new Float32Array(count * 3);
    const seed = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 5;
      pos[i * 3 + 1] = Math.random() * 3;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 4;
      seed[i] = Math.random();
    }
    const dg = new THREE.BufferGeometry();
    dg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    dg.setAttribute('seed', new THREE.BufferAttribute(seed, 1));
    this.dust = new THREE.Points(
      dg,
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: { uTime: { value: 0 }, uOpacity: { value: 0.5 }, uScale: { value: 1 } },
        vertexShader: `
          attribute float seed; uniform float uTime; uniform float uScale; varying float vA;
          void main(){
            vec3 p = position;
            p.y = mod(p.y + uTime * (0.02 + seed * 0.03), 3.0);
            p.x += sin(uTime * 0.2 + seed * 40.0) * 0.12;
            p.z += cos(uTime * 0.17 + seed * 23.0) * 0.12;
            vec4 mv = modelViewMatrix * vec4(p, 1.0);
            gl_Position = projectionMatrix * mv;
            gl_PointSize = (1.4 + seed * 2.4) * uScale * (3.5 / -mv.z);
            vA = 0.35 + 0.65 * sin(uTime * (0.5 + seed) + seed * 12.0) * 0.5 + 0.5;
          }`,
        fragmentShader: `
          uniform float uOpacity; varying float vA;
          void main(){
            float d = length(gl_PointCoord - 0.5);
            float a = smoothstep(0.5, 0.0, d);
            gl_FragColor = vec4(vec3(0.9), a * vA * uOpacity * 0.5);
          }`,
      }),
    );
    this.scene.add(this.dust);
  }

  // ── Annotations ─────────────────────────────────────────────────────
  private buildLabels() {
    const layer = this.opts.labelLayer;
    layer.innerHTML = '';
    let n = 0;
    const mobileKeep = new Set(['crankcase-right', 'crankshaft', 'piston', 'cylinder', 'cylinder-head', 'camshafts', 'drive-pulley', 'mainshaft', 'flywheel', 'timing-chain', 'conrod', 'countershaft', 'shift-drum', 'stator', 'drive-belt', 'driven-pulley', 'clutch', 'valves', 'bearings-right']);
    for (const part of this.rig.parts) {
      if (!part.label) continue;
      if (this.opts.mobile && part.layer === 'engine' && !mobileKeep.has(part.id)) continue;
      const el = document.createElement('div');
      el.className = 'anno';
      const isEngine = part.layer === 'engine';
      if (isEngine) n++;
      el.innerHTML = `<span class="anno__dot"></span><span class="anno__line"></span><span class="anno__text">${isEngine ? `<em>${String(n).padStart(2, '0')}</em>` : ''}${part.label}</span>`;
      el.setAttribute('aria-hidden', 'true');
      layer.appendChild(el);
      this.labels.push({ part, el, layer: isEngine ? 'engine' : 'outer', primary: !isEngine || (this.opts.mobile ? MOBILE_PRIMARY : PRIMARY).has(part.id) });
    }
  }

  get componentCount() {
    return this.rig.parts.filter((p) => p.layer === 'engine').length;
  }

  // ── Camera path ─────────────────────────────────────────────────────
  private buildCameraKeys() {
    // Resolve focus-slot targets from the fully exploded pose.
    this.applyPose(0.5, true, 1);
    this.rig.root.updateMatrixWorld(true);
    const box = new THREE.Box3();
    const centre = new THREE.Vector3();
    const focusKeys: CamKey[] = focusSlots.map((slot, i) => {
      box.makeEmpty();
      for (const part of this.rig.parts) if (part.focus === slot.focus) box.expandByObject(part.object);
      box.getCenter(centre);
      const dir = V(...slot.view).normalize();
      const span = T.focus[1] - T.focus[0];
      return {
        p: T.focus[0] + span * ((i + 0.5) / focusSlots.length),
        pos: centre.clone().addScaledVector(dir, slot.distance * 1.3),
        target: centre.clone(),
        fov: 30,
        shift: 0.15,
      };
    });
    this.applyPose(0, true, 0);

    this.keys = [
      { p: 0.0, pos: V(3.7, 1.3, 4.3), target: V(0.0, 0.5, 0), fov: 27, shift: 0.13 },
      { p: T.heroEnd, pos: V(3.2, 1.1, 3.8), target: V(0.0, 0.5, 0), fov: 27, shift: 0.08 },
      { p: 0.16, pos: V(0.8, 0.78, 4.4), target: V(0.0, 0.5, 0), fov: 27, shift: -0.14 },
      { p: 0.25, pos: V(-2.6, 1.15, 3.6), target: V(0.0, 0.52, 0), fov: 28, shift: -0.12 },
      { p: 0.335, pos: V(-1.2, 2.7, 4.2), target: V(0.0, 0.6, 0), fov: 30, shift: 0.12 },
      { p: 0.42, pos: V(1.9, 2.1, 3.4), target: V(-0.03, 0.62, 0), fov: 31, shift: 0.12 },
      { p: 0.5, pos: V(1.95, 1.5, 2.3), target: V(-0.05, 0.76, 0.0), fov: 32, shift: 0.13 },
      { p: 0.6, pos: V(2.3, 1.62, 2.1), target: V(-0.05, 0.86, 0.02), fov: 32, shift: 0.14 },
      ...focusKeys,
      { p: 0.925, pos: V(1.45, 1.05, 1.7), target: V(-0.03, 0.55, 0), fov: 30, shift: 0.0 },
      { p: 1.0, pos: V(0.15, 3.45, 0.95), target: V(-0.03, 0.2, 0.42), fov: 30, shift: 0.0 },
    ];
  }

  private sampleCamera(p: number, outPos: THREE.Vector3, outTarget: THREE.Vector3) {
    const k = this.keys;
    let i = 0;
    while (i < k.length - 2 && p > k[i + 1].p) i++;
    const a = k[Math.max(0, i - 1)];
    const b = k[i];
    const c = k[i + 1];
    const d = k[Math.min(k.length - 1, i + 2)];
    const raw = clamp((p - b.p) / (c.p - b.p), 0, 1);
    const t = lerp(raw, easeInOutCubic(raw), 0.55);
    catmull(a.pos, b.pos, c.pos, d.pos, t, outPos);
    catmull(a.target, b.target, c.target, d.target, t, outTarget);
    return { fov: lerp(b.fov, c.fov, t), shift: lerp(b.shift, c.shift, t) };
  }

  // ── Pose ────────────────────────────────────────────────────────────
  /** Engine explode amount for progress p. */
  private engineExplode(p: number) {
    return smoothstep(T.exploded[0], 0.545, p) * (1 - smoothstep(T.reassembly[0] + 0.005, 0.975, p));
  }

  private applyPose(p: number, silent = false, engineOverride?: number) {
    const body = smoothstep(T.surface[0], T.surface[1] - 0.04, p);
    const chassis = smoothstep(T.surface[0] + 0.08, T.surface[1] + 0.03, p);
    const eng = this.engineExplode(p);
    const bodyOpacity = 1 - smoothstep(0.33, 0.42, p);
    const chassisOpacity = 1 - smoothstep(0.42, 0.51, p);
    const bodyEdges = bell(0.29, 0.34, 0.41, 0.46, p) * 0.45;
    const chassisEdges = bell(0.36, 0.41, 0.49, 0.53, p) * 0.45;

    // Focus slots
    const span = T.focus[1] - T.focus[0];
    const fl = (p - T.focus[0]) / span;
    let slot = -1;
    let weight = 0;
    if (fl >= 0 && fl < 1) {
      slot = Math.min(focusSlots.length - 1, Math.floor(fl * focusSlots.length));
      const local = fl * focusSlots.length - slot;
      weight = smoothstep(0.0, 0.22, local) * (1 - smoothstep(0.82, 1.0, local));
      if (slot === 0) weight = Math.max(weight, smoothstep(0.0, 0.22, local));
      if (slot === focusSlots.length - 1) weight = Math.max(weight, 1 - smoothstep(0.6, 1.0, local));
    }
    this.focusIndex = slot;
    this.focusWeight = weight;
    const focusKey = slot >= 0 ? focusSlots[slot].focus : '';

    for (const part of this.rig.parts) {
      const d = part.delay;
      if (part.layer === 'body') {
        part.pose(easeInOutCubic(clamp((body - d * 0.4) / 0.6, 0, 1)));
        if (!silent) {
          part.setOpacity(bodyOpacity);
          part.setEdgeOpacity(bodyEdges);
        }
      } else if (part.layer === 'chassis') {
        part.pose(easeInOutCubic(clamp((chassis - d * 0.4) / 0.6, 0, 1)));
        if (!silent) {
          part.setOpacity(chassisOpacity);
          part.setEdgeOpacity(chassisEdges);
        }
      } else {
        const t = easeInOutCubic(clamp((eng - d * 0.45) / 0.55, 0, 1));
        part.pose(engineOverride ?? t);
        if (!silent) {
          const dim = focusKey && part.focus !== focusKey ? weight * 0.9 : 0;
          part.setOpacity(1 - dim);
        }
      }
    }
  }

  // ── Frame ───────────────────────────────────────────────────────────
  private tmpPos = new THREE.Vector3();
  private tmpTarget = new THREE.Vector3();
  private tmpV = new THREE.Vector3();

  private update(time: number) {
    const p = this.progress;
    const introE = easeInOutCubic(this.intro);
    this.applyPose(p);

    // Engine kinematics: crank turns with scroll (and idles gently).
    const theta = p * Math.PI * 2 * 9 + (this.opts.reducedMotion ? 0 : time * 0.35);
    this.rig.engine.setCrankAngle(theta, 0, 0);
    const roll = -p * 9;
    for (const w of this.rig.wheels) w.rotation.z = roll;

    // Camera
    const { fov, shift } = this.sampleCamera(p, this.tmpPos, this.tmpTarget);
    const aspect = this.width / this.height;
    const portrait = aspect < 1;
    // Narrow screens keep the desktop's horizontal field of view by widening
    // the vertical one (rather than dollying out past the fog).
    const minAspect = 1.5;
    const vfov = aspect < minAspect
      ? Math.min(78, THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(fov) / 2) * (minAspect / aspect) * (portrait ? 0.72 : 1))))
      : fov;
    this.tmpV.copy(this.tmpPos).sub(this.tmpTarget).multiplyScalar(1 + (1 - introE) * 0.55);
    // Subtle hand-held drift
    if (!this.opts.reducedMotion) {
      this.tmpV.x += Math.sin(time * 0.21) * 0.03;
      this.tmpV.y += Math.sin(time * 0.17 + 1.3) * 0.02;
    }
    this.camera.position.copy(this.tmpTarget).add(this.tmpV);
    this.camera.lookAt(this.tmpTarget);
    this.camera.fov = vfov;
    // Composition: shift the subject sideways on wide screens (copy sits
    // beside it) and upwards on portrait screens (copy sits below it).
    const ox = portrait ? 0 : -shift * this.width * (aspect < 1.6 ? 1.6 : 1);
    const oy = portrait ? this.height * 0.17 : 0;
    this.camera.setViewOffset(this.width, this.height, ox, oy, this.width, this.height);
    this.camera.updateProjectionMatrix();

    // Lighting evolves with the story.
    const exploded = smoothstep(0.45, 0.58, p);
    const finale = smoothstep(0.9, 1.0, p);
    this.key.intensity = (38 + exploded * 14 - finale * 16) * introE;
    this.key.position.set(lerp(1.6, 0.4, exploded), 5.2, lerp(2.4, 1.4, exploded));
    this.key.target.position.set(0, lerp(0.4, 0.7, exploded), 0);
    this.rim.intensity = lerp(2.4, 1.6, exploded) * (0.3 + 0.7 * introE);
    this.scan.intensity = bell(0.07, 0.11, 0.27, 0.33, p) * 9;
    this.scan.position.set(lerp(1.5, -1.6, smoothstep(0.08, 0.3, p)), 0.95, 1.05);
    this.bg.copy(this.bgA).lerp(this.bgB, exploded);
    (this.scene.fog as THREE.Fog).color.copy(this.bg);
    (this.grid.material as THREE.MeshBasicMaterial).opacity = smoothstep(0.44, 0.56, p) * (1 - smoothstep(0.9, 0.97, p)) * 0.4;
    (this.pool.material as THREE.MeshBasicMaterial).opacity = (0.16 + exploded * 0.06) * introE;
    (this.beam.material as THREE.ShaderMaterial).uniforms.uOpacity.value = (0.09 - exploded * 0.03) * introE;
    const contact = this.scene.getObjectByName('contact-shadow') as THREE.Mesh;
    (contact.material as THREE.MeshBasicMaterial).opacity = 1 - smoothstep(0.36, 0.5, p) * 0.6;
    const dm = this.dust.material as THREE.ShaderMaterial;
    dm.uniforms.uTime.value = this.opts.reducedMotion ? 0 : time;
    dm.uniforms.uOpacity.value = introE * (1 - exploded * 0.4);
    dm.uniforms.uScale.value = this.height / 900 * this.renderer.getPixelRatio();

    this.updateLabels(p);
  }

  private updateLabels(p: number) {
    const outerVis = bell(0.29, 0.33, 0.4, 0.43, p);
    const engineVis = bell(0.535, 0.56, 0.603, 0.618, p);
    const focusKey = this.focusIndex >= 0 ? focusSlots[this.focusIndex].focus : '';
    const w = this.width;
    const h = this.height;
    for (const l of this.labels) {
      let o = l.layer === 'outer' ? outerVis : l.primary ? engineVis : 0;
      if (l.layer === 'engine' && focusKey && l.part.focus === focusKey) o = Math.max(o, this.focusWeight);
      if (o < 0.01) {
        if (l.el.style.opacity !== '0') l.el.style.opacity = '0';
        continue;
      }
      l.part.worldCenter(this.tmpV);
      this.tmpV.project(this.camera);
      if (this.tmpV.z > 1) {
        l.el.style.opacity = '0';
        continue;
      }
      const x = (this.tmpV.x * 0.5 + 0.5) * w;
      const y = (-this.tmpV.y * 0.5 + 0.5) * h;
      const edge = this.opts.mobile ? 150 : 330;
      const left = x > w - edge ? true : x < edge ? false : x < w * (this.opts.mobile ? 0.5 : 0.56);
      l.el.classList.toggle('anno--left', left);
      l.el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
      l.el.style.opacity = o.toFixed(3);
    }
  }

  private render = () => {
    if (!this.running) return;
    this.raf = requestAnimationFrame(this.render);
    if (!this.visible) return;
    this.clock.update();
    const dt = this.clock.getDelta();
    this.update(this.clock.getElapsed());
    this.renderer.render(this.scene, this.camera);
    this.adapt(dt);
  };

  /** Adaptive quality: lower resolution, then shadows, when frames run long. */
  private adapt(dt: number) {
    if (dt > 0.25) return; // tab switch etc.
    this.frameTimes.push(dt);
    if (this.frameTimes.length < 90) return;
    const avg = this.frameTimes.reduce((a, b) => a + b, 0) / this.frameTimes.length;
    this.frameTimes.length = 0;
    if (avg > 1 / 40) {
      if (this.pixelRatio > 1) {
        this.pixelRatio = Math.max(1, this.pixelRatio - 0.25);
        this.renderer.setPixelRatio(this.pixelRatio);
        this.renderer.setSize(this.width, this.height, false);
      } else if (this.renderer.shadowMap.enabled) {
        this.renderer.shadowMap.enabled = false;
        this.key.castShadow = false;
      }
    }
  }

  // ── Public API ──────────────────────────────────────────────────────
  setProgress(p: number) {
    this.progress = clamp(p, 0, 1);
  }
  setIntro(t: number) {
    this.intro = clamp(t, 0, 1);
  }
  setVisible(v: boolean) {
    this.visible = v;
    if (v) this.clock.update();
  }
  resize(width: number, height: number) {
    this.width = width;
    this.height = height;
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }
  /** Compile shaders and render one frame (used by the loader). */
  warmup() {
    this.update(0);
    this.renderer.compile(this.scene, this.camera);
    this.renderer.render(this.scene, this.camera);
  }
  start() {
    if (this.running) return;
    this.running = true;
    this.clock.reset();
    this.render();
  }
  stop() {
    this.running = false;
    cancelAnimationFrame(this.raf);
  }
}

// ── helpers ───────────────────────────────────────────────────────────
function catmull(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3, d: THREE.Vector3, t: number, out: THREE.Vector3) {
  const t2 = t * t;
  const t3 = t2 * t;
  const f = (p0: number, p1: number, p2: number, p3: number) =>
    0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3);
  out.set(f(a.x, b.x, c.x, d.x), f(a.y, b.y, c.y, d.y), f(a.z, b.z, c.z, d.z));
  return out;
}

function radialTexture(inner: string, outer: string) {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  const grd = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  grd.addColorStop(0, inner);
  grd.addColorStop(1, outer);
  g.fillStyle = grd;
  g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function gridTexture() {
  const size = 1024;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  g.clearRect(0, 0, size, size);
  const cells = 32;
  for (let i = 0; i <= cells; i++) {
    const x = (i / cells) * size;
    const major = i % 4 === 0;
    g.strokeStyle = major ? 'rgba(200,206,214,0.55)' : 'rgba(200,206,214,0.22)';
    g.lineWidth = major ? 1.5 : 1;
    g.beginPath();
    g.moveTo(x, 0);
    g.lineTo(x, size);
    g.moveTo(0, x);
    g.lineTo(size, x);
    g.stroke();
  }
  // radial fade
  g.globalCompositeOperation = 'destination-in';
  const grd = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  grd.addColorStop(0, 'rgba(0,0,0,1)');
  grd.addColorStop(0.55, 'rgba(0,0,0,0.6)');
  grd.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, size, size);
  const t = new THREE.CanvasTexture(c);
  t.anisotropy = 4;
  return t;
}
