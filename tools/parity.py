"""Считает день на сервере для многих разных утренних отчётов. web/test/parity.test.mjs сравнивает это с расчётом в браузере."""

import json
import sys
from pathlib import Path

from s2p.day import Day

ROOT = Path(__file__).resolve().parent.parent


def one(text: str | None) -> dict:
    d = Day()
    if text:
        d.say("school", text)
    d.morning(skip_main=bool(text) and any(w.block == "Б" and w.kind == "masonry" for w in d.said[0].report.works))
    return {
        "text": text,
        "main": d.said[0].report.as_dict() if text else None,
        "changes": [[[c.block, c.floor, c.kind, c.before, c.after, c.plan] for c in s.changes] for s in d.said],
        "verdicts": [
            {
                "status": v.status,
                "due": v.due,
                "pay": v.pay,
                "hold": v.hold,
                "findings": [
                    [f.code, f.severity, f.title, f.doc_says, f.truth_says, f.source, f.amount] for f in v.findings
                ],
            }
            for v in d.verdicts()
        ],
        "late": [[x["block"], x["floor"], x["kind"], x["days"], x["left"]] for x in d.known.sites["school"].late()],
    }


if __name__ == "__main__":
    texts = [None] + [
        c["text"] for c in json.loads((ROOT / "tests" / "data" / "phrases.json").read_text(encoding="utf-8"))
    ]
    texts += [
        f"блок б {f} этаж кладка {q} кубов" for f in ("первый", "второй", "третий") for q in (1, 31, 48, 62.5, 124, 300)
    ] + [
        "блок б третий этаж кладку закончили",
        "блок б кладка 200 кубов",
        "спортзал кладка 40 кубов",
        "блок а третий этаж 7 окон",
    ]
    Path(sys.argv[1]).write_text(json.dumps([one(t) for t in texts], ensure_ascii=False), encoding="utf-8")
    print(len(texts))
