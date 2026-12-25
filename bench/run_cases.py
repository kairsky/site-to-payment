"""Замер: модель читает, правила сверяют, результат сравниваем с тем, что спрятали.

python -m bench.run_cases read   читает и пишет bench/read.json
python -m bench.run_cases score  считает по готовому чтению
python -m bench.run_cases truth  сверка на верных данных: проверяет сами правила
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from s2p.checks import Contract, Known, check, money, place
from s2p.schema import Doc, Line
from s2p.site import Site

B = Path(__file__).resolve().parent
FIELDS = ["type", "number", "date", "supplier", "bin", "iban", "contract", "vat", "total", "advance", "to_pay"]


def known_for(c: dict, d: Doc) -> Known:
    """С чем сверять именно этот документ: свой договор, своя площадка, свои накладные."""
    k = c["contract"]
    con = Contract(
        k["no"],
        k["supplier"],
        k["bin"],
        k["iban"],
        "o",
        date(2026, 1, 1),
        date(2027, 12, 31),
        k["advance"],
        k["prices"],
    )
    site = Site(
        {
            "id": "o",
            "name": "Объект",
            "due": "2027-12-31",
            "blocks": [{"id": b, "floors": 4, "plan": {}, "roof": 5000} for b in "АБВ"],
        },
        date(2026, 9, 24),
    )
    for s in c["site"]:
        b, fl, kind = place(
            Line(
                name={
                    "masonry": "кладка",
                    "plaster": "штукатурка",
                    "screed": "стяжка",
                    "roof": "кровля",
                    "windows": "окна",
                    "facade": "фасад",
                }[s["kind"]],
                place=s["place"],
                unit="",
                qty=0,
                price=0,
                sum=0,
            )
        )
        for f in fl or [None]:
            site.done[b, f, kind] = s["have"] / max(1, len(fl))
            site.plan[b, f, kind] = s["have"] * 3
    docs = []
    if c["came"]:
        docs.append(
            Doc(
                type="waybill",
                number="н1",
                date="2026-05-01",
                supplier=k["supplier"],
                bin=k["bin"],
                contract=k["no"],
                lines=[Line(name=x["name"], unit=x["unit"], qty=x["qty"], price=0, sum=0) for x in c["came"]],
                total=0,
            )
        )
    if c["bad"] == "duplicate":
        docs.append(Doc(**c["doc"]))
    return Known({k["no"]: con}, {"o": site}, [*docs, d], today=date(2026, 9, 24))


def loose(v):
    return re.sub(r"[\s«»\"'.,№xх×*-]+", "", str(v)).lower().replace("ё", "е") if isinstance(v, str) else v


def compare(w: Doc, d: Doc) -> tuple[int, int, list[str]]:
    ok = tot = 0
    bad = []

    def one(name, a, b):
        nonlocal ok, tot
        tot += 1
        same = (
            abs((a or 0) - (b or 0)) < 0.005
            if isinstance(a, float) or isinstance(b, float)
            else loose(a or "") == loose(b or "")
        )
        ok += same
        if not same:
            bad.append(f"{name}: {b!r} вместо {a!r}")

    for f in FIELDS:
        one(f, getattr(w, f), getattr(d, f))
    if len(w.lines) != len(d.lines):
        bad.append(f"строк {len(d.lines)} вместо {len(w.lines)}")
    for i, x in enumerate(w.lines):
        y = d.lines[i] if i < len(d.lines) else None
        for f in ("name", "place", "unit", "qty", "price", "sum"):
            one(f, getattr(x, f), getattr(y, f) if y else "нет строки")
    return ok, tot, bad


MONEY = {
    "number",
    "date",
    "bin",
    "iban",
    "contract",
    "total",
    "advance",
    "to_pay",
    "qty",
    "price",
    "sum",
}  # поля, от которых зависит платёж


def score(cases: list[dict], docs: dict[int, tuple[Doc, float]], loud: bool = True) -> dict:
    """Каждому документу один исход. Ошибка на деньги: caught или missed. Ошибки нет: clean, asked (спросил человека), false (остановил зря), misread (пропустил с неверной цифрой)."""
    ok = tot = 0
    sec, notes, marks = [], [], {}
    for c in cases:
        d, t = docs[c["id"]]
        sec.append(t)
        a, b, bad = compare(Doc(**c["doc"]), d)
        ok, tot = ok + a, tot + b
        found = check(d, known_for(c, d)).findings
        got = [f.code for f in found]
        if c["bad"] and c["bad"] != "unsure":
            m = "caught" if c["bad"] in got else "missed"
            if m == "caught" and set(got) - {c["bad"], "unsure", "vat"}:
                notes.append(f"лишнее к найденному {c['file']} {c['bad']}: {got} {bad[:3]}")
        elif got:
            m = "asked" if all(f.severity == "ask" for f in found) else "false"
        else:  # сюда же попадают снимки с бликом: суммы в них верные, вопрос в том, прочитаны ли они
            m = "misread" if any(x.split(":")[0] in MONEY and not _tiny(x) for x in bad) else "clean"
        marks[c["id"]] = m
        if m not in ("caught", "clean"):
            notes.append(f"{m.upper()} {c['file']} {c['bad'] or ''}: {got} {bad[:3]}")
        elif bad and loud and m == "clean":
            notes.append(f"поле {c['file']} ({c['media']}): {bad[:3]}")
    n = Counter(marks.values())
    glare = [c["id"] for c in cases if c["bad"] == "unsure"]
    res = {
        "docs": len(cases),
        "fields": tot,
        "fields_ok": ok,
        "planted": n["caught"] + n["missed"],
        "caught": n["caught"],
        "clean": len(cases) - n["caught"] - n["missed"],
        "clean_ok": n["clean"],
        "asked": n["asked"],
        "false": n["false"],
        "misread": n["misread"],
        "glare": len(glare),
        "glare_ok": sum(marks[i] == "clean" for i in glare),
        "sec": round(sum(sec) / len(sec), 2),
    }
    if loud:
        print("\n".join(notes))
    print(json.dumps(res, ensure_ascii=False))
    return {**res, "cases": marks}


def _tiny(note: str) -> bool:
    """Расхождение меньше тенге: «1902196.0 вместо 1902196.5» на платёж не влияет."""
    v = re.findall(r"-?\d+(?:\.\d+)?", note.split(":", 1)[1])
    return len(v) == 2 and abs(float(v[0]) - float(v[1])) <= 1


def main() -> None:
    cases = json.loads((B / "cases.json").read_text(encoding="utf-8"))
    mode = sys.argv[1]
    if mode == "truth":
        for c in cases:
            if c["bad"] == "unsure":
                c["doc"]["unsure"] = ["количество"]
        score(cases, {c["id"]: (Doc(**c["doc"]), 0.0) for c in cases})
        return
    if mode == "read":
        from s2p.read_docs import Reader

        R = Reader()

        def one(c):
            t = time.time()
            try:
                return c["id"], R.read(B / "cases" / c["file"]).model_dump(), round(time.time() - t, 2)
            except Exception as e:  # замер не должен падать из-за одного файла
                return c["id"], repr(e)[:200], round(time.time() - t, 2)

        t0 = time.time()
        with ThreadPoolExecutor(2) as ex:
            out = list(ex.map(one, cases))
        (B / "read.json").write_text(
            json.dumps({"wall": round(time.time() - t0, 1), "docs": out}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
    raw = json.loads((B / "read.json").read_text(encoding="utf-8"))
    empty = lambda e: Doc(type="invoice", number="", date="", supplier="", bin="", lines=[], total=0, unsure=["номер"])
    res = score(cases, {i: (Doc(**d) if isinstance(d, dict) else empty(d), s) for i, d, s in raw["docs"]})
    res["wall"] = raw["wall"]
    (B / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
