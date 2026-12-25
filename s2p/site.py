"""Стройка: что запланировано, что подтвердил прораб и где отстаём."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .hear import KINDS, Report

DATA = Path(__file__).resolve().parent.parent / "data"
COST = {
    "masonry": 48000,
    "slab": 36500,
    "columns": 36500,
    "windows": 168000,
    "plaster": 4200,
    "screed": 3600,
    "roof": 21500,
    "facade": 96000,
}  # тенге за единицу: вес работ в готовности
WHOLE = {"roof", "earth"}  # эти работы принимают на весь блок, без этажей


@dataclass
class Change:
    block: str
    floor: int | None
    kind: str
    before: float
    after: float
    plan: float

    def as_dict(self) -> dict:
        return {**self.__dict__, "unit": KINDS[self.kind][1], "title": KINDS[self.kind][0]}


class Site:
    """Один объект. Объёмы хранятся по блоку, этажу и виду работ."""

    def __init__(self, spec: dict, today: date):
        self.id, self.name, self.today = spec["id"], spec["name"], today
        self.due = date.fromisoformat(spec["due"])
        self.schedule = spec.get("schedule", [])
        self.plan: dict[tuple, float] = {}
        self.done: dict[tuple, float] = {}
        self.floors = {b["id"]: b["floors"] for b in spec["blocks"]}
        for b in spec["blocks"]:
            for kind, qty in b["plan"].items():
                for f in range(1, b["floors"] + 1):
                    self.plan[b["id"], f, kind] = qty
            self.plan[b["id"], None, "roof"] = b["roof"]
        for block, kinds in spec.get("done", {}).items():
            for kind, v in kinds.items():
                for f, qty in enumerate(v, 1) if isinstance(v, list) else [(None, v)]:
                    self.done[block, f, kind] = qty

    def confirmed(self, block: str, floors: list[int], kind: str) -> float:
        keys = [None] if kind in WHOLE else floors or range(1, self.floors.get(block, 0) + 1)
        return sum(self.done.get((block, f, kind), 0) for f in keys)

    def planned(self, block: str, floors: list[int], kind: str) -> float:
        keys = [None] if kind in WHOLE else floors or range(1, self.floors.get(block, 0) + 1)
        return sum(self.plan.get((block, f, kind), 0) for f in keys)

    def apply(self, report: Report) -> list[Change]:
        """Переносит отчёт прораба на объект. Объём без этажа ложится на первый незаконченный."""
        out: list[Change] = []
        only = next(iter(self.floors)) if len(self.floors) == 1 else None  # у башни один блок, его не называют
        for w in report.works:
            if not w.block and only:
                w.block = only
            if w.block not in self.floors:
                continue
            floors = [None] if w.kind in WHOLE else w.floors or self._open_floor(w.block, w.kind)
            floors = [f for f in floors if (w.block, f, w.kind) in self.plan]
            left = w.qty if w.unit == KINDS[w.kind][1] else None
            for i, f in enumerate(floors):
                key = (w.block, f, w.kind)
                had, plan = self.done.get(key, 0), self.plan[key]
                if left is None:
                    now = had if w.state == "start" else plan if w.state == "done" else had
                else:
                    take = left if i == len(floors) - 1 else min(left, plan - had)
                    now, left = min(plan, had + take), max(0.0, left - take)
                if now != had:
                    self.done[key] = now
                    out.append(Change(*key, had, now, plan))
        return out

    def _open_floor(self, block: str, kind: str) -> list[int]:
        for f in range(1, self.floors[block] + 1):
            if self.done.get((block, f, kind), 0) < self.plan.get((block, f, kind), 0):
                return [f]
        return []

    def late(self) -> list[dict]:
        """Работы, срок которых прошёл, а объём не подтверждён. Сначала самые просроченные."""
        out = []
        for s in self.schedule:
            key, end = (s["block"], s["floor"], s["kind"]), date.fromisoformat(s["end"])
            left = self.plan[key] - self.done.get(key, 0)
            if left > 0 and end < self.today:
                out.append(
                    {
                        **s,
                        "title": KINDS[s["kind"]][0],
                        "days": (self.today - end).days,
                        "left": left,
                        "unit": KINDS[s["kind"]][1],
                    }
                )
        return sorted(out, key=lambda x: -x["days"])

    def ready(self) -> float:
        """Готовность в деньгах: доля подтверждённых работ по ценам договоров."""
        total = sum(q * COST.get(k, 0) for (_, _, k), q in self.plan.items())
        return (
            sum(min(q, self.plan.get(key, 0)) * COST.get(key[2], 0) for key, q in self.done.items()) / total
            if total
            else 0.0
        )

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "ready": round(self.ready(), 4),
            "name": self.name,
            "due": self.due.isoformat(),
            "late": self.late(),
            "done": [
                {"block": b, "floor": f, "kind": k, "qty": q, "plan": self.plan[b, f, k]}
                for (b, f, k), q in self.done.items()
                if (b, f, k) in self.plan
            ],
        }


def load_sites(path: Path = DATA / "object.json") -> dict[str, Site]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    today = date.fromisoformat(spec["today"])
    return {o["id"]: Site(o, today) for o in spec["objects"]}
