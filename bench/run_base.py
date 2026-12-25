"""Вопросы к живой базе: запрос пишет модель, верный ответ считает запрос, написанный руками.

python -m bench.run_base dev show      вопросы, на которых подсказку для модели дорабатывали
python -m bench.run_base fresh         вопросы, которых при доработке не было
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg

from s2p.ask_sql import ask_database
from s2p.schema import Doc
from s2p.store import DSN, fresh

ROOT = Path(__file__).resolve().parent.parent


def fill(name: str) -> str:
    """Чистая база с одним днём стройки: отчёт прораба и 46 документов."""
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute(f"drop database if exists {name} with (force)")
        c.execute(f"create database {name}")
    s = fresh(DSN.rsplit("/", 1)[0] + "/" + name)
    text = "блок б второй этаж кладку закончили сорок восемь кубов кран стоял два часа из за ветра завтра нужно двадцать поддонов газоблока"
    s.add_report("school", text, "прораб", date(2026, 9, 24))
    for t in json.loads((ROOT / "data" / "day" / "truth.json").read_text(encoding="utf-8")):
        d = Doc(**t["doc"])
        if t["bad"] == "unsure":
            d.unsure = ["количество"]
        s.add_doc(d, t["file"])
    s.db.close()
    return DSN.replace("s2p:s2p@", "reader:reader@").rsplit("/", 1)[0] + "/" + name


def plain(v) -> str:
    """1200.00, 1200 и «1 200» это одно число."""
    if isinstance(v, datetime):
        v = v.date()
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return f"{float(v):.2f}"
    return str(v).strip().lower()


def right(want: list[tuple], got: list[dict]) -> bool:
    """Верно: каждая строка верного ответа нашлась среди строк модели и лишних строк почти нет."""
    if not got:  # пустой список на «сколько» это тоже ноль
        return not want or want == [(0,)]
    rows = [{plain(x) for x in r.values()} for r in got]

    def has(cell: str, row: set[str]) -> bool:
        if cell in row or any(cell in x for x in row if len(cell) > 3):
            return True
        try:  # проценты и доли: 66,7 вместо 67 тоже верно
            return any(
                abs(float(cell) - float(x) * k) < 0.51 for x in row if x.replace(".", "").isdigit() for k in (1, 100)
            )
        except ValueError:
            return False

    found = all(any(all(has(plain(c), r) for c in w) for r in rows) for w in want)
    first = len(want) == 1 and all(
        has(plain(c), rows[0]) for c in want[0]
    )  # «кому больше всего»: список, где верный первый
    return found and (len(got) <= max(len(want) + 2, 3) or first)


def main(part: str, show: bool) -> None:
    dsn = fill("s2p_ask")
    items = [
        x
        for x in json.loads((ROOT / "bench" / "questions" / "base.json").read_text(encoding="utf-8"))
        if x["part"] == part
    ]

    def one(x: dict) -> tuple[bool, float, str]:
        with psycopg.connect(dsn, autocommit=True) as c:
            want = c.execute(x["truth"]).fetchall()
        t = time.time()
        a = ask_database(x["q"], dsn)
        spent, ok = time.time() - t, right(want, a["rows"])
        said = f"{'верно ' if ok else 'ОШИБКА'} {x['q']} | {' '.join(a['sql'].split())[:400]}"
        if not ok:
            got = a.get("error") or [[plain(v) for v in r.values()] for r in a["rows"]][:6]
            said += f"\n       надо: {[[plain(v) for v in w] for w in want][:6]} | вышло: {got}"
        return ok, spent, said

    done = [one(x) for x in items]
    print(*(said for ok, _, said in done if show or not ok), sep="\n")
    spent = [s for _, s, _ in done]
    print(
        f"{part}: верно {sum(ok for ok, _, _ in done)} из {len(items)}, в среднем {sum(spent) / len(spent):.1f} с, самый долгий {max(spent):.1f} с"
    )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fresh", "show" in sys.argv)
