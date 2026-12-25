"""Читает документы дня моделью и сравнивает с правдой. python -m bench.read_day [сколько] [потоков]"""

import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
from s2p.read_docs import Reader, text_of
from s2p.schema import Doc

D = Path("data/day")
truth = json.loads((D / "truth.json").read_text(encoding="utf-8"))
pick = (
    [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 and sys.argv[1] != "all" else [t["id"] for t in truth]
)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 1
R = Reader()


def one(t):
    t0 = time.time()
    try:
        d = R.read(D / "files" / t["file"])
    except Exception as e:
        return t, None, time.time() - t0, repr(e)[:200]
    return t, d, time.time() - t0, ""


FIELDS = ["type", "number", "date", "supplier", "bin", "iban", "contract", "vat", "total", "advance", "to_pay"]
t0 = time.time()
ok = tot = 0
res = []
with ThreadPoolExecutor(n) as ex:
    for t, d, sec, err in ex.map(one, [t for t in truth if t["id"] in pick]):
        w = Doc(**t["doc"])
        bad = []
        if d:
            res.append({"id": t["id"], "sec": round(sec, 2), "doc": d.model_dump()})
            for f in FIELDS:
                a, b = getattr(w, f), getattr(d, f)
                tot += 1
                same = (a or 0) == (b or 0) if isinstance(a, float) or a is None else a == b
                ok += same
                if not same:
                    bad.append(f"{f}: {b!r} вместо {a!r}")
            if len(w.lines) != len(d.lines):
                bad.append(f"строк {len(d.lines)} вместо {len(w.lines)}")
            for x, y in zip(w.lines, d.lines):
                for f in ("name", "place", "unit", "qty", "price", "sum"):
                    a, b = getattr(x, f), getattr(y, f)
                    tot += 1
                    ok += a == b
                    if a != b:
                        bad.append(f"{f}: {b!r} вместо {a!r}")
        print(
            f"{t['file']:32} {sec:5.1f} с  {'текст' if text_of(D / 'files' / t['file']) else 'фото '}  {err or ('; '.join(bad) if bad else 'верно')}{'  unsure=' + str(d.unsure) if d and d.unsure else ''}"
        )
print(f"полей верно {ok} из {tot}; всего {time.time() - t0:.1f} с")
if len(pick) == len(truth):
    (D / "read.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
