// 07:50. Рассвет над стройкой, имя и главная цифра дня.
import { h, lines, mln, nb } from '../dom.js';

export default {
  id: 'start',
  name: 'Утро',
  short: 'Утро',
  beats: [{ time: '07:50' }, { time: '07:58' }],
  mount(ctx) {
    this.due = h('b');
    this.hold = h('b');
    const n = ctx.state.day.docs.length;
    return h(
      'section',
      null,
      h(
        'div.col',
        null,
        h(
          'div.beat',
          { 'data-on': '0' },
          h('h1', null, lines('Один день', 'стройки', 'школы')),
          h('p.who', null, h('b', null, 'Каирханов Абылайхан'), h('span', null, 'Python, AI и автоматизация')),
        ),
        h(
          'div.beat',
          { 'data-on': '1' },
          h('div.sum', null, this.due, h('span', null, nb(`млн ₸ попросят сегодня ${n} актов, счетов и накладных`))),
          h('div.sum.stop', null, this.hold, h('span', null, nb('млн ₸ из них платить рано'))),
          h('p.lead', null, nb('Программа найдёт их за две минуты. Начнём с утра на площадке.')),
        ),
      ),
    );
  },
  enter(j, { deck, world: { stage, school }, state, pins, papers }, { fresh, back, old }) {
    pins.keep();
    papers.hide();
    if (fresh) {
      state.fresh();
      if (!old) {
        stage.setHour('night', 0);
        stage.setHour('dawn', 6.5);
      } else stage.setHour('dawn', back ? 1.6 : 2.6);
      school.frame(null);
      stage.shadowBox(130, 95);
    }
    stage.veil(0.86, { side: 0 });
    if (j === 0)
      stage.look({ az: 0.52, pol: 1.405, r: 186, tx: 0, ty: 17, tz: 0, sx: 0.185 }, { k: 0.8, instant: !old });
    else {
      stage.look({ az: 0.34, pol: 1.37, r: 150, tx: 2, ty: 13, tz: 2, sx: 0.2 }, { k: 0.8 });
      const s = state.day.sum;
      deck.count(this.due, s.due, { dur: 1100, fmt: (v) => mln(v) });
      this.hold.textContent = mln(0);
      deck.after(700, () => deck.count(this.hold, s.hold, { dur: 1100, fmt: (v) => mln(v) }));
    }
  },
};
