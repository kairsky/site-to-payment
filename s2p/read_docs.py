"""Файл → документ. Читает локальная модель, проверяет программа.

Порядок такой: достать текст или картинку, попросить модель заполнить форму, проверить арифметику
и контрольные цифры. Не сошлось: прочитать второй раз. Два чтения разошлись: спросить человека.
Работает с любым сервером, который понимает формат OpenAI: Ollama, LM Studio, MLX, vLLM.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import time
from pathlib import Path

import httpx

from .schema import Doc, bin_ok, iban_ok

URL = os.environ.get("LLM_URL", "http://127.0.0.1:11434/v1")
MODEL = os.environ.get("LLM_MODEL", "qwen3.5:9b")
KEY = os.environ.get("LLM_KEY", "local")

RULES = """Ты переписываешь строительный документ в форму. Правила:
Поля: type (act: акт выполненных работ; invoice: счёт на оплату; waybill: любая накладная), number, date, supplier, bin (БИН поставщика, 12 цифр), iban (счёт поставщика, начинается с KZ), contract, object (стройка), lines (строки таблицы: name, place, unit, qty, price, sum), vat (сумма НДС), total (самый полный итог, с НДС), advance, to_pay, unsure.
1. Переписывай ровно то, что написано. Ничего не исправляй и не пересчитывай, даже если сумма посчитана неверно.
2. supplier: кто продаёт или выполняет работы, только форма и название, без БИН и счёта. В Казахстане пишут ТОО, АО, ИП, формы ООО здесь нет. Это не заказчик и не покупатель. contract: только номер договора, без даты.
3. place: блок и этажи, если они написаны. В name оставь только работу или товар.
4. Числа без пробелов, копейки через точку. Дата в виде ГГГГ-ММ-ДД.
5. advance: только если в документе есть строка о зачтённом или удержанном авансе. to_pay: только если есть отдельная строка «к оплате».
6. unsure оставь пустым, если всё читается. Если цифру не видно из-за блика, сгиба или печати, не угадывай: поставь 0 и назови поле в unsure по-русски."""


def _schema() -> dict:
    """Схема для модели: все поля обязательны, чтобы она не пропускала их молча."""
    s = Doc.model_json_schema()

    def walk(o):
        if isinstance(o, dict):
            if "properties" in o:
                o["required"] = list(o["properties"])
                o["additionalProperties"] = False
            o.pop("default", None)
            o.pop("title", None) if not isinstance(o.get("title"), dict) else None
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(s)
    return s


SCHEMA = _schema()


def text_of(path: Path) -> str | None:
    """Текст PDF или таблицы Excel. None: в файле только картинка."""
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        rows = []
        for ws in load_workbook(path, data_only=True).worksheets:
            for r in ws.iter_rows(values_only=True):
                cells = [str(c) for c in r if c is not None]
                if cells:
                    rows.append(" | ".join(cells))
        return "\n".join(rows)
    if path.suffix.lower() == ".pdf":
        import pymupdf

        with pymupdf.open(path) as pdf:
            text = "\n".join(_rows(page) for page in pdf)
            return text if len(text) > 60 else None
    return None


def _rows(page) -> str:
    """Текст страницы строками. Таблицы берём по линиям, чтобы ячейка в две строки не развалилась.
    Повёрнутый текст пропускаем: это буквы на печатях."""
    tables = [(tb.bbox, tb.extract()) for tb in page.find_tables().tables if tb.row_count > 1 and tb.col_count > 2]
    out: list[tuple[float, float, str]] = []
    for (x0, y0, _, _), rows in tables:
        for i, r in enumerate(rows):
            cells = [" ".join(str(c).split()) for c in r if c is not None]
            if any(cells):
                out.append((y0 + i * 0.01, x0, " | ".join(cells)))
    cells = []
    for block in page.get_text("dict")["blocks"]:
        for ln in block.get("lines", []):
            s = "".join(sp["text"] for sp in ln["spans"]).strip()
            x0, y0, x1, y1 = ln["bbox"]
            y, x = (y0 + y1) / 2, (x0 + x1) / 2
            if s and abs(ln["dir"][1]) < 0.02 and not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b, _ in tables):
                cells.append((y, x0, s))
    row: list = []
    for y, x, s in sorted(cells):
        if row and abs(row[0] - y) < 4:
            row[1].append((x, s))
        else:
            if row:
                out.append((row[0], 0, " | ".join(v for _, v in sorted(row[1]))))
            row = [y, [(x, s)]]
    if row:
        out.append((row[0], 0, " | ".join(v for _, v in sorted(row[1]))))
    return "\n".join(s for _, _, s in sorted(out))


def type_of(text: str | None) -> str | None:
    """Вид документа по заголовку, если текст есть. Модель здесь не нужна. «Счёт KZ…» в реквизитах не заголовок."""
    head = " ".join((text or "").split())[:700].lower()
    found = [
        (m.start(), k)
        for k, rx in (
            ("waybill", r"накладная"),
            ("act", r"\bакт\b"),
            ("invoice", r"\bсч[её]т\s+(?!kz)(на оплату|№|\S*\d)"),
        )
        if (m := re.search(rx, head))
    ]
    return min(found)[1] if found else None


def image_of(path: Path, side: int = 1568) -> str:
    """Картинка для модели в base64: фото как есть, скан из PDF рисуем сами."""
    from PIL import Image, ImageOps

    if path.suffix.lower() == ".pdf":
        import pymupdf

        with pymupdf.open(path) as pdf:
            pix = pdf[0].get_pixmap(dpi=170)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    else:
        img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    img.thumbnail((side, side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


class Reader:
    pause = 1.5  # секунд до повтора

    def __init__(self, url: str = URL, model: str = MODEL, key: str = KEY, timeout: float = 120):
        self.model = model
        self.http = httpx.Client(
            base_url=url.rstrip("/") + "/", timeout=timeout, headers={"Authorization": f"Bearer {key}"}
        )

    def ask(self, content, *, temperature: float = 0.0) -> Doc:
        body = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": 1500,
            "reasoning_effort": "none",
            "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": content}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "doc", "strict": True, "schema": SCHEMA},
            },
        }
        for left in (2, 1, 0):  # сервер модели изредка отвечает ошибкой: повторяем, а не теряем документ
            try:
                r = self.http.post("chat/completions", json=body)
                r.raise_for_status()
                return Doc.model_validate(json.loads(r.json()["choices"][0]["message"]["content"]))
            except (httpx.HTTPError, ValueError) as e:
                asked_wrong = isinstance(e, httpx.HTTPStatusError) and e.response.status_code < 500
                if asked_wrong or not left:
                    raise
                time.sleep(self.pause)
        raise AssertionError

    def read(self, path: Path | str) -> Doc:
        path = Path(path)
        text = text_of(path)
        first = self.ask(self._content(path, text))
        kind = type_of(text)
        if kind:
            first.type = kind
        wrong = doubts(first)
        if not wrong:
            return first
        # второе чтение: другой размер картинки, чтобы ошибка не повторилась сама собой
        try:
            second = self.ask(
                self._content(path, text, 2000, "Прочитай ещё раз и внимательно сверь: " + ", ".join(wrong) + ".")
            )
        except (httpx.HTTPError, ValueError):
            return first
        if kind:
            second.type = kind
        return settle(first, second)

    @staticmethod
    def _content(path: Path, text: str | None, side: int = 1568, more: str = ""):
        if text:
            return f"{more}\nТекст документа:\n{text}".strip()
        return [
            {"type": "text", "text": more or "Перепиши документ с фотографии в форму."},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_of(path, side)}},
        ]


def doubts(d: Doc) -> list[str]:
    """Поля, которым нельзя верить без второго чтения."""
    out = [f"поле «{u}»" for u in d.unsure]
    if not bin_ok(d.bin):
        out.append("БИН поставщика")
    if d.iban and not iban_ok(d.iban):
        out.append("счёт поставщика")
    for x in d.lines:
        if abs(round(x.qty * x.price, 2) - x.sum) > 1:
            out.append(f"количество, цена и сумма в строке «{x.name[:40]}»")
    s, vat = sum(x.sum for x in d.lines), d.vat or 0
    on_top = abs(s * 0.16 - vat) < abs(s * 16 / 116 - vat)  # налог прибавлен снизу, а не сидит внутри
    if d.lines and abs(s + (vat if on_top else 0) - d.total) > 1:
        out.append("итог")
    if not d.lines:
        out.append("строки таблицы")
    return out


def settle(a: Doc, b: Doc) -> Doc:
    """Два чтения: верим тому, где всё сходится. Совпали с ошибкой: ошибка в самом документе. Разошлись: спросим человека."""
    wa, wb = doubts(a), doubts(b)
    if not wb:
        return b
    if not wa:
        return a
    out = b.model_copy(deep=True)
    unsure = set(a.unsure) & set(b.unsure) if a.unsure and b.unsure else set(a.unsure or b.unsure)
    if a.bin != b.bin:
        unsure.add("БИН")
    if (a.iban or "") != (b.iban or ""):
        unsure.add("счёт поставщика")
    if a.total != b.total:
        unsure.add("итог")
    if [(x.qty, x.price, x.sum) for x in a.lines] != [(x.qty, x.price, x.sum) for x in b.lines]:
        unsure.add("количество и сумма")
    if any(x.qty <= 0 for x in b.lines) and not unsure:
        unsure.add("количество")
    out.unsure = sorted(unsure)
    return out
