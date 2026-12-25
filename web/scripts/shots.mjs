// Снимки шагов показа: node scripts/shots.mjs <папка> [start.0,voice.1,…] [ширина] [высота]
import puppeteer from 'puppeteer-core';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [out, only = '', W = '1600', H = '900'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const dir = mkdtempSync(path.join(tmpdir(), 's2p-shots-'));
const b = await puppeteer.launch({
  executablePath: process.env.BROWSER || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  userDataDir: dir,
  args: ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--hide-scrollbars'],
  defaultViewport: { width: +W, height: +H },
});
let bad = 0;
try {
  const p = await b.newPage();
  p.on('console', (m) => {
    if (['error', 'warn'].includes(m.type()) && !/X3595|GPU stall|ERR_CONNECTION_REFUSED/.test(m.text())) {
      bad += 1;
      console.log(m.type(), m.text().slice(0, 700));
    }
  });
  p.on('pageerror', (e) => {
    bad += 1;
    console.log('ОШИБКА', (e.stack || e.message).slice(0, 700));
  });
  await p.goto(`${pathToFileURL(path.resolve('dist/show.html')).href}?test=1`, { waitUntil: 'load' });
  await p.waitForFunction('window.__ready === true', { timeout: 30000 });
  const all = await p.evaluate(() => window.__deck.list.map(([i, j]) => `${window.__deck.scenes[i].id}.${j}`));
  const pick = only ? only.split(',') : all;
  for (const k of pick) {
    const [id, j] = k.split('.');
    await p.evaluate((a, c, s) => window.__go(a, +c, s), id, j, k === 'papers.1' ? 9 : 5);
    await new Promise((r) => {
      setTimeout(r, 900);
    });
    await p.evaluate(() => {
      window.__ctx.world.stage.render();
    });
    await p.screenshot({
      path: path.join(out, `${String(all.indexOf(k)).padStart(2, '0')}-${k}.jpg`),
      type: 'jpeg',
      quality: 88,
    });
  }
  console.log(`снято ${pick.length}, ошибок ${bad}`);
} finally {
  await b.close();
  try {
    rmSync(dir, { recursive: true, force: true });
  } catch {
    /* освободится позже */
  }
}
process.exitCode = bad ? 1 : 0;
