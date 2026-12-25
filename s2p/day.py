"""Один день в памяти: площадки, отчёты прорабов, документы и решения. Показ работает на этом без базы."""

from __future__ import annotations

import json
from dataclasses import dataclass

from .checks import Known, Verdict, check
from .hear import Report, hear
from .known import load_known
from .schema import Doc
from .site import DATA, Change


@dataclass
class Said:
    object: str
    who: str
    at: str
    report: Report
    changes: list[Change]


class Day:
    def __init__(self, docs: bool = True):
        self.known: Known = load_known()
        self.said: list[Said] = []
        self.files: list[dict] = []
        if docs:
            self.files = json.loads((DATA / "day" / "docs.json").read_text(encoding="utf-8"))
            self.known.docs = [Doc(**f["doc"]) for f in self.files]

    def say(self, object_id: str, text: str, who: str = "Прораб", at: str = "") -> Said:
        r = hear(text)
        s = Said(object_id, who, at, r, self.known.sites[object_id].apply(r))
        self.said.append(s)
        return s

    def morning(self, skip_main: bool = False) -> None:
        for x in json.loads((DATA / "reports.json").read_text(encoding="utf-8")):
            if not (skip_main and x.get("main")):
                self.say(x["object"], x["text"], x["who"], x["at"])

    def verdicts(self) -> list[Verdict]:
        return [check(d, self.known) for d in self.known.docs]
