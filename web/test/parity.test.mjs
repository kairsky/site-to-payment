// Браузер и сервер считают одно и то же: node test/parity.test.mjs
// Сервер (Python) сверяет документы дня для двухсот разных утренних отчётов, здесь это повторяет код показа.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

const root = path.resolve('..');
const dir = mkdtempSync(path.join(tmpdir(), 's2p-parity-'));
const py =
  process.env.PYTHON || path.join(root, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
let bad = 0;
const same = (a, b) =>
  typeof a === 'number' && typeof b === 'number'
    ? Math.abs(a - b) < 0.011
    : Array.isArray(a) && Array.isArray(b)
      ? a.length === b.length && a.every((x, i) => same(x, b[i]))
      : a === b || (a ?? null) === (b ?? null);
const check = (what, a, b, text) => {
  if (same(a, b)) return;
  bad += 1;
  if (bad < 12)
    console.log(`РАСХОЖДЕНИЕ, ${what}: «${text}»\n  сервер  ${JSON.stringify(a)}\n  браузер ${JSON.stringify(b)}`);
};

try {
  const out = path.join(dir, 'server.json');
  execFileSync(py, ['-m', 'tools.parity', out], { cwd: root, stdio: ['ignore', 'ignore', 'inherit'] });
  const lib = path.join(dir, 'state.mjs');
  await build({
    stdin: {
      contents:
        "export { State } from './src/state.js'; export { SiteModel } from './src/model.js'; import spec from './src/data/object.json'; export { spec };",
      resolveDir: '.',
      loader: 'js',
    },
    bundle: true,
    format: 'esm',
    outfile: lib,
    logLevel: 'error',
  });
  const { State, SiteModel, spec } = await import(pathToFileURL(lib).href);
  const list = JSON.parse(readFileSync(out, 'utf8'));
  let n = 0;
  for (const c of list) {
    const world = { models: Object.fromEntries(spec.objects.map((o) => [o.id, new SiteModel(o)])) };
    const st = new State(world);
    if (c.main) st.heard(c.text, c.main);
    const day = st.morning();
    check(
      'что изменилось на площадке',
      c.changes,
      day.map((x) => x.changes.map((q) => [q.block, q.floor, q.kind, q.before, q.after, q.plan])),
      c.text,
    );
    st.verdicts().forEach((v, i) => {
      const p = c.verdicts[i];
      check(`документ ${i + 1}, решение`, [p.status, p.due, p.pay, p.hold], [v.status, v.due, v.pay, v.hold], c.text);
      check(
        `документ ${i + 1}, замечания`,
        p.findings,
        v.findings.map((f) => [f.code, f.severity, f.title, f.doc_says, f.truth_says, f.source, f.amount]),
        c.text,
      );
      n += 1;
    });
    check(
      'отставания',
      c.late,
      world.models.school.late(st.day.today).map((x) => [x.block, x.floor ?? null, x.kind, x.days, x.left]),
      c.text,
    );
  }
  console.log(bad ? `расхождений: ${bad}` : `совпало: ${list.length} отчётов, ${n} проверок документов`);
} finally {
  rmSync(dir, { recursive: true, force: true });
}
process.exitCode = bad ? 1 : 0;
