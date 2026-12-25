// Проверка готовой папки: запускает start.bat, как это сделает человек, только браузер невидимый. Микрофон подменён записью.
// node scripts/launch.mjs "<папка показа>" "<запись фразы прораба.wav>" ["<запись вопроса директора.wav>"]
import { spawn } from 'node:child_process';
import { join } from 'node:path';
import puppeteer from 'puppeteer-core';

const [folder, wav, askWav] = process.argv.slice(2);
const nap = (ms) => new Promise((r) => setTimeout(r, ms));
let bad = 0;
const ok = (name, cond, more = '') => {
  if (!cond) bad += 1;
  console.log(`${cond ? 'ок  ' : 'СБОЙ'} ${name}${more !== '' ? ` (${String(more).slice(0, 200)})` : ''}`);
};
const up = async (port) => {
  try {
    return await (await fetch(`http://127.0.0.1:${port}/api/health`, { signal: AbortSignal.timeout(700) })).json();
  } catch {
    return null;
  }
};

async function go(file, act) {
  const before = new Set();
  for (let p = 8777; p < 8797; p += 1) if (await up(p)) before.add(p);
  const t0 = Date.now();
  spawn(
    'cmd.exe',
    [
      '/c',
      join(folder, 'start.bat'),
      '--headless=new',
      '--remote-debugging-port=9444',
      '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${file}%noloop`,
    ],
    { cwd: 'C:\\', windowsHide: true, stdio: 'ignore', windowsVerbatimArguments: false },
  );
  let browser = null;
  for (let i = 0; i < 120 && !browser; i += 1) {
    await nap(250);
    try {
      browser = await puppeteer.connect({
        browserURL: 'http://127.0.0.1:9444',
        defaultViewport: { width: 1920, height: 1080 },
      });
    } catch {
      /* ещё не открылся */
    }
  }
  ok('окно открылось', !!browser, `${((Date.now() - t0) / 1000).toFixed(1)} с от двойного щелчка`);
  if (!browser) return;
  let page = null;
  for (let i = 0; i < 40 && !page; i += 1) {
    page = (await browser.pages()).find((x) => x.url().startsWith('http://127.0.0.1:'));
    if (!page) await nap(250);
  }
  const url = page?.url() || '';
  const port = +url.split(':')[2]?.split('/')[0];
  ok('показ на своём порту', port >= 8777 && !before.has(port), url);
  const x = await up(port);
  ok('сервер слышит и понимает', x?.voice, JSON.stringify(x));
  const errs = [];
  page.on('console', (m) => {
    if (m.type() === 'error') errs.push(m.text());
  });
  page.on('pageerror', (e) => errs.push(e.message));
  await page.waitForFunction(() => window.__deck?.now, { timeout: 30000 });
  ok(
    'микрофон разрешён заранее',
    (await page.evaluate(async () => (await navigator.permissions.query({ name: 'microphone' })).state)) === 'granted',
  );
  await act(page);
  ok('ошибок на странице нет', !errs.length, errs.join(' | '));
  await browser.close();
  let left = true;
  const t1 = Date.now();
  for (let i = 0; i < 60 && left; i += 1) {
    await nap(250);
    left = !!(await up(port));
  }
  ok('закрыли показ, сервер выключился', !left, `${((Date.now() - t1) / 1000).toFixed(1)} с`);
}

const text = (page, sel) =>
  page.evaluate((s) => (document.querySelector(`.scene.on ${s}`)?.textContent || '').trim(), sel);
const open = async (page, id, b) => {
  await page.evaluate((i, j) => window.__deck.go(window.__deck.at(i, j)), id, b);
  await nap(2000);
};
const rows = (page) => page.evaluate(() => document.querySelectorAll('.scene.on .got li').length);
await go(wav, async (page) => {
  await open(page, 'voice', 0);
  await page.keyboard.press('KeyM');
  let said = '';
  for (let i = 0, still = 0; i < 80 && still < 8; i += 1) {
    await nap(250);
    const w = await text(page, '.words');
    still = w && w === said ? still + 1 : 0;
    said = w || said;
  } // договорил: слова больше не меняются
  await page.keyboard.press('KeyM');
  ok('живой голос услышан', said.length > 20, said);
  await nap(3500);
  if (await page.evaluate(() => !!document.querySelector('.scene.on .which.ask'))) {
    ok('букву блока не расслышала и спросила «Какой блок?»', true);
    await page.keyboard.press('ArrowRight'); // стрелка выбирает блок Б
    await nap(2500);
  }
  ok('записи готовы', (await rows(page)) > 2, await text(page, '.got'));
});
if (askWav)
  await go(askWav, async (page) => {
    await open(page, 'boss', 1);
    await page.keyboard.press('KeyM');
    let big = '';
    for (let i = 0; i < 100 && !big; i += 1) {
      await nap(250);
      big = (await text(page, '.answer.is .big')) || (await text(page, '.answer.is .ans-text'));
    }
    ok('вопрос голосом', !!big, `${await page.evaluate(() => document.querySelector('textarea.q')?.value)} → ${big}`);
  });
console.log(bad ? `СБОЕВ: ${bad}` : 'всё прошло');
process.exit(bad ? 1 : 0);
