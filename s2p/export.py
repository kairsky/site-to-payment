"""Что уходит дальше: реестр платежей в Excel, файл платёжек для 1С и письмо поставщику."""

from __future__ import annotations

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .checks import Verdict, money, num, ru
from .schema import Doc

STATUS = {"pay": "Оплатить", "part": "Оплатить частично", "stop": "Остановлен", "ask": "Нужен человек"}


def register(rows: list[dict], day: date) -> bytes:
    """Реестр на оплату. Итоги формулами: бухгалтер может править суммы прямо в файле."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Реестр"
    ws.append([f"Реестр на оплату, {day:%d.%m.%Y}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    head = [
        "Документ",
        "Дата",
        "Поставщик",
        "БИН",
        "Счёт",
        "Договор",
        "Объект",
        "Просят",
        "К оплате",
        "Остановлено",
        "Решение",
        "Почему",
    ]
    ws.append(head)
    for c in ws[3]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="FFE9A8")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        no = r.get("decision") == "reject"  # человек отказал: сумма к оплате обнуляется, что бы ни решила программа
        ws.append(
            [
                r["number"],
                r["date"],
                r["supplier"],
                r["bin"],
                r["iban"],
                r["contract_no"],
                r["object"],
                float(r["due"]),
                0 if no else float(r["pay"]),
                float(r["due"] if no else r["hold"]),
                "Отклонён" if no else STATUS[r["status"]],
                r["why"],
            ]
        )
        fill = "FBD5CF" if no else {"pay": None, "part": "FFF3D6", "stop": "FBD5CF", "ask": "DCE6F7"}[r["status"]]
        if fill:
            for c in ws[ws.max_row]:
                c.fill = PatternFill("solid", fgColor=fill)
    last = ws.max_row
    ws.append(
        ["Итого", None, None, None, None, None, None]
        + [f"=SUM({get_column_letter(c)}4:{get_column_letter(c)}{last})" for c in (8, 9, 10)]
    )
    for c in ws[last + 1]:
        c.font = Font(bold=True)
    for row in ws.iter_rows(min_row=4, max_row=last + 1):
        row[1].number_format = "DD.MM.YYYY"
        for c in row[7:10]:
            c.number_format = "#,##0.00"
        row[11].alignment = Alignment(wrap_text=True, vertical="top")
    for c, w in zip("ABCDEFGHIJKL", (11, 12, 28, 15, 24, 10, 26, 16, 16, 16, 19, 70)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:L{last}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def bank_1c(rows: list[dict], buyer: dict, day: date, first: int = 1) -> str:
    """Платёжные поручения текстом 1CClientBankExchange: 1С загружает его обработкой «Клиент-банк»."""
    pay = [r for r in rows if float(r["pay"]) > 0 and r.get("decision") != "reject"]
    out = [
        "1CClientBankExchange",
        "ВерсияФормата=2.00",
        "Кодировка=UTF-8",
        "Отправитель=Site to payment",
        "Получатель=1С:Бухгалтерия",
        f"ДатаСоздания={day:%d.%m.%Y}",
        f"ДатаНачала={day:%d.%m.%Y}",
        f"ДатаКонца={day:%d.%m.%Y}",
        f"РасчСчет={buyer['iban']}",
    ]
    for n, r in enumerate(pay, first):
        s = float(r["pay"])
        out += [
            "СекцияДокумент=ПлатежноеПоручение",
            f"Номер={n}",
            f"Дата={day:%d.%m.%Y}",
            f"Сумма={s:.2f}",
            f"ПлательщикНаименование={buyer['name']}",
            f"ПлательщикБИН_ИИН={buyer['bin']}",
            f"ПлательщикИИК={buyer['iban']}",
            f"ПолучательНаименование={r['supplier']}",
            f"ПолучательБИН_ИИН={r['bin']}",
            f"ПолучательИИК={r['iban']}",
            "КодНазначенияПлатежа=710",
            f"НазначениеПлатежа=Оплата по документу № {r['number']} от {ru(r['date'].isoformat() if hasattr(r['date'], 'isoformat') else r['date'])}, договор № {r['contract_no']}, в т. ч. НДС {s * 16 / 116:.2f}",
            "КонецДокумента",
        ]
    return "\r\n".join([*out, "КонецФайла", ""])


def letter(d: Doc, v: Verdict) -> str:
    """Письмо поставщику: что не сошлось и что сделать. Решение подписывает человек."""
    kind = {"act": "акту", "invoice": "счёту", "waybill": "накладной"}[d.type]
    out = [f"{d.supplier}", "", f"По {kind} № {d.number} от {ru(d.date)} на {money(d.due)} есть расхождения:", ""]
    out += [
        f"{i}. {f.title}: {f.doc_says}; {f.truth_says}. Источник: {f.source}."
        + (f" Сумма: {money(f.amount)}." if f.amount else "")
        for i, f in enumerate(v.findings, 1)
    ]
    out += ["", f"К оплате принимаем {money(v.pay)}." if v.pay else "Оплату приостанавливаем до ответа."]
    want = {
        "volume": "Пришлите акт на подтверждённый объём или вызовите нас на совместный обмер.",
        "iban": "Подтвердите новый счёт письмом за подписью директора. Мы перезвоним по номеру из договора.",
        "duplicate": "Подтвердите, что второй документ отправлен по ошибке.",
        "delivered": "Пришлите недостающие накладные или исправьте количество в счёте.",
        "price": "Исправьте цену по приложению к договору.",
        "advance": "Зачтите аванс в акте.",
        "math": "Пересчитайте сумму и пришлите исправленный документ.",
    }
    out += [want[c] for c in dict.fromkeys(f.code for f in v.findings) if c in want]
    return "\n".join(out)


__all__ = ["bank_1c", "letter", "num", "register"]
