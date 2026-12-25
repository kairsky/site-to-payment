// Стройка и сверка в браузере: те же правила, что на сервере (s2p/site.py и s2p/checks.py). Совпадение проверяет test/parity.test.mjs.
export const UNIT = {
  masonry: 'м³',
  slab: 'м³',
  columns: 'м³',
  rebar: 'т',
  plaster: 'м²',
  screed: 'м²',
  roof: 'м²',
  waterproof: 'м²',
  windows: 'шт',
  facade: 'м²',
  formwork: 'м²',
  stairs: 'шт',
  earth: 'м³',
};
const WHOLE = new Set(['roof', 'earth']);
const key = (b, f, k) => `${b}|${f ?? ''}|${k}`;
const round = (v, d = 2) => Math.round((v + Number.EPSILON) * 10 ** d) / 10 ** d;

export class SiteModel {
  constructor(spec) {
    this.spec = spec;
    this.p = new Map();
    this.d = new Map();
    this.floors = {};
    for (const b of spec.blocks) {
      this.floors[b.id] = b.floors;
      for (const [k, q] of Object.entries(b.plan))
        for (let f = 1; f <= b.floors; f += 1) this.p.set(key(b.id, f, k), q);
      this.p.set(key(b.id, null, 'roof'), b.roof);
    }
    for (const [b, kinds] of Object.entries(spec.done || {}))
      for (const [k, v] of Object.entries(kinds))
        if (Array.isArray(v)) v.forEach((q, i) => this.d.set(key(b, i + 1, k), q));
        else this.d.set(key(b, null, k), v);
  }
  plan(b, f, k) {
    return this.p.get(key(b, f, k)) || 0;
  }
  done(b, f, k) {
    return this.d.get(key(b, f, k)) || 0;
  }
  keys(b, floors, k) {
    if (WHOLE.has(k)) return [null];
    return floors.length ? floors : Array.from({ length: this.floors[b] || 0 }, (_, i) => i + 1);
  }
  confirmed(b, floors, k) {
    return this.keys(b, floors, k).reduce((a, f) => a + this.done(b, f, k), 0);
  }
  planned(b, floors, k) {
    return this.keys(b, floors, k).reduce((a, f) => a + this.plan(b, f, k), 0);
  }
  /** Работы, срок которых прошёл, а объём не подтверждён. Сначала самые просроченные. */
  late(today) {
    return this.spec.schedule
      .map((s) => ({
        ...s,
        left: this.plan(s.block, s.floor, s.kind) - this.done(s.block, s.floor, s.kind),
        days: Math.round((Date.parse(today) - Date.parse(s.end)) / 864e5),
      }))
      .filter((s) => s.left > 0 && s.days > 0)
      .sort((a, b) => b.days - a.days);
  }
  clone() {
    const s = new SiteModel(this.spec);
    s.d = new Map(this.d);
    return s;
  }
  /** Переносит отчёт прораба на объект. Возвращает, что изменилось. */
  apply(report) {
    const out = [];
    const ids = Object.keys(this.floors);
    const only = ids.length === 1 ? ids[0] : null;
    for (const w of report.works) {
      const block = w.block || only;
      if (!(block in this.floors)) continue;
      let floors = WHOLE.has(w.kind) ? [null] : w.floors.length ? w.floors : this.open(block, w.kind);
      floors = floors.filter((f) => this.p.has(key(block, f, w.kind)));
      let left = w.qty !== null && w.unit === UNIT[w.kind] ? w.qty : null;
      floors.forEach((f, i) => {
        const had = this.done(block, f, w.kind);
        const plan = this.plan(block, f, w.kind);
        let now;
        if (left === null) now = w.state === 'done' ? plan : had;
        else {
          const take = i === floors.length - 1 ? left : Math.min(left, plan - had);
          now = Math.min(plan, had + take);
          left = Math.max(0, left - take);
        }
        if (now !== had) {
          this.d.set(key(block, f, w.kind), now);
          out.push({ block, floor: f, kind: w.kind, before: had, after: now, plan });
        }
      });
    }
    return out;
  }
  open(b, k) {
    for (let f = 1; f <= this.floors[b]; f += 1) if (this.done(b, f, k) < this.plan(b, f, k)) return [f];
    return [];
  }
}

const nf = (v, d = 3) => {
  const [a, b] = String(round(Math.abs(v), d)).split('.');
  return (v < 0 ? '−' : '') + a.replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + (b ? `,${b}` : '');
};
export const num = (v) => nf(v);
export const money = (v) => {
  const s = Math.abs(v).toFixed(2).split('.');
  return `${v < 0 ? '−' : ''}${s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ' ')}${s[1] === '00' ? '' : `,${s[1]}`} ₸`;
};

/** Сверка одного документа. x: документ и всё, с чем его сравнивать (договор, накладные, повтор). site: площадка сейчас. */
export function check(x, site) {
  const d = x.doc;
  const out = [];
  const add = (code, severity, title, doc_says, truth_says, source, amount = 0, where = null) =>
    out.push({ code, severity, title, doc_says, truth_says, source, amount: round(amount), where });
  const due = round(d.to_pay ?? d.total - (d.advance || 0));
  const c = x.contract;
  if (d.unsure?.length)
    add('unsure', 'ask', 'Не прочиталось', d.unsure.join(', '), 'посмотрите документ и впишите', 'чтение документа');
  if (d.type === 'waybill') return sum(0, out);
  if (x.twin)
    add(
      'duplicate',
      'stop',
      'Этот документ уже был',
      `№ ${d.number} от ${d.date.split('-').reverse().join('.')}`,
      `такой же на ${money(due)} уже в реестре`,
      'реестр документов',
      due,
    );
  if (d.iban && d.iban !== c.iban) {
    const t = (v) => `${v.slice(0, 4)} … ${v.slice(-4)}`;
    add('iban', 'stop', 'Другой счёт для оплаты', t(d.iban), `в договоре ${t(c.iban)}`, `договор № ${c.no}`, due);
  }
  for (const l of d.lines) {
    const real = round(l.qty * l.price);
    if (Math.abs(real - l.sum) > 1)
      add(
        'math',
        l.sum > real ? 'part' : 'ask',
        'Строка посчитана неверно',
        `${num(l.qty)} × ${num(l.price)} = ${money(l.sum)}`,
        `должно быть ${money(real)}`,
        'пересчёт',
        Math.max(0, l.sum - real),
      );
  }
  const s = round(d.lines.reduce((a, l) => a + l.sum, 0));
  if (Math.abs(s - d.total) > 1)
    add(
      'math',
      d.total > s ? 'part' : 'ask',
      'Итог не сходится со строками',
      money(d.total),
      `сумма строк ${money(s)}`,
      'пересчёт',
      Math.max(0, d.total - s),
    );
  if (d.vat !== null && d.vat !== undefined) {
    const w = round((d.total * 16) / 116);
    if (Math.abs(w - d.vat) > Math.max(1, d.total * 1e-6))
      add('vat', 'ask', 'НДС посчитан неверно', money(d.vat), `16 % в сумме: ${money(w)}`, 'пересчёт');
  }
  d.lines.forEach((l, i) => {
    const t = x.lines[i];
    if (l.price - t.price > 0.02)
      add(
        'price',
        'part',
        'Цена выше договорной',
        `${money(l.price)} за ${l.unit}`,
        `в договоре ${money(t.price)}`,
        `договор № ${c.no}`,
        (l.price - t.price) * l.qty,
      );
  });
  d.lines.forEach((l, i) => {
    const t = x.lines[i];
    const cost = Math.min(l.price, t.price);
    if (t.block && site && t.kind) {
      const have = site.confirmed(t.block, t.floors, t.kind);
      const plan = site.planned(t.block, t.floors, t.kind);
      let over = round(l.qty - have, 3);
      if (over > Math.max(0.001, 0.005 * l.qty)) {
        over = Math.min(over, l.qty);
        add(
          'volume',
          'part',
          'Объём больше, чем на площадке',
          `${num(l.qty)} ${l.unit}`,
          `подтверждено ${num(have)} ${l.unit} из ${num(plan)} по проекту`,
          'отчёты прораба',
          over * cost,
          { block: t.block, floors: t.floors, kind: t.kind, claimed: l.qty, confirmed: have, plan, over },
        );
      }
    }
    if (t.came !== null && t.came !== undefined) {
      let over = round(l.qty - t.came, 3);
      if (over > 0.001) {
        over = Math.min(over, l.qty);
        add(
          'delivered',
          'part',
          'Привезли меньше, чем в счёте',
          `${num(l.qty)} ${l.unit}`,
          `по накладным ${num(Math.max(0, t.came))} ${l.unit}`,
          `накладные: ${t.bills}`,
          over * cost,
        );
      }
    }
  });
  if (c.advance && d.type === 'act') {
    const need = round((d.total * c.advance) / 100);
    const got = d.advance || 0;
    if (need - got > 1)
      add(
        'advance',
        'part',
        got ? 'Аванс зачтён не полностью' : 'Аванс не зачтён',
        `зачтено ${money(got)}`,
        `по договору ${num(c.advance)} %: ${money(need)}`,
        `договор № ${c.no}`,
        need - got,
      );
  }
  return sum(due, out);
}
function sum(due, findings) {
  if (findings.some((f) => f.severity === 'stop')) return { status: 'stop', due, pay: 0, hold: due, findings };
  if (findings.some((f) => f.severity === 'ask')) return { status: 'ask', due, pay: 0, hold: due, findings };
  const hold = Math.min(due, round(findings.reduce((a, f) => a + f.amount, 0)));
  return { status: hold ? 'part' : 'pay', due, pay: round(due - hold), hold, findings };
}
