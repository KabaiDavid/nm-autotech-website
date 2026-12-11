/**
 * Technical notes for the component-detail scene. These describe what each
 * assembly does in a typical single-cylinder ATV engine — general
 * engineering, not claims about NM AUTOTECH's processes.
 */
export interface FocusSlot {
  focus: string;
  index: string;
  title: string;
  body: string;
  spec: [string, string][];
  /** Camera direction from the component (normalised at runtime) and distance. */
  view: [number, number, number];
  distance: number;
  /** Optional workshop photograph shown with the card (media name from media.json). */
  photo?: { media: string; caption: string };
  /** Frame these part ids instead of every part in the focus group. */
  anchor?: string[];
}

export const focusSlots: FocusSlot[] = [
  {
    focus: 'piston',
    index: '01',
    title: 'Piston, rod & cylinder',
    body: 'Combustion pressure drives the piston down the bore; the connecting rod turns that push into torque. Rings seal the gap between piston and cylinder wall.',
    spec: [['Motion', 'Reciprocating'], ['Sealing', '3 rings'], ['Cooling', 'Air, finned barrel']],
    view: [1.0, 0.25, 0.95],
    distance: 1.15,
  },
  {
    focus: 'crank',
    index: '02',
    title: 'Crankshaft & main bearings',
    body: 'Counterweighted webs convert reciprocating motion into rotation and balance the reciprocating mass. Ball bearings in each crankcase half carry the load.',
    spec: [['Motion', 'Rotary'], ['Support', 'Main bearings'], ['Drives', 'Cam chain, CVT, rotor']],
    view: [0.75, 0.3, 1.0],
    distance: 1.05,
  },
  {
    focus: 'cams',
    index: '03',
    title: 'Cylinder head & valve train',
    body: 'Two camshafts, driven by the timing chain at half crank speed, open the intake and exhaust valves against their springs — in exact phase with the piston.',
    spec: [['Layout', 'DOHC, 4 valves'], ['Drive', 'Timing chain'], ['Ratio', '2 : 1']],
    view: [0.9, 0.55, 0.75],
    distance: 1.2,
  },
  {
    focus: 'cvt',
    index: '04',
    title: 'CVT & clutch',
    body: 'A rubber drive belt runs between two variable pulleys. As engine speed rises the drive pulley closes, the belt climbs, and the ratio changes continuously.',
    spec: [['Type', 'Continuously variable'], ['Engagement', 'Centrifugal'], ['Wear part', 'Drive belt']],
    view: [0.35, 0.45, 1.25],
    distance: 1.35,
  },
  {
    focus: 'gearbox',
    index: '05',
    title: 'Gearbox & shift drum',
    body: 'Behind the CVT, constant-mesh gears on the main shaft and countershaft give range selection. The shift drum moves the forks that lock each gear in.',
    spec: [['Shafts', 'Main & counter'], ['Selection', 'Drum & forks'], ['Output', 'To driveline']],
    view: [-0.55, 0.35, 1.05],
    distance: 1.1,
  },
];
