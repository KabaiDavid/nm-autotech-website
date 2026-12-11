import { site, isSet } from '../content/site';

/**
 * Contact form. Validates inline; when a business email is configured in
 * site.ts the enquiry opens in the visitor's mail app, pre-filled. Until
 * then it says plainly that delivery is not connected yet and offers to
 * copy the message — it never pretends to have sent anything.
 */
export function initContactForm() {
  const form = document.getElementById('contact-form') as HTMLFormElement | null;
  const status = document.getElementById('form-status')!;
  if (!form) return;

  const fields = {
    name: form.elements.namedItem('name') as HTMLInputElement,
    reply: form.elements.namedItem('reply') as HTMLInputElement,
    vehicle: form.elements.namedItem('vehicle') as HTMLInputElement,
    message: form.elements.namedItem('message') as HTMLTextAreaElement,
  };

  const setError = (el: HTMLInputElement | HTMLTextAreaElement, msg: string) => {
    const field = el.closest('.field')!;
    field.classList.toggle('is-invalid', !!msg);
    field.querySelector('.field__error')!.textContent = msg;
    el.setAttribute('aria-invalid', msg ? 'true' : 'false');
  };

  const validators: [HTMLInputElement | HTMLTextAreaElement, () => string][] = [
    [fields.name, () => (fields.name.value.trim().length < 2 ? 'Please enter your name' : '')],
    [
      fields.reply,
      () => {
        const v = fields.reply.value.trim();
        const email = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v);
        const phone = /^[+()\d\s-]{7,}$/.test(v);
        return email || phone ? '' : 'Enter a valid email address or phone number';
      },
    ],
    [fields.message, () => (fields.message.value.trim().length < 10 ? 'Tell us a little more (10+ characters)' : '')],
  ];

  for (const [el, check] of validators) {
    el.addEventListener('blur', () => el.value && setError(el, check()));
    el.addEventListener('input', () => el.closest('.field')!.classList.contains('is-invalid') && setError(el, check()));
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    let firstInvalid: HTMLElement | null = null;
    for (const [el, check] of validators) {
      const msg = check();
      setError(el, msg);
      if (msg && !firstInvalid) firstInvalid = el;
    }
    if (firstInvalid) {
      firstInvalid.focus();
      status.textContent = '';
      return;
    }

    const subject = `Workshop enquiry — ${fields.vehicle.value.trim() || 'ATV / quad / motorcycle'}`;
    const body = [
      `Name: ${fields.name.value.trim()}`,
      `Reply to: ${fields.reply.value.trim()}`,
      `Vehicle: ${fields.vehicle.value.trim() || '—'}`,
      '',
      fields.message.value.trim(),
    ].join('\n');

    if (isSet(site.business.email)) {
      window.location.href = `mailto:${site.business.email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
      status.innerHTML = '<span class="mono">Opening your mail app</span>Your enquiry is ready to send from your email program.';
      return;
    }

    status.innerHTML =
      '<span class="mono">Preview — delivery not yet connected</span>' +
      'Your enquiry was composed but <strong>not sent</strong>: online delivery is enabled once NM AUTOTECH confirms its contact email. ' +
      '<button type="button" id="copy-enquiry">Copy my message</button>';
    document.getElementById('copy-enquiry')!.addEventListener('click', async (ev) => {
      const btn = ev.currentTarget as HTMLButtonElement;
      try {
        await navigator.clipboard.writeText(`${subject}\n\n${body}`);
        btn.textContent = 'Copied ✓';
      } catch {
        btn.textContent = 'Copy unavailable in this browser';
      }
    });
  });
}
