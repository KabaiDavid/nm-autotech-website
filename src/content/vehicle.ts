import manifest from './vehicle.json';
import type { FocusSlot } from './components';

/**
 * Content for the scanned-vehicle experience. Active only when the scan
 * GLB exists at build time (see vite.config.ts → __SCAN_AVAILABLE__);
 * until then the site keeps the procedural illustration.
 *
 * Copy here describes assemblies at the level that is true for this
 * vehicle type. Spec rows are intentionally empty: fill them from BRP's
 * published specification for the scanned model year, never from memory.
 */

export type ScanLayer = 'body' | 'chassis' | 'engine';
export interface ScanPart {
  node: string;
  layer: ScanLayer;
  explode: [number, number, number];
  lateral?: boolean;
  delay?: number;
  label?: string;
  focus?: string;
  wheel?: boolean;
  optional?: boolean;
}

export const vehicle = manifest.vehicle;
export const scanAsset = manifest.asset;
export const scanParts = manifest.parts as ScanPart[];

export const vehicleName = `${vehicle.make} ${vehicle.model}`;
export const vehicleTitle = vehicle.modelYear ? `${vehicle.modelYear} ${vehicleName}` : vehicleName;

export const scanFocusSlots: FocusSlot[] = [
  {
    focus: 'front-suspension',
    index: '01',
    title: 'Front suspension',
    body: 'Upper and lower A-arms on each side locate the front wheels; the shocks control how quickly they move. The geometry here decides steering feel, stability and tyre wear.',
    spec: [],
    view: [1.0, 0.3, 0.75],
    distance: 1.55,
    anchor: ['susp_front_r', 'shock_front_r'],
  },
  {
    focus: 'wheels',
    index: '02',
    title: 'Wheels, tyres & brakes',
    body: 'Each corner carries a tyre, a rim and a hydraulic disc brake. Wear at any one of them shows up in how the whole machine stops and steers.',
    spec: [],
    view: [0.5, 0.3, 1.0],
    distance: 1.85,
    anchor: ['wheel_fr', 'brake_fr'],
  },
  {
    focus: 'engine',
    index: '03',
    title: 'Rotax V-twin & its systems',
    body: 'A liquid-cooled V-twin sits at the centre of the frame, with intake, exhaust and cooling routed around it. Diagnosis starts by looking at the engine together with everything it breathes through.',
    spec: [],
    view: [0.85, 0.5, 0.9],
    distance: 2.0,
    photo: { media: 'crankcase-open', caption: 'Workshop photograph · engine teardown on our bench' },
  },
  {
    focus: 'cvt',
    index: '04',
    title: 'CVT',
    body: 'Power reaches the gearbox through a continuously variable transmission: two pulleys and a belt that change ratio with engine speed and load.',
    spec: [],
    view: [0.3, 0.45, 1.0],
    distance: 1.9,
    photo: { media: 'clutch-macro', caption: 'Workshop photograph · clutch side during service' },
  },
  {
    focus: 'driveline',
    index: '05',
    title: 'Driveline',
    body: 'Prop shafts carry drive forward and back to the differentials; CV axles take it out to each wheel while the suspension moves.',
    spec: [],
    view: [0.6, 0.6, 0.9],
    distance: 2.4,
    photo: { media: 'gearcase-cover', caption: 'Workshop photograph · gearcase' },
  },
];

/** Replaces `[data-scan-copy]` elements' HTML in scan mode. */
export const scanCopy: Record<string, string> = {
  'machine.title': `${vehicle.make} ${vehicle.model.replace(/ (\S+)$/, '<br />$1')}.`,
  'machine.body': 'A full-size 4×4 ATV: frame, suspension, driveline and bodywork built around a Rotax V-twin. Real repair begins with understanding how every part works with the rest.',
  'surface.title': 'Panels off.<br />Engine exposed.',
  'surface.body': 'Lift away the bodywork and the structure appears: frame, suspension, driveline — and the engine at the centre of it.',
  'exploded.title': '<span id="part-count">00</span> assemblies.<br />One machine.',
  'exploded.body': 'Bodywork, frame, suspension, wheels, brakes, axles, differentials, engine, CVT, intake, exhaust and cooling — each pulled apart along its own axis.',
  'reassembly.body': 'Taking a machine apart is half the work. Putting it back together is where precision shows.',
  'stage.note': `3D scan · ${vehicleTitle}`,
  'footer.trademark': 'Can-Am, Outlander and Rotax are trademarks of BRP. NM AUTOTECH is an independent workshop and is not affiliated with or endorsed by BRP.',
  'details.title': 'Above, the machine. Here, the work.',
};
