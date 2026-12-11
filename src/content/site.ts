/**
 * NM AUTOTECH — editable site content.
 *
 * Everything the business still has to confirm lives in this file.
 * A value of `null` renders as a clearly marked placeholder on the site,
 * so nothing invented is ever shown to visitors.
 *
 * To go live: fill in the values, set `confirmed: true` on each service
 * that NM AUTOTECH actually offers (delete the rest), and rebuild.
 */

export interface Service {
  title: string;
  summary: string;
  /** What in the supplied photography suggests this service. Internal only. */
  evidence?: string;
  /** false → shown with a "to be confirmed" marker. */
  confirmed: boolean;
}

export interface SiteContent {
  business: {
    name: string;
    legalName: string | null;
    phone: string | null;
    email: string | null;
    address: { street: string | null; city: string | null; postcode: string | null; country: string | null };
    mapUrl: string | null;
    hours: { days: string; time: string }[] | null;
  };
  socials: { label: string; url: string | null }[];
  services: Service[];
  /** Vehicle categories, from the project brief. */
  vehicles: string[];
}

export const site: SiteContent = {
  business: {
    name: 'NM AUTOTECH',
    legalName: null,
    phone: null, // e.g. '+36 30 000 0000'
    email: null, // e.g. 'workshop@nmautotech.hu' — also enables the contact form
    address: { street: null, city: null, postcode: null, country: null },
    mapUrl: null,
    hours: null, // e.g. [{ days: 'Mon – Fri', time: '08:00 – 17:00' }]
  },
  socials: [
    { label: 'Facebook', url: null },
    { label: 'Instagram', url: null },
  ],
  vehicles: ['ATV', 'Quad', 'Motorcycle'],
  // DRAFT — drafted from the supplied workshop photography, NOT from a
  // confirmed service list. Every entry is flagged until NM AUTOTECH confirms.
  services: [
    {
      title: 'Engine overhaul & rebuild',
      summary:
        'Complete strip-down of single-cylinder ATV and motorcycle engines — crankcase, crankshaft, piston and cylinder — inspected and reassembled.',
      evidence: 'Fully dismantled engine laid out on tray; split crankcase on bench.',
      confirmed: false,
    },
    {
      title: 'Cylinder head & valve train',
      summary: 'Cylinder head, valves, springs, camshafts and timing chain — removed, inspected and rebuilt.',
      evidence: 'Cylinder head, valves, springs, camshafts and cam chain in photos.',
      confirmed: false,
    },
    {
      title: 'CVT, clutch & transmission',
      summary: 'Drive and driven pulleys, drive belt, clutch assemblies and gearbox internals.',
      evidence: 'CVT pulleys, drive belt, clutch and gearbox shafts in the flat-lay.',
      confirmed: false,
    },
    {
      title: 'Charging & ignition system',
      summary: 'Stator, flywheel rotor and related electrical components.',
      evidence: 'Stator and flywheel visible in the flat-lay.',
      confirmed: false,
    },
    {
      title: 'Diagnostics & fault finding',
      summary: 'Placeholder — describe how NM AUTOTECH diagnoses running and mechanical faults.',
      confirmed: false,
    },
    {
      title: 'Servicing & maintenance',
      summary: 'Placeholder — describe routine service work and intervals offered.',
      confirmed: false,
    },
  ],
};

export const isSet = <T>(v: T | null | undefined): v is T => v !== null && v !== undefined && v !== '';
