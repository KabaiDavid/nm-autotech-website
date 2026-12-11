import '@fontsource-variable/archivo/wdth.css';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';
import './styles/main.css';

import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import { renderContent } from './ui/content';
import { initContactForm } from './ui/contactForm';
import { initFlatlay } from './ui/flatlay';
import { initReveals, initParallax } from './ui/reveal';
import { focusSlots, type FocusSlot } from './content/vehicle';
import media from './content/media.json';
import { bell, smoothstep } from './utils/math';
import type { Stage } from './scene/Stage';
import type { Rect } from './scene/rig';

gsap.registerPlugin(ScrollTrigger);

const root = document.documentElement;
const reduced = root.classList.contains('reduced-motion');
const webgl = !root.classList.contains('no-webgl');
const mobileQuery = window.matchMedia('(max-width: 820px)');
const coarse = window.matchMedia('(pointer: coarse)').matches;
const isMobile = () => mobileQuery.matches;

// ── Smooth scrolling ──────────────────────────────────────────────────
let lenis: Lenis | null = null;
if (!reduced) {
  lenis = new Lenis({ lerp: 0.095, smoothWheel: true, wheelMultiplier: 0.9 });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add((t) => lenis!.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
  lenis.stop();
}

/** True while a navigation-initiated scroll runs: the nav must stay visible. */
let autoScrolling = false;
let autoTimer = 0;
const scrollToY = (y: number, immediate = false) => {
  autoScrolling = true;
  window.clearTimeout(autoTimer);
  const done = () => {
    autoTimer = window.setTimeout(() => (autoScrolling = false), 150);
  };
  if (lenis) lenis.scrollTo(y, { duration: immediate ? 0 : 1.8, immediate, easing: (t) => 1 - Math.pow(1 - t, 4), onComplete: done });
  else {
    window.scrollTo({ top: y, behavior: immediate ? 'auto' : 'smooth' });
    autoTimer = window.setTimeout(() => (autoScrolling = false), 1200);
  }
};
const scrollToEl = (el: HTMLElement) => scrollToY(el.getBoundingClientRect().top + window.scrollY);

// ── Content & static UI ───────────────────────────────────────────────
renderContent();

initContactForm();
initFlatlay();

// ── Stage (3D) ────────────────────────────────────────────────────────
const stageEl = document.getElementById('top')!;
const sticky = stageEl.querySelector<HTMLElement>('.stage__sticky')!;
let stage: Stage | null = null;
let targetP = 0;
let currentP = 0;

const stageProgressAt = (p: number) => stageEl.offsetTop + p * (stageEl.offsetHeight - sticky.offsetHeight);

interface ChapterWindow { el: HTMLElement; win: [number, number, number, number]; }
const chapterWindows: ChapterWindow[] = [];
const chapterDefs: Record<string, [number, number, number, number]> = {
  hint: [-1, -1, 0.012, 0.03],
  machine: [0.09, 0.12, 0.225, 0.255],
  surface: [0.29, 0.32, 0.425, 0.452],
  exploded: [0.49, 0.515, 0.592, 0.614],
  focus: [0.62, 0.636, 0.87, 0.884],
  reassembly: [0.9, 0.925, 1.1, 1.2],
};
document.querySelectorAll<HTMLElement>('[data-chapter]').forEach((el) => {
  const key = el.dataset.chapter!;
  if (chapterDefs[key]) chapterWindows.push({ el, win: chapterDefs[key] });
});
const hero = document.querySelector<HTMLElement>('.chapter--hero')!;
const railEl = document.querySelector<HTMLElement>('.rail')!;
const railFill = document.getElementById('rail-fill')!;
const railSteps = Array.from(document.querySelectorAll<HTMLElement>('.rail__steps li'));
const focusEl = document.querySelector<HTMLElement>('.focus')!;
const focusIndexEl = document.getElementById('focus-index')!;
const focusTitle = document.getElementById('focus-title')!;
const focusBody = document.getElementById('focus-body')!;
const focusSpec = document.getElementById('focus-spec')!;
const focusTotal = document.getElementById('focus-total')!;
const focusPhoto = document.getElementById('focus-photo')!;
let shownFocus = -1;
const currentSlots = (): FocusSlot[] => stage?.focusSlots ?? focusSlots;

type MediaEntry = { width: number; height: number; widths: number[]; lqip: string };
function photoHTML(name: string, caption: string) {
  const m = (media as Record<string, MediaEntry>)[name];
  if (!m) return '';
  const set = (ext: string) => m.widths.map((w) => `/media/${name}-${w}.${ext} ${w}w`).join(', ');
  const sizes = '(max-width: 820px) 60vw, 300px';
  return `<picture><source type="image/avif" srcset="${set('avif')}" sizes="${sizes}"><source type="image/webp" srcset="${set('webp')}" sizes="${sizes}"><img src="/media/${name}-${m.widths[0]}.jpg" srcset="${set('jpg')}" sizes="${sizes}" width="${m.width}" height="${m.height}" alt="" loading="lazy" decoding="async" style="background-image:url(${m.lqip})"></picture><figcaption class="mono">${caption}</figcaption>`;
}

function fillFocus(i: number) {
  const slots = currentSlots();
  const s = slots[i];
  if (!s) return;
  focusIndexEl.textContent = s.index;
  focusTotal.textContent = String(slots.length).padStart(2, '0');
  focusTitle.textContent = s.title;
  focusBody.textContent = s.body;
  focusSpec.innerHTML = s.spec.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  focusSpec.hidden = s.spec.length === 0;
  focusPhoto.innerHTML = s.photo ? photoHTML(s.photo.media, s.photo.caption) : '';
  focusPhoto.hidden = !s.photo;
}
function setFocusContent(i: number, animate: boolean) {
  if (!animate) return fillFocus(i);
  focusEl.classList.add('is-swapping');
  window.setTimeout(() => {
    fillFocus(i);
    focusEl.classList.remove('is-swapping');
  }, 260);
}
setFocusContent(0, false);

// ── Screen layout for the 3D composition ──────────────────────────────
/**
 * Free screen area (stage px) beside or above each chapter's copy, measured
 * on resize: the vehicle is framed into it, and its labels stay inside it
 * (and also clear of the progress rail, which the vehicle may pass behind).
 */
const frameAreas = new Map<string, Rect>();
const labelAreas = new Map<string, Rect>();
let fullArea: Rect = { left: 0, top: 0, right: 1e5, bottom: 1e5 };
const noteEl = document.querySelector<HTMLElement>('.stage__note')!;

function measureLayout() {
  const s = sticky.getBoundingClientRect();
  const W = s.width;
  const H = s.height;
  const rel = (el: HTMLElement): Rect => {
    const t = el.style.transform;
    el.style.transform = '';
    const r = el.getBoundingClientRect();
    el.style.transform = t;
    return { left: r.left - s.left, top: r.top - s.top, right: r.right - s.left, bottom: r.bottom - s.top };
  };
  const mobile = isMobile();
  const navBottom = document.getElementById('nav')!.offsetHeight;
  const rail = rel(railEl);
  const top = (mobile ? Math.max(navBottom, rail.bottom, rel(noteEl).bottom) : navBottom) + 12;
  const railLeft = mobile ? W - 12 : Math.min(W - 12, rail.left - 16);
  fullArea = { left: 12, top, right: W - 12, bottom: H - 24 };
  frameAreas.clear();
  labelAreas.clear();
  for (const { el } of chapterWindows) {
    const key = el.dataset.chapter!;
    if (key === 'hint') continue;
    const c = rel(el);
    if (key === 'focus' && mobile) {
      // the card changes height with its content: clear the tallest one
      let tallest = 0;
      currentSlots().forEach((_, i) => {
        fillFocus(i);
        tallest = Math.max(tallest, focusEl.offsetHeight);
      });
      fillFocus(Math.max(0, shownFocus));
      c.top = c.bottom - tallest;
    }
    let a: Rect;
    if (mobile || el.classList.contains('chapter--center')) a = { ...fullArea, bottom: c.top - 12 };
    else if ((c.left + c.right) / 2 < W / 2) a = { ...fullArea, left: c.right + 24 };
    else a = { ...fullArea, right: c.left - 24 };
    frameAreas.set(key, a);
    labelAreas.set(key, { ...a, right: Math.min(a.right, railLeft) });
  }
}

let introDone = false;
function updateOverlay(p: number) {
  let lead = '';
  let leadO = 0.04;
  for (const { el, win } of chapterWindows) {
    const o = bell(win[0], win[1], win[2], win[3], p);
    if (o > leadO && labelAreas.has(el.dataset.chapter!)) {
      leadO = o;
      lead = el.dataset.chapter!;
    }
    const shift = (1 - o) * (p < (win[1] + win[2]) / 2 ? 24 : -24);
    el.style.opacity = o.toFixed(3);
    el.style.visibility = o > 0.01 ? 'visible' : 'hidden';
    el.style.transform = reduced ? '' : `translate3d(0, ${shift.toFixed(1)}px, 0)`;
  }
  if (introDone) {
    const o = 1 - smoothstep(0.025, 0.065, p);
    hero.style.opacity = o.toFixed(3);
    hero.style.visibility = o > 0.01 ? 'visible' : 'hidden';
    hero.style.transform = reduced ? '' : `translate3d(0, ${(-(1 - o) * 40).toFixed(1)}px, 0)`;
  }
  railEl.classList.toggle('is-visible', p > 0.06 && p < 0.995);
  railFill.style.transform = `scaleY(${smoothstep(0.06, 0.99, p).toFixed(4)})`;
  let activeStep = -1;
  railSteps.forEach((li, i) => {
    if (p >= Number(li.dataset.step) - 0.01) activeStep = i;
  });
  railSteps.forEach((li, i) => li.classList.toggle('is-active', i === activeStep));

  if (stage) {
    // labels keep clear of whichever copy is on screen
    stage.setLabelBounds(labelAreas.get(lead) ?? fullArea);
    const fi = stage.focusIndex;
    if (fi >= 0 && fi !== shownFocus) {
      setFocusContent(fi, shownFocus !== -1 && !reduced);
      shownFocus = fi;
    }
  }
  updateNavLabel(p);
}

async function initStage() {
  if (!webgl) return;
  const mobile = isMobile() || coarse;
  const [{ Stage }, { loadVehicleModel }] = await Promise.all([import('./scene/Stage'), import('./scene/model')]);
  let rig: import('./scene/rig').VehicleRig;
  try {
    advance(42, 'Loading 3D model');
    rig = await loadVehicleModel({ mobile, onProgress: (f) => advance(42 + f * 40) });
  } catch (err) {
    // never substitute anything for the real model: show the photographic hero
    console.warn('3D model failed to load; using the photographic fallback.', err);
    root.classList.add('no-webgl');
    return;
  }
  const canvas = document.getElementById('stage-canvas') as HTMLCanvasElement;
  measureLayout();
  try {
    stage = new Stage({
      canvas,
      labelLayer: document.getElementById('stage-labels')!,
      mobile,
      reducedMotion: reduced,
      rig,
      area: (chapter) => frameAreas.get(chapter) ?? fullArea,
    });
  } catch (err) {
    console.warn('WebGL stage unavailable, using photographic fallback.', err);
    rig.dispose();
    root.classList.add('no-webgl');
    return;
  }
  document.getElementById('part-count')!.textContent = String(stage.componentCount);
  setFocusContent(0, false);
  const resize = () => {
    measureLayout();
    stage!.resize(sticky.clientWidth, sticky.clientHeight);
  };
  resize();
  let rt = 0;
  window.addEventListener('resize', () => {
    window.clearTimeout(rt);
    rt = window.setTimeout(() => {
      resize();
      ScrollTrigger.refresh();
    }, 120);
  });

  ScrollTrigger.create({
    trigger: stageEl,
    start: 'top top',
    end: 'bottom bottom',
    onUpdate: (self) => (targetP = self.progress),
  });
  new IntersectionObserver(([e]) => stage!.setVisible(e.isIntersecting), { rootMargin: '100px' }).observe(stageEl);

  const ease = reduced ? 1 : coarse ? 0.16 : 0.2;
  gsap.ticker.add(() => {
    const d = targetP - currentP;
    currentP = Math.abs(d) < 0.00005 ? targetP : currentP + d * ease;
    stage!.setProgress(currentP);
    updateOverlay(currentP);
  });
  stage.warmup();
}

// ── Navigation ────────────────────────────────────────────────────────
const nav = document.getElementById('nav')!;
const navIndex = document.getElementById('nav-index')!;
const navLabel = document.getElementById('nav-label')!;
const menu = document.getElementById('menu')!;
const toggle = document.getElementById('menu-toggle') as HTMLButtonElement;
let sectionLabel: [string, string] | null = null;

function setNavLabel(i: string, l: string) {
  if (navIndex.textContent !== i) navIndex.textContent = i;
  if (navLabel.textContent !== l) navLabel.textContent = l;
}
function updateNavLabel(p: number) {
  if (sectionLabel) return;
  if (p < 0.07) setNavLabel('01', 'Engineered for performance');
  else if (p < 0.27) setNavLabel('02', 'The machine');
  else if (p < 0.47) setNavLabel('03', 'Beyond the surface');
  else if (p < 0.615) setNavLabel('03.1', 'Exploded view');
  else if (p < 0.885) setNavLabel('03.2', 'Component detail');
  else setNavLabel('03.3', 'Reassembly');
}

const sections: [string, string, string, string | null][] = [
  ['#about', '04', 'Engineering details', '#about'],
  ['#workshop', '05', 'The workshop', '#workshop'],
  ['#services', '06', 'Our expertise', '#services'],
  ['#precision', '07', 'Precision in every detail', null],
  ['#contact', '08', 'Contact', '#contact'],
];
const navLinks = Array.from(document.querySelectorAll<HTMLAnchorElement>('.nav__links a'));
const setActiveLink = (hash: string | null) => navLinks.forEach((a) => a.classList.toggle('is-active', a.getAttribute('href') === hash));
for (const [sel, idx, label, link] of sections) {
  const el = document.querySelector<HTMLElement>(sel);
  if (!el) continue;
  ScrollTrigger.create({
    trigger: el,
    start: 'top 55%',
    end: 'bottom 55%',
    onToggle: (self) => {
      if (self.isActive) {
        sectionLabel = [idx, label];
        setNavLabel(idx, label);
        setActiveLink(link);
      }
    },
  });
}
ScrollTrigger.create({
  trigger: stageEl,
  start: 'top top',
  end: 'bottom 55%',
  onToggle: (self) => {
    if (self.isActive) {
      sectionLabel = null;
      setActiveLink('#top');
      updateNavLabel(currentP);
    }
  },
});

let lastY = 0;
// Hide the nav only for scrolling the visitor is doing themselves, never for
// programmatic jumps or layout shifts (lazy images, pin refreshes).
let lastInput = 0;
const markInput = () => (lastInput = performance.now());
for (const ev of ['wheel', 'touchmove', 'keydown', 'pointerdown'] as const) {
  window.addEventListener(ev, markInput, { passive: true });
}
const onScroll = () => {
  const y = window.scrollY;
  const inStage = y < stageEl.offsetTop + stageEl.offsetHeight - window.innerHeight * 0.5;
  nav.classList.toggle('is-solid', !inStage);
  const goingDown = y > lastY + 4;
  const goingUp = y < lastY - 4;
  const userDriven = performance.now() - lastInput < 1200;
  if (!inStage && goingDown && y > 200 && userDriven && !autoScrolling && !root.classList.contains('menu-open')) nav.classList.add('is-hidden');
  else if (goingUp || inStage || autoScrolling) nav.classList.remove('is-hidden');
  lastY = y;
};
window.addEventListener('scroll', onScroll, { passive: true });

function setMenu(open: boolean) {
  root.classList.toggle('menu-open', open);
  toggle.setAttribute('aria-expanded', String(open));
  toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
  menu.setAttribute('aria-hidden', String(!open));
  if (open) {
    menu.removeAttribute('inert');
    lenis?.stop();
    menu.querySelector<HTMLElement>('a')?.focus({ preventScroll: true });
  } else {
    menu.setAttribute('inert', '');
    lenis?.start();
  }
}
toggle.addEventListener('click', () => setMenu(!root.classList.contains('menu-open')));
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && root.classList.contains('menu-open')) {
    setMenu(false);
    toggle.focus();
  }
  if (e.key === 'Tab' && root.classList.contains('menu-open')) {
    const items = [toggle, ...Array.from(menu.querySelectorAll<HTMLElement>('a'))];
    const i = items.indexOf(document.activeElement as HTMLElement);
    if (e.shiftKey && i <= 0) {
      e.preventDefault();
      items[items.length - 1].focus();
    } else if (!e.shiftKey && i === items.length - 1) {
      e.preventDefault();
      items[0].focus();
    }
  }
});
mobileQuery.addEventListener('change', () => !isMobile() && setMenu(false));

document.querySelectorAll<HTMLAnchorElement>('a[data-nav]').forEach((a) => {
  a.addEventListener('click', (e) => {
    const hash = a.getAttribute('href');
    if (!hash?.startsWith('#')) return;
    e.preventDefault();
    const wasOpen = root.classList.contains('menu-open');
    if (wasOpen) setMenu(false);
    const go = () => {
      if (hash === '#top') scrollToY(0);
      else {
        const el = document.querySelector<HTMLElement>(hash);
        if (el) scrollToEl(el);
      }
    };
    wasOpen ? window.setTimeout(go, 350) : go();
  });
});
document.querySelectorAll<HTMLButtonElement>('[data-goto]').forEach((b) => {
  b.addEventListener('click', () => {
    const where = b.dataset.goto;
    if (where === 'top') scrollToY(0);
    if (where === 'machine') scrollToY(webgl && !root.classList.contains('no-webgl') ? stageProgressAt(0.155) : document.getElementById('about')!.offsetTop);
  });
});

// ── Precision gallery (horizontal on desktop) ─────────────────────────
function initPrecision() {
  const mm = gsap.matchMedia();
  mm.add('(min-width: 821px)', () => {
    if (reduced) return;
    const pin = document.querySelector<HTMLElement>('.precision__pin')!;
    const track = document.getElementById('precision-track')!;
    const distance = () => track.scrollWidth - window.innerWidth;
    const tween = gsap.to(track, {
      x: () => -distance(),
      ease: 'none',
      scrollTrigger: { trigger: pin, start: 'top top', end: () => `+=${distance()}`, pin: true, scrub: true, invalidateOnRefresh: true, anticipatePin: 1 },
    });
    track.querySelectorAll<HTMLElement>('.macro').forEach((m) => {
      const img = m.querySelector('img');
      if (!img) return;
      gsap.fromTo(img, { scale: 1.22 }, { scale: 1.0, ease: 'none', scrollTrigger: { trigger: m, containerAnimation: tween, start: 'left right', end: 'right 40%', scrub: true } });
    });
  });
}

// ── Loader & intro ────────────────────────────────────────────────────
const loader = document.getElementById('loader')!;
const countEl = document.getElementById('loader-count')!;
const barEl = document.getElementById('loader-bar')!;
const statusEl = document.getElementById('loader-status')!;
const shown = { v: 0 };
let goal = 0;
const advance = (to: number, label?: string) => {
  goal = Math.max(goal, to);
  if (label) statusEl.textContent = label;
  gsap.to(shown, {
    v: goal,
    duration: reduced ? 0.01 : 0.9,
    ease: 'power2.out',
    overwrite: true,
    onUpdate: () => {
      countEl.textContent = String(Math.round(shown.v)).padStart(3, '0');
      barEl.style.transform = `scaleX(${shown.v / 100})`;
    },
  });
};

async function boot() {
  advance(12, 'Loading typefaces');
  await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 2500))]);
  advance(38, 'Machining components');
  await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 30)));
  await initStage();
  advance(86, 'Calibrating light');
  initReveals(reduced);
  initParallax(reduced, isMobile());
  initPrecision();
  await new Promise((r) => setTimeout(r, reduced ? 0 : 350));
  advance(100, 'Ready');
  await new Promise((r) => setTimeout(r, reduced ? 0 : 900));
  reveal();
}

function reveal() {
  const intro = { t: 0 };
  stage?.start();
  const introEls = hero.querySelectorAll<HTMLElement>('[data-intro]');
  const tl = gsap.timeline({
    onComplete: () => {
      introDone = true;
      loader.remove();
    },
  });
  if (reduced) {
    stage?.setIntro(1);
    tl.to(loader, { opacity: 0, duration: 0.3 });
  } else {
    gsap.set(introEls, { yPercent: 110, opacity: 0 });
    tl.to(loader, { clipPath: 'inset(0 0 100% 0)', duration: 1.15, ease: 'expo.inOut' })
      .to(intro, { t: 1, duration: 2.8, ease: 'power3.out', onUpdate: () => stage?.setIntro(intro.t) }, 0.35)
      .to(introEls, { yPercent: 0, opacity: 1, duration: 1.4, ease: 'expo.out', stagger: 0.09 }, 0.85);
  }
  root.classList.remove('is-loading');
  lenis?.start();
  ScrollTrigger.refresh();
  onScroll();
  if (location.hash && location.hash.length > 1) {
    const el = document.querySelector<HTMLElement>(location.hash);
    if (el) window.setTimeout(() => scrollToEl(el), 600);
  }
}

boot().catch((err) => {
  console.error(err);
  root.classList.add('no-webgl');
  reveal();
});
