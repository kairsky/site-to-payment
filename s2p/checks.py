"""Сверка документа с договором, площадкой, накладными и прошлыми документами.

Здесь нет нейросети. Каждое правило отвечает на один вопрос и говорит, что в документе,
что на самом деле, откуда это известно и сколько тенге остановить.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date

from .hear import KINDS, WORKS, _distance, _find, split_words, tag
from .schema import Doc, bin_ok, iban_ok
from .site import Site

EPS = 1.0  # тенге: меньше этого расхождение считаем округлением


@dataclass
class Finding:
    code: str
    severity: str  # stop: не платить, part: платить без этой суммы, ask: решает человек
    title: str
    doc_says: str
    truth_says: str
    source: str
    amount: float = 0.0
    where: dict | None = None


@dataclass
class Verdict:
    status: str  # pay, part, stop, ask
    due: float
    pay: float
    hold: float
    findings: list[Finding] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Contract:
    no: str
    supplier: str
    bin: str
    iban: str
    object: str
    start: date
    end: date
    advance: float
    prices: list[dict]

    def price(self, name: str, unit: str | None = None) -> dict | None:
        """Строка договора, к которой относится строка документа: по словам и цифрам названия."""
        want = _words(name)
        best, score = None, 0.0
        for p in self.prices:
            have = _words(p["name"])
            s = len(want & have) / max(1, len(want | have)) + (0.05 if unit and unit == p["unit"] else 0)
            if s > score:
                best, score = p, s
        return best if score >= 0.34 else None


@dataclass
class Known:
    """Всё, с чем сверяем."""

    contracts: dict[str, Contract]
    sites: dict[str, Site]
    docs: list[Doc] = field(default_factory=list)  # уже принятые и сегодняшние, по порядку
    vat: float = 16
    today: date | None = None


def _words(t: str) -> set[str]:
    t = re.sub(r"[«»\"(),.]", " ", t.lower().replace("ё", "е"))
    return {w[:6] for w in re.split(r"[\s/×x*]+", t) if len(w) > 1}


def money(v: float) -> str:
    t = f"{abs(v):,.2f}".replace(",", " ").replace(".", ",")
    return ("−" if v < 0 else "") + (t[:-3] if t.endswith(",00") else t) + " ₸"


def num(v: float) -> str:
    return f"{v:,.3f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def place(line) -> tuple[str | None, list[int], str | None]:
    """Блок, этажи и вид работ из строки документа. Разбирает тот же код, что слушает прораба."""
    toks = tag(split_words(f"{line.place or ''} . {line.name}"))
    block = next((t.value for t in toks if t.kind == "block"), None)
    floors = next((t.value for t in toks if t.kind == "floor"), [])
    kind = next((k for w in split_words(line.name) if (k := _find(WORKS, w))), None)
    return block, floors, kind


def where_text(block: str | None, floors: list[int]) -> str:
    b = "" if not block else block if len(block) > 1 else f"блок {block}"
    f = "" if not floors else f"{floors[0]} этаж" if len(floors) == 1 else f"этажи {floors[0]}–{floors[-1]}"
    return ", ".join(x for x in (b, f) if x)


def same_doc(a: Doc, b: Doc) -> bool:
    return a.type == b.type and a.number == b.number and a.bin == b.bin and a.date == b.date


def find_contract(doc: Doc, known: Known) -> Contract | None:
    """Договор по номеру. Номер прочитан с опечаткой: ищем у того же поставщика по БИН."""
    c = known.contracts.get(doc.contract or "")
    if c or not doc.contract:
        return c
    near = [
        x for x in known.contracts.values() if x.bin == doc.bin and _distance(x.no.lower(), doc.contract.lower()) <= 2
    ]
    return near[0] if len(near) == 1 else None


def check(doc: Doc, known: Known) -> Verdict:
    out: list[Finding] = []
    earlier = []
    for d in known.docs:  # всё, что пришло до этого документа
        if d is doc:
            break
        earlier.append(d)
    c = find_contract(doc, known)

    if doc.unsure:
        out.append(
            Finding(
                "unsure",
                "ask",
                "Не прочиталось",
                ", ".join(doc.unsure),
                "посмотрите документ и впишите",
                "чтение документа",
            )
        )
    if not c:
        out.append(
            Finding(
                "contract",
                "ask",
                "Договора нет в базе",
                f"договор № {doc.contract or 'не указан'}",
                "такого договора нет",
                "реестр договоров",
            )
        )
    if doc.bin and not bin_ok(doc.bin):
        out.append(
            Finding("bin", "ask", "Ошибка в БИН", doc.bin, "контрольная цифра не сходится", "расчёт по 12 цифрам")
        )
    if doc.type == "waybill":
        return _sum_up(doc, out)

    if twin := next((d for d in earlier if same_doc(d, doc)), None):
        out.append(
            Finding(
                "duplicate",
                "stop",
                "Этот документ уже был",
                f"№ {doc.number} от {ru(doc.date)}",
                f"такой же на {money(twin.due)} уже в реестре",
                "реестр документов",
                doc.due,
            )
        )
    if c and doc.iban and doc.iban != c.iban:
        out.append(
            Finding(
                "iban",
                "stop",
                "Другой счёт для оплаты",
                tail(doc.iban),
                f"в договоре {tail(c.iban)}",
                f"договор № {c.no}",
                doc.due,
            )
        )
    if c and known.today and not (c.start.isoformat() <= doc.date <= c.end.isoformat()):
        out.append(
            Finding(
                "term",
                "ask",
                "Договор не действует на эту дату",
                ru(doc.date),
                f"срок договора {ru(c.start.isoformat())} – {ru(c.end.isoformat())}",
                f"договор № {c.no}",
            )
        )

    out += _arithmetic(doc, known.vat)
    g = gross(doc, known.vat)
    if c:
        for ln in doc.lines:
            p = c.price(ln.name, ln.unit)
            if not p:
                out.append(
                    Finding(
                        "line",
                        "ask",
                        "Нет такой строки в договоре",
                        ln.name,
                        "в приложении к договору её нет",
                        f"договор № {c.no}",
                    )
                )
                continue
            full = round(ln.price * g, 2)
            if full - p["price"] > 0.02 * g:
                out.append(
                    Finding(
                        "price",
                        "part",
                        "Цена выше договорной",
                        f"{money(full)} за {ln.unit}",
                        f"в договоре {money(p['price'])}",
                        f"договор № {c.no}",
                        round((full - p["price"]) * ln.qty, 2),
                    )
                )
        if doc.type == "act":
            out += _volume(doc, c, known, earlier)
        else:
            out += _delivered(doc, c, known, earlier)
        if c.advance and doc.type == "act":
            need, got = round(doc.total * c.advance / 100, 2), doc.advance or 0
            if need - got > EPS:
                out.append(
                    Finding(
                        "advance",
                        "part",
                        "Аванс не зачтён" if not got else "Аванс зачтён не полностью",
                        f"зачтено {money(got)}",
                        f"по договору {num(c.advance)} %: {money(need)}",
                        f"договор № {c.no}",
                        round(need - got, 2),
                    )
                )
    return _sum_up(doc, out)


def gross(doc: Doc, vat: float) -> float:
    """Во сколько раз цена с НДС больше цены строки. 1: НДС уже внутри, 1,16: его прибавили снизу."""
    s = sum(ln.sum for ln in doc.lines)
    on_top = doc.vat and abs(s * vat / 100 - doc.vat) < abs(s * vat / (100 + vat) - doc.vat) and doc.total > s + EPS
    return 1 + vat / 100 if on_top else 1.0


def _arithmetic(doc: Doc, vat: float) -> list[Finding]:
    out = []
    extra = 0.0
    for ln in doc.lines:
        real = round(ln.qty * ln.price, 2)
        if abs(real - ln.sum) > EPS:
            extra += ln.sum - real
            out.append(
                Finding(
                    "math",
                    "part" if ln.sum > real else "ask",
                    "Строка посчитана неверно",
                    f"{num(ln.qty)} × {num(ln.price)} = {money(ln.sum)}",
                    f"должно быть {money(real)}",
                    "пересчёт",
                    max(0.0, round(ln.sum - real, 2)),
                )
            )
    real = round(sum(ln.sum for ln in doc.lines), 2)
    if gross(doc, vat) > 1:
        real = round(real + (doc.vat or 0), 2)
    if abs(real - doc.total) > EPS:
        out.append(
            Finding(
                "math",
                "part" if doc.total > real else "ask",
                "Итог не сходится со строками",
                money(doc.total),
                f"сумма строк {money(real)}",
                "пересчёт",
                max(0.0, round(doc.total - real, 2)),
            )
        )
    if doc.vat is not None:
        want = round(doc.total * vat / (100 + vat), 2)
        if abs(want - doc.vat) > max(EPS, doc.total * 1e-6):
            out.append(
                Finding(
                    "vat",
                    "ask",
                    "НДС посчитан неверно",
                    money(doc.vat),
                    f"{num(vat)} % в сумме: {money(want)}",
                    "пересчёт",
                )
            )
    return out


def _volume(doc: Doc, c: Contract, known: Known, earlier: list[Doc]) -> list[Finding]:
    """Больше ли в акте, чем подтвердил прораб, с учётом прошлых актов."""
    out, site = [], known.sites.get(c.object)
    if not site:
        return out
    for ln in doc.lines:
        block, floors, kind = place(ln)
        if not kind or block not in site.floors or ln.unit != KINDS[kind][1]:
            continue
        before = 0.0
        for d in earlier:
            if d.type == "act" and d.contract == doc.contract and not same_doc(d, doc):
                for x in d.lines:
                    b2, f2, k2 = place(x)
                    if (b2, k2) == (block, kind) and (set(f2) & set(floors) or not floors):
                        before += x.qty
        have = site.confirmed(block, floors, kind)
        plan = site.planned(block, floors, kind)
        over = round(ln.qty + before - have, 3)
        if over > max(0.001, 0.005 * ln.qty):
            over = min(over, ln.qty)
            p = c.price(ln.name, ln.unit)
            cost = min(ln.price * gross(doc, known.vat), p["price"]) if p else ln.price
            hold = round(over * cost, 2)
            said = f"{num(ln.qty)} {ln.unit}" + (f" и ещё {num(before)} в прошлых актах" if before else "")
            out.append(
                Finding(
                    "volume",
                    "part",
                    "Объём больше, чем на площадке",
                    said,
                    f"подтверждено {num(have)} {ln.unit}" + (f" из {num(plan)} по проекту" if plan else ""),
                    "отчёты прораба",
                    hold,
                    {
                        "block": block,
                        "floors": floors,
                        "kind": kind,
                        "claimed": ln.qty,
                        "confirmed": have,
                        "plan": plan,
                        "over": over,
                    },
                )
            )
    return out


def _delivered(doc: Doc, c: Contract, known: Known, earlier: list[Doc]) -> list[Finding]:
    """Привезли ли то, за что просят деньги. Окна с монтажом сверяем с площадкой."""
    out = []
    bills = [d for d in known.docs if d.type == "waybill" and d.contract == doc.contract]
    for ln in doc.lines:
        p = c.price(ln.name, ln.unit)
        key = p["kind"] if p else None
        got = sum(x.qty for d in bills for x in d.lines if (q := c.price(x.name, x.unit)) and q["kind"] == key)
        if not bills:
            continue
        paid = sum(
            x.qty
            for d in earlier
            if d.type == "invoice" and d.contract == doc.contract and not same_doc(d, doc)
            for x in d.lines
            if (q := c.price(x.name, x.unit)) and q["kind"] == key
        )
        over = round(ln.qty + paid - got, 3)
        if over > 0.001:
            over = min(over, ln.qty)
            cost = min(ln.price * gross(doc, known.vat), p["price"]) if p else ln.price
            n = sum(1 for d in bills if any((q := c.price(x.name, x.unit)) and q["kind"] == key for x in d.lines))
            out.append(
                Finding(
                    "delivered",
                    "part",
                    "Привезли меньше, чем в счёте",
                    f"{num(ln.qty)} {ln.unit}",
                    f"по накладным {num(max(0.0, got - paid))} {ln.unit}",
                    f"накладные: {n}",
                    round(over * cost, 2),
                )
            )
    return out


def _sum_up(doc: Doc, out: list[Finding]) -> Verdict:
    due = doc.due if doc.type != "waybill" else 0.0
    if any(f.severity == "stop" for f in out):
        return Verdict("stop", due, 0.0, due, out)
    if any(f.severity == "ask" for f in out):
        return Verdict("ask", due, 0.0, due, out)
    hold = min(due, round(sum(f.amount for f in out), 2))
    return Verdict("part" if hold else "pay", due, round(due - hold, 2), hold, out)


def tail(v: str) -> str:
    return f"{v[:4]} … {v[-4:]}"


def ru(iso: str) -> str:
    return ".".join(reversed(iso.split("-")))


__all__ = [
    "Contract",
    "Finding",
    "Known",
    "Verdict",
    "bin_ok",
    "check",
    "iban_ok",
    "money",
    "num",
    "place",
    "where_text",
]
