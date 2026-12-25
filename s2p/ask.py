"""Вопрос директора → ответ с доказательством: главное число, фраза, строки и место на стройке.

Что спросили, решает question.py. Здесь для каждой темы одна функция, она считает ответ по данным дня.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace

from .checks import money, num, place, where_text
from .day import Day
from .hear import GOODS, KINDS, WORKS, _find
from .numbers import plural, read_number
from .question import WHO_IS, Question, read
from .site import COST, Site


@dataclass
class Answer:
    intent: str
    text: str
    big: str | None = None
    rows: list[dict] = field(default_factory=list)  # title, value, note
    source: str = ""
    look: dict | None = None  # куда смотреть камере: object, block, floors, kind

    def as_dict(self) -> dict:
        return asdict(self)


ASK_ME = [
    "Где мы отстаём?",
    "Сколько остановили и почему?",
    "Кому платим завтра?",
    "Почему стоял кран?",
    "Что нужно на завтра?",
    "Сколько людей сегодня?",
    "Кто поменял реквизиты?",
    "Что с кладкой в блоке Б?",
    "Что по бизнес-центру?",
    "Что с Металл База?",
    "Весь ли бетон залили?",
]
KNOWS = "Спросите про деньги, сроки, людей, простои, материалы, договоры или любой документ по номеру."
KIND_OF = {
    "act": ("акт", "акта", "актов"),
    "invoice": ("счёт", "счёта", "счетов"),
    "waybill": ("накладная", "накладные", "накладных"),
}
OF = {"school": "на школе", "tower": "на бизнес-центре"}
TO = {"school": "на школу ", "tower": "на бизнес-центр "}
FOR = {
    "Арматура": "арматуру",
    "Вязальная проволока": "проволоку",
    "masonry": "кладку",
    "plaster": "штукатурку",
    "screed": "стяжку",
    "roof": "кровлю",
}  # платим за что
EACH = {
    "people",
    "pay",
    "due",
    "hold",
    "delivered",
    "goods",
    "ready",
}  # по этим темам обе стройки можно сравнить одним ответом
FLOOR = r"как\w* этаж|(қай|нешінші) қабат"  # «на каком этаже»
BY_GOODS = {
    "Бетон": ("beton", "beton250", "beton400"),
    "Арматура": ("arm12", "arm16"),
    "Газоблок": ("gas",),
    "Клей": ("glue",),
    "Вязальная проволока": ("wire",),
    "Окна": ("windows",),
}


def answer(text: str, day: Day) -> Answer | None:
    """None: программа не поняла вопрос. Ответ с темой none: поняла, но таких данных нет."""
    q = read(text, day)
    a = _reply(q, day) if q.words else None
    if (
        a and a.intent not in ("none", "help") and not a.look and (q.object or q.block)
    ):  # камера летит туда, о чём спросили
        a.look = {"object": q.object, "block": q.block, "floors": q.floors, "kind": q.kind}
    return a


def _reply(q: Question, day: Day) -> Answer | None:
    if q.topic == "doc":
        return _doc(q, day)
    if q.topic == "none":
        return _none(q)
    if q.sum and (a := _by_sum(q, day)):
        return a
    if q.topic.startswith("code:"):
        return _code(q, day)
    if q.contract and q.contract not in day.known.contracts:
        return Answer(
            "none",
            f"Договора № {q.contract} в базе нет. Есть № {', № '.join(sorted(day.known.contracts))}.",
            None,
            [],
            "реестр договоров",
        )
    if q.strange:
        return Answer(
            "none",
            f"Компании «{q.strange}» в договорах нет. Есть: {', '.join(dict.fromkeys(_name(c.supplier) for c in day.known.contracts.values()))}.",
        )
    make = TOPICS.get(q.topic) or _about_what(q)
    if (
        make and q.both and q.topic in EACH and not (q.supplier or q.block or q.floors)
    ):  # названы обе стройки: отвечаем про каждую
        plain = re.sub(r"больше|меньше|больш\w+|көп\w*|\bаз\b", "", q.text)
        a = [make(replace(q, text=plain, object=o, both=False), day) for o in day.known.sites]
        return Answer(
            a[0].intent,
            " ".join(x.text for x in a),
            None,
            [{"title": s.name, "value": x.big or "", "note": ""} for s, x in zip(day.known.sites.values(), a)],
            a[0].source,
        )
    return make(q, day) if make else None


def _about_what(q: Question) -> Callable | None:
    """Темы нет, но названо, о чём речь: поставщик, работа, материал или место."""
    return (
        _supplier
        if q.supplier
        else _work
        if q.kind
        else _goods
        if q.goods
        else _place
        if q.block or q.floors
        else _object
        if q.object
        else None
    )


# ---------- маленькие помощники ----------
def short(v: float) -> str:
    """22 144 600 → «22,1 млн ₸»."""
    return f"{v / 1e6:.1f}".replace(".", ",") + " млн ₸" if abs(v) >= 1e6 else money(v)


def qty(n: float, unit: str) -> str:
    """«500 мешков», «20 поддонов», «228 м³»."""
    many = {"мешок": ("мешок", "мешка", "мешков"), "поддон": ("поддон", "поддона", "поддонов")}
    return f"{num(n)} {plural(n, *many[unit]) if unit in many else unit}"


def _days(n: int) -> str:
    return f"{n} {plural(n, 'день', 'дня', 'дней')}"


def _date(d) -> str:
    return f"{d:%d.%m.%Y}" if hasattr(d, "strftime") else ".".join(reversed(d.split("-")))


def _name(supplier: str) -> str:
    return re.sub(r"ТОО |[«»]", "", supplier)


def _papers(day: Day, q: Question | None = None, waybills: bool = False) -> list[tuple]:
    """Документы дня с решением по каждому. Вопрос сужает список: объект, поставщик, вид документа, работа."""
    out = []
    for d, v in zip(day.known.docs, day.verdicts()):
        c = day.known.contracts.get(d.contract or "")
        if (
            (d.type == "waybill") != waybills
            or q
            and (
                q.supplier
                and d.supplier != q.supplier
                or q.object
                and c
                and c.object != q.object
                or q.type
                and d.type != q.type
            )
        ):
            continue
        if q and (q.kind or q.goods) and not q.supplier and not any(_same(ln.name, q) for ln in d.lines):
            continue
        out.append((d, v))
    return out


def _same(name: str, q: Question) -> bool:
    """Строка документа о той работе или о том материале, про которые спросили."""
    words = name.lower().split()
    return (
        any(_find(WORKS, w) == q.kind for w in words if q.kind) or bool(q.goods) and _find(GOODS, words[0]) == q.goods
    )


def _look(papers: list[tuple]) -> dict | None:
    """Место на стройке, о котором говорит первый документ с блоком и этажом."""
    for _, v in papers:
        for f in v.findings:
            if f.where:
                return {"object": "school", **{k: f.where[k] for k in ("block", "floors", "kind")}}
    return None


def _row(d, v, value: float | None = None) -> dict:
    f = v.findings[0] if v.findings else None
    fine = f"работ на {money(d.total)}, аванс {money(d.advance)} вычтен" if d.advance else "всё сошлось"
    return {
        "title": f"{_name(d.supplier)}, {KIND_OF[d.type][0]} № {d.number}",
        "value": money(v.hold or v.pay if value is None else value),
        "note": f"{f.title}: {f.doc_says}, {f.truth_says}" if f else fine,
        "doc": f"{d.type}-{d.number}",
    }


def _foreman(who: str) -> str:
    """«Прораб, блок Б» → «прораб блока Б»."""
    at = who.split(", ")[-1]
    return f"прораб {at.replace('блок ', 'блока ') if at.startswith('блок') else at + 'а'}"


def _head(q: Question, text: str) -> str:
    """«Металл База 9: остановлено 6 210 000 ₸»: название впереди, чтобы его цифра не слилась с суммой."""
    return f"{_name(q.supplier)}: {text[0].lower()}{text[1:]}" if q.supplier else text


def _where(q: Question) -> str:
    """«на школе», «за кладку»: чем вопрос сузил ответ."""
    what = (
        FOR.get(q.goods or "") or FOR.get(q.kind or "") or (q.goods or KINDS[q.kind][0]).lower()
        if q.goods or q.kind
        else ""
    )
    return "" if q.supplier else (f" за {what}" if what else "") + (f" {OF[q.object]}" if q.object else "")


def _sites(q: Question, day: Day) -> list[Site]:
    return [s for i, s in day.known.sites.items() if not q.object or i == q.object]


def _said(q: Question, day: Day) -> list:
    """Отчёты прорабов про то место, о котором спросили."""
    out = []
    for x in day.said:
        r = x.report
        here = {w.block for w in r.works} | {r.block}
        if (
            q.object
            and x.object != q.object
            or q.block
            and q.block not in here
            or q.floors
            and not any(set(w.floors) & set(q.floors) for w in r.works)
        ):
            continue
        out.append(x)
    return out


# ---------- честный отказ и подсказка ----------
def _none(q: Question) -> Answer:
    if q.missing == "решение":
        return Answer(
            "none", "Это решаете вы. Программа показывает факты: где расхождение, на какую сумму и откуда это известно."
        )
    if q.missing == "прошлые дни":
        return Answer(
            "none", "Здесь один день, 24 сентября. Про прошлые дни и уже сделанные платежи в этих данных ничего нет."
        )
    return Answer(
        "none",
        f"{f'Про {q.missing}' if q.missing else 'Об этом'} в данных ничего нет. Программа знает то, что сказали прорабы, и то, что написано в документах и договорах.",
    )


def _help(q: Question, day: Day) -> Answer:
    if q.has(r"откуда|сказал|уверен|точно|верить|қайдан"):
        return Answer(
            "help",
            "Из отчётов прорабов, документов поставщиков, договоров и графика. Откуда взято, написано под "
            "каждым ответом. Если данных нет, программа так и скажет.",
        )
    if q.has(r"числ|какой день|дата|свеж|қай күн"):
        return Answer(
            "help",
            f"Данные за {_date(day.known.today)}, на вечер: отчёты прорабов, {len(day.said)}, и документы, {len(day.known.docs)}.",
            _date(day.known.today),
        )
    hello = (
        "Здравствуйте. "
        if q.has(r"привет|здравств|добр(ый|ое)|с[аә]лем")
        else "Пожалуйста. "
        if q.has(r"спасиб|рахмет|благодар")
        else ""
    )
    return Answer("help", hello + KNOWS, None, [{"title": x, "value": "", "note": ""} for x in ASK_ME[:4]])


# ---------- документы и деньги ----------
def _doc(q: Question, day: Day) -> Answer:
    kind, number = q.doc
    all_ = list(zip(day.known.docs, day.verdicts()))
    found = [(d, v) for d, v in all_ if d.number == number and (kind is None or d.type == kind)] or [
        (d, v) for d, v in all_ if d.number == number
    ]
    if q.supplier and len({d.supplier for d, _ in found}) > 1:
        found = [(d, v) for d, v in found if d.supplier == q.supplier]
    if not found:
        have = sorted({int(d.number) for d, _ in all_ if d.type == (kind or "act")})
        return Answer(
            "doc",
            f"Документа № {number} сегодня не было. {'Сегодня пришли: ' + ', '.join(f'№ {n}' for n in have) + '.' if len(have) < 12 else ''}".strip(),
            None,
            [],
            "реестр документов",
        )
    d, v = max(found, key=lambda x: x[1].hold)
    f = v.findings[0] if v.findings else None
    lines = [
        {
            "title": ln.name
            + (
                f", {ln.place.lower() if ln.place.startswith('Спорт') else ln.place[0].lower() + ln.place[1:]}"
                if ln.place
                else ""
            ),
            "value": money(ln.sum),
            "note": f"{num(ln.qty)} {ln.unit} × {money(ln.price)}",
        }
        for ln in d.lines
    ]
    head = f"{KIND_OF[d.type][0].capitalize()} № {d.number}, {_name(d.supplier)}"
    if (c := day.known.contracts.get(d.contract or "")) and (
        c.object == "tower" or q.has(r"объект|стройк|площадк|\bгде\b|куда|нысан|құрылыс")
    ):
        head += ", школа" if c.object == "school" else ", бизнес-центр"
    if d.type == "waybill":
        return Answer(
            "doc",
            f"{head}: "
            + (f"{f.title.lower()}, {f.doc_says}. Решает человек." if f else "принята, читается полностью."),
            None,
            lines,
            f"накладная, договор № {d.contract}",
        )
    ln = d.lines[0] if d.lines else None
    if ln and (
        not f or q.has(r"(за|про|на) что|что (это )?за|что (внутри|там)|не үшін|не туралы")
    ):  # что именно оплачиваем
        head += f", {ln.name[0].lower() + ln.name[1:]} {num(ln.qty)} {ln.unit}" + (
            f" и ещё {len(d.lines) - 1}" if len(d.lines) > 1 else ""
        )
    say = (
        (f"работ на {money(d.total)}, минус аванс {money(d.advance)}. " if d.advance else "")
        + f"{'Просят' if d.advance else 'просят'} {money(v.due)}, "
        + (
            "всё сошлось, можно платить."
            if not v.hold
            else f"к оплате {money(v.pay)}, остановлено {money(v.hold)}. {f.title}: {f.doc_says}, {f.truth_says}.{_extra(d, f)}"
        )
    )
    if len(found) > 1 and any(x.code == "duplicate" for x in v.findings):
        say = f"пришёл дважды. Один платим, {money(found[0][1].pay)}, второй остановлен."
    why = [{"title": x.title, "value": money(x.amount), "note": f"{x.doc_says}, {x.truth_says}"} for x in v.findings]
    return Answer(
        "doc",
        f"{head}: {say}",
        short(v.hold or v.pay),
        why + lines,
        f"договор № {d.contract}" + (f", {f.source}" if f and "договор" not in f.source else ""),
        _look([(d, v)]) or _spot(d),
    )


def _by_sum(q: Question, day: Day) -> Answer | None:
    """«За что 438 тысяч?» Ищем документ с такой суммой: остановленной, запрошенной или к оплате."""
    papers = _papers(day, q if q.supplier else None)
    near = lambda v: v and abs(v - q.sum) / v < 0.01  # «6,2 миллиона» это 6 210 000
    for key, whole in (("hold", _hold), ("pay", _pay), ("due", _due)):
        if near(sum(getattr(v, key) for _, v in papers)):
            return whole(Question("", []), day)
    if not q.sum % 1e6:  # «шесть миллионов» вслух округляют: похожих документов может быть несколько
        like = [(d, v) for d, v in papers if v.hold and q.sum / 1e6 in (v.hold // 1e6, round(v.hold / 1e6))]
        if len(like) > 1:
            return Answer(
                "hold",
                f"Около {num(q.sum / 1e6)} млн ₸ остановлено в {len(like)} документах. Какой из них?",
                None,
                [_row(d, v, v.hold) for d, v in like],
                "сверка документов",
            )
        if like:
            return _doc(Question("", [], doc=(like[0][0].type, like[0][0].number), supplier=like[0][0].supplier), day)
    best = min(
        (
            (abs(getattr(v, key) - q.sum), d)
            for key in ("hold", "due", "pay")
            for d, v in papers
            if near(getattr(v, key))
        ),
        key=lambda x: x[0],
        default=None,
    )
    return _doc(Question("", [], doc=(best[1].type, best[1].number), supplier=best[1].supplier), day) if best else None


def _spot(d) -> dict | None:
    """Где на школе то, за что выставлен акт."""
    for ln in d.lines:
        b, f, k = place(ln)
        if b:
            return {"object": "school", "block": b, "floors": f, "kind": k}
    return None


def _extra(d, f) -> str:
    """Сколько лишнего приписали: остановленная сумма, делённая на цену."""
    ln = d.lines[0]
    return f" Лишние {qty(f.amount / ln.price, ln.unit)}." if f.code in ("volume", "delivered") and ln.price else ""


def _code(q: Question, day: Day) -> Answer:
    """Документы с одной ошибкой: чужой счёт, повтор, цена, объём, аванс, арифметика, недовоз, нечитаемое."""
    code = q.topic[5:]
    papers = [
        (d, v, f)
        for w in (False, True)
        for d, v in _papers(day, None, w)
        for f in v.findings
        if f.code == code
        and (
            d.supplier == q.supplier
            if q.supplier
            else not (q.kind or q.goods) or any(_same(ln.name, q) for ln in d.lines)
        )
    ]
    if not papers and (
        q.supplier or q.kind or q.goods
    ):  # у этого подрядчика или материала такой ошибки нет: отвечаем про него самого
        return _supplier(q, day) if q.supplier else _delivered(q, day) if q.goods and not q.kind else _hold(q, day)
    if not papers:
        return Answer(code, "Таких документов сегодня не было.", "0", [], "сверка документов")
    d, v, f = max(papers, key=lambda x: x[2].amount)
    head = f"{_name(d.supplier)}, {KIND_OF[d.type][0]} № {d.number}: {f.title[0].lower() + f.title[1:]}. "
    tail = {
        "iban": f"{money(v.hold)} не платим, пока поставщик не подтвердит.",
        "duplicate": f"Второй раз {money(v.hold)} не платим.",
        "unsure": f"Не видно: {f.doc_says}. Программа не угадывает и просит посмотреть.",
    }.get(
        code, f"{f.doc_says[0].upper() + f.doc_says[1:]}, {f.truth_says}.{_extra(d, f)} Остановлено {money(f.amount)}."
    )
    rows = (
        [
            {"title": "В документе", "value": f.doc_says, "note": f"{KIND_OF[d.type][0]} № {d.number}"},
            {"title": "В договоре", "value": f.truth_says.replace("в договоре ", ""), "note": f.source},
        ]
        if code == "iban"
        else [{**_row(a, b, c.amount), "note": f"{c.doc_says}, {c.truth_says}"} for a, b, c in papers]
    )
    return Answer(
        code,
        head + tail,
        None if code == "unsure" else short(v.hold if code in ("iban", "duplicate") else f.amount),
        rows,
        f.source,
        _look([(d, v)]),
    )


def _hold(q: Question, day: Day) -> Answer:
    papers = _papers(day, q)
    bad = sorted([x for x in papers if x[1].hold], key=lambda x: -x[1].hold)
    if not bad:
        return Answer(
            "hold",
            _head(
                q,
                f"Ничего не остановлено{_where(q)}: {'всё сошлось с договором и площадкой' if papers else 'таких документов сегодня не было'}.",
            ),
            "0 ₸",
            [_row(d, v) for d, v in papers],
            "сверка документов",
            {"object": q.object} if q.object else None,
        )
    total = sum(v.hold for _, v in bad)
    look = _look(bad)
    f = bad[0][1].findings[0]
    why = (
        f"{KIND_OF[bad[0][0].type][0]} № {bad[0][0].number}. {f.title}: {f.doc_says}, {f.truth_says}."
        if len(bad) == 1
        else f"{len(bad)} {plural(len(bad), 'документ', 'документа', 'документов')}. Решение по каждому за вами."
    )
    return Answer(
        "hold",
        _head(q, f"Остановлено{_where(q)} {money(total)}, {why}"),
        short(total),
        [_row(d, v, v.hold) for d, v in bad],
        "сверка документов с договорами, накладными и площадкой",
        look or {"object": "school"},
    )


def _part(q: Question, day: Day) -> Answer:
    """Платим не всё: часть суммы можно, часть остановлена."""
    x = sorted([(d, v) for d, v in _papers(day, q) if v.pay and v.hold], key=lambda p: -p[1].hold)
    if not x:
        return (
            _supplier(q, day)
            if q.supplier
            else Answer(
                "part",
                f"Таких документов{_where(q)} сегодня нет: каждый платим целиком или не платим совсем.",
                "0",
                [],
                "сверка документов",
            )
        )
    names = ", ".join(f"{KIND_OF[d.type][0]} № {d.number}" for d, _ in x)
    return Answer(
        "part",
        _head(
            q,
            f"Платим не всё по {len(x)} {plural(len(x), 'документу', 'документам', 'документам')}: {names}. К оплате {money(sum(v.pay for _, v in x))}, остановлено {money(sum(v.hold for _, v in x))}.",
        ),
        str(len(x)),
        [_row(d, v, v.hold) for d, v in x],
        "сверка документов",
        _look(x),
    )


def _clean(q: Question, day: Day) -> Answer:
    """Сколько документов без замечаний, а если спросили «кто», то у какой компании всё сошлось."""
    if q.supplier:
        return _supplier(q, day)
    if not q.has(r"\bкто|у кого|кем\b|кому|подрядчик|поставщик|фирм|компани|честн|довер|\bкім|мердігер"):
        x, bills = _papers(day, q), _papers(day, q, True)
        fine = sorted([(d, v) for d, v in x if not v.findings], key=lambda p: -p[1].pay)
        seen = sum(not v.findings for _, v in bills)
        if not x:
            return _docs(q, day)
        return Answer(
            "clean",
            f"Без замечаний{_where(q)} {len(fine)} из {len(x)} {plural(len(x), *{'act': ('акта', 'актов', 'актов'), 'invoice': ('счёта', 'счетов', 'счетов')}.get(q.type, ('документа', 'документов', 'документов')))} на оплату: {money(sum(v.pay for _, v in fine))}, можно подписывать."
            + (f" Накладных принято {seen} из {len(bills)}." if bills and q.type is None else ""),
            f"{len(fine)} из {len(x)}",
            [_row(d, v, v.pay) for d, v in fine],
            "сверка документов",
        )
    by: dict[str, list] = {}
    for d, v in _papers(day, q) + _papers(day, q, True):
        by.setdefault(d.supplier, []).append((d, v))
    good = {s: x for s, x in by.items() if not any(v.findings for _, v in x)}
    if not good:
        return _hold(q, day)
    names = [_name(s) for s in good]
    return Answer(
        "clean",
        f"Без замечаний: {', '.join(names[:-1]) + ' и ' + names[-1] if len(names) > 1 else names[0]}.",
        f"{len(good)} из {len(by)}",
        [
            {"title": _name(s), "value": money(sum(v.pay for _, v in x)), "note": f"документов: {len(x)}, всё сошлось"}
            for s, x in good.items()
        ],
        "сверка документов",
    )


def _share(q: Question, day: Day) -> Answer:
    papers = _papers(day, q)
    due, hold = sum(v.due for _, v in papers), sum(v.hold for _, v in papers)
    if not hold:
        return _hold(q, day)
    bad = sum(1 for _, v in papers if v.hold)
    return Answer(
        "share",
        f"Остановлено {money(hold)} из {money(due)}: это {bad} {plural(bad, 'документ', 'документа', 'документов')} из {len(papers)} на оплату.",
        f"{hold / due * 100:.0f} %",
        [_row(d, v, v.hold) for d, v in sorted(papers, key=lambda x: -x[1].hold) if v.hold],
        "сверка документов",
    )


def _pay(q: Question, day: Day) -> Answer:
    good = sorted([x for x in _papers(day, q) if x[1].pay], key=lambda x: -x[1].pay)
    if not good:
        return (
            _supplier(q, day)
            if q.supplier
            else Answer("pay", f"Платить{_where(q)} сегодня нечего.", "0 ₸", [], "реестр на оплату")
        )
    total = sum(v.pay for _, v in good)
    hold = sum(v.hold for _, v in _papers(day, q))
    if q.has(r"\b1 ?с\b|один ?эс|поручени|файл"):
        return Answer(
            "pay",
            f"Файл для 1С готов: {len(good)} {plural(len(good), 'платёжное поручение', 'платёжных поручения', 'платёжных поручений')} на {money(total)}. Остановленное в файл не попадает.",
            short(total),
            [_row(d, v, v.pay) for d, v in good[:6]],
            "реестр на оплату",
        )
    return Answer(
        "pay",
        _head(
            q,
            f"К оплате{_where(q)} {money(total)} по {len(good)} {plural(len(good), 'документу', 'документам', 'документам')}."
            + (f" Ещё {money(hold)} ждут ответа поставщиков." if hold else ""),
        ),
        short(total),
        [_row(d, v, v.pay) for d, v in good[:6]],
        "реестр на оплату",
        {"object": q.object} if q.object else None,
    )


def _due(q: Question, day: Day) -> Answer:
    papers = sorted(_papers(day, q), key=lambda x: -x[1].due)
    total, pay = sum(v.due for _, v in papers), sum(v.pay for _, v in papers)
    if not papers:
        return Answer("due", _head(q, f"Сегодня{_where(q)} ничего не просили."), "0 ₸", [], "документы дня")
    return Answer(
        "due",
        _head(
            q,
            f"Сегодня{_where(q)} просят {money(total)} по {len(papers)} {plural(len(papers), 'документу', 'документам', 'документам')}. Можно платить {money(pay)}.",
        ),
        short(total),
        [_row(d, v, v.due) for d, v in papers[:6]],
        "документы дня",
    )


def _docs(q: Question, day: Day) -> Answer:
    papers = _papers(day, q) + _papers(day, q, True)
    n = {t: sum(d.type == t for d, _ in papers) for t in KIND_OF}
    due = {t: sum(v.due for d, v in papers if d.type == t) for t in KIND_OF}
    parts = [f"{n[t]} {plural(n[t], *KIND_OF[t])}" for t in KIND_OF if n[t]]
    if not papers:
        return Answer("docs", _head(q, f"Документов{_where(q)} сегодня не было."), "0", [], "реестр документов")
    rows = [
        {
            "title": {"act": "Акты", "invoice": "Счета", "waybill": "Накладные"}[t],
            "value": str(n[t]),
            "note": f"на {money(due[t])}" if due[t] else "то, что привезли",
        }
        for t in KIND_OF
        if n[t]
    ]
    if len(papers) < 7:  # мало: называем каждый
        rows = [
            _row(d, v, v.due)
            if d.type != "waybill"
            else {
                "title": f"Накладная № {d.number}",
                "value": qty(d.lines[0].qty, d.lines[0].unit),
                "note": d.lines[0].name,
            }
            for d, v in papers
        ]
    which = f": № {', № '.join(d.number for d, _ in papers)}" if len(papers) < 7 and len(parts) == 1 else ""
    return Answer(
        "docs",
        _head(
            q,
            f"Сегодня{_where(q)} пришло {', '.join(parts[:-1]) + ' и ' + parts[-1] if len(parts) > 1 else parts[0]}{which}.",
        ),
        str(len(papers)),
        rows,
        "реестр документов",
    )


def _top(q: Question, day: Day) -> Answer:
    """Самый большой или самый маленький: документ, поставщик или остановленная сумма."""
    sign = 1 if q.topic == "low" else -1
    if not _papers(day, q):
        return _due(q, day)
    if q.has(r"останов|наруш|ошиб|расхожд|переплат|обман|тоқтат"):
        x = sorted([p for p in _papers(day, q) if p[1].hold], key=lambda p: sign * p[1].hold)
        if not x:
            return _hold(q, day)
        d, v = x[0]
        return Answer(
            "top",
            f"{_name(d.supplier)}, {KIND_OF[d.type][0]} № {d.number}: остановлено {money(v.hold)}. {v.findings[0].title}.",
            short(v.hold),
            [_row(a, b, b.hold) for a, b in x[:4]],
            "сверка документов",
            _look([x[0]]),
        )
    if q.type or q.has(r"документ|сумм"):
        x = sorted(_papers(day, q), key=lambda p: sign * p[1].due)
        d, v = x[0]
        return Answer(
            "top",
            f"{KIND_OF[d.type][0].capitalize()} № {d.number}, {_name(d.supplier)}: просят {money(v.due)}, к оплате {money(v.pay)}.",
            short(v.due),
            [_row(a, b, b.due) for a, b in x[:4]],
            "документы дня",
            _look([x[0]]) or _spot(d),
        )
    due = q.has(r"прос(ят|ит|или)|сұра")
    by: dict[str, list[float]] = {}
    for d, v in _papers(day, q):
        s = by.setdefault(d.supplier, [0, 0, 0])
        s[0] += v.pay
        s[1] += v.due
        s[2] += 1
    x = sorted(by.items(), key=lambda p: sign * p[1][due])
    name, s = x[0]
    return Answer(
        "top",
        f"{'Больше' if sign < 0 else 'Меньше'} всех {'просит' if due else 'получит'} {_name(name)}: {money(s[due])}."
        + ("" if due else f" Просят {money(s[1])}."),
        short(s[due]),
        [{"title": _name(k), "value": money(p[due]), "note": f"документов: {p[2]:.0f}"} for k, p in x[:4]],
        "реестр на оплату",
    )


def _supplier(q: Question, day: Day) -> Answer:
    if q.has(WHO_IS):
        c = next(c for c in day.known.contracts.values() if c.supplier == q.supplier)
        return Answer(
            "supplier",
            f"{_name(q.supplier)}, договор № {c.no} {OF[c.object]}: {'; '.join(p['name'][0].lower() + p['name'][1:] for p in c.prices)}.",
            None,
            [{"title": p["name"], "value": f"{money(p['price'])} за {p['unit']}", "note": ""} for p in c.prices],
            "реестр договоров",
            {"object": c.object},
        )
    docs = _papers(day, Question("", [], supplier=q.supplier))
    due, pay, hold = (sum(getattr(v, k) for _, v in docs) for k in ("due", "pay", "hold"))
    say = f"просит {money(due)}, к оплате {money(pay)}" + (
        f", остановлено {money(hold)}." if hold else ". Всё сошлось."
    )
    credit = sum(d.advance or 0 for d, _ in docs)
    if credit:
        say += f" Из работ на {money(sum(d.total for d, _ in docs))} вычтен аванс {money(credit)}."
    bad = next((v.findings[0] for _, v in docs if v.hold), None)
    return Answer(
        "supplier",
        f"{_name(q.supplier)} {say}" + (f" {bad.title}: {bad.doc_says}, {bad.truth_says}." if bad else ""),
        short(hold if q.topic == "hold" and hold else pay),
        [_row(d, v) for d, v in sorted(docs, key=lambda x: -x[1].hold)],
        "документы и договор",
        _look(docs) or next((s for d, _ in docs if (s := _spot(d))), None),
    )


# ---------- договоры ----------
def _prices(q: Question, day: Day) -> list[tuple]:
    want = BY_GOODS.get(q.goods or "", ())
    out = [
        (c, p)
        for c in day.known.contracts.values()
        for p in c.prices
        if (not q.supplier or c.supplier == q.supplier)
        and (not q.contract or c.no == q.contract)
        and (not q.object or c.object == q.object)
    ]
    if q.has(r"\bкран"):
        return [(c, p) for c, p in out if "кран" in p["name"].lower()]
    if q.has(r"насос"):
        return [(c, p) for c, p in out if "насос" in p["name"].lower()]
    if want or q.kind:
        out = [
            (c, p)
            for c, p in out
            if p["kind"] in want
            or q.kind
            and (p["kind"] == q.kind or not want and _find(WORKS, p["name"].lower().split()[0]) == q.kind)
        ]
    return [(c, p) for c, p in out if _mark(q) in p["name"]] or out


def _mark(q: Question) -> str:
    """Марка бетона или диаметр арматуры: «М400», «16 мм». Не назвали, значит, подходит любая."""
    said = {int(m.value) for i in range(len(q.words)) if (m := read_number(q.words, i)) and m.value == int(m.value)}
    if q.goods == "Бетон":
        return next((f"М{n}" for n in (250, 350, 400) if n in said), "")
    return next((f"{n} мм" for n in (12, 16) if n in said), "") if q.goods == "Арматура" else ""


def _price(q: Question, day: Day) -> Answer | None:
    found = _prices(q, day)
    if not found or not (q.kind or q.goods or q.supplier or q.contract or q.has(r"\bкран|насос")):
        return _none_price(q)
    rows = [
        {
            "title": p["name"],
            "value": f"{money(p['price'])} за {p['unit']}",
            "note": f"договор № {c.no}, {_name(c.supplier)}",
        }
        for c, p in found
    ]
    c, p = found[0]
    say = (
        f"{p['name']}: {money(p['price'])} за {p['unit']} по договору № {c.no}."
        if len(found) == 1
        else "По договорам: "
        + ", ".join(f"{x['name'].split(', с ')[0]} {money(x['price'])}" for _, x in found[:3])
        + "."
    )
    return Answer("price", say, money(p["price"]) if len(found) == 1 else None, rows, "приложения к договорам")


def _none_price(q: Question) -> Answer:
    return Answer(
        "none",
        "Такой цены в договорах нет. Есть кладка, кровля, окна, штукатурка, стяжка, фасад, бетон, "
        "арматура, газоблок, клей, кран и насос.",
    )


def _contracts(q: Question, day: Day) -> Answer:
    k = day.known
    found = [
        c
        for c in k.contracts.values()
        if (not q.contract or c.no == q.contract)
        and (not q.supplier or c.supplier == q.supplier)
        and (not q.object or c.object == q.object)
        and (not (q.kind or q.goods or q.has(r"\bкран|насос")) or any(c2 is c for c2, _ in _prices(q, day)))
    ]
    if not found:
        return Answer("contracts", "Такого договора в базе нет.", None, [], "реестр договоров")
    if q.has(r"в этом году|до конца года|к концу года|биыл"):
        found = [c for c in found if c.end.year == day.known.today.year] or found
    found.sort(key=lambda c: c.end)
    rows = [
        {
            "title": f"№ {c.no}, {_name(c.supplier)}",
            "value": f"до {_date(c.end)}",
            "note": k.sites[c.object].name + (f", аванс {num(c.advance)} %" if c.advance else ""),
        }
        for c in found
    ]
    if len(found) == 1:
        c = found[0]
        return Answer(
            "contracts",
            f"Договор № {c.no}, {_name(c.supplier)}: действует с {_date(c.start)} до {_date(c.end)}, "
            + (f"аванс {num(c.advance)} %." if c.advance else "без аванса."),
            f"до {_date(c.end)}",
            [
                {"title": p["name"], "value": f"{money(p['price'])} за {p['unit']}", "note": "цена по договору"}
                for p in c.prices
            ],
            "договор",
        )
    n = len({c.supplier for c in found})
    return Answer(
        "contracts",
        f"{len(found)} {plural(len(found), 'договор', 'договора', 'договоров')}, {n} {plural(n, 'компания', 'компании', 'компаний')}. Первым заканчивается № {found[0].no}, {_name(found[0].supplier)}: {_date(found[0].end)}.",
        f"до {_date(found[0].end)}"
        if q.has(r"перв|раньше|ближайш|скоро|скорее|бірінші")
        else str(n if q.has(r"подрядчик|поставщик|компани|фирм|мердігер") else len(found)),
        rows,
        "реестр договоров",
    )


def _advance(q: Question, day: Day) -> Answer:
    of_kind = {c.no for c, _ in _prices(q, day)} if q.kind and not q.supplier else set()
    found = [
        c
        for c in day.known.contracts.values()
        if (
            c.supplier == q.supplier
            if q.supplier
            else c.no == q.contract
            if q.contract
            else c.no in of_kind
            if of_kind
            else c.advance
        )
    ]
    bad = [
        (d, f)
        for d, v in _papers(day)
        for f in v.findings
        if f.code == "advance" and d.supplier in {c.supplier for c in found}
    ]
    say = ", ".join(f"{_name(c.supplier)} {num(c.advance)} %" for c in found if c.advance)
    if not say:
        return Answer(
            "advance", f"По договору с {_name(q.supplier or found[0].supplier)} аванса нет.", "0 %", [], "договор"
        )
    return Answer(
        "advance",
        f"Аванс по договорам: {say}."
        + (
            f" {_name(bad[0][0].supplier)} не зачла его в акте № {bad[0][0].number}: {money(bad[0][1].amount)} остановлены."
            if bad
            else ""
        ),
        f"{num(found[0].advance)} %" if len(found) == 1 else None,
        [
            {
                "title": f"{_name(c.supplier)}, договор № {c.no}",
                "value": f"{num(c.advance)} %",
                "note": day.known.sites[c.object].name,
            }
            for c in found
        ],
        "договоры",
    )


def _who(q: Question, day: Day) -> Answer | None:
    """Кто делает кровлю, кто возит бетон."""
    if not (q.kind or q.goods or q.has(r"\bкран|насос")):
        return _contracts(q, day) if q.has(r"подрядчик|поставщик|фирм|компани") else None
    found = _prices(q, day)
    if not found:
        q.object, there = None, OF.get(q.object, "")
        other = next(iter(_prices(q, day)), None)
        return Answer(
            "none",
            f"Договора на это {there + ' ' if there else ''}в базе нет."
            + (
                f" Есть № {other[0].no}, {_name(other[0].supplier)}, но он только {'на школу' if other[0].object == 'school' else 'на бизнес-центр'}."
                if other
                else ""
            ),
        )
    cs = list({c.no: c for c, _ in found}.values())
    names = list(dict.fromkeys(_name(c.supplier) for c in cs))
    return Answer(
        "who",
        f"{' и '.join(names)}, "
        + (f"договор № {cs[0].no}." if len(cs) == 1 else f"договоры № {', '.join(c.no for c in cs)}."),
        None,
        [
            {
                "title": p["name"],
                "value": f"{money(p['price'])} за {p['unit']}",
                "note": f"{_name(c.supplier)}, договор № {c.no}",
            }
            for c, p in found
        ],
        "реестр договоров",
    )


# ---------- площадка ----------
def _late(q: Question, day: Day) -> Answer:
    rows, look = [], None
    for s in _sites(q, day):
        for x in s.late():
            if q.block and x["block"] != q.block or q.kind and x["kind"] != q.kind:
                continue
            at = where_text(x["block"], [x["floor"]] if x["floor"] else [])
            rows.append(
                {
                    "title": f"{at}, {x['title'].lower()}",
                    "value": _days(x["days"]),
                    "note": f"осталось {num(x['left'])} {x['unit']}, срок был {_date(x['end'])}",
                    "days": x["days"],
                }
            )
            if not look or x["days"] > look[0]:
                look = (
                    x["days"],
                    {
                        "object": s.id,
                        "block": x["block"],
                        "floors": [x["floor"]] if x["floor"] else [],
                        "kind": x["kind"],
                    },
                )
    if not rows:
        what = (
            where_text(q.block, [])
            if q.block and q.block != "башня"
            else {"school": "школа", "tower": "бизнес-центр"}.get(q.object, "всё")
            if not q.kind
            else KINDS[q.kind][0].lower()
        )
        return Answer(
            "late",
            f"{what[0].upper()}{what[1:]} по графику, отставаний нет: всё, что должно быть готово к сегодня, подтверждено.",
            "0",
            [],
            "график и отчёты прорабов",
            {"object": q.object, "block": q.block} if q.object else None,
        )
    rows.sort(key=lambda r: -r["days"])
    first = rows[0]
    more = (
        "" if q.object or q.block else " Бизнес-центр идёт по графику." if not day.known.sites["tower"].late() else ""
    )
    who = "Школа отстаёт" if look[1]["object"] == "school" else "Бизнес-центр отстаёт"
    if q.has(
        r"почему|из за чего|причин|неге|неліктен"
    ):  # причину не додумываем: повторяем то, что сказал прораб этого блока
        why = _stopped(day, look[1]["block"])
        more = (
            f" Прораб сегодня назвал причину простоя: {why}."
            if why
            else " Причину прораб сегодня не назвал: спросите его."
        )
    return Answer(
        "late",
        f"{who} в {len(rows)} {plural(len(rows), 'месте', 'местах', 'местах')}. Главное: {first['title']}, {first['value']}.{more}"
        if len(rows) > 1
        else f"{who}: {first['title']}, {first['value']}.{more}",
        first["value"],
        rows,
        "график и отчёты прорабов",
        look[1],
    )


def _stopped(day: Day, block: str | None) -> str:
    """Почему сегодня стояли в этом блоке: «кран 2 ч, ветер»."""
    return "; ".join(
        f"{s.who.lower()} {f'{num(s.hours)} ч' if s.hours else 'стоит'}, {s.why or 'причину не назвали'}"
        for x in day.said
        if x.report.block == block
        for s in x.report.stops
    )


def _deadline(q: Question, day: Day) -> Answer:
    """Когда сдаём объект, а если назвали работу, то когда её срок."""
    if q.kind or q.block and q.block != "башня" or q.floors:
        plan = [
            (s, x)
            for s in _sites(q, day)
            for x in s.schedule
            if (not q.kind or x["kind"] == q.kind)
            and (not q.block or x["block"] == q.block)
            and (not q.floors or x["floor"] in q.floors)
        ]
        if plan:
            rows = []
            for s, x in sorted(plan, key=lambda p: p[1]["end"]):
                left = s.plan[x["block"], x["floor"], x["kind"]] - s.done.get((x["block"], x["floor"], x["kind"]), 0)
                over = (day.known.today - type(day.known.today).fromisoformat(x["end"])).days
                rows.append(
                    {
                        "title": f"{where_text(x['block'], [x['floor']])}, {KINDS[x['kind']][0].lower()}",
                        "value": _date(x["end"]),
                        "note": "готово"
                        if left <= 0
                        else f"осталось {num(left)} {KINDS[x['kind']][1]}"
                        + (f", просрочено на {_days(over)}" if over > 0 else ""),
                    }
                )
            open_ = [r for r in rows if r["note"] != "готово"] or rows
            return Answer(
                "deadline",
                f"{open_[0]['title'][0].upper() + open_[0]['title'][1:]}: срок {open_[0]['value']}, {open_[0]['note']}.",
                open_[0]["value"],
                open_ + [r for r in rows if r not in open_],
                "график работ",
                {
                    "object": plan[0][0].id,
                    "block": plan[0][1]["block"],
                    "floors": [plan[0][1]["floor"]],
                    "kind": plan[0][1]["kind"],
                },
            )
    if q.kind and (
        own := [(c, p) for c, p in _prices(q, day) if p["kind"] == q.kind]
    ):  # в графике этой работы нет, но есть договор
        a, c = _work(q, day), own[0][0]
        a.text = f"{a.text} В графике отдельного срока нет, договор № {c.no} действует до {_date(c.end)}."
        return a
    rows = [
        {
            "title": s.name,
            "value": _date(s.due),
            "note": f"осталось {_days((s.due - s.today).days)}, готовность {s.ready() * 100:.0f} %",
        }
        for s in _sites(q, day)
    ]
    say = " ".join(
        f"{r['title'].split(',')[0].split(' на ')[0]}: {r['value']}, {r['note'].split(',')[0]}." for r in rows
    )
    late = [x for s in _sites(q, day) for x in s.late()]
    if q.has(r"успе|үлгер|риск|в срок|сорв|не сда|вовремя"):
        say += (
            f" Сейчас отстаём в {len(late)} {plural(len(late), 'месте', 'местах', 'местах')}, самое большое на {_days(late[0]['days'])}. Прогноз программа не придумывает."
            if late
            else " Отставаний сейчас нет."
        )
    left = (_sites(q, day)[0].due - day.known.today).days
    return Answer(
        "deadline",
        say,
        _days(left)
        if q.has(r"сколько|неше|қанша") and len(rows) == 1
        else rows[0]["value"]
        if len(rows) == 1
        else None,
        rows,
        "график",
        {"object": q.object} if q.object else None,
    )


def _stops(q: Question, day: Day) -> Answer:
    said = [(x, s) for x in _said(Question("", [], object=q.object, block=q.block), day) for s in x.report.stops]
    crane = q.has(r"\bкран")
    who = (
        "Кран"
        if crane
        else "Бетононасос"
        if q.has(r"насос")
        else "Бригада"
        if q.has(r"бригад|люд|рабоч|каменщик")
        else None
    )
    rows = [
        {
            "title": f"{s.who}, {x.who.split(', ')[-1]}",
            "value": f"{num(s.hours)} ч" if s.hours else "стоит",
            "note": f"причина: {s.why}" if s.why else "причину не назвали",
            "hours": s.hours or 0,
            "who": s.who,
            "object": x.object,
            "block": x.report.block,
        }
        for x, s in said
    ]
    if not rows:
        return Answer(
            "stops", f"Простоев{f' {OF[q.object]}' if q.object else ''} сегодня не было.", "0 ч", [], "отчёты прорабов"
        )
    if q.has(r"сколько .{0,20}(стоил|потеря|теря|обош|денег)|во сколько|қанша ақша|потеря"):
        c, p = next((c, p) for c in day.known.contracts.values() for p in c.prices if "кран" in p["name"].lower())
        lost = sum(r["hours"] for r in rows if r["who"] == "Кран") * p["price"]
        return Answer(
            "stops",
            f"Два часа крана стоят {money(lost)}: {money(p['price'])} в час по договору № {c.no}. Насос стоял на бизнес-центре, его цены в договорах нет.",
            money(lost),
            rows,
            "отчёты прорабов и договор",
            {"object": "school", "crane": True},
        )
    first = next((r for r in rows if r["who"] == who), None) if who else rows[0] if len(rows) == 1 else None
    if who and not first:
        return Answer("stops", f"{who}: простоев сегодня не было.", "0 ч", rows, "отчёты прорабов")
    if first:
        say = f"{first['title']}: {'стоял ' + first['value'] if first['hours'] else 'стоит'}, {first['note']}."
        if first["who"] == "Кран":
            say = f"Кран стоял {first['value']}, {first['note']}."
        if "арматур" in first["note"]:
            say = f"Бригада в спортзале стоит: нет арматуры.{_arrived('Арматура', day)}"
        return Answer(
            "stops",
            say,
            first["value"] if first["hours"] else None,
            [first, *(r for r in rows if r is not first)],
            "отчёты прорабов",
            {"object": "school", "crane": True}
            if first["who"] == "Кран"
            else {
                "object": first["object"],
                "block": first["block"] or ("башня" if first["object"] == "tower" else None),
                "floors": [],
            },
        )
    h = sum(r["hours"] for r in rows)
    return Answer(
        "stops",
        f"Простоев за день: {len(rows)}. "
        + ". ".join(f"{r['who']}: {r['value']}, {r['note'].replace('причина: ', '')}" for r in rows)
        + ".",
        f"{num(h)} ч" if h else None,
        rows,
        "отчёты прорабов",
        {"object": "school", "crane": True} if rows[0]["who"] == "Кран" else None,
    )


def _arrived(goods: str, day: Day) -> str:
    """Прораб говорит «нет», а накладная говорит «привезли»: это директору важнее всего."""
    got = sum(ln.qty for d, _ in _papers(day, None, True) for ln in d.lines if goods.lower()[:6] in ln.name.lower())
    unit = next(
        (ln.unit for d, _ in _papers(day, None, True) for ln in d.lines if goods.lower()[:6] in ln.name.lower()), ""
    )
    return f" А по накладным сегодня привезли {num(got)} {unit}: узнайте, где она." if got else ""


def _needs(q: Question, day: Day) -> Answer:
    rows = [
        {
            "title": n.name,
            "value": qty(n.qty, n.unit or "") if n.qty else "уточнить",
            "note": f"{x.who[0].lower() + x.who[1:]}, {n.when or 'срок не назван'}",
        }
        for x in _said(Question("", [], object=q.object, block=q.block), day)
        for n in x.report.needs
    ]
    mine = [r for r in rows if q.goods and r["title"] == q.goods]
    if q.goods and not mine:
        return Answer("needs", f"{q.goods}: такой заявки сегодня не было.", None, rows, "отчёты прорабов")
    if not rows:
        return Answer(
            "needs",
            f"Заявок на материалы{f' {OF[q.object]}' if q.object else ''} сегодня нет.",
            "0",
            [],
            "отчёты прорабов",
        )
    show = mine or rows
    say = ", ".join(
        f"{r['title'].lower()}" + (f" {r['value']}" if r["value"] != "уточнить" else " срочно") for r in show
    )
    return Answer(
        "needs",
        f"{'Заявка' if len(show) == 1 else f'Заявок {len(show)}'}: {say}."
        + (_arrived("Арматура", day) if any(r["title"] == "Арматура" for r in show) else ""),
        str(len(show)) if len(show) > 1 else show[0]["value"] if show[0]["value"] != "уточнить" else None,
        show,
        "отчёты прорабов",
        {"object": "school", "gate": True},
    )


def _worth(q: Question, day: Day) -> Answer | None:
    """На какую сумму привезли: количество из накладных на цену из договора."""
    price = {(c.no, p["name"]): p["price"] for c in day.known.contracts.values() for p in c.prices}
    by: dict[str, list[float]] = {}
    for d, _ in _papers(day, Question("", [], supplier=q.supplier, object=q.object), True):
        for ln in d.lines:
            if not q.goods or _find(GOODS, ln.name.lower().split()[0]) == q.goods:
                r = by.setdefault(ln.name, [0.0, 0.0])
                r[0] += ln.qty
                r[1] += ln.qty * price.get((d.contract, ln.name), ln.price or 0)
    if not by:
        return None
    total = sum(r[1] for r in by.values())
    return Answer(
        "delivered",
        f"{q.goods or 'Материалы'}: сегодня привезли на {money(total)} по ценам из договоров.",
        short(total),
        [
            {"title": n, "value": money(r[1]), "note": f"{num(r[0])}, по накладным"}
            for n, r in sorted(by.items(), key=lambda x: -x[1][1])
        ],
        "накладные и договоры",
        {"object": "school", "gate": True, "came": True},
    )


def _delivered(q: Question, day: Day) -> Answer:
    if q.has(r"на какую сумм|на сколько (денег|тенге|миллион)|қанша (ақша|сома)") and (a := _worth(q, day)):
        return a
    by: dict[tuple, list] = {}
    for d, _ in _papers(day, Question("", [], supplier=q.supplier, object=q.object), True):
        for ln in d.lines:
            if (
                q.goods
                and q.goods.lower()[:5] not in ln.name.lower()
                and not (q.goods == "Вязальная проволока" and "проволока" in ln.name.lower())
                or q.goods == "Газоблок"
                and "клей" in ln.name.lower()
            ):
                continue
            if _mark(q) not in ln.name:
                continue
            r = by.setdefault((ln.name, ln.unit), [0.0, 0, d.supplier])
            r[0] += ln.qty
            r[1] += 1
    if not by:
        return Answer(
            "delivered", f"{q.goods or 'Материалы'}: по накладным сегодня не привозили.", "0", [], "накладные"
        )
    rows = [
        {
            "title": n,
            "value": qty(r[0], u),
            "note": f"{_name(r[2])}, {r[1]} {plural(r[1], 'накладная', 'накладные', 'накладных')}",
        }
        for (n, u), r in sorted(by.items(), key=lambda x: -x[1][0])
    ]
    units = {u for _, u in by}
    n = sum(r[1] for r in by.values())
    if q.goods and len(units) == 1:
        total = qty(sum(r[0] for r in by.values()), next(iter(units)))
        return Answer(
            "delivered",
            f"{q.goods}: сегодня {TO.get(q.object, '')}привезли {total} по {n} {plural(n, 'накладной', 'накладным', 'накладным')}."
            + (_poured(q, day) if q.goods == "Бетон" and not _mark(q) else ""),
            f"{n} {plural(n, 'машина', 'машины', 'машин')}" if q.has(r"машин|миксер|рейс") else total,
            rows,
            "накладные",
            {"object": "school", "gate": True, "came": True},
        )
    concrete = sum(r[0] for (x, _), r in by.items() if x.startswith("Бетон"))
    other = [
        f"{x.split(',')[0].split(' D600')[0].lower()} {qty(r[0], u)}"
        for (x, u), r in by.items()
        if not x.startswith(("Бетон", "Арматура"))
    ]
    steel = sum(r[0] for (x, _), r in by.items() if x.startswith("Арматура"))
    parts = (
        ([f"бетон {num(concrete)} м³"] if concrete else []) + ([f"арматура {num(steel)} т"] if steel else []) + other
    )
    return Answer(
        "delivered",
        _head(q, f"Сегодня{_where(q)} привезли: {', '.join(parts)}."),
        f"{n} {plural(n, 'накладная', 'накладные', 'накладных')}",
        rows,
        "накладные",
        {"object": "school", "gate": True, "came": True},
    )


def _pour(q: Question, day: Day) -> list[tuple[Site, float, float]]:
    """По каждой стройке: сколько бетона привезли и сколько залили. На завтра его не отложить, поэтому числа обязаны сойтись."""
    out = []
    for s in _sites(q, day):
        came = sum(
            ln.qty
            for d, _ in _papers(day, Question("", [], object=s.id), True)
            for ln in d.lines
            if ln.name.startswith("Бетон")
        )
        used = sum(
            w.qty or 0
            for x in day.said
            if x.object == s.id
            for w in x.report.works
            if w.kind in ("slab", "columns", "stairs") and w.unit == "м³"
        )
        out.append((s, came, used))
    return out


def _poured(q: Question, day: Day) -> str:
    lost = [
        f"про {num(came - used)} м³ {OF[s.id]} прорабы ничего не сказали"
        for s, came, used in _pour(q, day)
        if came > used
    ]
    return f" Но {' и '.join(lost)}: спросите, куда они ушли." if lost else " Всё залито, прорабы подтвердили."


def _concrete(q: Question, day: Day) -> Answer:
    """Весь ли бетон залили: накладные против отчётов прорабов."""
    x = _pour(q, day)
    rows = [
        {
            "title": s.name.split(",")[0],
            "value": f"{num(used)} из {num(came)} м³",
            "note": "всё, что привезли, залито" if used >= came else f"про {num(came - used)} м³ в отчётах ни слова",
        }
        for s, came, used in x
    ]
    bad = [(s, came, used) for s, came, used in x if came > used]
    if not bad:
        return Answer(
            "concrete",
            "Да, весь: сколько привезли, столько и залили.",
            rows[0]["value"] if len(rows) == 1 else None,
            rows,
            "накладные и отчёты прорабов",
        )
    s, came, used = bad[0]
    fine = [f" {OF[s2.id][0].upper()}{OF[s2.id][1:]} всё сошлось." for s2, c2, u2 in x if c2 and c2 <= u2]
    return Answer(
        "concrete",
        f"{'На школу' if s.id == 'school' else 'На бизнес-центр'} привезли {num(came)} м³, а прорабы отчитались за {num(used)}. Спросите, куда ушли остальные {num(came - used)}.{''.join(fine)}",
        f"{num(came - used)} м³",
        rows,
        "накладные и отчёты прорабов",
        {"object": s.id, "gate": True, "came": True},
    )


def _today(q: Question, day: Day) -> Answer:
    """Что сделали за день, по словам прорабов."""
    rows, by = [], {}
    for x in _said(Question("", [], object=q.object, block=q.block), day):
        for w in x.report.works:
            if q.kind and w.kind != q.kind or q.goods == "Бетон" and w.kind not in ("slab", "columns"):
                continue
            if w.qty:
                by[w.kind] = by.get(w.kind, 0) + w.qty
            rows.append(
                {
                    "title": f"{KINDS[w.kind][0]}, {where_text(w.block, w.floors) if w.block != 'башня' else 'бизнес-центр, ' + where_text(None, w.floors)}",
                    "value": f"{num(w.qty)} {w.unit}" if w.qty else "готово",
                    "note": f"{x.who[0].lower() + x.who[1:]}, {x.at}",
                    "look": {"object": x.object, "block": w.block, "floors": w.floors, "kind": w.kind},
                }
            )
    if not rows and q.kind:  # сегодня этой работы не было: говорим, сколько сделано всего
        a = _work(q, day)
        a.text = "Сегодня прорабы об этом не отчитывались. " + a.text
        return a
    if not rows:
        return Answer("today", "За сегодня в отчётах ничего нет.", "0", [], "отчёты прорабов")
    if q.goods == "Бетон" and not q.kind:
        t = sum(by.values())
        return Answer(
            "today",
            f"Сегодня залили {num(t)} м³ бетона.{_poured(q, day)}",
            f"{num(t)} м³",
            rows,
            "отчёты прорабов",
            rows[0]["look"],
        )
    if q.has(r"больше вс|самы|лучше|ең көп") and q.kind:
        rows.sort(key=lambda r: -float(r["value"].split()[0].replace(",", ".")) if r["value"][0].isdigit() else 0)
        return Answer(
            "today",
            f"Больше всего: {rows[0]['title'].split(', ', 1)[-1]}, {rows[0]['title'].split(', ')[0].lower()} {rows[0]['value']}.",
            rows[0]["value"],
            rows,
            "отчёты прорабов",
            rows[0]["look"],
        )
    say = ", ".join(f"{KINDS[k][0].lower()} {num(v)} {KINDS[k][1]}" for k, v in by.items())
    return Answer(
        "today",
        f"За сегодня{', ' + where_text(q.block, []) if q.block and q.block != 'башня' else f' {OF[q.object]}' if q.object else ''}: {say}.",
        f"{num(next(iter(by.values())))} {KINDS[next(iter(by))][1]}" if len(by) == 1 else None,
        rows,
        "отчёты прорабов",
        rows[0]["look"] if q.kind or q.block or q.object else None,
    )


def _reports(q: Question, day: Day) -> Answer:
    said = _said(q, day)
    rows = [{"title": x.who, "value": x.at, "note": f"«{x.report.text}»"} for x in said]
    if not said:
        return Answer("reports", "Отчёта об этом месте сегодня нет.", None, [], "отчёты прорабов")
    if q.block or q.floors or len(said) == 1:
        x = said[0]
        return Answer(
            "reports",
            f"{x.who}, {x.at}: «{x.report.text}».",
            x.at,
            rows[1:],
            "отчёт прораба",
            {"object": x.object, "block": x.report.block or ("башня" if x.object == "tower" else None), "floors": []},
        )
    last = max(x.at for x in said)
    if edge := re.search(r"последн|позже|соңғы|перв(ый|ым|ая)|раньше|бірінші", q.text):
        x = (max if re.match(r"посл|позж|соң", edge[0]) else min)(said, key=lambda x: x.at)
        return Answer(
            "reports",
            f"{'Последним' if x.at == last else 'Первым'} отчитался {_foreman(x.who)}, в {x.at}.",
            x.at,
            rows,
            "отчёты прорабов",
        )
    return Answer(
        "reports",
        f"Отчитались все: {len(said)} из {len(said)}, последний в {last}.",
        f"{len(said)} из {len(said)}",
        rows,
        "отчёты прорабов",
    )


def _people(q: Question, day: Day) -> Answer | None:
    said = [
        x
        for x in _said(Question("", [], object=q.object, block=q.block, floors=q.floors), day)
        if x.report.people and (not q.kind or any(w.kind == q.kind for w in x.report.works))
    ]
    if not said:
        return Answer("none", "Сколько там было людей, прорабы сегодня не сказали.")
    craft = re.search(
        r"каменщик|монтажник|бетонщик|отделочник|штукатур|сварщик|электрик|сантехник|вязальщик|маляр|арматурщик",
        q.text.replace("қалаушы", "каменщик"),
    )
    if craft:
        said = [x for x in said if craft[0] in x.report.text]
        if not said:
            return Answer(
                "none",
                f"В отчётах прорабов {craft[0]}и отдельно не названы. Всего на площадках {sum(x.report.people or 0 for x in day.said)} человека.",
            )
    rows = [{"title": x.who, "value": str(x.report.people), "note": day.known.sites[x.object].name} for x in said]
    if q.has(r"меньше|больш|мало|маленьк|аз\b|көп\b") and len(said) > 1:
        at: dict[str, dict] = {}  # на одном месте может быть два прораба
        for r in rows:
            at.setdefault(r["title"], {**r, "value": "0"})["value"] = str(
                int(at.get(r["title"], {"value": 0})["value"]) + int(r["value"])
            )
        few = q.has(r"меньше|мал|\bаз\b")
        rows = sorted(at.values(), key=lambda r: int(r["value"]) * (1 if few else -1))
        return Answer(
            "people",
            f"{'Меньше' if few else 'Больше'} всего людей: {rows[0]['title'].split(', ')[-1]}, {rows[0]['value']} {plural(int(rows[0]['value']), 'человек', 'человека', 'человек')}.",
            rows[0]["value"],
            rows,
            "отчёты прорабов",
        )
    n = sum(x.report.people for x in said)
    word = {"каменщик": ("каменщик", "каменщика", "каменщиков")}.get(
        craft[0] if craft else "", ("человек", "человека", "человек")
    )
    at = (
        f"{KINDS[q.kind][0]}{', ' + where_text(q.block, []) if q.block and q.block != 'башня' else ''}: "
        if q.kind
        else f"{where_text(q.block, [])[0].upper()}{where_text(q.block, [])[1:]}: "
        if q.block and q.block != "башня"
        else f"{'На школе' if q.object == 'school' else 'На бизнес-центре'}: "
        if q.object
        else "На двух площадках "
    )
    return Answer(
        "people",
        f"{at}{n} {plural(n, *word)}, по словам прорабов.",
        str(n),
        rows,
        "отчёты прорабов",
        {"object": q.object, "block": q.block, "floors": []} if q.object else None,
    )


def _ready(q: Question, day: Day) -> Answer:
    if q.kind:
        return _work(q, day)
    if q.block or q.floors:
        return _place(q, day)
    if q.supplier:
        return _supplier(q, day)
    if q.goods:
        return _goods(q, day)
    if q.has(r"\bблок") and q.object != "tower":
        return _blocks(day)
    if q.object:
        return _object(q, day)
    if q.has(r"этаж|қабат"):
        return _storeys(day)
    rows = [
        {"title": s.name, "value": f"{s.ready() * 100:.0f} %", "note": f"срок {_date(s.due)}"}
        for s in day.known.sites.values()
    ]
    return Answer(
        "ready",
        "Готовность: "
        + ", ".join(f"{r['title'].split(',')[0].split(' на ')[0].lower()} {r['value']}" for r in rows)
        + ". Считаем по подтверждённым объёмам.",
        rows[0]["value"],
        rows,
        "проектные объёмы и отчёты прорабов",
    )


def _blocks(day: Day) -> Answer:
    """Какой блок школы готов больше, какой меньше."""
    s = day.known.sites["school"]
    rows = sorted(
        [_place(Question("", [], block=b, object="school"), day) for b in s.floors],
        key=lambda a: -float(a.big.split()[0]),
    )
    name = lambda a: where_text(a.look["block"], [])
    return Answer(
        "ready",
        f"Самый готовый: {name(rows[0])}, {rows[0].big}. Меньше всего сделано: {name(rows[-1])}, {rows[-1].big}.",
        rows[0].big,
        [
            {"title": name(a)[0].upper() + name(a)[1:], "value": a.big, "note": a.text.split(". ", 1)[-1].rstrip(".")}
            for a in rows
        ],
        "проектные объёмы и отчёты прорабов",
        rows[0].look,
    )


def _work(q: Question, day: Day) -> Answer:
    """Одна работа: сколько сделано и сколько осталось, по блокам и этажам."""
    title, unit = KINDS[q.kind]
    if q.has(FLOOR) and not q.floors:  # «фасад на каком этаже»
        at = sorted(
            [(s, r) for s in _sites(q, day) for r in _front(s) if r["title"].startswith(title)],
            key=lambda x: -x[1]["going"],
        )
        if at:
            s, r = at[0]
            return Answer(
                "work",
                f"{title}{'' if q.object else ' ' + OF[s.id]}: "
                + (
                    f"сейчас {r['value']}, сделано {r['note']}."
                    if r["going"]
                    else f"{r['floor'] - 1}-й этаж закончен, следующий {r['floor']}-й."
                ),
                r["value"],
                [x for _, x in at],
                "отчёты прорабов и проектные объёмы",
                {
                    "object": s.id,
                    "block": "башня" if s.id == "tower" else None,
                    "floors": [r["floor"]] if s.id == "tower" else [],
                    "kind": q.kind,
                },
            )
    rows, sums = [], []
    for s in _sites(q, day):
        have = plan = 0.0
        for b in s.floors:
            if q.block and b != q.block:
                continue
            keys = [k for k in s.plan if k[0] == b and k[2] == q.kind and (not q.floors or k[1] in q.floors)]
            if not keys:
                continue
            h, p = sum(s.done.get(k, 0) for k in keys), sum(s.plan[k] for k in keys)
            have, plan = have + h, plan + p
            for k in keys if q.block else [None]:
                a, z = (s.done.get(k, 0), s.plan[k]) if k else (h, p)
                rows.append(
                    {
                        "title": where_text(b, [k[1]] if k and k[1] else []) if b != "башня" or k else "бизнес-центр",
                        "value": f"{num(a)} из {num(z)} {unit}",
                        "note": "готово" if a >= z else "не начато" if not a else f"осталось {num(z - a)} {unit}",
                        "part": a / z,
                    }
                )
        if plan:
            sums.append((s, have, plan))
    if not sums:
        return Answer(
            "work",
            f"{title}: такой работы {'здесь ' if q.object or q.block else ''}в проекте нет.",
            None,
            [],
            "проектные объёмы",
        )
    have, plan = sum(x[1] for x in sums), sum(x[2] for x in sums)
    at = where_text(q.block, q.floors) if q.block != "башня" else where_text(None, q.floors)
    left = q.has(r"остал|остат|қалды|не сдел|недодел")
    if not have:
        say = (
            f"{title}{', ' + at if at else ''}: ещё не начинали. По проекту "
            + " и ".join(f"{num(p)} {unit} {OF[s.id]}" for s, _, p in sums)
            + "."
        )
    elif len(sums) == 2:
        say = f"{title}: " + ", ".join(f"{OF[s.id]} сделано {num(h)} из {num(p)} {unit}" for s, h, p in sums) + "."
    else:
        say = (
            f"{title}{', ' + at if at else ' ' + OF[sums[0][0].id] if q.object and not q.block else ''}: сделано {num(have)} из {num(plan)} {unit}"
            + (f", осталось {num(plan - have)} {unit}." if plan > have else ". Готово.")
        )
    block = (
        q.block or next((r for r in {k[0] for k in sums[0][0].plan if k[2] == q.kind}), None)
        if len({k[0] for k in sums[0][0].plan if k[2] == q.kind}) == 1
        else q.block
    )
    return Answer(
        "work",
        say,
        f"{num(plan - have)} {unit}" if left and plan > have else f"{have / plan * 100:.0f} %",
        rows,
        "проектные объёмы и отчёты прорабов",
        {"object": sums[0][0].id, "block": block, "floors": q.floors, "kind": q.kind},
    )


def _place(q: Question, day: Day) -> Answer:
    """Блок или этаж целиком: что готово, что нет."""
    s = day.known.sites[q.object or "school"]
    blocks = [q.block] if q.block else list(s.floors)
    rows, have, plan, ready, going, left = [], 0.0, 0.0, [], [], []
    for kind in dict.fromkeys(k for _, _, k in s.plan):
        keys = [k for k in s.plan if k[0] in blocks and k[2] == kind and (not q.floors or k[1] in q.floors)]
        if not keys:
            continue
        h, p = sum(s.done.get(k, 0) for k in keys), sum(s.plan[k] for k in keys)
        have, plan = have + h * COST.get(kind, 0), plan + p * COST.get(kind, 0)
        (ready if h >= p else going if h else left).append(KINDS[kind][0].lower())
        rows.append(
            {
                "title": KINDS[kind][0],
                "value": f"{num(h)} из {num(p)} {KINDS[kind][1]}",
                "note": "готово" if h >= p else "не начато" if not h else f"осталось {num(p - h)} {KINDS[kind][1]}",
                "part": h / p,
            }
        )
    if not rows:
        return Answer("place", "Такого этажа в проекте нет.", None, [], "проектные объёмы")
    at = where_text(q.block if q.block != "башня" else "бизнес-центр", q.floors)
    late = [x for x in s.late() if x["block"] in blocks and (not q.floors or x["floor"] in q.floors)]
    idle = _stopped(day, q.block) if q.block and not q.floors else ""
    pct = f"{have / plan * 100:.0f} %"
    rows.sort(key=lambda r: (r["part"] >= 1, -r["part"]))
    return Answer(
        "place",
        f"{at[0].upper() + at[1:]}: готово {pct}."
        + (f" Сделано: {', '.join(ready)}." if ready else "")
        + (f" Идёт: {', '.join(going)}." if going else "")
        + (f" Впереди: {', '.join(left)}." if left else "")
        + (f" Отставание: {late[0]['title'].lower()}, {_days(late[0]['days'])}." if late else "")
        + (f" Простой сегодня: {idle}." if idle else ""),
        pct,
        rows,
        "проектные объёмы и отчёты прорабов",
        {"object": s.id, "block": q.block, "floors": q.floors} if q.block else {"object": s.id},
    )


def _front(s: Site) -> list[dict]:
    """На каком этаже сейчас идёт каждая работа."""
    out = []
    for kind in ("slab", "columns", "masonry", "facade"):
        for b in s.floors:
            open_ = [
                f for f in range(1, s.floors[b] + 1) if 0 < s.done.get((b, f, kind), 0) < s.plan.get((b, f, kind), 0)
            ] or [f for f in range(1, s.floors[b] + 1) if s.done.get((b, f, kind), 0) < s.plan.get((b, f, kind), 0)]
            if open_:
                f = open_[0]
                have, plan = s.done.get((b, f, kind), 0), s.plan[b, f, kind]
                out.append(
                    {
                        "title": KINDS[kind][0] + (f", {where_text(b, [])}" if b != "башня" else ""),
                        "value": f"{f} этаж",
                        "note": f"{num(have)} из {num(plan)} {KINDS[kind][1]}" if have else "на очереди",
                        "floor": f,
                        "going": have > 0,
                    }
                )
    return out


def _storeys(day: Day, only: str | None = None) -> Answer:
    """До какого этажа поднялись: считаем этажи, где перекрытие уже залито."""
    rows = []
    for s in day.known.sites.values():
        for b, n in s.floors.items() if only in (None, s.id) else ():
            done = sum(
                1
                for f in range(1, n + 1)
                if s.plan.get((b, f, "slab")) and s.done.get((b, f, "slab"), 0) >= s.plan[b, f, "slab"]
            )
            if s.plan.get((b, 1, "slab")):
                rows.append(
                    {
                        "title": "Бизнес-центр" if b == "башня" else f"Школа, {where_text(b, [])}",
                        "value": f"{done} из {n}",
                        "note": "перекрытия залиты",
                        "n": done,
                    }
                )
    return Answer(
        "ready",
        "Перекрытия залиты: "
        + ", ".join(
            f"{r['title'][0].lower() + r['title'][1:]} {r['value']} этажей" for r in sorted(rows, key=lambda r: -r["n"])
        )
        + ".",
        None,
        rows,
        "проектные объёмы и отчёты прорабов",
    )


def _object(q: Question, day: Day) -> Answer:
    s = day.known.sites[q.object]
    if q.has(r"\bмест\b|ученик|орын|оқушы") and (seats := re.search(r"\d+ мест", s.name)):
        return Answer(
            "object",
            f"{s.name}: готовность {s.ready() * 100:.0f} %, срок {_date(s.due)}.",
            seats[0],
            [],
            "проект",
            {"object": s.id},
        )
    total = max(s.floors.values())
    if q.has(r"сколько (\w+ )?этаж|(неше|қанша) қабат") and q.has(r"\bуже\b|готов|залил|залит|подн|постро"):
        return _storeys(day, s.id)
    if q.has(r"сколько (\w+ )?этаж|этаж\w* (всего|по проекту|будет)|(неше|қанша) қабат") and not q.has(
        r"\bуже\b|готов|залил|подн|постро"
    ):
        going = max((r for r in _front(s) if r["going"]), key=lambda r: r["floor"])
        return Answer(
            "object",
            f"{s.name.split(',')[0]}: по проекту {total} {plural(total, 'этаж', 'этажа', 'этажей')}, сейчас работы дошли до {going['floor']}-го.",
            f"{total} {plural(total, 'этаж', 'этажа', 'этажей')}",
            _front(s),
            "проект и отчёты прорабов",
            {"object": s.id},
        )
    if q.has(FLOOR + r"|(до|на) как\w*|сколько этаж|(неше|қанша) қабат"):
        rows = sorted(_front(s), key=lambda r: (-r["going"], -r["floor"]))
        first = rows[0]
        return Answer(
            "object",
            f"{s.name.split(',')[0]}: сейчас {first['title'][0].lower() + first['title'][1:]} на {first['floor']} этаже, {first['note']}.",
            first["value"],
            rows,
            "отчёты прорабов и проектные объёмы",
            {
                "object": s.id,
                "block": "башня" if s.id == "tower" else None,
                "floors": [first["floor"]] if s.id == "tower" else [],
            },
        )
    docs = _papers(day, Question("", [], object=q.object))
    late, said = s.late(), [x for x in day.said if x.object == q.object]
    hold = sum(v.hold for _, v in docs)
    rows = [
        {"title": "Готовность", "value": f"{s.ready() * 100:.0f} %", "note": f"срок {_date(s.due)}"},
        {
            "title": "Людей на площадке",
            "value": str(sum(x.report.people or 0 for x in said)),
            "note": "по словам прорабов",
        },
        {
            "title": "К оплате",
            "value": money(sum(v.pay for _, v in docs)),
            "note": f"остановлено {money(hold)}" if hold else f"документов: {len(docs)}",
        },
        {
            "title": "Отставаний",
            "value": str(len(late)),
            "note": f"{where_text(late[0]['block'], [late[0]['floor']])}, {_days(late[0]['days'])}"
            if late
            else "по графику",
        },
    ]
    return Answer(
        "object",
        f"{s.name}: готовность {rows[0]['value']}, срок {_date(s.due)}, "
        + ("идём по графику." if not late else f"отставаний {len(late)}, самое большое {_days(late[0]['days'])}."),
        rows[0]["value"],
        rows,
        "отчёты прорабов, график, документы",
        {"object": q.object},
    )


def _compare(q: Question, day: Day) -> Answer:
    rows = []
    if q.has(r"денег|деньг|прос(ит|ят)|плат|сто(ит|ят)|сумм|дорож|ақша"):  # сравнивают деньги, а не сроки
        for s in day.known.sites.values():
            x = [v for _, v in _papers(day, Question("", [], object=s.id))]
            rows.append(
                {
                    "title": s.name,
                    "value": money(sum(v.due for v in x)),
                    "note": f"к оплате {money(sum(v.pay for v in x))}, документов {len(x)}",
                }
            )
        return Answer(
            "compare",
            "Просят: "
            + ", ".join(f"{r['title'].split(',')[0].split(' на ')[0].lower()} {r['value']}" for r in rows)
            + ".",
            None,
            rows,
            "документы дня",
        )
    for s in day.known.sites.values():
        late = s.late()
        rows.append(
            {
                "title": s.name,
                "value": f"{s.ready() * 100:.0f} %",
                "note": f"отстаёт на {_days(late[0]['days'])}" if late else "по графику",
            }
        )
    return Answer(
        "compare",
        "Бизнес-центр идёт по графику, школа отстаёт на " + _days(day.known.sites["school"].late()[0]["days"]) + "."
        if day.known.sites["school"].late()
        else "Обе стройки идут по графику.",
        None,
        rows,
        "график и отчёты прорабов",
        {"object": "school"},
    )


def _goods(q: Question, day: Day) -> Answer:
    """Материал вообще: сколько привезли и кому не хватает."""
    if q.goods == "Бетон" and q.has(r"\bвес(ь|ь ли)\b|все ли|куда|\bгде\b|сходит|сошл|совпа|пропал|қайда"):
        return _concrete(q, day)
    a = _delivered(q, day)
    if not q.goods:
        return a
    need = [(x, n) for x in day.said for n in x.report.needs if n.name == q.goods]
    if need:
        x, n = need[0]
        a.text += f" А {_foreman(x.who)} " + (
            f"просит ещё {qty(n.qty, n.unit or '')}, {n.when}." if n.qty else "говорит, что её нет: спросите, где она."
        )
    return a


def _summary(q: Question, day: Day) -> Answer:
    """Что из сегодняшнего требует директора."""
    papers = _papers(day)
    hold, bad = sum(v.hold for _, v in papers), [x for x in papers if x[1].hold]
    late = [(s, x) for s in day.known.sites.values() for x in s.late()]
    idle = [(x, s) for x in day.said for s in x.report.stops if not s.hours]
    ask = [(d, f) for d, v in _papers(day, None, True) for f in v.findings]
    rows = (
        [
            {
                "title": "Остановлены документы",
                "value": short(hold),
                "note": f"{len(bad)} {plural(len(bad), 'документ ждёт', 'документа ждут', 'документов ждут')} вашего решения",
            }
        ]
        if bad
        else []
    )
    rows += [
        {
            "title": f"Отстаёт {where_text(x['block'], [x['floor']])}",
            "value": _days(x["days"]),
            "note": f"{x['title'].lower()}, осталось {num(x['left'])} {x['unit']}",
        }
        for _, x in late[:1]
    ]
    rows += [
        {"title": f"{s.who} стоит, {x.who.split(', ')[-1]}", "value": "сейчас", "note": s.why or "причину не назвали"}
        for x, s in idle[:1]
    ]
    rows += [
        {
            "title": f"{KIND_OF[d.type][0].capitalize()} № {d.number}",
            "value": "посмотреть",
            "note": f"{f.title.lower()}: {f.doc_says}",
        }
        for d, f in ask[:1]
    ]
    if not rows:
        return Answer(
            "summary", "Вопросов к вам нет: документы сошлись, работы идут по графику.", None, [], "все данные дня"
        )
    say = [
        f"остановлено {short(hold)}" if bad else "",
        f"школа отстаёт на {_days(late[0][1]['days'])}" if late else "",
        "бригада в спортзале стоит без арматуры" if idle and "арматур" in (idle[0][1].why or "") else "",
    ]
    return Answer(
        "summary",
        f"Главное за день: {', '.join(x for x in say if x)}.",
        f"{len(rows)} {plural(len(rows), 'вопрос', 'вопроса', 'вопросов')}",
        rows,
        "отчёты прорабов, график, документы",
        {"object": "school", "block": late[0][1]["block"], "floors": [late[0][1]["floor"]], "kind": late[0][1]["kind"]}
        if late
        else None,
    )


TOPICS = {
    "help": _help,
    "part": _part,
    "clean": _clean,
    "who": _who,
    "price": _price,
    "advance": _advance,
    "contracts": _contracts,
    "top": _top,
    "low": _top,
    "stops": _stops,
    "needs": _needs,
    "delivered": _goods,
    "reports": _reports,
    "today": _today,
    "people": _people,
    "goods": _goods,
    "deadline": _deadline,
    "late": _late,
    "compare": _compare,
    "share": _share,
    "hold": _hold,
    "pay": _pay,
    "due": _due,
    "docs": _docs,
    "ready": _ready,
    "summary": _summary,
}
__all__ = ["ASK_ME", "Answer", "answer"]
