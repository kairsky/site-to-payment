"""Живая речь приходит обрывками, поэтому разбор обязан пережить любой порядок слов."""

import json
import random
from pathlib import Path

import pytest

from s2p.ask import answer
from s2p.day import Day
from s2p.hear import hear
from s2p.lexicon import WORDS

DATA = Path(__file__).resolve().parent.parent / "data"
SOME = sorted(WORDS) + [
    "1",
    "12",
    "3,5",
    "2-й",
    "м²",
    "кв. м",
    "№",
    "17",
    ".",
    "?",
    "-",
    "из",
    "из-за",
    "с",
    "до",
    "по",
    "на",
    "без",
    "не",
    "нет",
    "блока",
    "этаж",
    "акт",
    "счёт",
    "договор",
    "номер",
]


@pytest.mark.parametrize("seed", range(8))
def test_any_words_in_any_order(seed):
    r = random.Random(seed)
    for _ in range(1500):
        hear(" ".join(r.choices(SOME, k=r.randint(1, 9))))


def test_every_cut_of_real_reports():
    for x in json.loads((DATA / "reports.json").read_text(encoding="utf-8")):
        words = x["text"].split()
        for a in range(len(words)):
            for b in range(a + 1, len(words) + 1):
                hear(" ".join(words[a:b]))


def test_questions_survive_too():
    day = Day()
    day.morning()
    r = random.Random(1)
    asked = [
        q
        for q in (DATA / "questions.txt").read_text(encoding="utf-8").splitlines()
        + (DATA / "questions_talk.txt").read_text(encoding="utf-8").splitlines()
        if q and q[0] not in "#["
    ]
    for q in asked:
        answer(q, day)
    for _ in range(400):
        a, b = r.sample(asked, 2)
        answer(" ".join(a.split()[: r.randint(1, 4)] + b.split()[-r.randint(1, 4) :] + r.choices(SOME, k=2)), day)
