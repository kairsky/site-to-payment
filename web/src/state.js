// Состояние показа. То, что прораб сказал утром, днём проверяет акт, а вечером видит директор.
import day from './data/day.json';
import { SiteModel, check } from './model.js';

export class State {
  constructor(world) {
    this.world = world;
    this.day = day;
    this.reset();
  }

  reset() {
    this.text = null;
    this.main = null;
    this.note = '';
    this.fresh();
  }
  /** Площадка на начало дня: отчётов ещё нет. */
  fresh() {
    for (const [id, m] of Object.entries(this.world.models)) {
      m.d = new SiteModel(m.spec).d;
      void id;
    }
  }

  /** Утренний отчёт с показа. */
  heard(text, report, note = '') {
    this.text = text;
    this.main = report;
    this.note = note;
  }
  /** Сказал ли зал про кладку в блоке Б. Если нет, отчёт прораба этого блока берём из записи. */
  get coversB() {
    return !!this.main?.works.some((w) => w.block === 'Б' && w.kind === 'masonry');
  }
  /** Все отчёты утра по порядку: сначала тот, что прозвучал на показе. */
  reports() {
    const list = day.said.filter((x) => !(x.main && this.coversB));
    return this.main
      ? [{ object: 'school', who: 'Прораб, блок Б', at: '08:05', report: this.main, main: true }, ...list]
      : list;
  }
  /** Вносит отчёты в модель площадки. Возвращает, что изменилось, по каждому отчёту. */
  morning() {
    this.fresh();
    return this.reports().map((x) => ({ ...x, changes: this.world.models[x.object].apply(x.report) }));
  }

  /** Сверяет документы дня с площадкой, договорами и накладными. */
  verdicts() {
    return day.docs.map((x) => check(x, this.world.models[x.object]));
  }
  doc(id) {
    return day.docs.find((x) => x.id === id);
  }
  sums(v = this.verdicts()) {
    return v.reduce((a, x) => ({ due: a.due + x.due, pay: a.pay + x.pay, hold: a.hold + x.hold }), {
      due: 0,
      pay: 0,
      hold: 0,
    });
  }
}

/** Письмо поставщику: тот же текст, что собирает сервер (s2p/export.py). */
export function letter(d, v, money) {
  const kind = { act: 'акту', invoice: 'счёту', waybill: 'накладной' }[d.type];
  const want = {
    volume: 'Пришлите акт на подтверждённый объём или вызовите нас на совместный обмер.',
    iban: 'Подтвердите новый счёт письмом за подписью директора. Мы перезвоним по номеру из договора.',
    duplicate: 'Подтвердите, что второй документ отправлен по ошибке.',
    delivered: 'Пришлите недостающие накладные или исправьте количество в счёте.',
    price: 'Исправьте цену по приложению к договору.',
    advance: 'Зачтите аванс в акте.',
    math: 'Пересчитайте сумму и пришлите исправленный документ.',
  };
  return [
    d.supplier,
    '',
    `По ${kind} № ${d.number} от ${d.date.split('-').reverse().join('.')} на ${money(v.due)} есть расхождения:`,
    '',
    ...v.findings.map(
      (f, i) =>
        `${i + 1}. ${f.title}: ${f.doc_says}; ${f.truth_says}. Источник: ${f.source}.${f.amount ? ` Сумма: ${money(f.amount)}.` : ''}`,
    ),
    '',
    v.pay ? `К оплате принимаем ${money(v.pay)}.` : 'Оплату приостанавливаем до ответа.',
    ...[...new Set(v.findings.map((f) => f.code))].map((c) => want[c]).filter(Boolean),
  ].join('\n');
}
