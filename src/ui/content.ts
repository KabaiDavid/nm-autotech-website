import { site, isSet } from '../content/site';

/** Renders all editable business content from src/content/site.ts. */

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
const ph = (what: string) => `<span class="ph" title="Placeholder — edit src/content/site.ts">${esc(what)} — to be confirmed</span>`;

export function renderContent() {
  const b = site.business;

  // Services
  const list = document.getElementById('services-list')!;
  list.innerHTML = site.services
    .map(
      (s, i) => `
      <li class="service" data-reveal>
        <span class="service__idx mono">${String(i + 1).padStart(2, '0')}</span>
        <h3 class="service__title">${esc(s.title)}</h3>
        <p class="service__summary">${esc(s.summary)}</p>
        ${s.confirmed ? '' : '<span class="service__tag mono">To be confirmed</span>'}
      </li>`,
    )
    .join('');
  document.getElementById('services-note')!.hidden = site.services.every((s) => s.confirmed);
  const vehicles = site.vehicles.map((v) => `${v}s`.replace('Quads', 'quads').replace('Motorcycles', 'motorcycles'));
  document.getElementById('vehicle-list')!.textContent =
    vehicles.length > 1 ? `${vehicles.slice(0, -1).join(', ')} and ${vehicles.at(-1)}` : vehicles[0] ?? '';

  // Contact details
  const address = [b.address.street, [b.address.postcode, b.address.city].filter(isSet).join(' '), b.address.country].filter(isSet).join(', ');
  const rows: [string, string][] = [
    ['Phone', isSet(b.phone) ? `<a href="tel:${esc(b.phone.replace(/\s+/g, ''))}">${esc(b.phone)}</a>` : ph('Phone number')],
    ['Email', isSet(b.email) ? `<a href="mailto:${esc(b.email)}">${esc(b.email)}</a>` : ph('Email address')],
    [
      'Workshop',
      address
        ? isSet(b.mapUrl)
          ? `<a href="${esc(b.mapUrl)}" target="_blank" rel="noopener">${esc(address)}</a>`
          : esc(address)
        : ph('Workshop address'),
    ],
    [
      'Hours',
      b.hours && b.hours.length
        ? `<span class="hours">${b.hours.map((h) => `<span><span>${esc(h.days)}</span><span>${esc(h.time)}</span></span>`).join('')}</span>`
        : ph('Opening hours'),
    ],
    [
      'Social',
      site.socials
        .map((s) => (isSet(s.url) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label)}</a>` : ph(s.label)))
        .join(' '),
    ],
  ];
  document.getElementById('contact-details')!.innerHTML = rows
    .map(([k, v]) => `<div data-reveal><dt>${k}</dt><dd>${v}</dd></div>`)
    .join('');

  // Footer
  const fc = document.getElementById('footer-contact')!;
  fc.insertAdjacentHTML(
    'beforeend',
    [
      isSet(b.phone) ? `<a href="tel:${esc(b.phone.replace(/\s+/g, ''))}">${esc(b.phone)}</a>` : ph('Phone'),
      isSet(b.email) ? `<a href="mailto:${esc(b.email)}">${esc(b.email)}</a>` : ph('Email'),
      address ? `<span>${esc(address)}</span>` : ph('Address'),
    ].join(''),
  );
  document.getElementById('footer-social')!.insertAdjacentHTML(
    'beforeend',
    site.socials.map((s) => (isSet(s.url) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label)}</a>` : ph(s.label))).join(''),
  );
  document.getElementById('year')!.textContent = String(new Date().getFullYear());

  // Structured data — only confirmed facts are published.
  const ld: Record<string, unknown> = {
    '@context': 'https://schema.org',
    '@type': 'AutoRepair',
    name: b.name,
    image: new URL('/og-image.jpg', location.href).href,
    description: 'Mechanical technology and repair for ATVs, quads and motorcycles.',
  };
  if (isSet(b.phone)) ld.telephone = b.phone;
  if (isSet(b.email)) ld.email = b.email;
  if (address) ld.address = { '@type': 'PostalAddress', streetAddress: b.address.street, addressLocality: b.address.city, postalCode: b.address.postcode, addressCountry: b.address.country };
  const sameAs = site.socials.map((s) => s.url).filter(isSet);
  if (sameAs.length) ld.sameAs = sameAs;
  document.getElementById('ld-business')!.textContent = JSON.stringify(ld);
}
