// Что внутри: путь одного акта и живой запуск в n8n.
import { h, lines, nb } from '../dom.js';
import { PAGE, flow } from '../data/pics.js';

const card = (cls, body, title, text) =>
  h(
    `figure.node.${cls}`,
    null,
    h('div.node-box', null, body),
    h('figcaption', null, h('b', null, title), h('span', null, nb(text))),
  );
const code = (...rows) =>
  h(
    'pre.src-code',
    null,
    rows.map(([t, c]) => h(`span${c ? `.${c}` : ''}`, null, `${t}\n`)),
  );

export default {
  id: 'how',
  name: 'Что внутри',
  short: 'Внутри',
  sheet: true,
  beats: [{}, {}],

  mount() {
    const fact = (t, x) => h('div', null, h('h3', null, nb(t)), h('p', null, x));
    return h(
      'section',
      null,
      h(
        'div.path',
        { 'data-on': '0' },
        h('h2', null, nb('От фотографии акта до письма: 3,4 секунды')),
        h(
          'div.belt',
          null,
          h('i.belt-line'),
          card(
            'photo',
            h('img', { src: PAGE[38], alt: 'Акт № 17', draggable: 'false' }),
            'Документ',
            'фото, PDF, Excel',
          ),
          card(
            'n8n',
            h('div.crop', { style: { 'background-image': `url(${flow})` } }),
            'n8n',
            'ведёт документ по шагам',
          ),
          card(
            'py',
            code(
              ['# s2p/checks.py', 'dim'],
              ['have = site.confirmed(block, floors, kind)'],
              ['over = round(ln.qty + before - have, 3)'],
              ['if over > max(0.001, 0.005 * ln.qty):'],
              ['    hold = round(over * cost, 2)'],
              ['', ''],
              ['372 − 248 = 124 м³', 'val'],
              ['124 × 48 000 ₸ = 5 952 000 ₸', 'val'],
            ),
            'Python',
            'модель читает, программа сверяет',
          ),
          card(
            'db',
            h(
              'dl',
              null,
              h('dt', null, 'акт'),
              h('dd', null, '17'),
              h('dt', null, 'просят'),
              h('dd', null, '17 856 000'),
              h('dt', null, 'к оплате'),
              h('dd', null, '11 904 000'),
              h('dt', null, 'остановлено'),
              h('dd.red', null, '5 952 000'),
              h('dt', null, 'решил'),
              h('dd', null, 'бухгалтер'),
            ),
            'PostgreSQL',
            'помнит отчёты, акты и решения',
          ),
          card(
            'one',
            code(['1CClientBankExchange'], ['Номер=1'], ['Сумма=11904000.00', 'lit'], ['КонецДокумента']),
            '1С и Excel',
            'получают готовое',
          ),
        ),
        h(
          'div.facts',
          null,
          fact('Документы не уходят наружу', nb('Модель стоит на вашем сервере. Интернет не нужен.')),
          fact('Ставится одной командой', h('code', null, 'docker compose up -d')),
          fact('Модель можно поменять', nb('Ollama, LM Studio, MLX или облако: подключаются одинаково.')),
        ),
      ),
      h(
        'div.path',
        { 'data-on': '1' },
        h('h2', null, nb('Порядок согласования виден целиком')),
        h(
          'p.path-lead',
          null,
          nb(
            'Живой запуск в n8n. Зелёным отмечен путь акта № 17. Новый шаг, например подпись главного инженера, добавляется мышью.',
          ),
        ),
        h(
          'div.flow',
          null,
          h('img', { src: flow, alt: 'Процесс в n8n', draggable: 'false' }),
          h('i.ring'),
          h('b.ring-cap', null, nb('здесь решает человек')),
        ),
      ),
    );
  },
  enter() {},
};
