// Показ вживую, как на встрече: клавиши, щелчки, микрофон, переходы назад.
// node scripts/live.mjs <часть> <папка для снимков> [--url=http://127.0.0.1:8777] [--wav=файл.wav] [--browser=edge] [--adapter=0,78568 номер видеокарты]
import puppeteer from 'puppeteer-core';
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [part, out = 'tmp/live'] = process.argv.slice(2);
const opt = Object.fromEntries(
  process.argv
    .slice(4)
    .filter((x) => x.startsWith('--'))
    .map((x) => x.slice(2).split('='))
    .map(([k, ...v]) => [k, v.join('=') || true]),
);
const EXE =
  opt.browser === 'edge'
    ? 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
    : 'C:/Program Files/Google/Chrome/Application/chrome.exe';
mkdirSync(out, { recursive: true });
const dir = mkdtempSync(path.join(tmpdir(), 's2p-live-'));
const mic = opt.wav
  ? [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${path.resolve(opt.wav)}%noloop`,
    ]
  : [];
const [W, H] = (opt.size || '1920x1080').split('x').map(Number);
const flags = [
  '--enable-gpu',
  '--use-angle=d3d11',
  '--ignore-gpu-blocklist',
  '--hide-scrollbars',
  '--mute-audio',
  '--autoplay-policy=no-user-gesture-required',
  ...(opt.adapter ? [`--use-adapter-luid=${opt.adapter}`] : []),
  ...mic,
];
const view = { width: W, height: H };
const browser =
  opt.browser === 'edge'
    ? await edge()
    : await puppeteer.launch({
        executablePath: EXE,
        headless: true,
        userDataDir: dir,
        args: flags,
        defaultViewport: view,
      });
/** Edge перезапускает сам себя: подключаемся к тому окну, которое осталось. */
async function edge() {
  spawn(
    EXE,
    [
      `--user-data-dir=${dir}`,
      '--headless=new',
      '--remote-debugging-port=0',
      '--no-first-run',
      ...flags,
      'about:blank',
    ],
    { detached: true, stdio: 'ignore' },
  ).unref();
  const f = path.join(dir, 'DevToolsActivePort');
  for (let i = 0; i < 80; i += 1) {
    await new Promise((r) => {
      setTimeout(r, 250);
    });
    if (existsSync(f)) {
      const [port, ws] = readFileSync(f, 'utf8').split('\n');
      if (ws)
        return puppeteer.connect({ browserWSEndpoint: `ws://127.0.0.1:${port}${ws.trim()}`, defaultViewport: view });
    }
  }
  throw new Error('Edge не открылся');
}
const errs = [];
const net = [];
let bad = 0;
const ok = (name, cond, more = '') => {
  if (!cond) bad += 1;
  console.log(`${cond ? 'ок  ' : 'СБОЙ'} ${name}${more !== '' ? ` (${String(more).slice(0, 170)})` : ''}`);
};
const nap = (ms) =>
  new Promise((r) => {
    setTimeout(r, ms);
  });
const page = await browser.newPage();
page.on('console', (m) => {
  if (['error', 'warn'].includes(m.type()) && !/X3595|GPU stall|ERR_CONNECTION_REFUSED/.test(m.text()))
    errs.push(m.text().slice(0, 300));
});
page.on('pageerror', (e) => errs.push((e.stack || e.message).slice(0, 400)));
page.on('request', (r) => {
  if (!/^(file|data|blob):/.test(r.url()) && !/^(http|ws):\/\/(127\.0\.0\.1|localhost)[:/]/.test(r.url()))
    net.push(r.url());
});

const E = (f, ...a) => page.evaluate(f, ...a);
const key = (k) => page.keyboard.press(k);
const where = () => E(() => window.__deck.now.key);
const text = (sel) => E((q) => document.querySelector(q)?.innerText?.replace(/\s+/g, ' ').trim() ?? null, sel);
const cur = (sel) => `.scene.on ${sel}`;
const snap = (n) => page.screenshot({ path: path.join(out, `${part}-${n}.jpg`), type: 'jpeg', quality: 86 });
const go = (id, b = 0) => E((i, j) => window.__deck.go(window.__deck.at(i, j)), id, b);
const until = async (f, ms = 9000, ...a) => {
  const t = Date.now();
  while (Date.now() - t < ms) {
    if (await E(f, ...a)) return Date.now() - t;
    await nap(50);
  }
  return -1;
};
const at = (k, ms = 9000) => until((x) => window.__deck.now.key === x, ms, k);
const click = async (t) => {
  const p = await E((x) => {
    const b = [...document.querySelectorAll('.scene.on button')].find(
      (e) => e.innerText.trim() === x && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden',
    );
    if (!b) return null;
    const r = b.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + r.height / 2];
  }, t);
  if (!p) return false;
  await page.mouse.click(...p);
  return true;
};
/** Видно ли что-нибудь из чужих листов. */
const strangers = () =>
  E(() => {
    const on = document.querySelector('.scene.on');
    const list = [];
    for (const sc of document.querySelectorAll('.scene')) {
      if (sc === on) continue;
      for (const e of sc.querySelectorAll('h1,h2,h3,p,b,li,button,img,td')) {
        const c = getComputedStyle(e);
        const r = e.getBoundingClientRect();
        if (
          c.visibility !== 'hidden' &&
          r.width &&
          r.right > 0 &&
          r.bottom > 0 &&
          r.left < innerWidth &&
          r.top < innerHeight
        ) {
          let o = 1;
          for (let x = e; x && x !== document.body; x = x.parentElement) o *= Number(getComputedStyle(x).opacity);
          if (o > 0.02) list.push(`${sc.dataset.id}: ${e.textContent.slice(0, 30)}`);
        }
      }
    }
    return list.slice(0, 3);
  });

const parts = {
  /** Вперёд до конца, назад до начала, скачки цифрами. */
  async walk() {
    const n = await E(() => window.__deck.list.length);
    const seen = [];
    let dirty = [];
    for (let guard = 0; guard < 60 && (await where()) !== 'end.0'; guard += 1) {
      const a = await where();
      if (seen.at(-1) !== a) seen.push(a);
      await key('ArrowRight');
      await nap(a === 'voice.0' ? 700 : 260);
      if (guard % 6 === 5) {
        await nap(900);
        const s = await strangers();
        if (s.length) dirty.push(`${await where()}: ${s}`);
      }
    }
    ok(
      'стрелка вправо доводит до конца',
      (await where()) === 'end.0' && new Set(seen).size === n - 1,
      `шагов ${new Set(seen).size + 1} из ${n}`,
    );
    ok('чужих листов не видно', !dirty.length, dirty.join(' | '));
    dirty = [];
    for (let i = 1; i < n; i += 1) {
      await key('ArrowLeft');
      await nap(i % 6 ? 120 : 1100);
      if (i % 6 === 0) {
        const s = await strangers();
        if (s.length) dirty.push(`${await where()}: ${s}`);
      }
    }
    ok('стрелка влево возвращает в начало', (await where()) === 'start.0' && !dirty.length, dirty.join(' | '));
    dirty = [];
    for (const d of ['5', '9', '4', '0', '2', '7', '3', '8', '6', '1']) {
      await key(d);
      await nap(950);
      const s = await strangers();
      if (s.length) dirty.push(`${await where()}: ${s}`);
    }
    ok('скачки цифрами', !dirty.length, dirty.join(' | '));
    await key('End');
    await nap(500);
    ok('End: последний лист', (await where()) === 'end.0');
    await key('Home');
    await nap(500);
    ok('Home: первый', (await where()) === 'start.0');
    ok('часы внизу идут', /^\d\d:\d\d$/.test(await text('.clock')), await text('.clock'));
  },
  /** Запись голоса, четыре записи, отчитались все. */
  async tape() {
    await go('voice', 0);
    await nap(600);
    await key('ArrowRight');
    await nap(2600);
    ok('слова появляются по ходу записи', (await text(cur('.words'))).length > 10, await text(cur('.words')));
    await snap('listen');
    await key('ArrowRight');
    const t = await at('voice.1', 6000);
    ok('конец фразы сам ведёт дальше', t >= 0, `${t} мс`);
    await nap(1600);
    ok(
      'четыре записи',
      (await E(() => document.querySelectorAll('.scene.on .got li').length)) === 4,
      await text(cur('.got')),
    );
    await snap('four');
    await key('ArrowRight');
    await nap(2600);
    ok('54 человека', /54/.test(await text(cur('[data-on="2"]'))), await text(cur('[data-on="2"]')));
    await snap('six');
    await key('ArrowLeft');
    await nap(700);
    await key('ArrowLeft');
    await nap(900);
    ok('назад к началу', (await where()) === 'voice.0');
    ok('казахская запись', await click('Жазба, қазақша'));
    await nap(3200);
    ok('казахские слова', /[әіңғүұқөһ]/.test(await text(cur('.words'))), await text(cur('.words')));
    ok('дошла до конца сама', (await at('voice.1', 16000)) >= 0);
    await nap(1200);
    ok(
      'записи есть',
      (await E(() => document.querySelectorAll('.scene.on .got li').length)) >= 3,
      await text(cur('.got')),
    );
    await snap('kk');
  },
  /** Документы: стена, сортировка, акт № 17, остальные семь, письмо. */
  async papers() {
    await go('papers', 0);
    await nap(3600);
    ok('просят 122,7', /122,7/.test(await text(cur('[data-on="0"]'))), await text(cur('[data-on="0"]')));
    await key('ArrowRight');
    await nap(5600);
    ok('100,5 и 22,1', /100,5/.test(await text(cur('[data-on="1"]'))) && /22,1/.test(await text(cur('[data-on="1"]'))));
    await snap('sorted');
    await key('ArrowRight');
    await nap(2200);
    ok('акт: лишние 124 м³', /124 м³/.test(await text(cur('.verdict'))), await text(cur('.verdict')));
    for (let i = 0; i < 4; i += 1) {
      await key('ArrowDown');
      await nap(90);
    }
    await nap(300);
    ok('248 м³: акт проходит', /сошёлся/.test(await text(cur('.verdict'))), await text(cur('.verdict')));
    await snap('fits');
    await key('ArrowUp');
    await nap(300);
    ok('279 м³: снова остановлен', /31 м³/.test(await text(cur('.verdict'))), await text(cur('.verdict')));
    await key('ArrowRight');
    await nap(1500);
    const first = await text(cur('.rows li.now'));
    await key('ArrowDown');
    await nap(900);
    const second = await text(cur('.rows li.now'));
    ok('стрелка вниз меняет документ', first !== second, second);
    for (let i = 0; i < 9; i += 1) {
      await key('ArrowDown');
      await nap(70);
    }
    await nap(900);
    ok(
      'после быстрого листания один лист',
      (await E(() => document.querySelectorAll('.scene.on .doc-side .doc').length)) === 1,
    );
    await snap('seven');
    await key('ArrowRight');
    await nap(4200);
    ok(
      'письмо написано',
      /Оплату|оплате/.test(await text(cur('.letter-text'))),
      (await text(cur('.letter-text'))).slice(-90),
    );
    ok('кнопка «Отправить»', await click('Отправить'));
    await nap(900);
    ok('отправлено', /Отправлено/.test(await text(cur('.sent'))), await text(cur('.sent')));
    await snap('sent');
  },
  /** Вопросы директора: набранный руками, кнопкой, стрелкой, непонятный. */
  async boss() {
    await go('boss', 0);
    await nap(2400);
    const t = await text(cur('[data-on="0"]'));
    ok('четыре числа дня', /54/.test(t) && /100,5/.test(t) && /22,1/.test(t), t);
    await snap('evening');
    await key('ArrowRight');
    await nap(700);
    await key('ArrowRight');
    ok(
      'стрелка задаёт первый вопрос',
      (await until(() => document.querySelector('.scene.on .answer.is'), 6000)) >= 0,
      await text(cur('.answer')),
    );
    await nap(1600);
    await snap('late');
    const api = await E(() => window.__api.server);
    const ask = async (q) => {
      await page.click(cur('.q'));
      await E(() => {
        document.querySelector('.scene.on .q').value = '';
        document.querySelector('.scene.on .answer').classList.remove('is');
      });
      await page.keyboard.type(q);
      await key('Enter');
      await until(() => document.querySelector('.scene.on .answer.is'), 6000);
      await nap(150);
      return text(cur('.answer'));
    };
    for (const [q, rx] of [
      ['Почему стоял кран?', /ветер/],
      ['что с актом 17', /5 952 000/],
      ['сколько стоит куб кладки', /48 000/],
      ['какая зарплата у прораба', /нет/],
      ['сколько бетона привезли сегодня', /228/],
      ['Весь ли бетон залили?', /99 м/],
      ['Покажи мне, пожалуйста, что сейчас происходит в спортзале и почему там стоит бригада', /спортзал/i],
    ]) {
      const a = await ask(q);
      ok(`«${q}»`, rx.test(a.replace(/\u00a0/g, ' ')), a);
    }
    for (const [q, rx] of api
      ? [
          ['Где мы отстаём?', /4 дня/],
          ['а почему?', /кран 2 ч, ветер/],
          ['а кто это делает?', /Кладка Плюс Север, договор № 14-С/],
          ['сколько там людей?', /12 человек/],
          ['а на башне?', /23 человека/],
        ]
      : []) {
      const a = await ask(q);
      ok(`вдогонку: «${q}»`, rx.test(a.replace(/\u00a0/g, ' ')), a);
      await nap(900);
      if (/делает/.test(q)) await snap('talk');
    }
    await snap('answer');
    ok('стрелка после ответа листает', (await key('ArrowRight'), await nap(500), (await where()) === 'proof.0'));
  },
  /** Живой микрофон: звук из файла идёт тем же путём, что и голос. */
  async mic() {
    ok('сервер и модель речи на месте', await E(() => window.__api.voice));
    await go(opt.boss ? 'boss' : 'voice', opt.boss ? 1 : 0);
    await nap(700);
    if (opt.first) {
      await page.click(cur('.q'));
      await page.keyboard.type(opt.first);
      await key('Enter');
      await until(() => document.querySelector('.scene.on .answer.is'), 6000);
      await nap(1200);
    }
    await key('m');
    const t0 = Date.now();
    if (opt.boss) {
      await nap(400);
      const t = await until(() => document.querySelector('.scene.on .answer.is'), 15000);
      ok(
        'вопрос голосом получил ответ',
        t >= 0,
        `${await E(() => document.querySelector('.scene.on .q').value)} → ${await text(cur('.answer'))}`,
      );
      await nap(1500);
      await snap('voice-question');
      return;
    }
    ok(
      'слова идут с микрофона',
      (await until(() => document.querySelector('.scene.on .words')?.innerText.length > 5, 12000)) >= 0,
      await text(cur('.words')),
    );
    await nap(Number(opt.wait || 9000));
    const heard = await text(cur('.words'));
    await snap('mic');
    await key('m');
    if (opt.which) {
      ok('спросила, какой блок', (await until(() => document.querySelector('.scene.on .which.ask'), 6000)) >= 0, heard);
      await nap(1500);
      await snap('which');
      ok('выбрали Б', await click('Б'));
    }
    const t = await at('voice.1', 8000);
    ok('дошла до записей', t >= 0, `${heard}; ${Date.now() - t0} мс`);
    await nap(1300);
    console.log('    ', await text(cur('.got')));
    await snap('mic-four');
    const was = (await text(cur('.got'))).match(/Блок (.)/)?.[1];
    await key('ArrowDown');
    await nap(1300);
    const now = (await text(cur('.got'))).match(/Блок (.)/)?.[1];
    await key('ArrowUp');
    await nap(900);
    const again = (await text(cur('.got'))).match(/Блок (.)/)?.[1];
    ok(
      'стрелка меняет блок и возвращает',
      was && now && was !== now && again === was,
      `${was} → ${now} → ${again}; ${await E(() => window.__ctx.state.text)}`,
    );
  },
  /** Листы: экзамен, деньги, финал; возврат из финала на стройку. */
  async rest() {
    await go('proof', 0);
    await nap(1800);
    await key('ArrowRight');
    await nap(2300);
    ok('42 из 42', /42 из 42/.test(await text(cur('[data-on="1"]'))), await text(cur('[data-on="1"]')));
    const p = await E(() => {
      const r = document.querySelectorAll('.scene.on .cell')[37].getBoundingClientRect();
      return [r.x + r.width / 2, r.y + r.height / 2];
    });
    await page.mouse.move(...p);
    await nap(400);
    ok('подпись под листом', /:/.test(await text(cur('.exam-cap'))), await text(cur('.exam-cap')));
    await snap('hover');
    await go('money', 1);
    await nap(700);
    const a = await text(cur('.total'));
    await E(() => {
      const i = document.querySelector('.scene.on input[aria-label="Акты и счета за месяц"]');
      i.value = 800;
      i.dispatchEvent(new Event('input'));
    });
    await nap(200);
    const b = await text(cur('.total'));
    ok('ползунок пересчитывает', a !== b, `${a} → ${b}`);
    await snap('money800');
    await E(() => {
      for (const [l, v] of [
        ['Акты и счета за месяц', 50],
        ['Лишнее в них', 0],
        ['Документов за месяц', 50],
        ['Минут на сверку одного', 3],
      ]) {
        const i = document.querySelector(`.scene.on input[aria-label="${l}"]`);
        i.value = v;
        i.dispatchEvent(new Event('input'));
      }
    });
    await nap(150);
    if (await text(cur('.times')))
      ok('на малых числах честно', /не окуплю/.test(await text(cur('.times'))), await text(cur('.times')));
    await E(() => window.__deck.go(window.__deck.list.length - 2)); // предпоследний шаг
    await nap(3500);
    await key('ArrowRight');
    await nap(3800);
    ok('финал', (await where()) === 'end.0');
    await snap('end');
    await go('papers', 2);
    await nap(2600);
    ok(
      'после финала третий этаж снова не построен',
      /124 м³/.test(await text(cur('.verdict'))) && !(await E(() => window.__ctx.world.dirty)),
      await text(cur('.verdict')),
    );
    await snap('back');
    await key('Home');
    await nap(2500);
    ok('Home после финала', (await where()) === 'start.0');
    await snap('home');
  },
  /** Служебные клавиши и второй экран. */
  async keys() {
    await go('papers', 1);
    await nap(500);
    await key('b');
    await nap(400);
    ok('B: чёрный экран', await E(() => getComputedStyle(document.querySelector('.black')).opacity === '1'));
    await key('b');
    await nap(400);
    ok('B ещё раз: вернулся', await E(() => getComputedStyle(document.querySelector('.black')).opacity === '0'));
    const pop = new Promise((r) => {
      page.once('popup', r);
      setTimeout(() => r(null), 5000);
    });
    await key('n');
    const w = await pop;
    ok('N: экран докладчика', Boolean(w));
    if (w) {
      await nap(600);
      const t = () => w.evaluate(() => document.body.innerText.replace(/\s+/g, ' '));
      const a = await t();
      ok('подсказка к шагу', /договором/.test(a), a);
      await w.keyboard.press('ArrowRight');
      await nap(500);
      ok('клавиши работают и из него', (await where()) === 'papers.2' && (await t()) !== a);
      await w.setViewport({ width: 880, height: 740 });
      await w.screenshot({ path: path.join(out, 'keys-notes.png') });
      await w.close();
    }
    await key('PageDown');
    await nap(300);
    ok('кликер вперёд', (await where()) === 'papers.3');
    await key('PageUp');
    await nap(300);
    ok('кликер назад', (await where()) === 'papers.2');
    await E(() => window.__deck.ticks[3].click());
    await nap(500);
    ok('щелчок по линейке', (await where()) === 'boss.0');
    await key('f');
    await nap(700);
    ok('F: полный экран', await E(() => Boolean(document.fullscreenElement)));
    await key('f');
    await nap(500);
    ok('F ещё раз: обратно', await E(() => !document.fullscreenElement));
  },
  /** Плавность: сколько кадров в секунду в самых тяжёлых местах. */
  async fps() {
    const rate = async (name, ms = 2200) => {
      const r = await E(
        (T) =>
          new Promise((done) => {
            let n = 0;
            const t0 = performance.now();
            let last = t0;
            let worst = 0;
            const f = (t) => {
              n += 1;
              worst = Math.max(worst, t - last);
              last = t;
              if (t - t0 < T) requestAnimationFrame(f);
              else
                done([(n / (t - t0)) * 1000, worst, window.__ctx.world.stage.dpr, window.__ctx.world.stage.lvl ?? 0]);
            };
            requestAnimationFrame(f);
          }),
        ms,
      );
      console.log(
        `     ${name}: ${r[0].toFixed(0)} кадр/с, худший кадр ${r[1].toFixed(0)} мс, чёткость ${Number(r[2]).toFixed(2)}, ступень ${r[3]}`,
      );
      return r;
    };
    await rate('рассвет');
    await go('papers', 0);
    await nap(600);
    await rate('листы летят');
    await go('papers', 1);
    await nap(700);
    await rate('сортировка');
    await go('boss', 0);
    await nap(900);
    await rate('вечер');
    await go('end', 0);
    await nap(600);
    await rate('финал');
  },
};
try {
  const url = opt.url || pathToFileURL(path.resolve('dist/show.html')).href;
  await page.goto(url, { waitUntil: 'load', timeout: 45000 });
  await until(() => window.__ready === true, 20000);
  for (const p of part.split(',')) {
    console.log(`--- ${p}`);
    await parts[p]();
  }
  ok('в сеть не ходит', !net.length, net.join(' '));
  ok('ошибок в консоли нет', !errs.length, [...new Set(errs)].join(' | '));
  console.log(bad ? `СБОЕВ: ${bad}` : 'всё прошло');
} finally {
  await browser.close();
  try {
    rmSync(dir, { recursive: true, force: true });
  } catch {
    /* освободится позже */
  }
}
process.exitCode = bad ? 1 : 0;
