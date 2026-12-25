// Печатает страницы: на входе JSON [{html, pdf, png}]. Три браузера, у каждого одна вкладка: фоновые вкладки снимков не делают.
import puppeteer from 'puppeteer-core';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
let raw = '';
for await (const c of process.stdin) raw += c;
const jobs = JSON.parse(raw);
let i = 0;
const work = async () => {
  const dir = mkdtempSync(path.join(tmpdir(), 's2p-print-'));
  const browser = await puppeteer.launch({
    executablePath: process.env.BROWSER || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    userDataDir: dir,
  });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 794, height: 1123, deviceScaleFactor: 2 });
    while (i < jobs.length) {
      const j = jobs[i];
      i += 1;
      await page.setContent(j.html, { waitUntil: 'load' });
      if (j.png)
        await page.screenshot({ path: j.png, clip: { x: 0, y: 0, width: 794, height: 1123 }, optimizeForSpeed: true });
      if (j.pdf) await page.pdf({ path: j.pdf, format: 'A4', printBackground: true });
    }
  } finally {
    await browser.close();
    try {
      rmSync(dir, { recursive: true, force: true });
    } catch {
      /* освободится позже */
    }
  }
};
await Promise.all([work(), work(), work()]);
