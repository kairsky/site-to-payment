// Собирает показ в один файл: шрифты, картинки, звук, данные и код внутри. Интернет не нужен.
import { build } from 'esbuild';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fonts } from './fonts.mjs';

const LICENSE =
  '<!-- three.js: MIT. Шрифты Geologica и Golos Text: SIL OFL 1.1. Голоса записи: Piper, dmitri (CC0) и issai (CC BY 4.0). -->';
// страница обращается только к серверу на этом же компьютере
const CSP =
  "default-src 'none'; script-src 'unsafe-inline' blob:; worker-src blob:; style-src 'unsafe-inline'; img-src data: blob: 'self'; font-src data:; media-src data: blob:; connect-src 'self' http://127.0.0.1:* ws://127.0.0.1:* http://localhost:* ws://localhost:* data: blob:";

const ICON =
  "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='#16181b'/><path d='M8 26V9h14M8 9l5-4 13 4M12 26V9M22 9v5' fill='none' stroke='#ffb81f' stroke-width='2.4' stroke-linejoin='round' stroke-linecap='round'/><path d='M18.5 15h7v5h-7z' fill='#ffb81f'/></svg>"; // башенный кран: значок окна

/** Папки personal может не быть: тогда показ собирается без личных листов и заметок. */
const personal = {
  name: 'personal',
  setup(b) {
    if (existsSync('personal/index.js')) return;
    b.onResolve({ filter: /personal\/index\.js$/ }, () => ({ path: 'personal', namespace: 'empty' }));
    b.onLoad({ filter: /.*/, namespace: 'empty' }, () => ({ contents: 'export default {};' }));
  },
};

export async function page(entry, css, title, minify = true) {
  const r = await build({
    entryPoints: [entry],
    bundle: true,
    write: false,
    format: 'iife',
    target: 'chrome110',
    minify,
    legalComments: 'none',
    plugins: [personal],
    charset: 'utf8',
    loader: { '.jpg': 'dataurl', '.png': 'dataurl', '.mp3': 'dataurl', '.json': 'json' },
  });
  const style = (
    await build({
      stdin: { contents: css.map((f) => readFileSync(f, 'utf8')).join('\n'), loader: 'css' },
      write: false,
      minify,
      target: 'chrome110',
    })
  ).outputFiles[0].text;
  const js = r.outputFiles[0].text.replace(/<\/script/gi, '<\\/script');
  return `<!doctype html>\n${LICENSE}\n<html lang="ru" data-tone="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="${CSP}"><link rel="icon" href="data:image/svg+xml,${encodeURIComponent(ICON)}"><title>${title}</title><style>${fonts}\n${style}</style></head><body><main id="app"></main><script>${js}</script></body></html>`;
}

if (process.argv[1]?.endsWith('build.mjs')) {
  mkdirSync('dist', { recursive: true });
  const t = Date.now();
  const html = await page(
    'src/main.js',
    ['src/styles.css', 'personal/styles.css'].filter(existsSync),
    'Один день стройки школы',
  );
  writeFileSync('dist/show.html', html);
  console.log(`dist/show.html ${(Buffer.byteLength(html) / 1048576).toFixed(2)} МБ, ${Date.now() - t} мс`);
}
