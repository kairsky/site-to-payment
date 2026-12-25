// Как отвечает показ без сервера: node test/nearest.mjs [show]. Вопросы берём из bench/questions.
import { build } from 'esbuild';
import { readFileSync, readdirSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

globalThis.location = { host: '' };
const dir = mkdtempSync(path.join(tmpdir(), 's2p-near-'));
const out = path.join(dir, 'api.mjs');
await build({
  entryPoints: ['src/api.js'],
  bundle: true,
  format: 'esm',
  outfile: out,
  loader: { '.mp3': 'empty' },
  logLevel: 'error',
});
const { nearest } = await import(pathToFileURL(out).href);
const flat = (t) =>
  t
    .replace(/[\u00a0\u202f]/g, ' ')
    .toLowerCase()
    .replace(/ё/g, 'е')
    .replace(/\s+/g, ' ');
let good = 0;
let all = 0;
let mute = 0;
for (const f of readdirSync('../bench/questions'))
  for (const x of JSON.parse(readFileSync(`../bench/questions/${f}`, 'utf8'))) {
    const a = nearest(x.q);
    const said =
      a && a.intent !== 'none'
        ? flat([a.big || '', a.text, ...a.rows.map((r) => `${r.title} ${r.value} ${r.note}`)].join(' '))
        : '';
    const ok = x.known ? !!said && x.must.every((m) => m.split('|').some((v) => said.includes(flat(v)))) : !said;
    all += 1;
    good += ok;
    if (!ok && !a) mute += 1;
    if (!ok && process.argv[2]) console.log(x.id, x.q, '→', a ? `[${a.intent}] ${a.text.slice(0, 110)}` : 'нет');
  }
console.log(
  `без сервера верно ${good} из ${all}, попросила спросить иначе ${mute}, ответила не то ${all - good - mute}`,
);
