"""Фразы прораба с известным ответом: python -m bench.voice_cases <папка>

Половина шаблонов отладочная (dev), половина контрольная (test). По контрольной правила не правят.
Числа, блоки и этажи случайные. Озвучивает Piper, распознаёт и разбирает наша программа.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from tools.words import _form, spell

NOM = {1: "первый", 2: "второй", 3: "третий", 4: "четвёртый", 5: "пятый"}
GEN = {1: "первого", 2: "второго", 3: "третьего", 4: "четвёртого", 5: "пятого"}
PREP = {1: "первом", 2: "втором", 3: "третьем", 4: "четвёртом", 5: "пятом"}
KK_ORD = {1: "бірінші", 2: "екінші", 3: "үшінші", 4: "төртінші", 5: "бесінші"}
KK1 = "- бір екі үш төрт бес алты жеті сегіз тоғыз".split()
KK10 = "- он жиырма отыз қырық елу алпыс жетпіс сексен тоқсан".split()
KKB = {"А": "А", "Б": "Б", "В": "В"}


def kk(n: int) -> str:
    out = []
    if n >= 100:
        out += ([KK1[n // 100]] if n >= 200 else []) + ["жүз"]
    n %= 100
    return " ".join(out + ([KK10[n // 10]] if n >= 10 else []) + ([KK1[n % 10]] if n % 10 else []))


def f(n, one, few, many):
    return f"{spell(n)} {_form(n, one, few, many)}"


cub = lambda n: f(n, "куб", "куба", "кубов")
sq = lambda n: f(n, "квадрат", "квадрата", "квадратов")
ton = lambda n: f"{'одна тонна' if n == 1 else 'две тонны' if n == 2 else f(n, 'тонна', 'тонны', 'тонн')}"
men = lambda n: f(n, "человек", "человека", "человек")
hour = lambda n: f(n, "час", "часа", "часов")
W = lambda kind, b, fl, q: ["work", kind, b, [fl] if fl else [], float(q)]

DEV = [
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Сегодня на блоке {b}, {NOM[e]} этаж, выложили {cub(q)} газоблока, было {men(p)}",
            [W("masonry", b, e, q), ["people", p]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (f"На {PREP[e]} этаже блока {b} оштукатурили {sq(q * 4)}", [W("plaster", b, e, q * 4)]),
    ),
    ("ru", lambda b, e, q, p, h: (f"Блок {b}. Залили перекрытие {GEN[e]} этажа, {cub(q)}", [W("slab", b, e, q)])),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Завтра привезите {ton(h + 3)} арматуры на блок {b}",
            [["need", "Арматура", float(h + 3)]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Бетононасос простоял {hour(h)}, ждали электричество",
            [["stop", "Бетононасос", float(h)]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Кирпич не привезли, бригада стоит с утра",
            [["stop", "Бригада", None], ["need", "Кирпич", None]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (f"Стяжку на {PREP[e]} этаже блока {b} сделали, {sq(q * 3)}", [W("screed", b, e, q * 3)]),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Нужно {f(p * 5, 'мешок', 'мешка', 'мешков')} цемента на послезавтра",
            [["need", "Цемент", float(p * 5)]],
        ),
    ),
    ("ru", lambda b, e, q, p, h: (f"Кран не работал {hour(h)}, был сильный ветер", [["stop", "Кран", float(h)]])),
    (
        "kk",
        lambda b, e, q, p, h: (
            f"{b} блогы, {KK_ORD[e]} қабат, қалау бітті, {kk(q)} текше метр",
            [W("masonry", b, e, q)],
        ),
    ),
    (
        "kk",
        lambda b, e, q, p, h: (
            f"Бүгін {kk(p)} адам жұмыс істеді, {b} блогында сылақ {kk(q * 2)} шаршы метр",
            [W("plaster", b, None, q * 2), ["people", p]],
        ),
    ),
    ("kk", lambda b, e, q, p, h: (f"Кран {kk(h)} сағат тұрды, жел болды", [["stop", "Кран", float(h)]])),
    ("kk", lambda b, e, q, p, h: (f"Ертең {kk(h + 3)} тонна арматура керек", [["need", "Арматура", float(h + 3)]])),
]
TEST = [
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Доложу по блоку {b}: на {PREP[e]} этаже кладка готова, {cub(q)}",
            [W("masonry", b, e, q)],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Блок {b}, уложили бетон в перекрытие {GEN[e]} этажа, вышло {cub(q)}",
            [W("slab", b, e, q)],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"У нас сегодня {men(p)}, штукатурим {NOM[e]} этаж блока {b}, сделали {f(q * 4, 'квадратный метр', 'квадратных метра', 'квадратных метров')}",
            [W("plaster", b, e, q * 4), ["people", p]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Закажите, пожалуйста, {f(p, 'поддон', 'поддона', 'поддонов')} газоблока на завтра",
            [["need", "Газоблок", float(p)]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (f"Простояли {hour(h)}, кран не мог поднимать из-за ветра", [["stop", "Кран", float(h)]]),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Блок {b}, {NOM[e]} этаж, окна встали, {f(p, 'штука', 'штуки', 'штук')}",
            [W("windows", b, e, p)],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Нет арматуры, бригада простаивает, срочно нужно {ton(h + 4)}",
            [["stop", "Бригада", None], ["need", "Арматура", float(h + 4)]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Колонны на {PREP[e]} этаже залили, блок {b}, {cub(q)}, людей было {spell(p)}",
            [W("columns", b, e, q), ["people", p]],
        ),
    ),
    (
        "ru",
        lambda b, e, q, p, h: (
            f"Завтра нужен бетон, {cub(q)}, и {ton(h + 2)} арматуры",
            [["need", "Бетон", float(q)], ["need", "Арматура", float(h + 2)]],
        ),
    ),
    (
        "kk",
        lambda b, e, q, p, h: (
            f"{b} блогында {KK_ORD[e]} қабаттың қабырғасын қаладық, {kk(q)} текше метр",
            [W("masonry", b, e, q)],
        ),
    ),
    ("kk", lambda b, e, q, p, h: (f"Ертеңге {kk(p * 5)} қап цемент керек", [["need", "Цемент", float(p * 5)]])),
    (
        "kk",
        lambda b, e, q, p, h: (
            f"Бүгін {kk(p)} адам шықты, кран {kk(h)} сағат тұрып қалды",
            [["people", p], ["stop", "Кран", float(h)]],
        ),
    ),
    (
        "kk",
        lambda b, e, q, p, h: (
            f"{b} блогында {KK_ORD[e]} қабатта {kk(q * 2)} шаршы метр сылақ жасалды",
            [W("plaster", b, e, q * 2)],
        ),
    ),
]
VOICE = {
    "ru": ["ru_RU-dmitri-medium", "ru_RU-denis-medium"],
    "kk": ["kk_KZ-issai-high", "kk_KZ-iseke-x_low", "kk_KZ-raya-x_low"],
}


def make(each: int = 3, seed: int = 11) -> list[dict]:
    r, out = random.Random(seed), []
    for part, table in (("dev", DEV), ("test", TEST)):
        for t, (lang, fn) in enumerate(table):
            for k in range(each):
                text, truth = fn(
                    r.choice("АБВ"),
                    r.randint(1, 5),
                    r.choice([18, 24, 36, 48, 65, 72, 96, 120, 145]),
                    r.randint(4, 18),
                    r.choice([2, 3, 4, 5]),
                )
                out.append(
                    {
                        "id": f"{part}-{lang}-{t:02d}-{k}",
                        "part": part,
                        "lang": lang,
                        "text": text,
                        "truth": truth,
                        "voice": VOICE[lang][k % len(VOICE[lang])],
                        "len": r.choice([0.9, 1.0, 1.1]),
                    }
                )
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    cases = make()
    (folder / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(cases), "фраз")
