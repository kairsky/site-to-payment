"""Проверочный набор: 120 документов, которых не было при настройке. У 48 внутри спрятана проблема.

python -m bench.make_cases [номер набора]   → bench/cases/ и bench/cases.json
"""

from __future__ import annotations

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from s2p.known import make_bin, make_iban
from s2p.schema import Doc, Line
from tools import files, paper

OUT = Path(__file__).resolve().parent / "cases"
SUP = [
    "Строй Монолит",
    "Алтын Блок",
    "Сары Арка Бетон",
    "Каркас Сервис",
    "Мегаполис Снаб",
    "Темир Групп",
    "Ақ Жол Құрылыс",
    "Фасад Мастер",
    "Инерт Транс",
    "Плита Комплект",
    "Степь Строй",
    "Айсберг Окна",
    "Гранит Лайн",
    "Восток Металл",
    "Жаңа Құрылыс",
]
OBJ = [
    "Школа на 1200 мест, г. Астана",
    "Бизнес-центр «Север», г. Астана",
    "Школа-лицей, г. Кокшетау",
    "Офисный центр, 9 этажей, г. Алматы",
]
WORK = [
    ("Кладка перегородок из кирпича", "м³", 61500, "masonry"),
    ("Кладка наружных стен из газоблока", "м³", 52300, "masonry"),
    ("Штукатурка внутренних стен", "м²", 3850, "plaster"),
    ("Стяжка пола цементная", "м²", 3300, "screed"),
    ("Устройство кровли плоской", "м²", 24800, "roof"),
    ("Монтаж окон ПВХ", "шт", 154000, "windows"),
    ("Облицовка фасада керамогранитом", "м²", 31200, "facade"),
]
GOODS = [
    ("Бетон М300 (В22,5)", "м³", 34900),
    ("Бетон М200 (В15)", "м³", 30400),
    ("Арматура А500С, 14 мм", "т", 341000),
    ("Арматура А240, 8 мм", "т", 356000),
    ("Кирпич рядовой М150", "тыс. шт", 118000),
    ("Газоблок D500, 600×300×250", "м³", 33600),
    ("Утеплитель, минвата 100 мм", "м²", 4650),
    ("Плитка керамогранит 600×600", "м²", 7900),
    ("Кабель ВВГнг 3×2,5", "м", 640),
    ("Цемент М500, 50 кг", "мешок", 2850),
    ("Доска обрезная 50×150", "м³", 96000),
    ("Краска водоэмульсионная, 14 кг", "ведро", 11800),
]
BAD = ["volume", "delivered", "duplicate", "iban", "price", "advance", "math", "unsure"]


def case(i: int, bad: str | None, r: random.Random) -> dict:
    typ = {"volume": "act", "advance": "act", "delivered": "invoice", "unsure": "waybill"}.get(bad) or r.choice(
        ["act", "invoice", "invoice", "waybill"] if not bad else ["act", "invoice"]
    )
    s = r.randrange(len(SUP))
    sup, no = f"ТОО «{SUP[s]} {r.randint(2, 99)}»", f"{r.randint(1, 340)}{r.choice(['', '-С', '/26', '-П', '-ОС'])}"
    adv = r.choice([20, 30, 40]) if bad == "advance" else r.choice([0, 0, 0, 30]) if typ == "act" else 0
    form = r.randrange(3 if typ != "waybill" else 2)
    net = form == 2
    k = (
        1
        if bad in ("volume", "delivered", "price", "unsure")
        else r.choice([1, 1, 2, 3, 4] if form != 1 or typ != "waybill" else [1, 1, 2])
    )
    prices, lines, site, came = [], [], [], []
    for name, unit, price, *kind in r.sample(WORK if typ == "act" else GOODS, k):
        price = round(price * r.uniform(0.86, 1.18) / 50) * 50
        q = (
            r.randint(6, 960)
            if unit in ("м²", "шт", "м", "мешок")
            else round(r.uniform(3, 160), r.choice([0, 0, 1, 2])) or 5
        )
        said = round(price * r.choice([1.08, 1.12, 1.2]) / 10) * 10 if bad == "price" else price
        p = round(said / 1.16, 2) if net else float(said)
        block, a = r.choice("АБВ"), r.randint(1, 3)
        b = min(4, a + r.randint(0, 2))
        pl = (
            None
            if typ != "act"
            else f"Блок {block}"
            + ("" if kind[0] == "roof" else r.choice([f", {a} этаж", f", этажи {a}–{b}"]) if b > a else f", {a} этаж")
        )
        lines.append(Line(name=name, place=pl, unit=unit, qty=q, price=p, sum=round(q * p, 2)))
        prices.append({"kind": kind[0] if kind else f"g{len(prices)}", "name": name, "unit": unit, "price": price})
        if typ == "act":
            site.append(
                {"place": pl, "kind": kind[0], "have": round(q * r.uniform(0.5, 0.85), 1) if bad == "volume" else q}
            )
        if typ == "invoice":
            came.append(
                {"name": name, "unit": unit, "qty": round(q * r.uniform(0.6, 0.92), 1) if bad == "delivered" else q}
            )
    if bad == "math":
        x = r.choice(lines)
        x.sum = round(x.sum + r.choice([10000, 90000, 100000, 180000]), 2)
    base = round(sum(x.sum for x in lines), 2)
    vat = round(base * 0.16, 2) if net else round(base * 16 / 116, 2)
    total = round(base + vat, 2) if net else base
    a = round(total * adv / 100, 2) if adv and bad != "advance" else None
    d = Doc(
        type=typ,
        number=f"{r.randint(1, 990)}{r.choice(['', '', '/9', '-А'])}",
        date=f"2026-0{r.randint(5, 9)}-{r.randint(1, 28):02d}",
        supplier=sup,
        bin=make_bin(100 + i),
        iban=None if typ == "waybill" else make_iban(200 + i, 1 if bad == "iban" else 0),
        contract=no,
        object=r.choice(OBJ),
        lines=lines,
        vat=vat,
        total=total,
        advance=a,
        to_pay=round(total - a, 2) if a else None,
    )
    media = (
        "photo"
        if typ == "waybill"
        else r.choice(["pdf", "pdf", "scan", "photo", "excel"] if not net else ["pdf", "scan", "photo"])
    )
    if typ == "invoice" and media == "excel":
        media = "pdf"
    return {
        "id": i,
        "bad": bad,
        "form": form,
        "media": media,
        "doc": d.model_dump(),
        "contract": {
            "no": no,
            "supplier": sup,
            "bin": d.bin,
            "iban": make_iban(200 + i, 0),
            "advance": adv,
            "prices": prices,
        },
        "site": site,
        "came": came,
    }


def main() -> None:
    r = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 2027)
    kinds = BAD * 6 + [None] * 72
    r.shuffle(kinds)
    OUT.mkdir(exist_ok=True)
    cases, jobs, after = [], [], []
    for i, b in enumerate(kinds, 1):
        c = case(i, b, r)
        d = Doc(**c["doc"])
        ctx = {
            "buyer": "ТОО «Ваша компания»",
            "buyer_bin": "270140000007",
            "vat": 16,
            "contract_date": f"2026-0{r.randint(1, 4)}-1{r.randint(0, 9)}",
            "truck": f"{r.randint(100, 999)} ABC 01",
            "trip": "08:10 / 08:45",
            "seal_x": r.choice([40, 180]),
            "seal_y": -40,
        }
        page = paper.html(d, ctx, c["form"], 1000 + i)
        stem = str(OUT / f"{i:03d}")
        ext = {"pdf": ".pdf", "scan": ".jpg", "photo": ".jpg", "excel": ".xlsx"}[c["media"]]
        c["file"] = f"{i:03d}{ext}"
        if c["media"] == "excel":
            files.excel(d, ctx, Path(stem + ".xlsx"))
        elif c["media"] == "pdf":
            jobs.append({"html": page, "pdf": stem + ".pdf"})
        else:
            jobs.append({"html": page, "png": stem + ".png"})
            spot = (
                ((0.68, 0.385, 0.30, 0.062) if c["form"] == 0 else (0.60, 0.315, 0.26, 0.105))
                if b == "unsure"
                else None
            )
            after.append((Path(stem + ".png"), Path(stem + ".jpg"), 3000 + i, spot))
        cases.append(c)
    files.print_all(jobs)
    with ProcessPoolExecutor(8) as ex:
        list(ex.map(files.photo, *zip(*after)))
    for a in after:
        a[0].unlink()
    (OUT.parent / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(cases), "документов, с проблемами", sum(1 for c in cases if c["bad"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
