// Финал: школа достроена, вопрос залу.
import { h, lines } from '../dom.js';
import { qr } from '../data/qr.js';

export default {
  id: 'end',
  name: 'С чего начнём',
  short: 'Финал',
  beats: [{}],
  mount() {
    const svg = `<svg viewBox="0 0 ${qr.n} ${qr.n}" shape-rendering="crispEdges" aria-label="Адрес сайта"><path d="${qr.d}"/></svg>`;
    return h(
      'section',
      null,
      h(
        'div.col',
        { 'data-on': '0' },
        h(
          'div.beat.is.end',
          null,
          h('h1', null, lines('С какого', 'объекта', 'начнём?')),
          h(
            'div.card-me',
            null,
            h('div.qr', { html: svg }),
            h(
              'div',
              null,
              h('b', null, 'Каирханов Абылайхан'),
              h('span', null, 'kairkhanovabylai@gmail.com'),
              h('span', null, 'abylaikhan-ai.vercel.app'),
              h('span', null, 'github.com/kairsky'),
            ),
          ),
        ),
      ),
    );
  },
  enter(j, ctx, { back }) {
    const { world, pins, papers } = ctx;
    pins.keep();
    papers.hide();
    world.dirty = true;
    const { stage, school, site } = world;
    stage.setHour('gold', back ? 1 : 3);
    stage.shadowBox(130, 95);
    stage.veil(0.84, { side: 0 });
    stage.look({ az: 0.3, pol: 1.38, r: 158, tx: 0, ty: 12, tz: 8, sx: 0.185 }, { k: 0.8 });
    school.finish();
    site.finish();
  },
};
