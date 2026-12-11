import { hotspots } from '../content/flatlay';

/** Interactive component markers on the real engine teardown photograph. */
export function initFlatlay() {
  const frame = document.getElementById('flatlay');
  const list = document.getElementById('flatlay-list');
  if (!frame || !list) return;

  const ring = document.createElement('span');
  ring.className = 'flatlay__spot-ring';
  frame.appendChild(ring);

  const dots: HTMLButtonElement[] = [];
  const rows: HTMLButtonElement[] = [];

  hotspots.forEach((h, i) => {
    const n = String(i + 1).padStart(2, '0');
    const dot = document.createElement('button');
    dot.type = 'button';
    dot.className = 'hotspot';
    dot.style.left = `${h.x}%`;
    dot.style.top = `${h.y}%`;
    dot.setAttribute('aria-label', `${n} ${h.label}`);
    dot.innerHTML = `<span class="hotspot__tip">${n} · ${h.label}</span>`;
    frame.appendChild(dot);
    dots.push(dot);

    const li = document.createElement('li');
    li.innerHTML = `<button type="button"><span class="mono">${n}</span><span>${h.label}</span><span class="group">${h.group}</span></button>`;
    const row = li.querySelector('button')!;
    list.appendChild(li);
    rows.push(row);
  });

  let active = -1;
  const set = (i: number) => {
    if (i === active) return;
    active = i;
    dots.forEach((d, j) => d.classList.toggle('is-active', j === i));
    rows.forEach((r, j) => {
      r.classList.toggle('is-active', j === i);
      r.setAttribute('aria-pressed', String(j === i));
    });
    frame.classList.toggle('has-active', i >= 0);
    if (i >= 0) {
      ring.style.left = `${hotspots[i].x}%`;
      ring.style.top = `${hotspots[i].y}%`;
      ring.style.opacity = '1';
    } else ring.style.opacity = '0';
  };

  const hoverable = window.matchMedia('(hover: hover)').matches;
  dots.forEach((d, i) => {
    if (hoverable) {
      d.addEventListener('mouseenter', () => set(i));
      d.addEventListener('mouseleave', () => set(-1));
    }
    d.addEventListener('focus', () => set(i));
    d.addEventListener('blur', () => set(-1));
    d.addEventListener('click', () => set(hoverable || active !== i ? i : -1));
  });
  rows.forEach((r, i) => {
    if (hoverable) {
      r.addEventListener('mouseenter', () => set(i));
      r.addEventListener('mouseleave', () => set(-1));
    }
    r.addEventListener('focus', () => set(i));
    r.addEventListener('click', () => set(hoverable || active !== i ? i : -1));
  });
  document.addEventListener('click', (e) => {
    if (!(e.target as HTMLElement).closest('.hotspot, .flatlay__list')) set(-1);
  });
}
