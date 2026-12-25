// Маленькие помощники для разметки и чисел. Фреймворка нет: странице он не нужен.

/** h('div.card', { onclick }, 'текст', элемент) → элемент. */
export function h(sel, attrs, ...kids) {
  const [tag, ...cls] = sel.split('.');
  const el = document.createElement(tag || 'div');
  if (cls.length) el.className = cls.join(' ');
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'html') el.innerHTML = v;
    else if (k === 'style' && typeof v === 'object')
      for (const [p, x] of Object.entries(v)) p.startsWith('--') ? el.style.setProperty(p, x) : (el.style[p] = x);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(3))
    if (c !== null && c !== undefined && c !== false) el.append(c.nodeType ? c : document.createTextNode(String(c)));
  return el;
}

const NB = '\u00a0';
/** 13601280 → «13 601 280», 45.6 → «45,6». */
export const nf = (n, d = 0) => {
  const [a, b] = Math.abs(n).toFixed(d).split('.');
  return (n < 0 ? '−' : '') + a.replace(/\B(?=(\d{3})+(?!\d))/g, NB) + (b ? `,${b}` : '');
};
/** 22144600 → «22,1». */
export const mln = (n, d = 1) => nf(n / 1e6, d);
export const plural = (n, one, few, many) => {
  const a = Math.abs(Math.round(n)) % 100;
  const b = a % 10;
  return a > 10 && a < 20 ? many : b === 1 ? one : b > 1 && b < 5 ? few : many;
};
/** Предлоги и единицы не отрываются от слова. */
export const nb = (t) =>
  String(t)
    .replace(/(^|[\s(«])([а-яёa-z]{1,2}|не|из|за|до|по|на|п\.|№) /gi, (_, a, w) => `${a}${w}${NB}`)
    .replace(/(\d) (?=[а-яё%₸]|\d{3}(?!\d))/gi, `$1${NB}`);
/** Заголовок с переносом там, где нужно по смыслу. */
export const lines = (...t) => t.flatMap((x, i) => (i ? [document.createElement('br'), nb(x)] : [nb(x)]));

const P = (d) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square" aria-hidden="true"><path d="${d}"/></svg>`;
const icon = {
  ok: P('m5 12.5 4.6 4.6L19 7.4'),
  bad: P('M6.5 6.5l11 11m0-11-11 11'),
  minus: P('M5 12h14'),
  plus: P('M5 12h14M12 5v14'),
  arrow: P('M4 12h15m-6-6 6 6-6 6'),
  mic: P('M12 3.5a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0v-5a3 3 0 0 0-3-3M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3'),
  stop: P('M7 7h10v10H7z'),
  play: P('M8.5 5.5v13l10-6.5z'),
};
export const ico = (name, cls = '') => h(`i.ico${cls ? `.${cls}` : ''}`, { html: icon[name] });

/** Кнопка: после нажатия отдаёт фокус, чтобы кликер листал показ дальше. */
export const btn = (label, onclick, cls = '', more = {}) =>
  h(
    `button.btn${cls ? `.${cls}` : ''}`,
    {
      type: 'button',
      ...more,
      onclick: (e) => {
        e.currentTarget.blur();
        onclick(e);
      },
    },
    label,
  );
