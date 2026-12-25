"""Документы одного дня: 10 актов, 10 счетов, 28 накладных. Внутри восемь проблем, как в жизни.

python -m tools.make_day   кладёт файлы в data/day/files и правду о них в data/day/truth.json
"""

from __future__ import annotations

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from s2p.known import load_known, make_iban
from s2p.schema import Doc, Line

from . import files, paper

OUT = Path(__file__).resolve().parent.parent / "data" / "day"
OBJ = {"school": "Школа на 900 мест, г. Астана", "tower": "Бизнес-центр, 16 этажей, г. Астана"}
BUYER = json.loads((OUT.parent / "contracts.json").read_text(encoding="utf-8"))["buyer"]


def build(k, no, type_, number, lines, *, date="2026-09-24", advance=None, iban=None, **fix) -> Doc:
    c = k.contracts[no]
    ls = []
    for kind, place, qty, *price in lines:
        p = next(x for x in c.prices if x["kind"] == kind)
        r = price[0] if price else p["price"]
        ls.append(Line(name=p["name"], place=place, unit=p["unit"], qty=qty, price=r, sum=round(qty * r, 2)))
    for i, v in fix.pop("sums", {}).items():
        ls[i].sum = v
    total = round(sum(x.sum for x in ls), 2)
    adv = round(total * advance / 100, 2) if advance else None
    return Doc(
        type=type_,
        number=number,
        date=date,
        supplier=c.supplier,
        bin=c.bin,
        iban=None if type_ == "waybill" else iban or c.iban,
        contract=no,
        object=OBJ[c.object],
        lines=ls,
        vat=round(total * 16 / 116, 2),
        total=total,
        advance=adv,
        to_pay=round(total - adv, 2) if adv else None,
    )


def day(k) -> list[tuple[Doc, dict]]:
    """Документы в порядке, в котором они пришли. Второе поле: как напечатан и что с ним не так."""
    D: list[tuple[Doc, dict]] = []
    add = lambda d, **how: D.append((d, how))
    way = lambda no, num, kind, qty, form=1, **h: add(
        build(k, no, "waybill", num, [(kind, None, qty)]), form=form, photo=True, **h
    )
    # утренний бетон на школу: 7 машин по 12 кубов
    for i in range(7):
        way("07-П", str(5120 + i), "beton", 12)
    for i in range(10):
        way("31-П", str(5140 + i), "beton", 12)
    for i in range(2):
        way("07-П", str(5160 + i), "beton250", 12)
    add(build(k, "03-П", "waybill", "318", [("arm12", None, 18)]), form=0, photo=True)
    add(build(k, "03-П", "waybill", "319", [("arm16", None, 9), ("wire", None, 0.4)]), form=0, photo=True)
    for i, q in enumerate((22, 22, 20)):
        way("09-П", str(904 + i), "gas", q, form=0)
    way("09-П", "907", "glue", 320, form=0)
    way("09-П", "908", "glue", 180, form=0, spot=True, bad="unsure")
    # счета
    add(build(k, "07-П", "invoice", "214", [("beton", None, 96)]), form=0, bad="delivered")
    add(build(k, "07-П", "invoice", "215", [("beton250", None, 24)]), form=0)
    add(build(k, "31-П", "invoice", "216", [("beton", None, 120)]), form=0)
    add(build(k, "03-П", "invoice", "77", [("arm12", None, 18)], iban=make_iban(3, 5)), form=1, bad="iban")
    add(build(k, "03-П", "invoice", "78", [("arm16", None, 9), ("wire", None, 0.4)]), form=1)
    add(build(k, "09-П", "invoice", "87", [("gas", None, 64)]), form=0)
    add(build(k, "09-П", "invoice", "87", [("gas", None, 64)]), form=0, bad="duplicate")
    add(build(k, "09-П", "invoice", "91", [("glue", None, 320)]), form=0)
    add(build(k, "18-С", "invoice", "33", [("windows", None, 18)], sums={0: 3_204_000}), form=1, bad="math")
    add(build(k, "18-С", "invoice", "34", [("windows", None, 24)]), form=1)
    # акты
    add(build(k, "14-С", "act", "17", [("masonry", "Блок Б, этажи 1–3", 372)]), form=0, bad="volume")
    add(build(k, "14-С", "act", "18", [("masonry", "Блок А, 3 этаж", 124)]), form=0)
    add(build(k, "14-С", "act", "19", [("masonry", "Блок В, 1 этаж", 94)]), form=0)
    add(build(k, "14-С", "act", "20", [("masonry", "Спортзал", 96)]), form=0, excel=True)
    add(build(k, "25-С", "act", "41", [("plaster", "Блок А, 1 этаж", 1240, 4900)]), form=1, bad="price")
    add(build(k, "25-С", "act", "42", [("plaster", "Блок А, 2 этаж", 380)]), form=1, excel=True)
    add(build(k, "21-С", "act", "8", [("roof", "Блок А", 972)]), form=1, bad="advance")
    add(build(k, "05-У", "act", "55", [("crane", None, 176)]), form=0, excel=True)
    add(build(k, "05-У", "act", "56", [("pump", None, 38)]), form=0)
    add(build(k, "33-С", "act", "12", [("facade", "4 этаж", 320)], advance=20), form=1)
    order = list(range(len(D)))
    random.Random(4).shuffle(order)
    order.sort(key=lambda i: 0 if D[i][0].type == "waybill" else 1)  # накладные приходят утром с машинами
    a, b = [i for i, (d, _) in enumerate(D) if (d.number, d.type) == ("87", "invoice")]
    ia, ib = order.index(a), order.index(b)
    if ia > ib:
        order[ia], order[ib] = order[ib], order[ia]
    return [D[i] for i in order]


def main() -> None:
    k = load_known()
    out = OUT / "files"
    out.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(12)
    jobs, after, truth = [], [], []
    for i, (d, how) in enumerate(day(k), 1):
        c = k.contracts[d.contract]
        base = f"{i:02d}-{ {'act': 'акт', 'invoice': 'счет', 'waybill': 'накладная'}[d.type] }-{d.number}"
        h0 = rnd.randint(7, 11)
        ctx = {
            "buyer": BUYER["name"],
            "buyer_bin": BUYER["bin"],
            "vat": 16,
            "contract_date": c.start.isoformat(),
            "truck": f"{rnd.randint(100, 999)} {rnd.choice(['ABK', 'KZA', 'BTN'])} 01",
            "trip": f"{h0:02d}:{rnd.randint(10, 29)} / {h0:02d}:{rnd.randint(35, 59)}",
            "seal_x": 180,
            "seal_y": -40,
        }
        page = paper.html(d, ctx, how["form"], 100 + i)
        rec = {"id": i, "type": d.type, "bad": how.get("bad"), "doc": d.model_dump()}
        if how.get("excel"):
            rec["file"] = base + ".xlsx"
            files.excel(d, ctx, out / rec["file"])
            jobs.append({"html": page, "png": str(out / f"{base}.png")})
        elif how.get("photo"):
            rec["file"] = base + ".jpg"
            png = out / f"{base}.png"
            jobs.append({"html": page, "png": str(png)})
            after.append((png, out / rec["file"], 40 + i, (0.68, 0.385, 0.30, 0.062) if how.get("spot") else None))
        else:
            rec["file"] = base + ".pdf"
            jobs.append({"html": page, "pdf": str(out / rec["file"]), "png": str(out / f"{base}.png")})
        truth.append(rec)
    files.print_all(jobs)
    with ProcessPoolExecutor(8) as ex:
        list(ex.map(files.photo, *zip(*after)))
    (OUT / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    from s2p.checks import check, money
    from s2p.hear import hear

    k.sites["school"].apply(hear("блок б второй этаж кладку закончили сорок восемь кубов"))
    k.docs = [Doc(**t["doc"]) for t in truth]
    for d, t in zip(k.docs, truth):
        if t["bad"] == "unsure":
            d.unsure = ["количество"]
    due = hold = 0
    for d, t in zip(k.docs, truth):
        v = check(d, k)
        due, hold = due + v.due, hold + v.hold
        got = [f.code for f in v.findings]
        if (t["bad"] or None) != (got[0] if got else None) or len(got) > 1:
            print("НЕ СОШЛОСЬ:", d.type, d.number, t["bad"], got)
    print(f"{len(truth)} документов на {money(due)}, остановлено {money(hold)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
