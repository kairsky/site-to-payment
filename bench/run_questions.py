"""Экзамен на вопросах директора, которые писал не автор программы.

python -m bench.run_questions director dev show     ошибки части, на которой программу дорабатывали
python -m bench.run_questions director2 final       только итог части, которую до замера никто не открывал
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

from s2p.day import Day

FOLDER = Path(__file__).resolve().parent / "questions"


def flat(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\u00a0", " ").replace("\u202f", " ").lower().replace("ё", "е"))


def passed(item: dict, a) -> bool:
    """Верно: в ответе есть всё, что должно быть. На вопрос без данных верный ответ один: «этого нет»."""
    if not item["known"]:
        return (
            a is None or a.intent == "none" or not a.big and "сегодня не было" in a.text
        )  # «Документа № 100 сегодня не было»
    if a is None or a.intent == "none":
        return False
    said = flat(" ".join([a.big or "", a.text, *(f"{r['title']} {r['value']} {r['note']}" for r in a.rows)]))
    return all(any(flat(x) in said for x in m.split("|")) for m in item["must"])


def run(name: str, part: str, show: bool, answer) -> tuple[int, int]:
    day = Day()
    day.morning()
    items = [x for x in json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8")) if x["part"] == part]
    good = 0
    kinds: dict[str, list[int]] = {}
    for x in items:
        try:
            a = answer(x["q"], day)
            ok = passed(x, a)
        except Exception as e:  # упавший ответ тоже ошибка
            a, ok = None, False
            if show:
                print("ОШИБКА КОДА", type(e).__name__, e)
        good += ok
        for k in (
            x["lang"],
            "нет в данных" if not x["known"] else "есть в данных",
            "не ответила"
            if not ok and x["known"] and (a is None or a.intent == "none")
            else "ответила не то"
            if not ok
            else "верно",
        ):
            kinds.setdefault(k, [0, 0])
            kinds[k][0] += ok
            kinds[k][1] += 1
        if show and not ok:
            print(
                f"\n{x['id']} [{x['lang']}] {x['q']}\n   нужно: {x['must'] or 'честный отказ'}  ({x['why']})\n   ответ: {'НЕТ' if a is None else f'[{a.intent}] {a.big} | {a.text}'}"
            )
    print(
        f"\n{name}, {part}: {good} из {len(items)}; "
        + ", ".join(
            f"{k} {v[0]}/{v[1]}" if k not in ("не ответила", "ответила не то", "верно") else f"{k} {v[1]}"
            for k, v in kinds.items()
        )
    )
    return good, len(items)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    old = next((a[4:] for a in sys.argv if a.startswith("old=")), None)
    if old:  # прежняя версия правил, для сравнения
        spec = importlib.util.spec_from_file_location("s2p.ask_old", old)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["s2p.ask_old"] = mod
        spec.loader.exec_module(mod)
        fn = mod.answer
    else:
        from s2p.ask import answer as fn
    run(sys.argv[1], sys.argv[2], "show" in sys.argv, fn)
