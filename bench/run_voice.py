"""Замер голоса: python -m bench.run_voice <папка с cases.json и wav> [dev|test|all] [тихо]

Каждая фраза трижды: сам текст, чистая запись и шум площадки, речь громче шума на 10 дБ. Считаем факты: место, работу, объём, людей, простои, заявки.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

from s2p.hear import hear, tidy
from s2p.listen import level
from s2p.voice import RATE, Speech


def site_noise(n: int, rng) -> np.ndarray:
    """Гул с упором на низкие частоты и удары раз в секунду."""
    w = np.fft.rfft(rng.standard_normal(n))
    x = np.fft.irfft(w / np.sqrt(np.arange(len(w)) + 1), n)
    x /= x.std()
    for k in rng.integers(0, max(1, n - 2400), max(1, n // RATE)):
        x[k : k + 2400] += rng.standard_normal(2400) * np.exp(-np.arange(2400) / 400) * 5
    return x / x.std()


def facts(text: str) -> list:
    r = hear(text)
    out = (
        [["work", w.kind, w.block, w.floors, w.qty] for w in r.works]
        + [["stop", s.who if s.who in ("Кран", "Бетононасос") else "Бригада", s.hours] for s in r.stops]
        + [["need", n.name, n.qty] for n in r.needs]
    )
    return out + ([["people", r.people]] if r.people else [])


def main() -> None:
    folder, part = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "all"
    cases = [c for c in json.loads((folder / "cases.json").read_text(encoding="utf-8")) if part in ("all", c["part"])]
    speech, res = Speech(threads=8), {}
    for name, snr in (("text", None), ("clean", None), ("noise", 10)):  # text: только разбор, без звука

        def one(i):
            c, rng = cases[i], np.random.default_rng(1000 + i)
            if name == "text":
                return c["text"], 0.0, 1.0
            x, r = sf.read(folder / f"{c['id']}.wav", dtype="float32")
            x = np.interp(np.arange(0, len(x), r / RATE), np.arange(len(x)), x).astype(np.float32)
            if snr is not None:
                x = x + site_noise(len(x), rng).astype(np.float32) * x.std() / 10 ** (snr / 20)
                x = x / max(1.0, float(np.abs(x).max()))
            t = time.time()
            text = tidy(speech.text(level(x)))
            return text, time.time() - t, len(x) / RATE

        with ThreadPoolExecutor(3) as ex:
            heard = list(ex.map(one, range(len(cases))))
        ok = tot = extra = full = 0
        by = {}
        for c, (text, _, _) in zip(cases, heard):
            got = facts(text)
            hit = [t for t in c["truth"] if t in got]
            more = [g for g in got if g not in c["truth"]]
            good = len(hit) == len(c["truth"]) and not more
            ok, tot, extra, full = ok + len(hit), tot + len(c["truth"]), extra + len(more), full + good
            a = by.setdefault((c["part"], c["lang"]), [0, 0])
            a[0] += good
            a[1] += 1
            if not good and len(sys.argv) < 4:
                print(
                    f"{c['id']} {name}\n   сказано:  {c['text']}\n   услышано: {text}\n   надо: {[t for t in c['truth'] if t not in got]}  лишнее: {more}"
                )
        res[name] = {
            "phrases": len(cases),
            "phrases_ok": full,
            "facts": tot,
            "facts_ok": ok,
            "extra": extra,
            "by": {f"{p}-{l}": v for (p, l), v in by.items()},
            "sec_per_sec": round(sum(h[1] for h in heard) / sum(h[2] for h in heard), 3),
        }
        print(name, json.dumps(res[name], ensure_ascii=False))
    (folder / f"result_{part}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
