// Снимки ответов директору: по одному на вопрос.
import puppeteer from 'puppeteer-core';
const out = process.argv[2];
const qs = process.argv.slice(3);
const b = await puppeteer.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--hide-scrollbars', '--mute-audio'],
  defaultViewport: { width: 1920, height: 1080 },
});
const p = await b.newPage();
const errs = [];
p.on('pageerror', (e) => errs.push(e.message));
p.on('console', (m) => {
  if (m.type() === 'error') errs.push(m.text());
});
await p.goto('http://127.0.0.1:8777', { waitUntil: 'load' });
await p.waitForFunction(() => window.__ready === true, { timeout: 20000 });
await p.evaluate(() => window.__deck.go(window.__deck.at('boss', 1)));
await new Promise((r) => setTimeout(r, 1500));
for (const [i, q] of qs.entries()) {
  await p.click('.scene.on .q');
  await p.evaluate(() => {
    document.querySelector('.scene.on .q').value = '';
  });
  await p.keyboard.type(q);
  await p.keyboard.press('Enter');
  await new Promise((r) => setTimeout(r, 2600));
  await p.screenshot({ path: `${out}/q${i}.jpg`, type: 'jpeg', quality: 80 });
}
console.log(errs.length ? errs.join('|') : 'ошибок нет');
await b.close();
