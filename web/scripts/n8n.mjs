// Проходит процесс n8n как человек: загружает акт в форму, читает письмо, принимает решение. Потом снимает схему с отметками выполнения.
// node scripts/n8n.mjs <файл документа> <папка снимков> [адрес n8n]
import puppeteer from 'puppeteer-core';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

const [file, out, base = 'http://127.0.0.1:5679'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const dir = mkdtempSync(path.join(tmpdir(), 's2p-n8n-'));
const b = await puppeteer.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  userDataDir: dir,
  args: ['--lang=ru', '--hide-scrollbars'],
  defaultViewport: { width: 1600, height: 900, deviceScaleFactor: 2 },
});
const shot = (p, n) => p.screenshot({ path: path.join(out, `${n}.png`) });
const wait = (ms) =>
  new Promise((r) => {
    setTimeout(r, ms);
  });
try {
  const p = await b.newPage();
  p.setDefaultTimeout(20000);
  await p.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }]);
  await p.evaluateOnNewDocument(() => {
    try {
      localStorage.setItem('N8N_THEME', 'light');
    } catch {
      /* пустая страница */
    }
  });
  if (process.env.N8N_PASS) {
    // вход владельца: первый запуск создаёт его, следующий входит
    await p.goto(`${base}/healthz`);
    const r = await p.evaluate(async (pass) => {
      const post = (u, d) =>
        fetch(u, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(d) }).then(
          async (x) => [x.status, (await x.text()).slice(0, 200)],
        );
      const who = { email: 'owner@example.com', password: pass };
      const a = await post('/rest/owner/setup', { ...who, firstName: 'Владелец', lastName: 'Процесса' });
      return a[0] < 300 ? a : post('/rest/login', { emailOrLdapLoginId: who.email, password: pass });
    }, process.env.N8N_PASS);
    console.log('вход', r[0], r[0] < 300 ? '' : r[1]);
  }
  if (file !== '-') {
    const f = await b.newPage();
    await f.setViewport({ width: 900, height: 900, deviceScaleFactor: 2 });
    f.setDefaultTimeout(20000);
    await f.goto(`${base}/form/document`, { waitUntil: 'networkidle2' });
    await shot(f, 'form-1');
    const input = await f.waitForSelector('input[type=file]');
    await input.uploadFile(file);
    await wait(300);
    const t = Date.now();
    await f.evaluate(() => document.querySelector('#submit-btn, button[type=submit], .btn')?.click());
    await f.waitForFunction(() => /расхожд|Всё сошлось/i.test(document.body.innerText), { timeout: 30000 });
    console.log('ответ через', ((Date.now() - t) / 1000).toFixed(1), 'с');
    await wait(600);
    await shot(f, 'form-2');
    if (await f.$('.multiselect-checkbox')) {
      await f.click('.multiselect-checkbox');
      await f.evaluate(() => document.querySelector('#submit-btn, button[type=submit], .btn')?.click());
      await wait(3500);
      await shot(f, 'form-3');
    }
    console.log((await f.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 300));
    await f.close();
  }
  const ex = await p.evaluate(async () =>
    (
      await (
        await fetch(`/rest/executions?limit=3&filter=${encodeURIComponent('{"workflowId":"s2pDocuments0001"}')}`)
      ).json()
    ).data?.results?.map((x) => [x.id, x.status]),
  );
  console.log('запуски', JSON.stringify(ex));
  if (ex?.length) {
    await p.goto(`${base}/workflow/s2pDocuments0001/executions/${ex[0][0]}`, { waitUntil: 'networkidle2' });
    await wait(3500);
    await shot(p, 'execution');
    const box = await p.evaluate(() => {
      const q = [...document.querySelectorAll('.vue-flow__node')]
        .map((e) => e.getBoundingClientRect())
        .filter((e) => e.width);
      return {
        x: Math.min(...q.map((e) => e.left)),
        y: Math.min(...q.map((e) => e.top)),
        r: Math.max(...q.map((e) => e.right)),
        b: Math.max(...q.map((e) => e.bottom)),
      };
    });
    await p.screenshot({
      path: path.join(out, 'flow.png'),
      clip: { x: box.x, y: box.y, width: box.r - box.x, height: box.b - box.y },
    });
  }
  await p.goto(`${base}/workflow/s2pDocuments0001`, { waitUntil: 'networkidle2' });
  await wait(2500);
  await shot(p, 'editor');
} finally {
  await b.close();
  try {
    rmSync(dir, { recursive: true, force: true });
  } catch {
    /* позже */
  }
}
