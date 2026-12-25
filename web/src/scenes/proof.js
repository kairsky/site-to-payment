// Экзамен: 120 документов, которых программа раньше не видела.
import { h, lines, nb, nf } from '../dom.js';
import bench from '../data/bench.json';
import { exam } from '../data/pics.js';

const TYPE = { act: 'Акт', invoice: 'Счёт', waybill: 'Накладная' };
const FORM = { photo: 'фото с телефона', pdf: 'PDF', scan: 'скан', excel: 'Excel' };
const BAD = {
  volume: 'объём больше сделанного',
  price: 'цена выше договора',
  iban: 'чужой счёт для оплаты',
  duplicate: 'выставлен второй раз',
  delivered: 'привезли меньше, чем в счёте',
  advance: 'не зачли аванс',
  math: 'ошибка в сумме',
  unsure: 'на фото блик',
};
const count = (f) => bench.cases.filter(f).length;

export default {
  id: 'proof',
  name: 'Проверка на 120 документах',
  short: 'Проверка',
  sheet: true,
  beats: [{}, {}],

  mount() {
    const { cols, rows } = bench.atlas;
    this.cells = bench.cases.map((c, i) =>
      h('i.cell', {
        'data-m': c.m,
        'data-i': i,
        style: {
          '--i': i,
          '--d': (i % cols) * 3 + Math.floor(i / cols),
          'background-position': `${((i % cols) / (cols - 1)) * 100}% ${(Math.floor(i / cols) / (rows - 1)) * 100}%`,
        },
      }),
    );
    this.grid = h(
      'div.exam',
      {
        style: { '--pic': `url(${exam})` },
        onpointerover: (e) => this.tell(e.target.dataset?.i),
        onpointerleave: () => this.tell(),
      },
      this.cells,
    );
    this.cap = h('p.exam-cap');
    this.hit = h('b');
    this.kinds = nb(
      `${count((c) => c.f === 'photo')} фото с телефона, ${count((c) => c.f === 'scan')} сканов, ${count((c) => c.f === 'pdf')} PDF и ${count((c) => c.f === 'excel')} Excel`,
    );
    const row = (tone, n, t) => h('li', null, h(`i.key.${tone}`), h('b', null, n), h('span', null, nb(t)));
    return h(
      'section',
      null,
      h(
        'div.col.exam-col',
        null,
        h(
          'div.beat',
          { 'data-on': '0' },
          h('h2', null, lines('120 документов.', 'Программа видит', 'их впервые')),
          h('p.lead', null, nb(`Акты, счета и накладные. В ${bench.planted} из них я спрятал ошибку на деньги.`)),
        ),
        h(
          'div.beat',
          { 'data-on': '1' },
          h('div.sum.stop', null, this.hit, h('span', null, nb('спрятанных ошибок программа нашла'))),
          h(
            'ol.keys',
            null,
            row('ok', bench.clean_ok, 'прошли сами, без человека'),
            row('ask', bench.asked, 'отдала человеку: не была уверена'),
            row('miss', bench.false, 'остановила зря'),
          ),
          h(
            'ol.keys.plain',
            null,
            row('none', `${nf((bench.fields_ok / bench.fields) * 100, 1)} %`, 'полей прочитано верно'),
            row('none', `${nf(bench.sec, 1)} с`, 'на документ на моём компьютере'),
          ),
        ),
      ),
      this.grid,
      this.cap,
    );
  },
  tell(i) {
    const c = bench.cases[i];
    this.cap.textContent = !c
      ? this.kinds
      : nb(
          [
            `${TYPE[c.t]}, ${FORM[c.f]}`,
            this.beat === 0
              ? ''
              : c.m === 'caught'
                ? `${BAD[c.bad]}, остановлен`
                : c.m === 'asked'
                  ? 'передан человеку'
                  : c.m === 'false'
                    ? 'остановлен зря'
                    : c.bad === 'unsure'
                      ? 'блик, но цифры прочитаны верно'
                      : 'всё сошлось',
          ]
            .filter(Boolean)
            .join(': '),
        );
  },
  enter(j, { deck, test }, { fresh, back }) {
    this.beat = j;
    this.tell();
    this.grid.classList.toggle('in', true);
    if (fresh && !back && !test) {
      this.grid.classList.remove('in');
      void this.grid.offsetHeight;
      deck.after(350, () => this.grid.classList.add('in'));
    }
    this.grid.classList.toggle('done', j === 1);
    if (j === 1) deck.count(this.hit, bench.caught, { dur: 1700, fmt: (v) => `${Math.round(v)} из ${bench.planted}` });
  },
};
