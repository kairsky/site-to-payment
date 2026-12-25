// Разовая проверка в браузере: node scripts/probe.mjs 'js, который вернёт значение' [файл для снимка] [ширина] [высота]
import puppeteer from 'puppeteer-core';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const [code, shot, W = '1600', H = '900'] = process.argv.slice(2);
const dir = mkdtempSync(path.join(tmpdir(), 's2p-probe-'));
const b = await puppeteer.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  userDataDir: dir,
  args: [
    '--enable-gpu',
    '--use-angle=d3d11',
    '--ignore-gpu-blocklist',
    '--hide-scrollbars',
    '--autoplay-policy=no-user-gesture-required',
  ],
  defaultViewport: { width: +W, height: +H },
});
try {
  const p = await b.newPage();
  p.on('console', (m) => {
    if (!/X3595|GPU stall|REFUSED/.test(m.text())) console.log(m.type(), m.text().slice(0, 900));
  });
  p.on('pageerror', (e) => console.log('ОШИБКА', (e.stack || e.message).slice(0, 900)));
  await p.goto(`${pathToFileURL(path.resolve('dist/show.html')).href}?test=1`, { waitUntil: 'load' });
  await p.waitForFunction('window.__ready === true', { timeout: 30000 });
  const r = await p.evaluate(`(async()=>{const ctx=window.__ctx, st=ctx.world.stage, go=window.__go;${code}})()`);
  console.log(JSON.stringify(r, null, 1));
  if (shot) await p.screenshot({ path: shot, type: 'jpeg', quality: 88 });
} finally {
  await b.close();
  try {
    rmSync(dir, { recursive: true, force: true });
  } catch {
    /* позже */
  }
}
