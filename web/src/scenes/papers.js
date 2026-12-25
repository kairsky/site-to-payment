// 13:00. Документы дня прилетают на стройку, и каждый сверяется с договором, накладными и площадкой.
import * as THREE from 'three';
import { btn, h, ico, lines, mln, nb, nf, plural } from '../dom.js';
import { check, money, num } from '../model.js';
import { letter } from '../state.js';
import { PAGE } from '../data/pics.js';
import { lookAt } from './voice.js';

const STAR = 38; // акт № 17: три этажа в бумаге, два на площадке
const OTHERS = [37, 45, 30, 35, 42, 33, 23];
const KIND = { act: 'Акт', invoice: 'Счёт', waybill: 'Накладная' };
// где на стройке то, о чём говорит документ, и откуда на это смотреть
const PLACE = {
  38: { at: [27, 12, 30] },
  37: { at: [47, 1.4, 26], cam: { az: 0.75, pol: 1.3, r: 58, tx: 45, ty: 5, tz: 26 } },
  45: { at: [-27, 12.4, 6], cam: { az: -0.35, pol: 1.16, r: 104, tx: -27, ty: 11, tz: 4 } },
  30: { at: [45.6, 2, 47.6], cam: { az: 0.55, pol: 1.3, r: 62, tx: 45, ty: 5, tz: 46 } },
  35: { at: [-18, 3, 22], cam: { az: 0.55, pol: 1.36, r: 72, tx: -20, ty: 5, tz: 18 } },
  42: { at: [15, 4.4, 34], cam: { az: 0.28, pol: 1.32, r: 66, tx: 13, ty: 6, tz: 32 } },
  33: { at: [-18, 9.4, 10], cam: { az: 0.62, pol: 1.36, r: 74, tx: -20, ty: 8, tz: 10 } },
  23: { at: [-66, 4, 51], cam: { az: 0.3, pol: 1.3, r: 62, tx: -66, ty: 5, tz: 48 } },
};
const V = (a) => new THREE.Vector3(...a);
const who = (d) => d.supplier.replace('ТОО ', '').replace(/[«»]/g, '');

/** Лист документа с отметками на том, что не сошлось. */
const page = (x) =>
  h(
    'figure.doc',
    null,
    h(
      'div.page',
      null,
      h('img', { src: PAGE[x.id], alt: `${KIND[x.doc.type]} № ${x.doc.number}`, draggable: 'false' }),
      ...x.marks.map(([l, t, w, q], i) =>
        h('i.mark', {
          style: { left: `${l * 100}%`, top: `${t * 100}%`, width: `${w * 100}%`, height: `${q * 100}%`, '--i': i },
        }),
      ),
    ),
  );

export default {
  id: 'papers',
  name: 'Документы',
  short: 'Документы',
  beats: [{ time: '13:00' }, { time: '13:02' }, { time: '13:02' }, { time: '13:03' }, { time: '13:05' }],

  mount(ctx) {
    const { day } = ctx.state;
    this.due = h('b');
    this.pay = h('b');
    this.hold = h('b');
    this.left = h('span');
    const star = day.docs.find((x) => x.id === STAR);
    this.star = star;
    this.q = h('b');
    this.verdict = h('div.verdict');
    this.others = h('ol.rows');
    this.slot = h('div.doc-slot');
    this.letter = h('pre.letter-text');
    this.sent = h('p.sent');
    this.acts = h(
      'div.row',
      null,
      btn('Отправить', () => this.send(ctx, true)),
      btn('Не отправлять', () => this.send(ctx, false), 'ghost'),
    );
    return h(
      'section',
      null,
      h(
        'div.col',
        { 'data-on': '0' },
        h(
          'div.beat.is',
          null,
          h('h2', null, lines(`${day.docs.length} документов`, 'за одно утро')),
          h('div.sum', null, this.due, h('span', null, nb('млн ₸ просят подрядчики и поставщики'))),
          h(
            'p.lead',
            null,
            nb('Акты, счета и накладные. PDF, Excel и фото с телефона: всё читает модель на этом компьютере.'),
          ),
        ),
      ),
      h(
        'div.col',
        { 'data-on': '1' },
        h(
          'div.beat.is',
          null,
          h('h2', null, lines('Каждый сверен', 'с договором,', 'накладными', 'и площадкой')),
          h('div.sum.ok.small', null, this.pay, h('span', null, nb('млн ₸ можно платить'))),
          h('div.sum.stop.small', null, this.hold, h('span', null, this.left)),
        ),
      ),
      h(
        'div.star',
        { 'data-on': '2' },
        page(star),
        h(
          'div.star-text',
          null,
          h('h2', null, lines('В акте три этажа.', 'На площадке два.')),
          h(
            'div.pair',
            null,
            h(
              'div',
              null,
              h('span', null, 'в акте'),
              h(
                'div.step',
                null,
                btn(ico('minus'), () => this.edit(ctx, -31), 'sq', { 'aria-label': 'меньше' }),
                this.q,
                btn(ico('plus'), () => this.edit(ctx, 31), 'sq', { 'aria-label': 'больше' }),
              ),
            ),
            h('div', null, h('span', null, 'подтвердил прораб'), (this.real = h('b'))),
          ),
          this.verdict,
        ),
      ),
      h(
        'div.col.wide',
        { 'data-on': '3' },
        h('div.beat.is', null, h('h2', null, lines('Ещё семь', 'за то же утро')), this.others),
      ),
      h('div.doc-side', { 'data-on': '3' }, this.slot),
      h(
        'div.out',
        { 'data-on': '4' },
        h('div.letter', null, this.letter, this.acts, this.sent),
        h(
          'div.out-text',
          null,
          h('h2', null, lines('Письмо готово.', 'Решает человек.')),
          h(
            'div.files',
            null,
            h('div.file.xls', null, h('b', null, 'Реестр на оплату.xlsx'), (this.reg = h('span'))),
            h(
              'div.file.one',
              null,
              h('b', null, 'Платёжки для 1С'),
              h(
                'span',
                null,
                nb(
                  `${day.out.payments} ${plural(day.out.payments, 'поручение', 'поручения', 'поручений')}, загружаются обработкой «Клиент-банк»`,
                ),
              ),
              h('code', null, day.out.bank.slice(1, 9).join('\n')),
            ),
          ),
        ),
      ),
    );
  },

  enter(j, ctx, { fresh, back }) {
    const {
      world: { stage, school, both },
      state,
      pins,
      papers,
      deck,
    } = ctx;
    this.ctx = ctx;
    if (fresh) {
      state.morning();
      school.set(both);
      stage.setHour('noon', back ? 1.4 : 3.2);
      stage.shadowBox(130, 95);
      papers.hide();
    }
    this.v = state.verdicts();
    pins.keep();
    if (j !== 2) {
      school.ghost(null, [], false);
      school.frame(null);
    }
    [this.arrive, this.sort, this.floor3, this.rest, this.finish][j].call(this, ctx, { fresh, back, prev: ctx.was });
    ctx.was = j;
    void deck;
  },
  leave({ world: { school }, papers }) {
    school.ghost(null, [], false);
    school.frame(null);
    papers.hide();
  },

  /** Шаг 1. Листы слетаются со всех сторон и встают стеной. */
  arrive({ world: { stage }, state, papers, deck, test }) {
    stage.veil(0.86, { side: 0 });
    stage.look({ az: 0.3, pol: 1.4, r: 178, tx: 2, ty: 26, tz: 0, sx: 0.12 }, { k: 1.3 });
    const wall = papers.wall();
    wall.forEach((w, i) => {
      const a = i * 0.9 + 1;
      papers.color(i, 'none');
      papers.put(i, V([Math.cos(a) * (110 + (i % 5) * 12), 4 + (i % 7) * 7, Math.sin(a) * 110]), 0);
      papers.fly(i, w.p, w.s, { delay: 0.35 + i * 0.045, dur: 1.9, arc: 34, instant: test === 'still' });
    });
    this.due.textContent = mln(0);
    deck.after(500, () => deck.count(this.due, state.sums(this.v).due, { dur: 2600, fmt: (v) => mln(v) }));
  },

  /** Шаг 2. Каждый лист проверен: сошлось, в стопку; нет, на вид. */
  sort({ world: { stage }, state, papers, deck, test }, { prev }) {
    stage.veil(0.86, { side: 0 });
    stage.look({ az: 0.3, pol: 1.4, r: 178, tx: 2, ty: 26, tz: 0, sx: 0.12 }, { k: 1.3 });
    const { docs } = state.day;
    const at = papers.view();
    if (prev !== 0)
      papers.wall().forEach((w, i) => {
        papers.put(i, w.p, w.s);
        papers.color(i, 'none');
        papers.mesh.visible = true;
      });
    const bad = docs.filter((x, i) => this.v[i].status !== 'pay' && x.id !== STAR).map((x) => x.id);
    const order = [STAR, ...bad];
    const step = 0.075;
    let paid = 0;
    const marks = docs.map((x, i) => {
      const k = order.indexOf(x.id);
      const t = 0.5 + i * step;
      if (k < 0) {
        const n = paid;
        paid += 1;
        const far = 60 - n * 0.24;
        papers.fly(i, at(0.72 + (n % 3) * 0.006 - n * 0.0011, -0.62 + n * 0.0055, far), 0.12 * far, {
          delay: t + 0.22,
          dur: 0.85,
          arc: 10,
          instant: test === 'still',
        });
      } else
        papers.fly(i, at(-0.03 + (k % 4) * 0.285, 0.63 - Math.floor(k / 4) * 0.56, 58), 5.8, {
          delay: 0.5 + docs.length * step + 0.15 + k * 0.08,
          dur: 0.95,
          arc: 8,
          instant: test === 'still',
        });
      return { i, t, v: this.v[i], ok: k < 0 };
    });
    const end = state.sums(this.v);
    const n = docs.filter((x, i) => this.v[i].status !== 'pay').length;
    this.left.textContent = nb(`млн ₸ остановлено, вопросы к ${n} документам`);
    let next = 0;
    let pay = 0;
    let hold = 0;
    const show = () => {
      this.pay.textContent = mln(pay);
      this.hold.textContent = mln(hold);
    };
    show();
    const mark = (m) => {
      papers.color(m.i, m.ok ? 'ok' : m.v.status === 'ask' ? 'ask' : 'bad');
      papers.pulse(m.i);
      pay += m.v.pay;
      hold += m.v.hold;
      show();
    };
    if (test) {
      marks.forEach(mark);
      this.pay.textContent = mln(end.pay);
      this.hold.textContent = mln(end.hold);
      return;
    }
    deck.every((t) => {
      while (next < marks.length && marks[next].t <= t) {
        mark(marks[next]);
        next += 1;
      }
      return next < marks.length;
    });
  },

  /** Шаг 3. Акт № 17: бумага и здание рядом. */
  floor3({ world: { stage, school }, state, papers, pins, test }, { prev }) {
    stage.veil(0.92, { side: 0 });
    stage.look({ az: 0.74, pol: 1.385, r: 96, tx: 12, ty: 10.5, tz: 6, sx: 0.225, sy: 0.155 }, { k: 1.25 });
    const ids = state.day.docs.map((x) => x.id);
    if (prev !== 1) papers.hide();
    else
      ids.forEach((id, i) => {
        const p = PLACE[id];
        if (p && id !== STAR) papers.fly(i, V(p.at).add(V([0, 9, 0])), 0.01, { dur: 1.1 + i * 0.01, arc: 14 });
        else
          papers.fly(i, id === STAR ? papers.view()(-0.62, 0.15, 40) : V([150, 60, 90]), 0.01, {
            dur: id === STAR ? 0.7 : 1.2,
            arc: 12,
            delay: id === STAR ? 0 : (i % 9) * 0.03,
            instant: test === 'still',
          });
      });
    this.qty = this.star.doc.lines[0].qty;
    this.edit(this.ctx, 0);
    void pins;
    void school;
  },
  /** Зал меняет объём в акте: сверка идёт заново. */
  edit(ctx, add) {
    const {
      world: { school, models },
      pins,
    } = ctx;
    const x = this.star;
    const ln = x.doc.lines[0];
    this.qty = Math.max(0, Math.min(744, this.qty + add));
    const sum = Math.round(this.qty * ln.price * 100) / 100;
    const doc = {
      ...x.doc,
      lines: [{ ...ln, qty: this.qty, sum }],
      total: sum,
      vat: Math.round((sum * 1600) / 116) / 100,
    };
    const v = check({ ...x, doc }, models.school);
    const f = v.findings.find((q) => q.code === 'volume');
    const have = models.school.confirmed('Б', [1, 2, 3], 'masonry');
    this.q.textContent = `${nf(this.qty)} м³`;
    this.real.textContent = `${nf(have, have % 1 ? 1 : 0)} м³`;
    const empty = [1, 2, 3].filter(
      (n) => models.school.done('Б', n, 'masonry') < models.school.plan('Б', n, 'masonry'),
    );
    if (f) {
      school.ghost('Б', empty);
      school.frame('Б', empty, '#ff3a20');
      pins.set('gap', {
        at: school.at('Б', [empty[empty.length - 1]], 0).map((q, i) => (i === 1 ? q + 1.6 : i === 2 ? q + 14 : q)),
        title: 'Стен здесь нет',
        note: `${empty[empty.length - 1]} этаж, блок Б`,
        up: 6,
        tone: 'stop',
      });
    } else {
      school.ghost(null, [], false);
      school.frame('Б', [1, 2], '#17a05c');
      pins.keep();
    }
    this.verdict.className = `verdict ${f ? 'stop' : 'ok'}`;
    this.verdict.replaceChildren(
      h('b', null, f ? money(f.amount) : money(v.pay)),
      h('span', null, nb(f ? `остановлено: ${num(f.where.over)} м³ лишние` : 'к оплате: объём сошёлся')),
    );
  },

  /** Шаг 4. Остальные семь: у каждой бумаги своё место на стройке. */
  rest(ctx, { prev }) {
    const {
      world: { stage },
      state,
      papers,
      deck,
    } = ctx;
    stage.veil(0.94, { side: 0, reach: [0.34, 0.6] });
    state.day.docs.forEach((x, i) => {
      if (!OTHERS.includes(x.id)) papers.put(i, V([0, -20, 0]), 0);
    });
    papers.mesh.visible = true;
    this.k = 0;
    this.others.replaceChildren(
      ...OTHERS.map((id, k) => {
        const x = state.doc(id);
        const v = this.v[state.day.docs.indexOf(x)];
        const f = v.findings[0];
        return h(
          'li',
          {
            onclick: () => {
              this.hand = true;
              this.pick(ctx, k);
            },
          },
          h('span', null, nb(`${KIND[x.doc.type]} № ${x.doc.number}, ${who(x.doc)}`)),
          h('b', null, v.hold ? money(f.amount || v.hold) : 'спросить'),
          h(
            'em',
            null,
            h('i', null, f.title),
            h(
              'span',
              null,
              nb(
                f.code === 'unsure'
                  ? 'Блик закрыл цифры. Программа не угадывает: просит человека посмотреть.'
                  : `${f.doc_says}, ${f.truth_says}`,
              ),
            ),
          ),
        );
      }),
    );
    this.hand = false;
    this.pick(ctx, 0);
    if (ctx.test) return;
    let t0 = 0;
    deck.every((t) => {
      if (this.hand) return false;
      if (t - t0 > 4.2) {
        t0 = t;
        if (this.k + 1 >= OTHERS.length) return false;
        this.pick(ctx, this.k + 1);
      }
      return true;
    });
    void prev;
  },
  pick(ctx, k) {
    const {
      world: { stage },
      state,
      papers,
      pins,
    } = ctx;
    this.k = (k + OTHERS.length) % OTHERS.length;
    const id = OTHERS[this.k];
    const x = state.doc(id);
    [...this.others.children].forEach((li, i) => li.classList.toggle('now', i === this.k));
    this.slot.replaceChildren(page(x));
    const p = PLACE[id];
    stage.look({ ...p.cam, sx: 0.06 }, { k: 1.5 });
    state.day.docs.forEach((y, i) => {
      if (!OTHERS.includes(y.id)) return;
      const q = PLACE[y.id];
      const on = y.id === id;
      papers.color(i, y.id === 23 ? 'ask' : 'bad');
      papers.fly(i, V(q.at).add(V([0, on ? 6.4 : 5, 0])), on ? 6 : 3.4, {
        dur: 0.9,
        arc: 2,
        instant: papers.items[i].s < 0.02,
      });
    });
    pins.keep();
    void lookAt;
  },

  /** Шаг 5. Что уходит дальше. */
  finish(ctx) {
    const {
      world: { stage, school },
      state,
      papers,
      deck,
      test,
    } = ctx;
    stage.veil(0.95, { side: 0 });
    stage.look({ az: 0.42, pol: 1.36, r: 170, tx: 10, ty: 22, tz: 0, sx: 0.1 });
    school.frame(null);
    papers.hide();
    const s = state.sums(this.v);
    this.reg.textContent = nb(
      `${this.v.filter((v, i) => state.day.docs[i].doc.type !== 'waybill').length} документов, к оплате ${money(s.pay)}`,
    );
    const text = letter(this.star.doc, this.v[state.day.docs.indexOf(this.star)], money);
    this.acts.hidden = false;
    this.sent.textContent = '';
    if (test) {
      this.letter.textContent = text;
      return;
    }
    this.letter.textContent = '';
    deck.every((t) => {
      const n = Math.floor(t * 210);
      this.letter.textContent = text.slice(0, n);
      return n < text.length;
    });
  },
  send(ctx, yes) {
    this.acts.hidden = true;
    this.sent.textContent = nb(
      yes
        ? 'Отправлено подрядчику. Остальные шесть писем ждут вашего решения.'
        : 'Не отправлено. Письмо осталось в черновиках, оплата по акту стоит.',
    );
    if (!yes) return;
    const {
      papers,
      world: { stage },
    } = ctx;
    const at = papers.view();
    papers.items.forEach((o, i) => {
      papers.color(i, 'ok');
      papers.put(i, at(0.5, -0.5, 60), 0.1);
      papers.fly(i, at(0.4 + o.rnd * 1.2, 1.5 + o.rnd, 90 + o.rnd * 120), 5, { delay: i * 0.03, dur: 2.2, arc: 20 });
    });
    stage.look({ az: 0.42, pol: 1.4, r: 176, tx: 10, ty: 30, tz: 0, sx: 0.1 });
  },

  key(k, j, ctx) {
    if (j === 2 && (k === 'ArrowUp' || k === 'ArrowDown')) {
      this.edit(ctx, k === 'ArrowUp' ? 31 : -31);
      return true;
    }
    if (j === 3 && (k === 'ArrowUp' || k === 'ArrowDown')) {
      this.hand = true;
      this.pick(ctx, this.k + (k === 'ArrowDown' ? 1 : -1));
      return true;
    }
    return false;
  },
};
