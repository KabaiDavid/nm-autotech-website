/**
 * Content for the 3D vehicle: a visual reconstruction of the 2025 Can-Am
 * Outlander XT-P 1000R, modelled in Blender (blender/) and exported to
 * public/models/canam-outlander-1000r.glb.
 *
 * Every component in the GLB carries its own data as node extras (label,
 * group, assembled and exploded position, assembly relationship,
 * provenance), so this file holds only presentation: which components are
 * labelled when, and the copy of the inspection cards.
 *
 * Spec rows quote BRP's published 2025 specification. Where the model is
 * representative rather than measured (engine internals, frame, suspension
 * pivot points) the copy says so.
 */

export interface FocusSlot {
  /** Matches the `focus` extra of the components shown together. */
  focus: string;
  index: string;
  title: string;
  body: string;
  spec: [string, string][];
  /** Direction from the components towards the camera (normalised at runtime; the Stage works out the distance). */
  view: [number, number, number];
  /** Optional workshop photograph shown with the card (media name from media.json). */
  photo?: { media: string; caption: string };
}

export const vehicle = { make: 'Can-Am', model: 'Outlander XT-P 1000R', year: 2025 };
export const vehicleTitle = `${vehicle.year} ${vehicle.make} ${vehicle.model}`;

export const modelAsset = '/models/canam-outlander-1000r.glb';

export const focusSlots: FocusSlot[] = [
  {
    focus: 'front-suspension',
    index: '01',
    title: 'Front suspension & brakes',
    body: 'Arched upper and lower A-arms locate each front wheel, a coil-over shock controls how fast it moves, and a twin-piston caliper clamps the disc on the hub. Their geometry and condition decide steering feel, stability, braking and tyre wear.',
    spec: [
      ['Type', 'Arched double A-arm, sway bar'],
      ['Shocks', 'FOX 1.5 PODIUM QS3'],
      ['Brakes', '214 mm discs, twin-piston calipers'],
    ],
    view: [1.0, 0.4, 0.62],
  },
  {
    focus: 'engine',
    index: '02',
    title: 'Rotax V-twin',
    body: 'Two cylinders set in a V share one crankshaft. Timing chains drive the camshafts in each head, which open the valves in step with the pistons, and a liquid-cooling circuit keeps temperatures stable. The internal layout shown here is representative.',
    spec: [
      ['Engine', 'Rotax 1000R V-twin, 999 cc'],
      ['Cooling', 'Liquid'],
      ['Model', 'Internals representative'],
    ],
    view: [0.75, 0.6, 1.0],
    photo: { media: 'crankcase-open', caption: 'Workshop photograph · engine teardown on our bench' },
  },
  {
    focus: 'cvt',
    index: '03',
    title: 'CVT',
    body: 'A rubber belt runs between two variable pulleys. As engine speed rises the primary clutch closes, the belt climbs and the ratio changes continuously. Belt and sheave condition decide how cleanly the power arrives.',
    spec: [
      ['Type', 'Continuously variable'],
      ['Primary clutch', 'pDrive'],
      ['Wear parts', 'Belt, sheaves'],
    ],
    view: [1.0, 0.62, 0.62],
    photo: { media: 'clutch-macro', caption: 'Workshop photograph · clutch side during service' },
  },
  {
    focus: 'driveline',
    index: '04',
    title: 'Driveline',
    body: 'From the gearbox, propshafts carry drive forward to the front differential and back to the rear gearcase; CV axles take it out to each wheel while the suspension moves.',
    spec: [
      ['Front differential', 'Visco-4Lok'],
      ['Drive', 'Selectable 2WD / 4WD'],
      ['Gearbox', 'L / H / N / R / P'],
    ],
    view: [0.42, 0.85, 1.0],
    photo: { media: 'gearcase-cover', caption: 'Workshop photograph · gearcase' },
  },
  {
    focus: 'breathing',
    index: '05',
    title: 'Intake, exhaust & cooling',
    body: 'Air reaches the engine through the airbox and the electronic throttle body; exhaust leaves through two headers into the muffler; the radiator and fan keep the coolant in range. All three are routed around the engine inside the frame.',
    spec: [
      ['Throttle', 'iTC electronic throttle'],
      ['Exhaust', 'Muffler with spark arrestor'],
      ['Cooling', 'Radiator & fan'],
    ],
    view: [0.5, 0.62, 1.0],
  },
];

/** Labelled while the camera approaches the front of the vehicle. */
export const approachLabels = ['front_bumper', 'headlight_r', 'winch', 'wheel_fr', 'shock_fr', 'front_rack'];
/** Framed by the camera as it approaches: the front half, then the front-right corner. */
export const approachWide = ['front_bumper', 'front_fascia', 'lower_fascia', 'front_rack', 'front_fender_l', 'front_fender_r', 'wheel_fl', 'wheel_fr', 'winch', 'handlebar'];
export const approachClose = ['front_bumper', 'front_fascia', 'headlight_r', 'winch', 'front_fender_r', 'wheel_fr', 'shock_fr', 'arm_upper_fr', 'arm_lower_fr', 'brake_fr'];
/** Labelled in the exploded overview, in priority order (a label that would overlap an earlier one stands aside). */
export const overviewLabels = [
  'frame', 'head_front', 'wheel_fr', 'cvt_cover', 'shock_fr', 'front_diff', 'radiator', 'muffler',
  'seat', 'airbox', 'front_rack', 'rear_gearcase', 'crankcase_right',
];
export const mobileOverviewLabels = ['seat', 'frame', 'wheel_fr', 'head_front', 'cvt_cover', 'front_diff'];

