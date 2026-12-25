// Ход показа: листы, шаги, клавиши, часы дня внизу и экран докладчика.
import { h, btn } from './dom.js';
import own from '../personal/index.js'; // заметки докладчика, папки может не быть

const notes = own.notes ?? {};

const typing = (f) =>
  f && (f.isContentEditable || f.tagName === 'TEXTAREA' || (f.tagName === 'INPUT' && f.type !== 'range'));

export class Deck {
  constructor(ctx, scenes, root) {
    this.ctx = ctx;
    ctx.deck = this;
    this.scenes = scenes;
    this.list = scenes.flatMap((sc, i) => sc.beats.map((_, j) => [i, j]));
    this.pos = -1;
    this.stops = [];
    this.token = 0;
    for (const sc of scenes) {
      sc.el = sc.mount(ctx);
      sc.el.classList.add('scene', sc.sheet ? 'sheet' : 'space');
      sc.el.dataset.id = sc.id;
      sc.el.inert = true;
      root.append(sc.el);
    }
    this.ticks = scenes.map((sc, i) =>
      h(
        'button',
        {
          type: 'button',
          title: sc.name,
          'aria-label': `${i + 1}. ${sc.name}`,
          onclick: (e) => {
            e.currentTarget.blur();
            this.go(this.at(sc.id));
          },
        },
        h('i'),
        h('span', null, sc.short || sc.name),
      ),
    );
    this.clock = h('b.clock');
    this.live = h('span.live');
    this.bar = h('footer.bar', null, this.clock, h('nav.ruler', { 'aria-label': 'Ход показа' }, this.ticks), this.live);
    this.black = h('div.black', { onclick: () => this.blank() });
    root.append(this.bar, this.black);
    this.bind(window);
  }

  at(id, b = 0) {
    return this.list.findIndex(([i, j]) => this.scenes[i].id === id && j === b);
  }
  get now() {
    const [i, j] = this.list[this.pos] || [0, 0];
    return { scene: this.scenes[i], i, j, key: `${this.scenes[i].id}.${j}` };
  }

  // --- то, что шаг может попросить и что отменится само при уходе с него
  after(ms, fn) {
    const t = this.token;
    const id = setTimeout(
      () => {
        if (t === this.token) fn();
      },
      this.ctx.test ? 0 : ms,
    );
    this.stops.push(() => clearTimeout(id));
  }
  every(fn) {
    let on = true;
    const t0 = performance.now();
    const run = (t) => {
      if (on && fn((t - t0) / 1000) !== false) requestAnimationFrame(run);
    };
    requestAnimationFrame(run);
    this.stops.push(() => {
      on = false;
    });
  }
  onLeave(fn) {
    this.stops.push(fn);
  }
  count(el, to, { from = 0, dur = 900, fmt = String } = {}) {
    if (this.ctx.test) {
      el.textContent = fmt(to);
      return;
    }
    this.every((t) => {
      const x = Math.min(1, (t * 1000) / dur);
      el.textContent = fmt(from + (to - from) * (1 - (1 - x) ** 3));
      return x < 1;
    });
  }
  /** Часы бегут от прошлого времени к новому. */
  time(hm) {
    if (!hm) return;
    const [a, b] = [this.clock.dataset.t || hm, hm].map((x) => {
      const [u, v] = x.split(':');
      return +u * 60 + +v;
    });
    this.clock.dataset.t = hm;
    this.count(this.clock, b, {
      from: a,
      dur: 1800,
      fmt: (m) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(Math.round(m) % 60).padStart(2, '0')}`,
    });
  }
  /** Подпись справа внизу: живой расчёт или запись. */
  say(text, on = false) {
    this.live.textContent = text || '';
    this.live.classList.toggle('on', on);
  }

  go(pos, { again = false } = {}) {
    pos = Math.max(0, Math.min(this.list.length - 1, pos));
    if (pos === this.pos && !again) return;
    const old = this.pos < 0 ? null : this.now;
    const back = pos < this.pos;
    this.token += 1;
    for (const f of this.stops.splice(0)) f();
    this.pos = pos;
    const { scene, i, j, key } = this.now;
    const beat = scene.beats[j];
    const fresh = !old || old.scene !== scene;
    if (fresh) this.turn(old?.scene, scene, back);
    for (const x of scene.el.querySelectorAll('[data-on]')) {
      const on = x.dataset.on.split(' ').includes(String(j));
      x.classList.toggle('is', on);
      x.inert = !on;
    }
    scene.el.dataset.beat = j;
    document.documentElement.dataset.tone = beat.tone || scene.tone || 'light';
    this.time(beat.time || scene.time);
    this.say(beat.live || scene.live || '');
    this.bar.classList.toggle('after', !(beat.time || scene.time));
    this.ticks.forEach((t, k) => {
      t.classList.toggle('now', k === i);
      t.classList.toggle('past', k < i);
      t.style.setProperty('--p', k === i ? (j + 1) / scene.beats.length : k < i ? 1 : 0);
    });
    this.ctx.backdrop(!scene.sheet);
    if (fresh) this.ctx.before?.(scene);
    scene.enter(j, this.ctx, { fresh, back, again, old });
    this.tell(key);
    try {
      history.replaceState(null, '', `#${key}`);
    } catch {
      /* файл с диска в старом браузере */
    }
  }
  /** Листы-страницы выезжают поверх стройки, как бумага из папки. */
  turn(was, now, back) {
    if (was) {
      was.el.classList.remove('on');
      was.el.inert = true;
      was.leave?.(this.ctx);
      if (was.sheet) {
        was.el.classList.add('out', back ? 'down' : 'up');
        clearTimeout(was.away);
        was.away = setTimeout(() => was.el.classList.remove('out', 'up', 'down'), 760);
      }
    }
    const e = now.el;
    if (now.sheet) {
      clearTimeout(now.away);
      e.classList.remove('out', 'up', 'down');
      e.classList.add('prep', back ? 'up' : 'down');
      void e.offsetHeight;
      e.classList.remove('prep');
      void e.offsetHeight;
      e.classList.add('on');
      e.classList.remove('up', 'down');
    } else e.classList.add('on');
    e.inert = false;
  }
  next() {
    if (this.pos < this.list.length - 1) this.go(this.pos + 1);
  }
  prev() {
    if (this.pos > 0) this.go(this.pos - 1);
  }
  blank() {
    this.black.classList.toggle('on');
  }
  full() {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen?.().catch(() => {});
  }

  bind(w) {
    w.addEventListener('keydown', (e) => {
      const f = e.target;
      // кликер шлёт PageDown и PageUp: для показа это те же «дальше» и «назад»
      const click = { PageDown: 'ArrowRight', PageUp: 'ArrowLeft' }[e.key];
      const k = click || e.key;
      const stop = () => {
        e.preventDefault();
        this.wake?.();
      };
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (click && typing(f)) f.blur();
      if (k === 'Escape' && typing(f)) {
        f.blur();
        return;
      }
      if (typing(f) && !click) return;
      const sc = this.now.scene;
      if (sc.key && sc.key(k, this.now.j, this.ctx, e)) {
        stop();
        return;
      }
      if (['ArrowRight', ' ', 'Enter'].includes(k)) {
        if (k !== 'ArrowRight' && f?.tagName === 'BUTTON') return;
        stop();
        this.next();
      } else if (['ArrowLeft', 'Backspace'].includes(k)) {
        stop();
        this.prev();
      } else if (k === 'Home') {
        stop();
        this.ctx.reset?.();
        this.go(0, { again: true });
      } else if (k === 'End') {
        stop();
        this.go(this.list.length - 1);
      } else if (/^\d$/.test(k)) {
        stop();
        const n = k === '0' ? 10 : +k;
        if (n <= this.scenes.length) this.go(this.at(this.scenes[n - 1].id));
      } else if (e.code === 'KeyF') {
        stop();
        this.full();
      } else if (e.code === 'KeyB' || k === '.') {
        stop();
        this.blank();
      } else if (e.code === 'KeyN') {
        stop();
        this.openNotes();
      } else if (e.code === 'KeyR') {
        stop();
        this.go(this.pos, { again: true });
      }
    });
    if (w !== window) return;
    let t = 0;
    this.wake = () => {
      document.documentElement.classList.remove('idle');
      clearTimeout(t);
      t = setTimeout(() => document.documentElement.classList.add('idle'), 2600);
    };
    for (const n of ['pointermove', 'pointerdown']) w.addEventListener(n, this.wake, { passive: true });
    this.wake();
  }

  // --- экран докладчика: второе окно с подсказками, клавиши работают и в нём
  openNotes() {
    if (this.w && !this.w.closed) {
      this.w.focus();
      return;
    }
    const w = (this.w = window.open('', 'notes', 'width=880,height=740'));
    if (!w) return;
    const d = w.document;
    d.title = 'Экран докладчика';
    d.body.innerHTML = '';
    const st = d.createElement('style');
    st.textContent =
      'body{margin:0;padding:28px 34px;background:#12151a;color:#f3f1ec;font:22px/1.45 "Segoe UI",sans-serif}small{color:#a9adb5;font-size:16px}h1{font-size:26px;margin:4px 0 20px}#say{font-size:27px;line-height:1.42}#tip{color:#ffb81f;margin-top:20px}#next{margin-top:30px;border-top:1px solid #3a3f47;padding-top:16px;color:#c9ccd2}#top{display:flex;justify-content:space-between}button{font:inherit;font-size:16px;background:#2b3038;color:inherit;border:0;padding:8px 16px;margin-right:8px;cursor:pointer}';
    d.head.append(st);
    const el = (tag, id) => {
      const x = d.createElement(tag);
      if (id) x.id = id;
      d.body.append(x);
      return x;
    };
    const top = el('div', 'top');
    const where = d.createElement('small');
    const clock = d.createElement('small');
    top.append(where, clock);
    this.n = { where, title: el('h1'), say: el('div', 'say'), tip: el('div', 'tip'), next: el('div', 'next') };
    const ctl = el('p');
    for (const [t, f] of [
      ['← Назад', () => this.prev()],
      ['Дальше →', () => this.next()],
      [
        'Сбросить время',
        () => {
          this.t0 = Date.now();
        },
      ],
    ]) {
      const b = d.createElement('button');
      b.textContent = t;
      b.onclick = () => {
        f();
        b.blur();
      };
      ctl.append(b);
    }
    this.t0 = Date.now();
    clearInterval(this.tick);
    this.tick = setInterval(() => {
      if (w.closed) {
        clearInterval(this.tick);
        return;
      }
      const x = Math.floor((Date.now() - this.t0) / 1000);
      clock.textContent = `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`;
    }, 500);
    this.bind(w);
    this.tell(this.now.key);
  }
  tell(key) {
    if (!this.w || this.w.closed || !this.n) return;
    const n = notes[key] || {};
    const nx = this.list[this.pos + 1];
    const nk = nx && `${this.scenes[nx[0]].id}.${nx[1]}`;
    const { scene, i, j } = this.now;
    this.n.where.textContent = `Лист ${i + 1} из ${this.scenes.length}, шаг ${j + 1} из ${scene.beats.length}`;
    this.n.title.textContent = scene.name;
    this.n.say.textContent = n.say || '';
    this.n.tip.textContent = n.tip ? `Подсказка: ${n.tip}` : '';
    const ahead = nk ? notes[nk]?.say || this.scenes[nx[0]].name : '';
    this.n.next.textContent = nk
      ? `Дальше: ${ahead.length > 150 ? `${ahead.slice(0, 140).replace(/\s+\S*$/, '')}…` : ahead}`
      : 'Это последний шаг.';
  }
}
export { btn };
