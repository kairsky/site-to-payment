// 08:05. Прораб говорит, стройка слушает: слова сразу меняют здание.
import { btn, h, ico, lines, nb, nf, plural } from '../dom.js';
import { api, listen, playTape } from '../api.js';
import { SiteModel } from '../model.js';
import { BLOCKS } from '../stage/school.js';

const CLASS = {
  block: 'place',
  floor: 'place',
  thing: 'work',
  qty: 'num',
  people: 'num',
  hours: 'num',
  stop: 'stop',
  why: 'stop',
  who: 'stop',
  absent: 'stop',
  need: 'need',
  when: 'need',
};
const BY = {
  masonry: 'кладки',
  slab: 'перекрытия',
  columns: 'колонн',
  plaster: 'штукатурки',
  screed: 'стяжки',
  windows: 'окон',
  rebar: 'арматуры',
  roof: 'кровли',
  facade: 'фасада',
};
const floorText = (f) => (!f?.length ? '' : f.length === 1 ? `${f[0]} этаж` : `этажи ${f[0]}–${f[f.length - 1]}`);
export const placeText = (b, f) =>
  [b && (b.length > 1 ? b[0].toUpperCase() + b.slice(1) : `Блок ${b}`), floorText(f)].filter(Boolean).join(', ');
const many = (q, u) =>
  `${nf(q, q % 1 ? 1 : 0)} ${u === 'поддон' ? plural(q, 'поддон', 'поддона', 'поддонов') : u === 'мешок' ? plural(q, 'мешок', 'мешка', 'мешков') : u}`;

/** Камера, в которой видны обе стройки, а слева остаётся место для текста. */
export const BOTH = { az: -0.5, pol: 1.335, r: 262, tx: 20, ty: 17, tz: -10, sx: 0.172 };

/** Рисует на здании то, что изменил отчёт. */
export function draw({ school }, changes, opt = {}) {
  for (const c of changes) {
    const part = c.plan ? c.after / c.plan : 0;
    if (c.kind === 'masonry') school.wallsTo(c.block, c.floor, part, { glow: true, ...opt });
    else if (c.kind === 'windows') school.windowsTo(c.block, c.floor, part);
    else if (c.kind === 'plaster') school.plaster(c.block, c.floor, part);
    else if (c.kind === 'columns') school.columnsTo(c.block, c.floor, part);
    else if (c.kind === 'slab' && part > 0.3) school.slabOn(c.block, c.floor);
  }
}
/** Камера к блоку: так, чтобы был виден нужный этаж, а низ кадра остался под слова. */
export function lookAt(stage, id, floors, more = {}) {
  const b = BLOCKS[id];
  const y = 0.35 + ((floors?.length ? floors[0] : (b.n + 1) / 2) - 0.5) * (b.sto || 3.6);
  const size = Math.max(b.w, b.d, b.tower ? 46 : 0);
  stage.look(
    {
      az: id === 'А' || id === 'спортзал' ? -0.62 : id === 'В' ? 0.12 : 0.66,
      pol: 1.31,
      r: size * 1.75 + 12,
      tx: b.x,
      ty: y + 1,
      tz: b.z + b.d * 0.1,
      sy: 0.12,
      ...more,
    },
    { k: 1.5 },
  );
}

export default {
  id: 'voice',
  name: 'Голос прораба',
  short: 'Голос',
  beats: [{ time: '08:05' }, { time: '08:06' }, { time: '08:31' }],

  mount(ctx) {
    this.mic = btn([ico('mic'), h('span', null, 'Говорите')], () => this.toggle(ctx), 'mic');
    this.tapes = [
      ['ru', 'Запись на русском'],
      ['kk', 'Жазба, қазақша'],
    ].map(([l, t]) => btn([ico('play'), t], () => this.tape(ctx, l), 'ghost'));
    this.words = h('p.words', { 'aria-live': 'polite' });
    this.list = h('ol.got');
    this.title = h('h2');
    this.people = h('b');
    this.fail = h('p.fail');
    this.which = h(
      'div.which',
      null,
      h('span', null, 'Какой блок?'),
      ['А', 'Б', 'В'].map((b) => btn(b, () => this.place(ctx, b))),
    );
    return h(
      'section',
      null,
      h(
        'div.col.voice-ask',
        { 'data-on': '0' },
        h(
          'div.beat.is',
          null,
          h('h2', null, lines('Прораб', 'не пишет отчёт.', 'Он говорит.')),
          h('p.lead', null, nb('Скажите своими словами, что сделали на блоке Б.')),
          h(
            'p.like',
            null,
            nb(
              '«Блок Б, второй этаж, кладку закончили, 48 кубов. Кран стоял два часа из-за ветра. Завтра нужно 20 поддонов газоблока».',
            ),
          ),
          h('div.row', null, this.mic),
          h('div.row.tapes', null, ...this.tapes),
          this.fail,
        ),
      ),
      h('div.caption', { 'data-on': '0' }, this.which, this.words),
      h('div.col', { 'data-on': '1' }, h('div.beat.is', null, this.title, this.list)),
      h(
        'div.col',
        { 'data-on': '2' },
        h(
          'div.beat.is',
          null,
          h('h2', null, lines('К 08:31', 'отчитались', 'все шестеро')),
          h('div.sum.small', null, this.people, (this.where = h('span'))),
        ),
      ),
    );
  },

  enter(j, ctx, { fresh, back, again }) {
    const {
      world: { stage, school, site },
      state,
      pins,
      papers,
      deck,
    } = ctx;
    this.ctx = ctx;
    papers.hide();
    if (fresh) {
      stage.setHour('dawn', 2);
      stage.shadowBox(130, 95);
    }
    if (j === 0) {
      if (fresh && back) {
        state.reset();
      }
      this.clear(ctx);
      stage.veil(0.86, { side: 0 });
      stage.look({ az: 0.6, pol: 1.36, r: 140, tx: 8, ty: 10, tz: 4, sx: 0.2 });
      deck.say(api.voice ? 'микрофон готов' : '');
      deck.onLeave(() => this.quiet());
      return;
    }
    if (!state.main) state.heard(...this.recorded());
    if (j === 1) {
      state.fresh();
      const ch = state.world.models.school.apply(state.main);
      if (fresh || back || again) {
        school.set(ctx.world.both);
      }
      draw(ctx.world, ch);
      this.changes = ch;
      this.react(ctx, state.main, true);
      this.results(ctx, state.main, ch);
      const w = state.main.works[0];
      stage.veil(0.86, { side: 0 });
      lookAt(stage, w?.block || state.main.block || 'Б', w?.floors, { r: 118, sx: 0.235, sy: 0, ty: 10 });
      return;
    }
    const day = state.morning();
    draw(
      ctx.world,
      day.flatMap((x) => x.changes),
    );
    this.everyone(ctx, day);
    stage.shadowBox(200, 130, 30, 0);
    stage.veil(0.86, { side: 0 });
    stage.look(BOTH, { k: 1.1 });
    site.craneStop(true);
    const people = day.reduce((a, x) => a + (x.report.people || 0), 0);
    this.where.textContent = nb(
      `${plural(people, 'человек', 'человека', 'человек')} на двух площадках, и по каждой известно, что сделано`,
    );
    deck.count(this.people, people, { dur: 1200, fmt: (v) => nf(Math.round(v)) });
  },
  leave({ world: { school, site } }) {
    this.quiet();
    school.frame(null);
    site.crewTo(0);
    site.craneStop(false);
    site.order(0);
  },

  /** Всё как до первого слова. */
  clear(ctx) {
    const {
      world: { school, site, both },
      state,
      pins,
    } = ctx;
    this.quiet();
    state.fresh();
    school.set(both);
    school.frame(null);
    site.crewTo(0);
    site.craneStop(false);
    site.order(0);
    pins.keep();
    this.words.replaceChildren();
    this.fail.textContent = '';
    this.which.classList.remove('ask');
    this.miss = null;
    this.seen = {};
    this.el?.classList.remove('hearing');
    this.base = new SiteModel(ctx.world.models.school.spec);
  },
  /** Пока слова идут по тёмной полосе, низ экрана тоже тёмный. */
  dim(on) {
    document.documentElement.dataset.tone = on ? 'dark' : 'light';
  },
  quiet() {
    this.dim(false);
    this.ear?.cancel?.();
    this.ear = null;
    this.on = false;
    this.mic?.classList.remove('on');
    this.el?.classList.remove('hearing');
  },
  recorded() {
    const x = playTape.last(this.lang || 'ru');
    return [x.text, x.report];
  },

  async toggle(ctx) {
    if (this.on) {
      this.ear?.stop?.();
      return;
    }
    this.clear(ctx);
    try {
      this.on = 'mic';
      this.ear = await listen(
        (t, r, f, x) => this.heard(ctx, t, r, f, x),
        (v) => this.mic.style.setProperty('--level', v.toFixed(2)),
      );
      if (!this.on) {
        this.ear.cancel();
        return;
      }
      this.mic.classList.add('on'); // красный кружок значит «уже слышу»
      this.start(ctx, 'живая речь, разбор на ноутбуке');
    } catch (e) {
      this.quiet();
      this.fail.textContent = nb(
        api.voice
          ? `Микрофон не открылся: ${e.message}`
          : 'Живой голос работает, когда показ запущен файлом start.bat. Сейчас можно включить запись.',
      );
    }
  },
  tape(ctx, lang) {
    this.clear(ctx);
    this.on = 'tape';
    this.lang = lang;
    this.ear = playTape(lang, (t, r, f) => this.heard(ctx, t, r, f), { silent: ctx.test });
    this.start(ctx, 'запись, слова в темпе распознавания');
  },
  start(ctx, note) {
    this.el.classList.add('hearing');
    this.dim(true);
    ctx.deck.say(note, true);
    const { stage } = ctx.world;
    stage.veil(0.9, { side: 2, dark: true });
    stage.look({ az: 0.6, pol: 1.34, r: 128, tx: 8, ty: 9, tz: 4, sx: 0, sy: 0.12 });
  },

  heard(ctx, text, report, final, { note = '', doubt = false } = {}) {
    if (!text && !final) return;
    this.write(text, report);
    if (report) this.react(ctx, report, final);
    if (!final) return;
    this.on = false;
    this.ear = null;
    this.mic.classList.remove('on');
    if (!report || !(report.works.length || report.stops.length || report.needs.length || report.people)) {
      this.dim(false);
      this.el.classList.remove('hearing');
      this.fail.textContent = nb(
        text
          ? `Услышал: «${text}». Назовите блок, работу и объём.`
          : 'Ничего не услышал. Нажмите ещё раз и скажите ближе к микрофону.',
      );
      ctx.world.stage.veil(0.86, { side: 0 });
      ctx.deck.say('');
      return;
    }
    if (doubt || report.works.some((w) => !w.block && w.kind !== 'roof' && w.kind !== 'earth')) {
      this.ask(ctx, text, report);
      return;
    }
    this.accept(ctx, text, report, note);
  },
  /** Букву блока не расслышали: показываем все три и спрашиваем, а не угадываем. */
  ask(ctx, text, report) {
    const {
      world: { stage, school },
      pins,
      deck,
    } = ctx;
    this.miss = [text, report];
    this.which.classList.add('ask');
    school.frame(null);
    pins.keep();
    deck.say('букву блока не расслышала');
    stage.look({ az: 0.6, pol: 1.34, r: 128, tx: 8, ty: 9, tz: 4, sx: 0, sy: 0.12 });
    for (const b of 'АБВ') pins.set(`ask${b}`, { at: school.topOf(b, 0), title: `Блок ${b}`, up: 4 });
  },
  place(ctx, b) {
    if (!this.miss) return;
    const [text, report] = this.miss;
    this.miss = null;
    this.which.classList.remove('ask');
    ctx.pins.keep();
    const full = {
      ...report,
      block: report.block || b,
      works: report.works.map((w) => ({ ...w, block: w.block || b })),
    };
    this.react(ctx, full, true);
    this.accept(ctx, `блок ${b.toLowerCase()} ${text}`, full);
  },
  accept(ctx, text, report, note) {
    ctx.state.heard(text, report, note);
    ctx.deck.after(1500, () => ctx.deck.go(ctx.deck.at('voice', 1)));
  },

  /** Слова крупно; цветом отмечено, что программа из них взяла. */
  write(text, report) {
    const list = text.split(/\s+/).filter(Boolean);
    const cls = [];
    for (const [a, b, k] of report?.marks || [])
      for (let i = a; i < b; i += 1) cls[i] = `${CLASS[k] || ''}${i > a ? ' join' : ''}`;
    const old = this.words.children;
    list.forEach((w, i) => {
      const c = `w ${cls[i] || ''}`.trim();
      if (old[i]) {
        if (old[i].textContent !== `${w} `) old[i].textContent = `${w} `;
        if (old[i].className !== c) old[i].className = c;
      } else this.words.append(h('span', { class: c }, `${w} `));
    });
    while (this.words.children.length > list.length) this.words.lastChild.remove();
  },

  /** Здание отвечает на то, что уже понятно, не дожидаясь конца фразы. */
  react(ctx, r, final) {
    const {
      world: { stage, school, site },
      pins,
      deck,
    } = ctx;
    const s = this.seen || (this.seen = {});
    const steady = (k, v) => {
      const j = JSON.stringify(v);
      const ok = final || s[k] === j;
      s[k] = j;
      return ok;
    };
    const live = deck.now.j === 0;
    const block = r.works[0]?.block || r.block;
    const floors = r.works[0]?.floors?.length ? r.works[0].floors : r.floors;
    if (block && steady('place', [block, floors])) {
      school.frame(block, floors, '#ffab00');
      if (live && s.look !== `${block}${floors}`) {
        s.look = `${block}${floors}`;
        lookAt(stage, block, floors);
      }
      if (!r.works.length && live)
        pins.set('work', { at: school.at(block, floors, 0), title: placeText(block, floors), up: 7 });
    }
    if (r.works.length && steady('works', r.works)) {
      if (live) {
        const m = this.base.clone();
        const ch = m.apply(r);
        draw(ctx.world, ch);
        this.changes = ch;
      }
      const w = r.works[0];
      const c = (this.changes || []).filter((x) => x.kind === w.kind);
      const done = c.length && c.every((x) => x.after >= x.plan);
      if (w.block || block)
        pins.set('work', {
          at: school.at(w.block || block, w.floors, 0),
          title: w.qty ? `${w.title}: ${nf(w.qty)} ${w.unit}` : w.title,
          note: done ? `${floorText(w.floors)} закрыт` : placeText(w.block, w.floors),
          up: 7,
          tone: done ? 'ok' : 'go',
        });
    }
    if (r.people && steady('people', r.people)) {
      const b = block || 'Б';
      const f = floors?.[0] || 1;
      site.crewTo(Math.min(24, r.people), b, f);
      const at = school.at(b, [f]);
      pins.set('people', {
        at: [at[0], at[1], at[2] + BLOCKS[b].d / 2],
        title: `${r.people} ${plural(r.people, 'человек', 'человека', 'человек')}`,
        note: 'в табель',
        up: 3.4,
        tone: 'go',
      });
    }
    const crane = r.stops.find((x) => x.who === 'Кран');
    if (crane && steady('crane', crane)) {
      site.craneStop(true);
      pins.set('crane', {
        at: live ? site.cranePoint() : [7, 24, 13],
        title: crane.hours ? `Кран стоял ${nf(crane.hours, crane.hours % 1 ? 1 : 0)} ч` : 'Кран стоял',
        note: crane.why ? `причина: ${crane.why}` : '',
        up: 2.4,
        tone: 'stop',
      });
    }
    const need = r.needs[0];
    if (need && steady('need', need)) {
      if (need.unit === 'поддон') site.order(need.qty);
      pins.set('need', {
        at: site.orderPoint(),
        title: need.qty ? many(need.qty, need.unit) : need.name,
        note: need.qty ? `${need.name.toLowerCase()}, ${need.when || 'срок не назван'}` : need.when || '',
        up: 3,
        tone: 'go',
      });
    }
  },

  /** Что вышло из одной фразы. */
  results(ctx, r, changes) {
    const w = r.works[0];
    const c = changes.filter((x) => x.kind === w?.kind);
    const after = c.reduce((a, x) => a + x.after, 0);
    const plan = c.reduce((a, x) => a + x.plan, 0);
    const rows = [
      w && [
        'Отчёт за день',
        `${placeText(w.block || r.block, w.floors)}: ${w.qty ? `${nf(w.qty)} ${w.unit} ${BY[w.kind] || ''}` : w.title.toLowerCase()}`,
        [plan ? (after >= plan ? 'этаж закрыт' : `сделано ${nf(after)} из ${nf(plan)}`) : '', ctx.state.note]
          .filter(Boolean)
          .join('; '),
      ],
      r.people && ['Табель', `${r.people} ${plural(r.people, 'человек', 'человека', 'человек')}`, ''],
      ...r.stops
        .slice(0, 1)
        .map((s) => [
          'Простой',
          `${s.who}${s.hours ? `, ${nf(s.hours, s.hours % 1 ? 1 : 0)} ч` : ''}`,
          s.why ? `причина: ${s.why}` : 'причину уточнить',
        ]),
      ...r.needs
        .slice(0, 1)
        .map((n) => [
          'Заявка снабжению',
          `${n.name}${n.qty ? `, ${many(n.qty, n.unit)}` : ''}`,
          n.when || 'срок уточнить',
        ]),
    ].filter(Boolean);
    const word =
      ['', 'одна запись', 'две записи', 'три записи', 'четыре записи'][rows.length] || `${rows.length} записей`;
    this.title.replaceChildren(...lines('Одна фраза,', word));
    this.list.replaceChildren(
      ...rows.map(([a, b, n], i) =>
        h('li', { style: { '--i': i } }, ico('ok'), h('span', null, a), h('b', null, nb(b)), n && h('em', null, nb(n))),
      ),
    );
  },

  everyone(ctx, day) {
    const {
      world: { school },
      pins,
    } = ctx;
    pins.keep();
    // высота ножки и сдвиг карточки влево: шесть подписей не закрывают друг друга
    const PLACE = [
      [5, 0],
      [7, 6],
      [10.5, 7],
      [4, 0],
      [1.2, 0],
      [0.6, 0],
    ];
    day.forEach((x, i) => {
      const w = x.report.works[0];
      const b = w?.block || x.report.block || (x.object === 'tower' ? 'башня' : 'Б');
      const stop = x.report.stops[0];
      const at = x.object === 'tower' ? school.at(b, w?.floors, -1) : school.topOf(b, 0);
      const title = w
        ? `${w.title}${w.qty ? `, ${nf(w.qty)} ${w.unit}` : ''}`
        : x.report.people
          ? `${x.report.people} ${plural(x.report.people, 'человек', 'человека', 'человек')}`
          : 'Отчёт принят';
      const why = stop && (stop.why || 'причину уточняем');
      pins.set(`r${i}`, {
        at,
        title: x.object === 'tower' ? `${floorText(w?.floors)}: ${title.toLowerCase()}` : title,
        note: stop
          ? `${stop.who.toLowerCase()} ${stop.hours ? `${nf(stop.hours)} ч` : 'стоит'}: ${why}`
          : x.object === 'tower'
            ? 'бизнес-центр'
            : placeText(w?.block, w?.floors),
        up: PLACE[i]?.[0] ?? 5,
        side: PLACE[i]?.[1] ?? 0,
        tone: stop ? 'stop' : 'ok',
        delay: 250 + i * 260,
      });
    });
  },

  /** Услышала не ту букву блока: стрелки вверх и вниз меняют её, отчёт пересчитывается. */
  other(ctx, step) {
    const { text, main } = ctx.state;
    const now = main.works[0].block || main.block;
    const b = 'АБВ'[('АБВ'.indexOf(now) + step + 3) % 3];
    const l = b.toLowerCase();
    const said = text
      .replace(/(блок\p{L}*\s+)[абв](?!\p{L})/u, `$1${l}`)
      .replace(/(^|\s)[абв](\s+бло[гк])/u, `$1${l}$2`);
    ctx.state.heard(said === text ? `блок ${l} ${text}` : said, {
      ...main,
      block: b,
      works: main.works.map((w) => ({ ...w, block: b })),
    });
    ctx.deck.go(ctx.deck.at('voice', 1), { again: true });
  },

  key(k, j, ctx, e) {
    if (j === 1 && ['ArrowUp', 'ArrowDown'].includes(k) && ctx.state.main?.works.length) {
      this.other(ctx, k === 'ArrowDown' ? 1 : -1);
      return true;
    }
    if (j !== 0) return false;
    if (this.miss) {
      const b =
        { KeyF: 'А', Comma: 'Б', KeyD: 'В', Digit1: 'А', Digit2: 'Б', Digit3: 'В' }[e?.code] ||
        (['ArrowRight', 'Enter', ' '].includes(k) ? 'Б' : null);
      if (b) {
        this.place(ctx, b);
        return true;
      }
    }
    if (e?.code === 'KeyM' || k === ' ') {
      this.toggle(ctx);
      return true;
    }
    if (k === 'ArrowRight' || k === 'Enter') {
      if (this.on === 'mic') {
        this.ear?.stop?.();
        return true;
      }
      if (this.on === 'tape') {
        this.finish(ctx);
        return true;
      }
      if (!ctx.state.main) {
        this.tape(ctx, 'ru');
        return true;
      }
    }
    return false;
  },
  /** «Дальше» посреди записи: сразу показываем конец фразы. */
  finish(ctx) {
    const [t, r] = this.recorded();
    this.quiet();
    this.dim(true);
    this.el.classList.add('hearing');
    this.heard(ctx, t, r, true);
  },
};
