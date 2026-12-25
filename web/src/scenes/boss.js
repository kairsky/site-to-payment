// 19:00. Директор видит обе стройки и спрашивает голосом. Камера летит туда, где ответ.
import { btn, h, ico, lines, mln, nb, nf, plural } from '../dom.js';
import { api, ask, listen } from '../api.js';
import { BLOCKS } from '../stage/school.js';
import { BOTH } from './voice.js';

const CHIPS = [0, 3, 10, 8]; // какие из подготовленных вопросов видны на экране

export default {
  id: 'boss',
  name: 'Вечер директора',
  short: 'Вечер',
  tone: 'dark',
  beats: [{ time: '19:00' }, { time: '19:01' }],

  mount(ctx) {
    const { day } = ctx.state;
    this.nums = { people: h('b'), pay: h('b'), hold: h('b'), late: h('b') };
    this.input = h('textarea.q', {
      rows: 1,
      placeholder: 'Спросите о стройке',
      'aria-label': 'Вопрос о стройке',
      spellcheck: 'false',
      autocomplete: 'off',
      onkeydown: (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          this.input.blur();
          this.run(ctx, this.input.value);
        }
      },
      oninput: () => this.grow(),
    });
    this.mic = btn(ico('mic'), () => this.toggle(ctx), 'mic.round', { 'aria-label': 'Спросить голосом' });
    this.chips = h(
      'div.chips',
      null,
      CHIPS.map((i) =>
        h(
          'button',
          {
            type: 'button',
            onclick: (e) => {
              e.currentTarget.blur();
              this.type(ctx, day.answers[i].q);
            },
          },
          day.answers[i].q,
        ),
      ),
    );
    this.big = h('b.big');
    this.text = h('p.ans-text');
    this.rows = h('ol.ans-rows');
    this.src = h('p.src');
    this.box = h('div.answer', null, this.big, this.text, this.rows, this.src);
    this.names = {};
    const cell = (k, t) => h('div', null, this.nums[k], (this.names[k] = h('span', null, nb(t))));
    return h(
      'section',
      null,
      h(
        'div.col',
        { 'data-on': '0' },
        h(
          'div.beat.is',
          null,
          h('h2', null, lines('Весь день', 'на одном экране')),
          h(
            'div.grid',
            null,
            cell('people', ''),
            cell('late', ''),
            cell('pay', 'млн ₸ к оплате'),
            cell('hold', 'млн ₸ остановлено'),
          ),
        ),
      ),
      h(
        'div.col.ask-col',
        { 'data-on': '1' },
        (this.room = h('div.ask-in', null, h('div.ask-line', null, this.mic, this.input), this.chips, this.box)),
      ),
    );
  },

  enter(j, ctx, { fresh, back }) {
    const {
      world: { stage, school, site, both },
      state,
      pins,
      papers,
      deck,
    } = ctx;
    this.ctx = ctx;
    if (fresh) {
      const day = state.morning();
      this.said = day;
      school.set(both);
      papers.hide();
      stage.setHour('dusk', back ? 1.6 : 4);
      stage.shadowBox(200, 130, 30, 0);
      site.crewTo(0);
    }
    stage.veil(0.9, { side: 0, dark: true });
    pins.keep();
    school.frame(null);
    if (j === 0) {
      stage.look(BOTH, { k: 1.0 });
      const s = state.sums();
      const late = day0(state);
      const people = this.said.reduce((a, x) => a + (x.report.people || 0), 0);
      this.names.people.textContent = nb(`${plural(people, 'человек', 'человека', 'человек')} на двух площадках`);
      this.names.late.textContent = nb(`${plural(late, 'день', 'дня', 'дней')} отставания в школе`);
      deck.count(this.nums.people, people, { dur: 1400, fmt: (v) => nf(Math.round(v)) });
      deck.count(this.nums.late, late, { dur: 1400, fmt: (v) => nf(Math.round(v)) });
      deck.count(this.nums.pay, s.pay, { dur: 1400, fmt: (v) => mln(v) });
      deck.count(this.nums.hold, s.hold, { dur: 1400, fmt: (v) => mln(v) });
      pins.set('school', {
        at: school.topOf('В', 2),
        title: 'Школа на 900 мест',
        note: `кладка блока Б: минус ${late} ${plural(late, 'день', 'дня', 'дней')}`,
        up: 6,
        tone: 'stop',
        delay: 700,
      });
      pins.set('tower', {
        at: school.at('башня', [13]),
        title: 'Бизнес-центр',
        note: 'идёт по графику',
        up: 3,
        tone: 'ok',
        delay: 1000,
      });
      return;
    }
    stage.look(BOTH);
    this.put('');
    this.box.classList.remove('is');
    this.asked = false;
    this.before = null;
    deck.say(api.voice ? 'микрофон готов' : '');
    deck.onLeave(() => {
      this.ear?.cancel?.();
      this.ear = null;
      this.mic.classList.remove('on');
    });
    if (ctx.test) this.run(ctx, state.day.answers[0].q);
  },
  leave({ world: { school, site } }) {
    school.frame(null);
    site.craneStop(false);
    site.order(0);
  },

  /** Вопрос в строке. Длинный переносится на вторую строку, а не прячется за край. */
  put(q) {
    this.input.value = q ? q[0].toUpperCase() + q.slice(1) : '';
    this.grow();
  },
  grow() {
    const { style, value } = this.input;
    style.fontSize = value.length > 46 ? '2rem' : '';
    style.height = 'auto';
    style.height = `${this.input.scrollHeight}px`;
  },
  /** Лишние строки убираем, чтобы ответ не наехал на часы. */
  fit() {
    const tall = () => this.box.lastChild.getBoundingClientRect().bottom - this.mic.getBoundingClientRect().top;
    while (tall() > this.room.getBoundingClientRect().height && this.rows.children.length > 1)
      this.rows.lastChild.remove();
  },
  /** Вопрос печатается сам, если его выбрали из списка. */
  type(ctx, q) {
    this.asked = true;
    this.before = null; // вопрос из списка полный сам по себе
    let n = 0;
    const id = (this.typing = Symbol('q'));
    const run = () => {
      if (this.typing !== id) return;
      n += 1;
      this.put(q.slice(0, n));
      if (n < q.length) setTimeout(run, 26);
      else this.run(ctx, q);
    };
    run();
  },
  async toggle(ctx) {
    if (this.ear) {
      this.ear.stop?.();
      return;
    }
    if (this.opening) return;
    this.opening = true;
    this.asked = true;
    this.put('');
    this.box.classList.remove('is');
    try {
      let quiet = 0;
      let last = '';
      const live = (this.ear = await listen(
        (t, r, final) => {
          void r;
          if (t) this.put(t);
          if (t !== last) {
            last = t;
            clearTimeout(quiet);
            if (t) quiet = setTimeout(() => live?.stop?.(), 1500);
          }
          if (final) {
            clearTimeout(quiet);
            this.ear = null;
            this.mic.classList.remove('on');
            this.run(ctx, t && `${t}?`);
          }
        },
        (v) => this.mic.style.setProperty('--level', v.toFixed(2)),
        { ask: true },
      ));
      this.mic.classList.add('on');
      ctx.deck.say('живая речь, разбор на ноутбуке', true);
    } catch {
      this.ear = null;
      this.mic.classList.remove('on');
      ctx.deck.say('голос: запустите start.bat');
    } finally {
      this.opening = false;
    }
  },
  async run(ctx, q) {
    if (!q.trim()) return;
    this.asked = true;
    this.put(q);
    const a = await ask(q, ctx.state.text, this.before);
    if (a && a.intent !== 'help' && a.intent !== 'none') this.before = a.asked || q; // «а на башне?» дополняет прошлый вопрос
    this.show(ctx, a);
  },
  show(ctx, a) {
    const {
      world: { stage, school, site },
      pins,
    } = ctx;
    pins.keep();
    school.frame(null);
    site.craneStop(false);
    site.order(0);
    this.box.classList.remove('is');
    void this.box.offsetHeight;
    this.box.classList.add('is');
    if (!a) {
      this.big.textContent = '';
      this.text.textContent = nb(
        'Не поняла вопрос и не буду угадывать. Спросите иначе: про деньги, сроки, людей, простои, материалы или документ по номеру.',
      );
      this.rows.replaceChildren();
      this.src.textContent = '';
      return;
    }
    this.big.textContent = a.big || '';
    this.text.textContent = nb(a.text);
    this.rows.replaceChildren(
      ...a.rows
        .slice(0, 4)
        .map((r, i) =>
          h(
            'li',
            { style: { '--i': i } },
            h('span', null, nb(r.title)),
            h('b', null, nb(r.value)),
            h('em', null, nb(r.note)),
          ),
        ),
    );
    this.src.textContent = a.source ? `Откуда: ${a.source}` : '';
    this.fit();
    this.fly(ctx, a.look, a);
    void stage;
  },
  /** Камера летит туда, о чём ответ. */
  fly(ctx, look, a) {
    const {
      world: { stage, school, site },
      pins,
    } = ctx;
    if (!look) {
      stage.look(BOTH);
      return;
    }
    if (look.crane) {
      site.craneStop(true);
      stage.look({ az: 0.95, pol: 1.45, r: 120, tx: 7, ty: 28, tz: 13, sx: 0.19 });
      pins.set('crane', { at: site.cranePoint(), title: 'Кран', note: a.rows[0]?.note || '', up: 1.5, tone: 'stop' });
      return;
    }
    if (look.gate) {
      const n = look.came ? 0 : Number.parseInt(a.rows.find((r) => /поддон/.test(r.value))?.value || 0, 10);
      site.order(n);
      stage.look({ az: 0.5, pol: 1.3, r: 92, tx: 24, ty: 6, tz: 46, sx: 0.19 });
      pins.set('gate', {
        at: site.orderPoint(),
        title: look.came ? a.big : 'Ждём на завтра',
        note: look.came
          ? a.intent === 'concrete'
            ? 'бетона не хватает в отчётах'
            : 'привезли сегодня'
          : a.rows[0]?.title || '',
        up: 4,
        tone: a.intent === 'concrete' ? 'stop' : 'go',
      });
      return;
    }
    if (look.object === 'tower') {
      stage.look({ az: 0.5, pol: 1.4, r: 172, tx: 122, ty: 26, tz: -40, sx: 0.17 });
      school.frame('башня', null, '#ffb000');
      return;
    }
    if (look.object === 'school' && !look.block) {
      stage.look({ az: 0.6, pol: 1.36, r: 140, tx: 8, ty: 10, tz: 4, sx: 0.2 });
      return;
    }
    if (look.block) {
      const b = BLOCKS[look.block];
      const late = a.intent === 'late' || a.intent === 'hold';
      const f = look.floors?.length ? look.floors : null;
      school.frame(look.block, f, late ? '#ff3a20' : '#ffb000');
      stage.look({
        az: 0.7,
        pol: 1.36,
        r: Math.max(b.w, b.d) * 1.75 + 14,
        tx: b.x * 0.75,
        ty: 8,
        tz: b.z + 3,
        sx: 0.2,
      });
      const top = f ? Math.max(...f) : b.n;
      pins.set('place', {
        at: school.at(look.block, [top]).map((v, i) => (i === 1 ? v + 2 : v)),
        title: a.big || '',
        note: `${look.block.length > 1 ? look.block : `блок ${look.block}`}${f && look.block.length < 2 ? `, ${f.length > 1 ? `этажи ${f[0]}–${f[f.length - 1]}` : `${f[0]} этаж`}` : ''}`,
        up: 5,
        tone: late ? 'stop' : 'go',
      });
    }
  },
  key(k, j, ctx, e) {
    if (j !== 1) return false;
    if (e?.code === 'KeyM' || k === ' ') {
      this.toggle(ctx);
      return true;
    }
    if ((k === 'ArrowRight' || k === 'Enter') && !this.asked) {
      this.type(ctx, ctx.state.day.answers[0].q);
      return true;
    }
    if (k === 'ArrowDown' || k === 'ArrowUp') {
      this.c = ((this.c ?? 0) + (k === 'ArrowDown' ? 1 : -1) + CHIPS.length) % CHIPS.length;
      this.type(ctx, ctx.state.day.answers[CHIPS[this.c]].q);
      return true;
    }
    return false;
  },
};
/** Самое большое отставание школы в днях, по графику и подтверждённым объёмам. */
function day0(state) {
  return state.world.models.school.late(state.day.today)[0]?.days || 0;
}
