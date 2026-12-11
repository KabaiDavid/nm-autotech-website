import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

/** Splits [data-split] headings into masked words and reveals them on scroll. */
export function splitWords(el: HTMLElement) {
  if (el.dataset.splitDone) return [];
  el.dataset.splitDone = '1';
  const label = el.textContent?.trim() ?? '';
  const words: HTMLElement[] = [];
  const walk = (node: Node, out: Node[]) => {
    node.childNodes.forEach((child) => {
      if (child.nodeType === Node.TEXT_NODE) {
        const parts = (child.textContent ?? '').split(/(\s+)/);
        for (const p of parts) {
          if (!p) continue;
          if (/^\s+$/.test(p)) out.push(document.createTextNode(' '));
          else {
            const w = document.createElement('span');
            w.className = 'split-word';
            const inner = document.createElement('span');
            inner.textContent = p;
            w.appendChild(inner);
            words.push(inner);
            out.push(w);
          }
        }
      } else if (child.nodeName === 'BR') {
        out.push(child.cloneNode());
      } else {
        const clone = child.cloneNode(false);
        const inner: Node[] = [];
        walk(child, inner);
        inner.forEach((n) => clone.appendChild(n));
        out.push(clone);
      }
    });
  };
  const out: Node[] = [];
  walk(el, out);
  el.replaceChildren(...out);
  el.setAttribute('aria-label', label);
  words.forEach((w) => w.parentElement!.setAttribute('aria-hidden', 'true'));
  return words;
}

export function initReveals(reduced: boolean) {
  document.querySelectorAll<HTMLElement>('[data-split]').forEach((el) => {
    const words = splitWords(el);
    if (reduced) return;
    gsap.set(words, { yPercent: 110 });
    ScrollTrigger.create({
      trigger: el,
      start: 'top 88%',
      once: true,
      onEnter: () => gsap.to(words, { yPercent: 0, duration: 1.2, ease: 'expo.out', stagger: 0.045 }),
    });
  });

  const io = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (e.isIntersecting) {
          e.target.classList.add('is-in');
          io.unobserve(e.target);
        }
      }
    },
    { rootMargin: '0px 0px -12% 0px', threshold: 0.01 },
  );
  document.querySelectorAll('[data-reveal], [data-reveal-list]').forEach((el) => io.observe(el));
}

/** Parallax for full-bleed imagery and the macro gallery. */
export function initParallax(reduced: boolean, mobile: boolean) {
  if (reduced) return;
  document.querySelectorAll<HTMLElement>('[data-parallax-frame]').forEach((frame) => {
    const img = frame.querySelector('img');
    if (!img) return;
    gsap.fromTo(
      img,
      { yPercent: -10 },
      { yPercent: 6, ease: 'none', scrollTrigger: { trigger: frame, start: 'top bottom', end: 'bottom top', scrub: true } },
    );
  });
  if (mobile) {
    document.querySelectorAll<HTMLElement>('.macro__frame img').forEach((img) => {
      gsap.fromTo(img, { scale: 1.18 }, { scale: 1.0, ease: 'none', scrollTrigger: { trigger: img.closest('.macro'), start: 'top bottom', end: 'bottom 30%', scrub: true } });
    });
  }
}
