"""Числа словами: «сто двадцать», «полторы», «третий», «екі жүз елу», «12,5»."""

from __future__ import annotations

import re
from dataclasses import dataclass

UNITS = {
    "ноль": 0,
    "один": 1,
    "одна": 1,
    "одну": 1,
    "одно": 1,
    "одного": 1,
    "одной": 1,
    "два": 2,
    "две": 2,
    "двух": 2,
    "двумя": 2,
    "три": 3,
    "трех": 3,
    "тремя": 3,
    "трем": 3,
    "четыре": 4,
    "четырех": 4,
    "пять": 5,
    "пяти": 5,
    "шесть": 6,
    "шести": 6,
    "семь": 7,
    "семи": 7,
    "восемь": 8,
    "восьми": 8,
    "девять": 9,
    "девяти": 9,
    "десять": 10,
    "десяти": 10,
    "одиннадцать": 11,
    "двенадцать": 12,
    "двенадцати": 12,
    "тринадцать": 13,
    "четырнадцать": 14,
    "пятнадцать": 15,
    "пятнадцати": 15,
    "шестнадцать": 16,
    "семнадцать": 17,
    "восемнадцать": 18,
    "девятнадцать": 19,
    "двадцать": 20,
    "двадцати": 20,
    "тридцать": 30,
    "тридцати": 30,
    "сорок": 40,
    "сорока": 40,
    "пятьдесят": 50,
    "шестьдесят": 60,
    "семьдесят": 70,
    "восемьдесят": 80,
    "девяносто": 90,
    "сто": 100,
    "ста": 100,
    "двести": 200,
    "двухсот": 200,
    "триста": 300,
    "четыреста": 400,
    "пятьсот": 500,
    "шестьсот": 600,
    "семьсот": 700,
    "восемьсот": 800,
    "девятьсот": 900,
    # казахский
    "бір": 1,
    "екі": 2,
    "үш": 3,
    "төрт": 4,
    "бес": 5,
    "алты": 6,
    "жеті": 7,
    "сегіз": 8,
    "тоғыз": 9,
    "он": 10,
    "жиырма": 20,
    "отыз": 30,
    "қырық": 40,
    "елу": 50,
    "алпыс": 60,
    "жетпіс": 70,
    "сексен": 80,
    "тоқсан": 90,
}
SCALE = {
    "тыс": 1000,
    "млн": 10**6,
    "лям": 10**6,
    "ляма": 10**6,
    "лямов": 10**6,
    "тысяча": 1000,
    "тысячи": 1000,
    "тысяч": 1000,
    "тысячу": 1000,
    "мың": 1000,
    "миллион": 10**6,
    "миллиона": 10**6,
    "миллионов": 10**6,
}
HALF = {
    "полтора": 1.5,
    "полторы": 1.5,
    "полутора": 1.5,
    "полсотни": 50,
    "сотня": 100,
    "сотню": 100,
    "десяток": 10,
    "десятка": 10,
    "пара": 2,
    "пару": 2,
    "дюжина": 12,
    "дюжину": 12,
    "жарты": 0.5,
}
_END = r"(ый|ий|ой|ом|ем|ого|его|ая|ую|ому|ему|ым|им|ые|ых)"
ORDINAL = [
    (stem + _END, n)
    for n, stem in enumerate(
        [
            "перв",
            "втор",
            "трет(?:ь)?",
            "четверт",
            "пят",
            "шест",
            "седьм",
            "восьм",
            "девят",
            "десят",
            "одиннадцат",
            "двенадцат",
            "тринадцат",
            "четырнадцат",
            "пятнадцат",
            "шестнадцат",
            "семнадцат",
            "восемнадцат",
            "девятнадцат",
            "двадцат",
        ],
        1,
    )
] + [(r"треть(я|ю|ей|и|их)", 3), ("тридцат" + _END, 30)]
_KK = r"(ден|дан|ге|ға|нің|ның|де|да|дегі|дағы)?"
ORDINAL += [
    (stem + _KK, n)
    for stem, n in (
        ("бірінш[іи]", 1),
        ("екінші", 2),
        ("үшінші", 3),
        ("төртінші", 4),
        ("бесінші", 5),
        ("алтыншы", 6),
        ("жетінші", 7),
        ("сегізінші", 8),
        ("тоғызыншы", 9),
        ("оныншы", 10),
        ("жиырмасыншы", 20),
        ("отызыншы", 30),
    )
]
ORDINAL = [(re.compile(p + "$"), n) for p, n in ORDINAL]


TENS = {"двадцать": 20, "тридцать": 30, "он": 10, "жиырма": 20, "отыз": 30}


def plural(n: float, one: str, few: str, many: str) -> str:
    """1 день, 4 дня, 11 дней."""
    a, b = abs(int(n)) % 100, abs(int(n)) % 10
    return many if 10 < a < 20 else one if b == 1 else few if 1 < b < 5 else many


@dataclass
class Num:
    value: float
    ordinal: bool
    end: int  # индекс первого слова после числа


def ordinal(word: str) -> int | None:
    m = re.match(r"^(\d{1,2})-?(й|м|го|ый|ом|ой|ая|ую|ші|шы)$", word)
    if m:
        return int(m[1])
    return next((n for p, n in ORDINAL if p.match(word)), None)


def read_number(words: list[str], i: int) -> Num | None:
    """Читает число, которое начинается со слова i."""
    if i >= len(words):  # фраза оборвалась: «кладка на этаже…»
        return None
    w = words[i]
    if (n := ordinal(w)) is not None:
        return Num(n, True, i + 1)
    if re.fullmatch(r"\d+(?:[.,]\d+)?", w):
        value, j = float(w.replace(",", ".")), i + 1
        while (
            j < len(words) and re.fullmatch(r"\d{3}", words[j]) and value < 10**6 and "," not in w and "." not in w
        ):  # «1 200»
            value, j = value * 1000 + int(words[j]), j + 1
        if j < len(words) and words[j] in SCALE:
            value, j = value * SCALE[words[j]], j + 1
        return Num(value, False, j)
    if w in HALF:
        j = i + 1
        k = SCALE.get(words[j]) if j < len(words) else None
        return Num(HALF[w] * (k or 1), False, j + 1 if k else j)
    if (
        w in TENS and i + 1 < len(words) and (n := ordinal(words[i + 1])) is not None and n < 10
    ):  # «двадцать первый», «он екінші»
        return Num(TENS[w] + n, True, i + 2)
    if w in ("тысячи", "тысяч") and i + 1 < len(words) and 2 <= UNITS.get(words[i + 1], 0) < 100:  # «тысячи две штук»
        return Num(UNITS[words[i + 1]] * 1000, False, i + 2)
    total = part = 0.0
    j, seen, low = i, False, 10**9
    while j < len(words):
        w = words[j]
        if w == "жүз":  # екі жүз, жүз
            part = (part or 1) * 100 if part < 10 else part + 100
            seen, low = True, 100
        elif w in UNITS and (not seen or _fits(UNITS[w], low)):
            part += UNITS[w]
            seen, low = True, _step(UNITS[w])
        elif w in SCALE and (seen or w not in ("тысяч", "миллионов")):
            total, part, seen, low = total + (part or 1) * SCALE[w], 0.0, True, 10**9
        elif (
            w == "и"
            and seen
            and low == 10
            and 0 < UNITS.get(words[j + 1] if j + 1 < len(words) else "", 0) < 10
            and part >= 20
        ):  # «двадцать и четыре»
            pass
        elif w == "жарым" and seen:
            part += 0.5
        elif w == "и" and seen and words[j + 1 : j + 2] == ["половиной"]:
            part += 0.5
            j += 1
        elif w == "с" and seen and words[j + 1 : j + 2] == ["половиной"]:
            part += 0.5
            j += 1
        elif (
            w in ("целых", "целая", "целые")
            and seen
            and j + 2 < len(words)
            and words[j + 1] in UNITS
            and words[j + 2].startswith("десят")
        ):
            part += UNITS[words[j + 1]] / 10
            j += 2
        else:
            break
        j += 1
    return Num(total + part, False, j) if seen else None


def _step(n: int) -> int:
    return 100 if n >= 100 else 10 if n >= 20 or n == 10 else 1


def _fits(n: int, low: int) -> bool:
    """После сотен идут десятки, после десятков единицы: «двадцать пять» одно число, «пять двадцать» два."""
    return n < low if low > 1 else False
