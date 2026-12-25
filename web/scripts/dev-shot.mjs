// Снимки сцены при разработке: node scripts/dev-shot.mjs out '[["name","js code"],…]' [ширина] [высота]
import { build } from 'esbuild';
import puppeteer from 'puppeteer-core';
import { mkdtempSync, rmSync, writeFileSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const [out, shots, W = '1600', H = '900'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const dir = mkdtempSync(path.join(tmpdir(), 's2p-dev-'));
const r = await build({
  entryPoints: ['src/dev.js'],
  bundle: true,
  write: false,
  format: 'iife',
  target: 'chrome110',
  loader: { '.json': 'json' },
});
const f = path.join(dir, 'dev.html');
writeFileSync(
  f,
  `<!doctype html><meta charset="utf-8"><style>body{margin:0}div{position:fixed;inset:0}canvas{width:100%;height:100%;display:block}</style><div><canvas id="c"></canvas></div><script>${r.outputFiles[0].text.replace(/<\/script/gi, '<\\/script')}</script>`,
);
const b = await puppeteer.launch({
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  userDataDir: path.join(dir, 'p'),
  args: ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--hide-scrollbars'],
  defaultViewport: { width: +W, height: +H },
});
try {
  const p = await b.newPage();
  p.on('console', (m) => {
    if (m.type() !== 'log' || !/THREE/.test(m.text())) console.log(m.type(), m.text().slice(0, 1500));
  });
  p.on('pageerror', (e) => console.log('ОШИБКА', e.message.slice(0, 1500)));
  const t0 = Date.now();
  await p.goto(pathToFileURL(f).href, { waitUntil: 'load' });
  for (let i = 0; i < 100 && !(await p.evaluate('window.__ready===true')); i += 1)
    await new Promise((q) => {
      setTimeout(q, 100);
    });
  console.log('загрузка', Date.now() - t0, 'мс');
  for (const [n, code] of JSON.parse(shots)) {
    const info = await p.evaluate(
      `(async()=>{${code};const t=performance.now();for(let i=0;i<90;i++)w.stage.step(1/30);const t1=performance.now();for(let i=0;i<5;i++)w.stage.render();w.stage.renderer.getContext().finish();const px=new Uint8Array(4);w.stage.renderer.getContext().readPixels(0,0,1,1,6408,5121,px);const t2=performance.now();const inf=w.stage.renderer.info;return {шаг:+((t1-t)/90).toFixed(2),кадр:+((t2-t1)/5).toFixed(1),вызовов:inf.render.calls,треуг:inf.render.triangles}})()`,
    );
    await p.screenshot({ path: path.join(out, `${n}.jpg`), type: 'jpeg', quality: 90 });
    console.log(n, JSON.stringify(info));
  }
} finally {
  await b.close();
  try {
    rmSync(dir, { recursive: true, force: true });
  } catch {
    /* позже */
  }
}
