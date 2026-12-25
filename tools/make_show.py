"""Данные для показа: документы дня с контекстом сверки, миниатюры, крупные листы, отчёты, ответы, запись голоса.

python -m tools.make_show          всё, кроме записи голоса
python -m tools.make_show tape     ещё и запись голоса: нужны файлы модели речи
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pymupdf
from openpyxl import load_workbook
from PIL import Image

from s2p.ask import ASK_ME, answer
from s2p.checks import check, place, same_doc
from s2p.day import Day
from s2p.export import bank_1c
from s2p.hear import hear
from s2p.schema import Doc

from .files import print_all
from .teach import OWN, examples

ROOT = Path(__file__).resolve().parent.parent
FILES, OUT, PIC = ROOT / "data" / "day" / "files", ROOT / "web" / "src" / "data", ROOT / "web" / "assets"
TMP = ROOT / "web" / "tmp"

# что подчеркнуть на крупном листе: номер документа → текст и какой по счёту раз он встретился
MARK = {
    38: [("372", 0), ("Блок Б, этажи 1–3", 0)],
    35: [("4 900", 0)],
    45: [("20 898 000,00", -1)],
    42: [("96", 0)],
    37: [("KZ36", 0)],
    30: [("№ 87", 0)],
    33: [("3 204 000", 0)],
}
GLARE = [0.50, 0.345, 0.37, 0.085]  # блик на накладной 908: доли ширины и высоты снимка


def context(doc: Doc, day: Day) -> dict:
    """С чем браузер сверяет документ. То же, что на сервере берётся из базы."""
    k, c = day.known, day.known.contracts.get(doc.contract or "")
    earlier = []
    for d in k.docs:
        if d is doc:
            break
        earlier.append(d)
    lines = []
    for ln in doc.lines:
        p = c.price(ln.name, ln.unit) if c else None
        x = {
            "price": p["price"] if p else ln.price,
            "block": None,
            "floors": [],
            "kind": None,
            "came": None,
            "bills": 0,
        }
        if doc.type == "act":
            b, f, kind = place(ln)
            if b in k.sites[c.object].floors:
                x.update(block=b, floors=f, kind=kind)
        if doc.type == "invoice" and p:
            bills = [d for d in k.docs if d.type == "waybill" and d.contract == doc.contract]
            same = lambda y: (q := c.price(y.name, y.unit)) and q["kind"] == p["kind"]
            if bills:
                x["came"] = round(
                    sum(y.qty for d in bills for y in d.lines if same(y))
                    - sum(
                        y.qty
                        for d in earlier
                        if d.type == "invoice" and d.contract == doc.contract and not same_doc(d, doc)
                        for y in d.lines
                        if same(y)
                    ),
                    3,
                )
                x["bills"] = sum(1 for d in bills if any(same(y) for y in d.lines))
        lines.append(x)
    return {
        "contract": {"no": c.no, "iban": c.iban, "advance": c.advance},
        "object": c.object,
        "twin": any(same_doc(d, doc) for d in earlier),
        "lines": lines,
    }


def sheet_html(path: Path) -> str:
    """Excel-файл так, как он выглядит в окне программы: сетка, буквы столбцов, номера строк."""
    ws = load_workbook(path).worksheets[0]
    widths = [max(48, int((ws.column_dimensions[c].width or 9) * 5.1)) for c in "ABCDEFG"]
    cell = lambda v: (
        "" if v is None else f"{v:,.2f}".replace(",", " ").replace(".", ",") if isinstance(v, float) else str(v)
    )
    rows = "".join(
        f"<tr><th>{r}</th>"
        + "".join(
            f"<td style='{'font-weight:700;' if ws.cell(r, c).font.bold else ''}{'text-align:right;' if isinstance(ws.cell(r, c).value, (int, float)) else ''}{'border:1px solid #444;' if ws.cell(r, c).border.left.style else ''}'>{cell(ws.cell(r, c).value)}</td>"
            for c in range(1, 8)
        )
        + "</tr>"
        for r in range(1, 40)
    )
    cols = "".join(f"<col style='width:{w}px'>" for w in [28, *widths])
    return f"""<meta charset=utf-8><style>body{{margin:0;font:13px Calibri,Arial;background:#fff}}.t{{background:#1d6f42;color:#fff;padding:14px 18px;font-size:17px}}.t b{{background:#fff;color:#1d6f42;padding:2px 8px;margin-right:12px}}table{{border-collapse:collapse;table-layout:fixed;width:900px}}td,th{{border:1px solid #dadada;height:23px;padding:0 5px;white-space:nowrap;overflow:hidden;font-weight:400}}th{{background:#f1f1f1;color:#555;font-size:12px}}</style><div class=t><b>X</b>{path.name}</div><table><colgroup>{cols}</colgroup><tr><th></th>{"".join(f"<th>{c}</th>" for c in "ABCDEFG")}</tr>{rows}</table>"""


def pictures(paths: list[Path], width: int = 1240) -> dict[Path, Image.Image]:
    """Картинка каждого файла: фото как есть, PDF рисуем, Excel печатаем через браузер."""
    TMP.mkdir(parents=True, exist_ok=True)
    books = [p for p in paths if p.suffix == ".xlsx"]
    if books:
        print_all([{"html": sheet_html(p), "png": str(TMP / f"{p.parent.name}-{p.stem}.png")} for p in books])
    out = {}
    for p in paths:
        if p.suffix == ".pdf":
            with pymupdf.open(p) as pdf:
                m = pdf[0].get_pixmap(dpi=round(width / pdf[0].rect.width * 72))
                out[p] = Image.frombytes("RGB", (m.width, m.height), m.samples)
        else:
            out[p] = Image.open(TMP / f"{p.parent.name}-{p.stem}.png" if p.suffix == ".xlsx" else p).convert("RGB")
    return out


def atlas(img: list[Image.Image], to: Path, cols: int, w: int, h: int, quality: int = 80) -> dict:
    rows = -(-len(img) // cols)
    a = Image.new("RGB", (cols * w, rows * h), "white")
    for i, m in enumerate(img):
        k = w / m.width
        t = m.resize((w, round(m.height * k)), Image.LANCZOS).crop((0, 0, w, h))
        a.paste(t, (i % cols * w, i // cols * h))
    a.save(to, quality=quality, optimize=True, progressive=True)
    return {"cols": cols, "rows": rows, "n": len(img)}


def marks(i: int, path: Path) -> list[list[float]]:
    if path.suffix == ".jpg":
        return [GLARE]
    out = []
    with pymupdf.open(path) as pdf:
        page = pdf[0]
        for text, n in MARK[i]:
            hits = page.search_for(text)
            if not hits:
                raise SystemExit(f"{path.name}: на листе нет «{text}»")
            r = hits[n]
            if text == "KZ36":  # подчёркиваем счёт целиком
                w = next(w for w in page.get_text("words") if w[4].startswith("KZ36"))
                r = pymupdf.Rect(w[:4])
            W, H = page.rect.width, page.rect.height
            out.append([round(v, 4) for v in ((r.x0 - 3) / W, (r.y0 - 2) / H, (r.width + 6) / W, (r.height + 4) / H)])
    return out


def day_json() -> None:
    day = Day()
    day.morning()
    ver = day.verdicts()
    paths = [FILES / f["file"] for f in day.files]
    img = pictures(paths)
    grid = atlas([img[p] for p in paths], PIC / "atlas.jpg", 8, 256, 340)
    docs = []
    for f, d, v, p in zip(day.files, day.known.docs, ver, paths):
        x = {
            "id": f["id"],
            "file": f["file"],
            "sec": f["sec"],
            "doc": {k: q for k, q in d.model_dump().items() if k not in ("object",)},
            **context(d, day),
            "verdict": v.as_dict(),
        }
        if v.findings:
            x["marks"] = marks(f["id"], p)
            m = img[p]
            m = m.resize((1100, round(m.height * 1100 / m.width)), Image.LANCZOS)
            m.save(PIC / f"doc-{f['id']}.jpg", quality=82, optimize=True, progressive=True)
            x["ratio"] = round(m.height / m.width, 4)
        docs.append(x)
    said = [
        {
            "object": s.object,
            "who": s.who,
            "at": s.at,
            "report": s.report.as_dict(),
            "main": s.report.works[0].block == "Б" if s.report.works else False,
        }
        for s in day.said
    ]
    answers = [{"q": q, **answer(q, day).as_dict()} for q in ASK_ME]
    due = {t: sum(v.due for v, d in zip(ver, day.known.docs) if d.type == t) for t in ("act", "invoice")}
    rows = [
        {
            "number": d.number,
            "date": d.date,
            "supplier": d.supplier,
            "bin": d.bin,
            "iban": d.iban,
            "contract_no": d.contract,
            "pay": v.pay,
        }
        for d, v in zip(day.known.docs, ver)
        if d.type != "waybill"
    ]
    bank = bank_1c(
        rows, {"name": "ТОО «Ваша компания»", "bin": "270140000007", "iban": "KZ00000KZT0000000000"}, day.known.today
    ).split("\r\n")
    out = {"payments": sum(1 for r in rows if r["pay"] > 0), "bank": bank[9:22]}
    ask_json(day)
    save(
        "day.json",
        {
            "today": day.known.today.isoformat(),
            "atlas": grid,
            "out": out,
            "docs": docs,
            "said": said,
            "answers": answers,
            "sum": {"due": sum(due.values()), "pay": sum(v.pay for v in ver), "hold": sum(v.hold for v in ver)},
        },
    )


def ask_json(day: Day) -> None:
    """Готовые ответы для показа без сервера: вопрос из примеров → номер ответа. Браузер ищет самый похожий вопрос по словам."""
    names = {re.sub(r"ТОО |[«»]| \d+$", "", c.supplier) for c in day.known.contracts.values()}
    asked = [q for f in OWN for _, q in examples(ROOT / "data" / f) if "подрядчик" not in q] + [
        form.format(n)
        for n in names
        for form in ("что с {}", "сколько просит {}", "сколько платим {}", "почему не платим {}", "договор {}")
    ]
    asked += [
        f"{w} {d.number}"
        for d in day.known.docs
        for w in {"act": ("акт", "акт номер"), "invoice": ("счёт", "счёт номер"), "waybill": ("накладная",)}[d.type]
    ]
    pool, q = {}, []
    for text in dict.fromkeys(asked):
        a = answer(text, day)
        if a:
            q.append([text, pool.setdefault(json.dumps(a.as_dict(), ensure_ascii=False), len(pool))])
    save("ask.json", {"q": q, "a": [json.loads(x) for x in pool]})


def bench_json() -> None:
    B = ROOT / "bench"
    cases, res = (
        json.loads((B / "cases.json").read_text(encoding="utf-8")),
        json.loads((B / "result.json").read_text(encoding="utf-8")),
    )
    paths = [B / "cases" / c["file"] for c in cases]
    img = pictures(paths, 500)
    grid = atlas([img[p] for p in paths], PIC / "bench.jpg", 15, 120, 160, 74)
    mark = res.pop("cases")
    save(
        "bench.json",
        {
            "atlas": grid,
            **res,
            "cases": [
                {
                    "m": mark[str(c["id"])] if str(c["id"]) in mark else mark[c["id"]],
                    "bad": c["bad"],
                    "t": c["doc"]["type"],
                    "f": c["media"],
                }
                for c in cases
            ],
        },
    )


def tape(speech, wav: Path, name: str, lang: str) -> dict:
    """Проигрываем запись живой модели речи и запоминаем, когда появилось каждое слово."""
    import numpy as np
    import soundfile as sf
    from s2p.listen import Listener

    ear = Listener(speech)
    x, r = sf.read(wav, dtype="float32")
    x = np.interp(np.arange(0, len(x), r / 16000), np.arange(len(x)), x)
    pcm, steps, at, last = (np.clip(x, -1, 1) * 32767).astype(np.int16), [], 0.0, None
    while at < len(pcm) / 16000:
        a = len(ear.buf)  # запись короче 18 секунд: режут только длинные фразы
        b = min(len(pcm), max(int(at * 16000), a + 3300))
        ear.feed(pcm[a:b].tobytes())
        t = time.time()
        text = ear.text()
        at = b / 16000 + time.time() - t
        if text != last:
            last = text
            steps.append({"t": round(at, 2), "text": text, "report": hear(text).as_dict()})
        if b == len(pcm):
            break
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-b:a", "56k", str(PIC / f"{name}.mp3")],
        check=True,
    )
    return {"lang": lang, "sec": round(len(pcm) / 16000, 2), "steps": steps}


def save(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {(OUT / name).stat().st_size / 1024:.0f} КБ")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    PIC.mkdir(parents=True, exist_ok=True)
    (OUT / "object.json").write_bytes((ROOT / "data" / "object.json").read_bytes())
    what = sys.argv[1:] or ["day", "bench"]
    if "day" in what:
        day_json()
    if "bench" in what:
        bench_json()
    if "tape" in what:
        from s2p.voice import Speech

        speech, V = Speech(), ROOT / "data" / "voice"
        save("tape.json", {lang: tape(speech, V / f"main-{lang}.wav", f"tape-{lang}", lang) for lang in ("ru", "kk")})
    for f in sorted(PIC.iterdir()):
        print(f"{f.name}: {f.stat().st_size / 1024:.0f} КБ")
