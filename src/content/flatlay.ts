/**
 * Component markers on the engine flat-lay photograph (engine-flatlay.jpg).
 * x / y are percentages of the image width / height. Only parts that are
 * clearly identifiable in the photograph are labelled.
 */
export interface Hotspot {
  x: number;
  y: number;
  label: string;
  group: 'Top end' | 'Bottom end' | 'Drive' | 'Electrical';
}

export const hotspots: Hotspot[] = [
  { x: 14, y: 15, label: 'Valves & springs', group: 'Top end' },
  { x: 42, y: 11, label: 'Cylinder head', group: 'Top end' },
  { x: 68, y: 9, label: 'Cylinder', group: 'Top end' },
  { x: 37, y: 31, label: 'Camshafts', group: 'Top end' },
  { x: 15, y: 32, label: 'Timing chain', group: 'Top end' },
  { x: 70, y: 26, label: 'Piston', group: 'Top end' },
  { x: 84, y: 29, label: 'Gasket set', group: 'Top end' },
  { x: 30, y: 54, label: 'Crankcase — left half', group: 'Bottom end' },
  { x: 64, y: 46, label: 'Crankcase — right half', group: 'Bottom end' },
  { x: 51, y: 69, label: 'Crankshaft & rod', group: 'Bottom end' },
  { x: 57, y: 60, label: 'Secondary shaft & gear', group: 'Bottom end' },
  { x: 25, y: 80, label: 'Gearbox shafts', group: 'Drive' },
  { x: 20, y: 91, label: 'Shift drum', group: 'Drive' },
  { x: 85, y: 38, label: 'CVT pulley', group: 'Drive' },
  { x: 92, y: 63, label: 'Drive belt', group: 'Drive' },
  { x: 71, y: 62, label: 'Clutch', group: 'Drive' },
  { x: 58, y: 79, label: 'Flywheel rotor', group: 'Electrical' },
  { x: 85, y: 80, label: 'Stator', group: 'Electrical' },
];
