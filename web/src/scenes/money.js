// Деньги: случай из новостей и расчёт на числах тех, кто сидит в зале.
import { h, lines, mln, nb, nf, plural } from '../dom.js';
import own from '../../personal/index.js';

const RATE = 3500; // час работы бухгалтера или инженера, ₸
const AFTER = 2; // минут на документ, когда остаётся только посмотреть спорное
const YEAR = (own.pay ?? 0) * 12; // год работы того, кто это сделает: с ним сравниваем выгоду, если он указан
const DIALS = [
  { id: 'sum', label: 'Акты и счета за месяц', min: 50, max: 1000, step: 10, value: 300, fmt: (v) => `${nf(v)} млн ₸` },
  { id: 'over', label: 'Лишнее в них', min: 0, max: 3, step: 0.1, value: 0.5, fmt: (v) => `${nf(v, 1)} %` },
  { id: 'docs', label: 'Документов за месяц', min: 50, max: 2000, step: 10, value: 400, fmt: (v) => nf(v) },
  { id: 'mins', label: 'Минут на сверку одного', min: 3, max: 30, step: 1, value: 12, fmt: (v) => nf(v) },
];

/** «18», а не «18,0». */
const short = (v) => mln(v).replace(/,0$/, '');

export default {
  id: 'money',
  name: 'Деньги',
  short: 'Деньги',
  sheet: true,
  beats: [{}, {}],

  mount() {
    this.v = Object.fromEntries(DIALS.map((d) => [d.id, d.value]));
    this.out = Object.fromEntries(DIALS.map((d) => [d.id, h('b')]));
    this.total = h('b.total');
    this.a = h('b');
    this.b = h('b');
    this.fa = h('span');
    this.fb = h('span');
    this.bar = h('i.gain');
    this.pay = h('i.cost');
    this.times = h('p.times');
    this.dials = DIALS.map((d) => {
      const el = h('input', {
        type: 'range',
        min: d.min,
        max: d.max,
        step: d.step,
        value: d.value,
        'aria-label': d.label,
        oninput: () => {
          this.v[d.id] = +el.value;
          this.calc();
        },
        onchange: () => el.blur(),
      });
      return h('label.dial', null, h('span', null, d.label), this.out[d.id], el);
    });
    return h(
      'section',
      null,
      h(
        'div.poster',
        { 'data-on': '0' },
        h('p.huge', null, h('b', null, '1,23'), h('span', null, lines('млрд', 'тенге'))),
        h(
          'div.poster-in',
          null,
          h('h2', null, lines('подрядчик получил за работы,', 'которых не было')),
          h(
            'div',
            null,
            h(
              'p',
              null,
              nb(
                'Школа на 980 мест в Костанае, деньги из бюджета. Аудиторы нашли это, когда сравнили акты с тем, что построено на самом деле.',
              ),
            ),
            h('p.from', null, lines('Комитет внутреннего государственного аудита,', '29 мая 2025 года')),
          ),
        ),
      ),
      h(
        'div.calc',
        { 'data-on': '1' },
        h(
          'div.calc-in',
          null,
          h('h2', null, lines('Посчитаем', 'на ваших числах')),
          ...this.dials,
          h(
            'p.calc-note',
            null,
            nb(
              `Человеку остаются ${AFTER} минуты на документ: посмотреть спорное. Час его работы считаю по ${nf(RATE)} ₸.`,
            ),
          ),
        ),
        h(
          'div.calc-out',
          null,
          this.total,
          h('p.calc-cap', null, nb('в год, если программа забирает эту сверку')),
          h(
            'ol.sums',
            null,
            h('li', null, this.a, h('span', null, h('strong', null, nb('не уйдёт за лишнее')), this.fa)),
            h('li', null, this.b, h('span', null, h('strong', null, nb('времени людей')), this.fb)),
          ),
          YEAR > 0 &&
            h(
              'div.bars',
              null,
              h('div', null, this.bar, h('span', null, 'выгода за год')),
              h(
                'div',
                null,
                this.pay,
                h('span', null, nb(`год моей работы: ${nf(own.pay)} ₸ × 12 = ${mln(YEAR)} млн ₸`)),
              ),
            ),
          YEAR > 0 && this.times,
        ),
      ),
    );
  },

  calc() {
    const { sum, over, docs, mins } = this.v;
    for (const d of DIALS) {
      this.out[d.id].textContent = d.fmt(this.v[d.id]);
    }
    this.dials.forEach((el, i) => {
      const d = DIALS[i];
      el.style.setProperty('--at', `${((this.v[d.id] - d.min) / (d.max - d.min)) * 100}%`);
    });
    const a = sum * 1e6 * (over / 100) * 12;
    const saved = Math.max(0, mins - AFTER);
    const b = (docs * saved * 12 * RATE) / 60;
    const all = a + b;
    this.total.textContent = nb(`${short(all)} млн ₸`);
    this.a.textContent = nb(`${short(a)} млн`);
    this.b.textContent = nb(`${short(b)} млн`);
    this.fa.textContent = nb(`${nf(sum)} млн × ${nf(over, 1)} % × 12 месяцев`);
    this.fb.textContent = nb(`${nf(docs)} документов × ${saved} мин × 12 месяцев × ${nf(RATE)} ₸ в час`);
    const top = Math.max(all, YEAR);
    this.bar.style.setProperty('--w', all / top);
    this.pay.style.setProperty('--w', YEAR / top);
    if (!YEAR) return;
    const k = all / YEAR;
    const x = k >= 10 ? Math.round(k) : Math.round(k * 10) / 10;
    this.times.textContent = nb(
      k >= 1.05
        ? `В ${nf(x, x % 1 ? 1 : 0)} ${x % 1 ? 'раза' : plural(x, 'раз', 'раза', 'раз')} больше, чем стоит моя работа.`
        : k >= 0.95
          ? 'Столько же, сколько стоит моя работа.'
          : 'На таких числах я себя не окуплю. Значит, начинать надо с другой задачи.',
    );
  },
  enter() {
    this.calc();
  },
};
