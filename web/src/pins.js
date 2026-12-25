// Подписи, привязанные к точкам площадки: флажок на тонкой ножке, который держится за своё место.
import { h } from './dom.js';

export class Pins {
  constructor(stage, root) {
    this.stage = stage;
    this.box = h('div.pins');
    this.list = new Map();
    root.append(this.box);
    stage.onFrame.add(() => this.place());
  }

  /** at: точка в пространстве. up: высота ножки в rem. tone: go, stop, ok, plain. delay: мс до появления. */
  set(id, { at, title, note = '', up = 5, side = 0, tone = 'plain', delay = 0 }) {
    let p = this.list.get(id);
    if (!p) {
      p = { b: h('b'), s: h('span'), el: null };
      p.el = h(
        'div.pin',
        { style: { '--delay': `${delay}ms` } },
        h('div.pin-card', null, p.b, p.s),
        h('i.pin-leg'),
        h('i.pin-dot'),
      );
      this.box.append(p.el);
      this.list.set(id, p);
      requestAnimationFrame(() => requestAnimationFrame(() => p.el.classList.add('is')));
    }
    if (p.b.textContent !== title) p.b.textContent = title;
    if (p.s.textContent !== note) p.s.textContent = note;
    p.s.hidden = !note;
    p.at = at;
    p.el.dataset.tone = tone;
    p.el.style.setProperty('--up', `${up}rem`);
    p.el.style.setProperty('--side', side);
    this.place();
  }

  drop(id) {
    const p = this.list.get(id);
    if (!p) return;
    this.list.delete(id);
    p.el.classList.remove('is');
    p.el.classList.add('gone');
    this.place(p);
    setTimeout(() => p.el.remove(), 400);
  }

  /** Оставить только эти подписи. */
  keep(...ids) {
    for (const id of [...this.list.keys()]) if (!ids.includes(id)) this.drop(id);
  }

  place(one) {
    for (const p of one ? [one] : this.list.values()) {
      const q = this.stage.project(...p.at);
      p.el.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px)`;
      p.el.style.visibility = q.on ? '' : 'hidden';
      p.el.classList.toggle('left', q.x > this.stage.W * 0.84); // у правого края карточка раскрывается влево
    }
  }
}
