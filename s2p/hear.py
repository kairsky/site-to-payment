"""Разбор речи прораба: что сделали, где, сколько, что нужно и почему стояли.

Правила, а не нейросеть: ответ за миллисекунды, одинаковый каждый раз, видно, какое слово что дало.
Понимает русский, казахский и обычную для площадки смесь. Знаков препинания может не быть.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache

from .lexicon import WORDS
from .numbers import read_number

KINDS = {  # вид работы: название и единица, в которой его принимают
    "masonry": ("Кладка стен", "м³"),
    "slab": ("Перекрытие", "м³"),
    "columns": ("Колонны", "м³"),
    "rebar": ("Армирование", "т"),
    "plaster": ("Штукатурка", "м²"),
    "screed": ("Стяжка", "м²"),
    "roof": ("Кровля", "м²"),
    "waterproof": ("Гидроизоляция", "м²"),
    "windows": ("Окна", "шт"),
    "facade": ("Фасад", "м²"),
    "formwork": ("Опалубка", "м²"),
    "stairs": ("Лестница", "шт"),
    "earth": ("Земляные работы", "м³"),
}
WORKS = [
    ("masonry", r"клад(к|оч)|кладем|кладут|перегородк|қала(у|дық|нды|п)|қабырға|кірпіш қала"),
    ("slab", r"перекрыт|перекрыл|плит(а|у|ы|е|ой)$|плита(сы|ны|ға)|жабын|аражабын"),
    ("columns", r"колонн?(а|ы|у|е|ам|ах|)$|колонн?а(лар|ға|ны)|бағана"),
    ("rebar", r"армир|арматурн|каркас"),
    ("plaster", r"(о|за|от)?штукатур(к|ил|ен|им|ят)|сылақ|сылад|сылан"),
    ("screed", r"стяжк"),
    ("roof", r"кровл|крыш|утепл[ия]|шатыр"),
    ("waterproof", r"гидроизол"),
    ("windows", r"ок(на|но|он|ну|нам|нами|нах|ошк[аио]?)$|оконн|стеклопакет|витраж|остеклен|терезе"),
    ("facade", r"фасад|облицов|керамогранит|қасбет"),
    ("formwork", r"опалуб|полубк"),
    ("stairs", r"лестни|марш(и|ей|а)?$|баспалдақ"),
    ("earth", r"котлован|засыпк|грунт"),
]
GOODS = [
    ("Арматура", r"арматур"),
    ("Бетон", r"бетон(а|у|ом|)$|бетонд"),
    ("Газоблок", r"газоблок|газобетон|газаблок"),
    ("Кирпич", r"кирпич|кірпіш"),
    ("Вязальная проволока", r"проволок"),
    ("Цемент", r"цемент"),
    ("Песок", r"пес(ок|ка)|құм"),
    ("Щебень", r"щеб[её]?н"),
    ("Утеплитель", r"утеплител"),
    ("Доска", r"доск"),
    ("Клей", r"кле(й|я|ю)$|желім"),
    ("Сетка", r"сетк"),
    ("Опалубка", r"опалуб"),
    ("Окна", r"ок(на|он)$|стеклопакет"),
    ("Краска", r"краск"),
    ("Раствор", r"раствор"),
]
OF_GOODS = {
    "Арматура": "арматуры",
    "Бетон": "бетона",
    "Газоблок": "газоблока",
    "Кирпич": "кирпича",
    "Вязальная проволока": "проволоки",
    "Цемент": "цемента",
    "Песок": "песка",
    "Щебень": "щебня",
    "Утеплитель": "утеплителя",
    "Доска": "доски",
    "Клей": "клея",
    "Сетка": "сетки",
    "Опалубка": "опалубки",
    "Окна": "окон",
    "Краска": "краски",
    "Раствор": "раствора",
}  # чего нет
WHO = [
    ("Кран", r"кран(а|овщик|)$"),
    ("Бетононасос", r"\w*насос"),
    (
        "Бригада",
        r"бригад|люди$|каменщики|монтажники|бетонщики|отделочники|арматурщики|вязальщики|рабочие$|маляры$|"
        r"мужики|ребята|парни|жұмысшылар|жігіттер|сылақшылар|штукатуры$",
    ),
    ("Сварщик", r"сварщик(а|)$"),
    ("Работы", r"работы$"),
]
CUES = [
    (
        "done",
        r"залил|заливал|законч|заверш|доделал|сделал|сделан|улож|полож|выложил|сложил|смонтир|постав|"
        r"установ|собрал|подняли|связал|вязал|подписал|покрыл|прошли|закрыл|вставил|навесил|добавил|"
        r"стелили|постелил|готов|залит|залива(ем|ют)|бетониру|забетонир|уклад|монтиру|ставим|делаем|"
        r"бітірд|біт[іт]і?$|аяқта|құйды?|жасад|жасал|жасап|орнат|қой(д|ып)|байлад|салдық|салынд|салып|"
        r"сылап|төкт|төгіл|үлгер|дайын|қаладық|сыладық|(о|за|от)штукатурил|перекрыли",
    ),
    ("start", r"начал|начат|приступ|бастад"),
    ("take", r"принял|привез(ли|ен)|приехал|пришл|поступил|разгрузил|получил|келді|әкелді|қабылда"),
    (
        "need",
        r"нужн|надо|нужен|требу|дайте$|исходе$|закаж|заказать|закуп|подвез|привезите|доставьте|керек|"
        r"қажет|тапсырыс|әкел(ің|іп|ші|сең|у)|алып|жеткіз|жібер",
    ),
    (
        "stop",
        r"стоял|стоит|стоим|стоят|просто[ий]|простаив|простоив|простоя|остан(о|а)в|прождал|сид(ят|ит|им|"
        r"ели|ел)|впустую|бос$|қарап$|отыр|кідір|встал(а|и|)$|опозд|задерж|ждали|ждем|тұрды|тұрып|тұр$|"
        r"тоқта",
    ),
    ("move", r"перенос|перенес|ауыстыр"),
    ("left", r"осталось|остал[аи]сь|қалды"),
]
WHEN = [
    ("сегодня", r"сегодня|бүгін"),
    ("завтра", r"завтра|ертең"),
    ("послезавтра", r"послезавтра"),
    ("в понедельник", r"понедельник|дүйсенбі"),
    ("во вторник", r"вторник"),
    ("в среду", r"среду"),
    ("в четверг", r"четверг"),
    ("в пятницу", r"пятниц"),
    ("в субботу", r"суббот"),
]
WHY = [
    ("ветер", r"вет(е)?р|желд|жел$|желге"),
    ("дождь", r"дожд|жаңбыр"),
    ("снег", r"снег|қар$|қардан"),
    ("мороз", r"мороз|холод|аяз"),
    ("нет электричества", r"электричеств|свет(а|)$|жарық"),
    ("поломка", r"полом|сломал|ремонт"),
]
UNIT = [
    ("м³", r"куб|текше"),
    ("м²", r"квадрат|шаршы"),
    ("т", r"тонн"),
    ("шт", r"штук(а|и|)$|дана|блоков$|проем"),
    ("поддон", r"п[оа]д+он"),
    ("мешок", r"меш(ок|к)|қап$|хап$|хаб$"),
    ("час", r"час(а|ов|)$|сағат"),
    ("мин", r"минут"),
    (
        "чел",
        r"человек|каменщик|кісі|жігіт$|вязальщик|бетонщик|рабоч(их|ие)|монтажник|арматурщик|маляр|"
        r"отделочник|штукатур(ов|а|ы|)$|сварщик(ов|а)$|адам|жұмысшы$",
    ),
    ("м", r"метр"),
]
MADE_OF = {
    "Бетон": ("slab", "columns", "stairs"),
    "Газоблок": ("masonry",),
    "Кирпич": ("masonry",),
    "Арматура": ("rebar", "slab", "columns"),
    "Раствор": ("plaster", "screed", "masonry"),
    "Утеплитель": ("roof", "facade"),
}
BY_WEIGHT = ("Арматура", "Вязальная проволока")
CRAFT = [
    ("masonry", r"каменщик|выложил|выклад"),
    ("plaster", r"штукатуры$|сылақшы"),
    ("windows", r"стекольщик"),
    ("rebar", r"вязальщик|арматурщик"),
]  # кто работал, тот и подсказывает, что сделали
SKIP_NUM = r"накладн|рейс|машин|диаметр|миллиметр|марк"
LETTER = {"а": "А", "a": "А", "б": "Б", "бэ": "Б", "бе": "Б", "бы": "Б", "в": "В", "вэ": "В", "ве": "В"}
STUCK = {
    "а": "А",
    "б": "Б",
    "п": "Б",
    "в": "В",
    "ф": "В",
}  # буква блока прилипла к следующему слову: «блока поштукатурили»
GYM = "спортзал"
_rx = {
    id(t): [(n, re.compile(r"^(?:" + p + ")")) for n, p in t] for t in (WORKS, GOODS, WHO, CUES, WHEN, WHY, UNIT, CRAFT)
}


_DOMAIN = sorted(
    w for w in WORDS if len(w) > 4 and any(rx.match(w) for t in (WORKS, GOODS, WHO, CUES, WHY) for _, rx in _rx[id(t)])
)


@dataclass
class Work:
    kind: str
    block: str | None = None
    floors: list[int] = field(default_factory=list)
    qty: float | None = None
    unit: str | None = None
    state: str = "done"  # done, start, part
    left: float | None = None

    @property
    def title(self) -> str:
        return KINDS[self.kind][0]


@dataclass
class Item:
    name: str
    qty: float | None = None
    unit: str | None = None
    when: str | None = None


@dataclass
class Stop:
    who: str
    hours: float | None = None
    why: str | None = None


@dataclass
class Report:
    text: str
    works: list[Work] = field(default_factory=list)
    needs: list[Item] = field(default_factory=list)
    took: list[Item] = field(default_factory=list)
    stops: list[Stop] = field(default_factory=list)
    people: int | None = None
    marks: list[tuple[int, int, str]] = field(default_factory=list)  # какие слова что дали: с, по, вид
    block: str | None = None  # последнее названное место: по нему камера летит, пока человек ещё говорит
    floors: list[int] = field(default_factory=list)

    def as_dict(self) -> dict:
        d = asdict(self)
        for w, o in zip(d["works"], self.works):
            w["title"] = o.title
        return d


@dataclass
class Tok:
    kind: str
    value: object
    a: int
    b: int


def split_words(text: str) -> list[str]:
    t = text.lower().replace("ё", "е").replace("м³", " кубов ").replace("м²", " квадратов ")
    t = re.sub(r"\b(куб|кв)\.?\s*м(етр\w*)?\b\.?", lambda m: " кубов " if m[1] == "куб" else " квадратов ", t)
    t = re.sub(r"\bм3\b", "кубов", re.sub(r"\bм2\b", "квадратов", t)).replace("из-за", "из за")
    t = re.sub(r"(\d)\s*[-–—]\s*(?=\d)", r"\1 по ", t)
    return re.findall(r"\d+(?:[.,]\d+)?(?:-?(?:й|м|го|ый|ом|ой|ші|шы)\b)?|[^\W\d_]+|[.;!?]", t)


def tidy(text: str) -> str:
    """Правит распознанную речь: «арма тура» → «арматура», «сылық» → «сылақ»."""
    out: list[str] = []
    for w in text.split():
        if (
            out
            and len(out[-1]) > 2
            and len(w) > 2
            and out[-1] not in WORDS
            and ((j := out[-1] + w) in WORDS or len(j) > 7 and _near(j) != j)
        ):
            out[-1] = _near(j)
        else:
            out.append(_near(w))
    return re.sub(
        r"\b(кар|крам|кром|кра|гран) (?=(\w+ )?(стоял|простоял|не работал|тұрды))", "кран ", " ".join(out)
    )  # «кар стоял два часа»


def _place(words: list[str], i: int, out: list[Tok]) -> tuple[str | None, int] | None:
    """Блок, названный со слова i: буква и номер слова после неё. Буква None значит «сказали блок, а какой, не слышно»."""
    w, nxt, third = (words[i : i + 3] + ["", ""])[:3]
    if (
        m := re.match(r"([абв])[аеыэ]?бло[бгк]|б?локр?([абв])[ыа]?$", w)
    ) and w != "блока":  # «аблогында», «баблогы», «локб»
        return (m[1] or m[2]).upper(), i + 1
    if w in LETTER and (
        nxt.startswith("блог")
        or nxt.startswith("блок")
        and third not in LETTER
        and (w != "в" or any(re.search(r"[әіңғүұқөһ]", x) for x in words))
    ):  # «в блок» по-русски может значить «внутрь»
        return LETTER[w], i + 2
    if m := re.match(r"(б[эе]?|вэ|а)шк[аеуи]$", w):  # «в бэшке», «на вэшке»
        return m[1][0].upper(), i + 1
    if w in ("б", "бэ", "вэ"):  # одна буква без слова «блок»: ничего другого она на стройке не значит
        return LETTER[w], i + 1
    if (
        w in ("блоки", "блоковы")
        or i
        and re.match(r"оконн|дверн|фундамент", words[i - 1])
        or not re.match(r"блок|блоук|блога$|лока$", w)
        or w in ("блока", "блоков")
        and out
        and out[-1].kind in ("num", "qty")
        and out[-1].b == i
    ):
        return None
    if nxt in LETTER and not (nxt == "в" and re.match(r"перекрыт|стен|плит|колонн", third)):
        return LETTER[nxt], i + 2
    if nxt == "по" and re.search(r"(ли|л)$", third):  # «блока б оштукатурили» слышится как «блока по штукатурили»
        return "Б", i + 2
    if len(nxt) > 4 and nxt[0] in STUCK and nxt not in WORDS and (nxt[1:] in WORDS or _find(CUES, nxt[1:])):
        words[i + 1] = nxt[1:]
        return STUCK[nxt[0]], i + 1
    return ("А" if w in ("блока", "лока", "блога") else "В" if w == "блоков" else None), i + 1


def _find(table, word: str):
    for name, rx in _rx[id(table)]:
        if rx.match(word):
            return name
    return None


@lru_cache(4096)
def _near(word: str) -> str:
    """Распознавание иногда ошибается в букве длинного слова: «гидроизолицие», «полубку», «сылық». Берём ближайшее слово стройки."""
    if len(word) < 5 or word in WORDS or any(_find(t, word) for t in (WORKS, GOODS, WHO, CUES, WHEN, WHY, UNIT)):
        return word
    far = 2 if len(word) > 8 else 1
    near = [(d, w) for w in _DOMAIN if abs(len(w) - len(word)) <= far and (d := _distance(word, w)) <= far]
    return min(near)[1] if near else word


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def _floors(words: list[str], i: int) -> tuple[list[int], int, bool] | None:
    """Этажи со слова i: «третий и четвёртый», «с первого по третий», «төртіншіден алтыншы». Третье значение: порядковое ли число."""
    m = read_number(words, i)
    if not m or not (m.ordinal or 0 < m.value <= 30 and m.value == int(m.value)):
        return None
    fl, e, first = [int(m.value)], m.end, words[m.end - 1]
    while e < len(words):
        joint = words[e] in ("и", "мен", "да", "по", "до")
        k = e + 1 if joint else e
        q = read_number(words, k) if k < len(words) else None
        if not q or not 0 < q.value <= 30 or not (q.ordinal or joint and not m.ordinal):
            break
        span = joint and words[e] in ("по", "до") or first.endswith(("ден", "дан"))
        fl = list(range(fl[-1], int(q.value) + 1)) if span else fl + [int(q.value)]
        e, first = q.end, ""
    return fl, e, m.ordinal


def tag(words: list[str]) -> list[Tok]:
    """Слова → метки: место, работа, количество, причина."""
    out: list[Tok] = []
    n, i = len(words), 0

    def put(kind: str, value, a: int, b: int) -> None:
        nonlocal i
        out.append(Tok(kind, value, a, b))
        i = b

    while i < n:
        w, nxt = words[i], words[i + 1] if i + 1 < n else ""
        if w in ".;!?":
            put("break", w, i, i + 1)
            continue
        if at := _place(words, i, out):
            put("block" if at[0] else "noblock", at[0], i, at[1])
            continue
        if w.startswith("спортзал") or w.startswith("спортивн") and nxt.startswith("зал"):
            put("block", GYM, i, i + (1 if w.startswith("спортзал") else 2))
            continue
        if (
            re.match(r"этаж|қабат", w)
            and (f := _floors(words, i + 1 + (nxt in ("с", "со"))))
            and not _find(UNIT, words[f[1]] if f[1] < n else "")
        ):
            put("floor", f[0], i, f[1])
            continue
        if re.match(r"потом$|затем$|кейін$|содан$", w):  # «насос два часа был в ремонте, потом залили…»
            put("break", w, i, i + 1)
            continue
        if (
            w in ("с", "со")
            and (a := read_number(words, i + 1) if i + 1 < n else None)
            and not a.ordinal
            and a.end < n
            and words[a.end] in ("до", "утра")
        ):  # «с десяти до двенадцати»
            k = a.end + 1 + (words[a.end] == "утра")
            z = read_number(words, k) if k < n and words[k - 1] == "до" else None
            if (
                z
                and not z.ordinal
                and max(a.value, z.value) <= 24
                and not _find(UNIT, words[z.end] if z.end < n else "")
                and not re.match(r"этаж", words[z.end] if z.end < n else "")
            ):
                put("hours", ((z.value - a.value) % 12 or 12.0, "час"), i, z.end)
                continue
        if w in ("полчаса", "получаса"):
            put("hours", (0.5, "час"), i, i + 1)
            continue
        if re.match(r"люд(ей|и)$|человек$|адам$|народу$", w):
            k = i + 1
            while k < n and words[k] in (
                "было",
                "были",
                "сегодня",
                "всего",
                "у",
                "нас",
                "работает",
                "работали",
                "работало",
                "вышло",
                "болды",
                "саны",
                "на",
                "объекте",
                "площадке",
                "стройке",
                "смене",
                "смену",
                "участке",
                "по",
                "стройплощадке",
            ):
                k += 1
            m = read_number(words, k) if k < n else None
            if m and not m.ordinal and not _find(UNIT, words[m.end] if m.end < n else ""):
                put("people", (m.value, "чел"), i, m.end)
                continue
        if (u := _find(UNIT, w)) in ("м³", "м²", "т", "шт", "поддон", "мешок") and i + 1 < n:  # «мешков сто двадцать»
            m = read_number(words, i + 1)
            if (
                m
                and not m.ordinal
                and not _find(UNIT, words[m.end] if m.end < n else "")
                and not re.match(r"этаж|қабат", words[m.end] if m.end < n else "")
            ):
                put("qty", (m.value, u), i, m.end)
                continue
        m = read_number(words, i)
        if m:
            j = m.end
            after = words[j] if j < n else ""
            f = _floors(words, i)
            if f and re.match(r"этаж|қабат", words[f[1]] if f[1] < n else ""):
                put("floor", f[0], i, f[1] + 1)
                continue
            if m.ordinal and f:
                past = words[f[1]] if f[1] < n else ""
                if not re.match(SKIP_NUM + r"|очеред|участ|день|дня|месяц|недел|раз", past) and (
                    i and words[i - 1] in ("на", "по") or any(t.kind == "floor" for t in out) and _find(WORKS, past)
                ):
                    put("floor", f[0], i, f[1])
                    continue
            if not m.ordinal:
                u = _find(UNIT, after)
                if u and not (u == "м" and re.match(r"миллиметр", after)):
                    k = j + 1
                    if u == "м" and k < n and re.match(r"квадратн|кубическ", words[k]):
                        u, k = ("м²" if words[k].startswith("кв") else "м³"), k + 1
                    elif u in ("м³", "м²") and k < n and words[k].startswith("метр"):
                        k += 1
                    if (
                        u == "чел" and i > 1 and words[i - 2 : i] == ["из", "них"]
                    ):  # «из них шесть сварщиков»: часть уже названных
                        i = k
                        continue
                    put(
                        "people" if u == "чел" else "hours" if u in ("час", "мин") else "qty",
                        (m.value / 60 if u == "мин" else m.value, u),
                        i,
                        k,
                    )
                    continue
                if re.match(SKIP_NUM, after) or i and re.match(SKIP_NUM, words[i - 1]):
                    i = j + 1 if re.match(SKIP_NUM, after) else j
                    continue
                put("num", m.value, i, j)
                continue
            i = j
            continue
        if w in ("час", "сағат"):
            put("hours", (1.0, "час"), i, i + 1)
            continue
        if w in ("куб", "тонну", "тонна"):
            put("qty", (1.0, "м³" if w == "куб" else "т"), i, i + 1)
            continue
        if w in ("не", "нет", "ни"):
            v = _find(CUES, nxt)
            if re.match(r"работа(л|ет|ют)|запуст", nxt):
                put("stop", "stop", i, i + 2)
                continue
            if (
                v == "take"
                or re.match(r"(при|за|под|до)в[её]з|завоз|приш|приех|постав|доставил|поступ|дожд|хвата", nxt)
                and not re.match(r"поставил", nxt)
            ):
                put("absent", None, i, i + 2)
                continue
            if re.match(r"выш(ел|л)", nxt):
                put("stop", "не вышел", i, i + 2)
                continue
            if v in ("done", "start") or re.match(r"успел|доделал|законч", nxt):
                put("undone", None, i, i + 2)
                continue
            if w == "нет":
                put("absent", None, i, i + 1)
                continue
            i += 1
            continue
        if (
            w == "без"
            and _find(GOODS, nxt)
            or re.match(r"келмед|әкелмед|жетпе|жоқ|таусыл|зак(о|а)нч(ил|ива)\w*(ся|сь)$|конч(ил|ит|а)\w*(ся|сь)$", w)
        ):
            put("absent", None, i, i + 1)
            continue
        if w == "для" and _find(GOODS, nxt):  # «для раствора не хватает песка»: раствор не заявка
            i += 2
            continue
        if re.match(r"шықпад", w):
            put("stop", "не вышел", i, i + 1)
            continue
        if (
            re.match(r"тұр$|отыр$|жатыр", w)
            and i
            and re.match(r"болып$|\w+[ыі]п$", words[i - 1])
            and not re.match(r"тұрып$|қарап$", words[i - 1])
        ):  # «керек болып тұр» не простой
            i += 1
            continue
        craft = _find(CRAFT, w)
        for kind, table in (("when", WHEN), ("why", WHY), ("cue", CUES), ("who", WHO)):
            if v := _find(table, w):
                out.append(Tok(v if kind == "cue" else kind, v, i, i + 1))
                break
        else:
            k, g = _find(WORKS, w), _find(GOODS, w)
            if k or g:
                out.append(Tok("thing", (k, g), i, i + 1))
        if craft:
            out.append(Tok("craft", craft, i, i + 1))
        if w.startswith(
            ("оштукатур", "заштукатур", "қалад", "сылад", "сылап", "перекрыли")
        ):  # глагол сразу называет работу
            out.append(Tok("thing", (_find(WORKS, w), None), i, i + 1))
        i += 1
    for k in range(len(out) - 1):  # «двенадцать окон»: число стоит прямо перед тем, что считают штуками
        a, b = out[k], out[k + 1]
        if a.kind == "num" and b.kind == "thing" and a.b == b.a and b.value[0] and KINDS[b.value[0]][1] == "шт":
            out[k] = Tok("qty", (a.value, "шт"), a.a, a.b)
    return out


class _Part(list):
    """Кусок фразы об одном деле."""

    def has(self, *kinds: str) -> bool:
        return any(t.kind in kinds for t in self)

    def first(self, kind: str):
        return next((t for t in self if t.kind == kind), None)


def cut(tokens: list[Tok]) -> list[_Part]:
    """Делит поток меток на куски. Точек у распознанной речи нет, поэтому смотрим на смысл."""
    parts, cur = [], _Part()

    def flush(tail: int = 0):
        nonlocal cur
        keep, cur2 = _Part(cur[: len(cur) - tail]), _Part(cur[len(cur) - tail :])
        if keep:
            parts.append(keep)
        cur = cur2

    def tail_of(*kinds: str) -> int:
        k = 0
        while k < len(cur) and cur[-1 - k].kind in kinds:
            k += 1
        return k

    for i, t in enumerate(tokens):
        ahead = tokens[i + 1 : i + 5]
        verb = cur.has("done", "start", "take", "undone", "move")
        if t.kind == "break":
            flush()
            continue
        if (
            t.kind == "when"
            and t.value != "сегодня"
            and cur.has("thing")
            and (verb or cur.has("qty", "stop", "absent"))
        ):
            flush()
        elif t.kind == "need" and (
            verb
            or cur.has("stop", "absent", "hours")
            or cur.has("qty")
            and cur.first("thing")
            and cur.first("thing").value[0]
            and cur[-1].kind == "thing"
            and not cur[-1].value[0]
        ):
            k = tail_of("thing", "qty", "num", "when")
            if (
                k > 1
                and cur[-k].kind == "qty"
                and cur[-k].value[1] in ("м³", "м²")
                and cur[1 - k].kind == "thing"
                and cur[1 - k].value[1] in BY_WEIGHT
            ):
                k -= 1  # «шесть кубов, арматура на исходе»: кубы не про арматуру
            flush(k)
        elif t.kind == "absent" and (
            verb
            or cur.has("need", "stop", "hours")
            or cur.has("qty")
            and cur.first("thing")
            and cur.first("thing").value[0]
            and cur[-1].kind == "thing"
            and not cur[-1].value[0]
        ):
            flush(tail_of("thing"))  # «кладка двадцать четыре куба, арматуры нет»: сделанное и нехватка отдельно
        elif t.kind == "stop" and (verb or cur.has("need", "qty")) and not cur.has("who", "absent"):
            flush(tail_of("who", "hours", "why"))
        elif (
            t.kind == "who"
            and cur.has("who")
            and cur.has("stop", "hours")
            and any(a.kind in ("stop", "hours") for a in ahead)
        ):
            flush()  # «кран простоял час, а бетононасос ещё дольше»
        elif (
            t.kind == "who"
            and len(cur)
            and not cur.has("who", "absent")
            and any(a.kind in ("stop", "hours") for a in ahead)
        ):
            flush(tail_of("why"))  # «желден кран тұрды»: причина названа раньше того, кто стоял
        elif t.kind == "thing" and cur.has("thing"):
            k0 = cur.first("thing").value[0]
            mine = [x for x in cur if x.kind == "thing"]
            full = cur.has("qty") and (verb or cur.has("need", "stop"))
            if cur.has("need") and t.value[1]:
                pass  # список материалов в одной заявке
            elif (
                len(mine) == 1
                and not k0
                and t.value[0] in MADE_OF.get(mine[0].value[1], ())
                and (t.a - mine[0].b <= 1 or not cur.has("qty", "take"))
                and not cur.has("absent", "need")
            ):
                pass  # «уложили бетон в перекрытие»: материал и работа из него
            elif (
                t.value[0]
                and t.value[0] != k0
                and len(cur) > 1
                and cur[-1].kind in ("qty", "num")
                and cur[-1].b == t.a
                and sum(x.kind == "qty" for x in cur) > 1
            ):
                flush(
                    1
                )  # «десять окон поставили и сто пятьдесят квадратов штукатурки»: число перед словом относится к нему
            elif (
                t.value[0]
                and t.value[0] != k0
                and (verb or cur.has("qty", "stop", "absent", "hours"))
                and not (mine and mine[-1].b == t.a and not full)
            ):
                flush(
                    tail_of("block", "floor", "when", "start", "done")
                    if full or cur.has("stop", "absent")
                    else tail_of("block", "floor", "when")
                )
        elif (
            t.kind in ("block", "floor")
            and cur.has("thing", "craft")
            and (
                cur.has("qty", "num")
                and (verb or cur.has(t.kind))
                and _new_work(tokens[i + 1 :])
                or cur.has("stop", "absent", "need")
                or cur.has(t.kind)
                and (verb or cur.has("qty", "num"))
            )
        ):
            flush()
        elif t.kind == "undone" and cur.has("stop", "hours"):
            flush(tail_of("thing", "block", "floor"))
        cur.append(t)
    flush()
    # место, названное в конце фразы, относится к работе перед ним
    out: list[_Part] = []
    for p in parts:
        if (
            out
            and not p.has("thing", "need", "stop", "absent", "take", "hours")
            and p.has("block", "floor")
            and p is parts[-1]
            and not out[-1].has("block", "floor")
        ):
            out[-1].extend(p)
        elif (
            out
            and not p.has("thing", "stop", "absent", "who", "need")
            and p.has("qty", "people", "done", "left")
            and out[-1].has("thing")
            and not p.has("block", "floor")
        ):
            out[-1].extend(p)
        else:
            out.append(p)
    return out


def _new_work(rest: list[Tok]) -> bool:
    """Начинается ли за местом новая работа, или место просто назвали в конце."""
    for t in rest:
        if t.kind == "break":
            return False
        if t.kind in ("thing", "craft", "qty", "done", "start"):
            return True
    return False


def hear(text: str) -> Report:
    words = split_words(text)
    r = Report(text=text.strip())
    toks = tag(words)
    r.marks = [
        (t.a, t.b, t.kind)
        for t in toks
        if t.kind
        in ("block", "floor", "thing", "qty", "people", "hours", "why", "need", "absent", "stop", "when", "who")
    ]
    block: str | None = None
    floors: list[int] = []
    things: list = []
    spoke: str | None = None  # материал, названный в прошлом куске
    goods_of = lambda ts: next((g for _, g in ts if g), None)
    for p in cut(toks):
        b, f = p.first("block"), p.first("floor")
        if b:
            floors = floors if b.value == block else []
            block = b.value
        if f:
            floors = f.value
        spoke = goods_of(things) if things else spoke
        things = [t.value for t in p if t.kind == "thing"]
        qty = [t for t in p if t.kind == "qty"]
        left_at = p.first("left")
        when = p.first("when")
        if h := [t for t in p if t.kind == "people"]:
            r.people = (r.people or 0) + int(sum(t.value[0] for t in h))
        why = p.first("why")
        hours = p.first("hours")
        craft = p.first("craft")
        if (
            (
                p.has("stop")
                and not p.has("who", "why", "hours", "absent")
                or p.has("who", "hours")
                and p.has("done")
                and not p.has("stop")
            )
            and (any(k for k, _ in things) or craft)
            and qty
        ):
            pass  # «окна встали, девять штук», «бригада за восемь часов уложила сорок кубов»
        elif p.has("stop") or p.has("who") and (hours or why and why.value == "поломка"):
            who = p.first("who")
            goods = [g for _, g in things if g]
            reason = (
                why.value
                if why
                else f"нет {OF_GOODS[goods[0]]}"
                if goods and p.has("absent")
                else p.first("stop").value
                if p.has("stop") and p.first("stop").value == "не вышел"
                else None
            )
            r.stops.append(Stop(who.value if who else "Бригада", hours.value[0] if hours else None, reason))
            if goods and p.has("absent"):
                r.needs.append(Item(goods[0], when="срочно"))
            continue
        if p.has("absent"):
            r.needs += [
                Item(g, qty[0].value[0] if qty else None, qty[0].value[1] if qty else None, "срочно")
                for _, g in things
                if g
            ][:3]
            continue
        if p.has("need"):
            more = _goods(p, when.value if when else None)
            if not more and qty and r.needs and r.needs[-1].qty is None:  # «нет арматуры, срочно нужно восемь тонн»
                r.needs[-1].qty, r.needs[-1].unit = qty[0].value
                r.needs[-1].when = when.value if when else r.needs[-1].when
            elif not more and qty and spoke:  # «цемент бітті, отыз қап керек»
                more = [Item(spoke, *qty[0].value, when.value if when else None)]
            r.needs += more
            continue
        made = any(
            k in MADE_OF.get(g, ()) for _, g in things if g for k, _ in things
        )  # «приняли сорок кубов бетона в плиту»: уже работа
        if p.has("take") and any(g for _, g in things) and (qty or not any(k for k, _ in things)) and not made:
            r.took += _goods(p, None)
            continue
        if p.has("move") or not things and not (craft and qty):
            continue
        kind = next((k for k, _ in things if k), None) or (
            craft.value if craft and qty and any(t.value[1] == KINDS[craft.value][1] for t in qty) else None
        )
        if not kind and things:
            goods = things[0][1]
            unit = qty[0].value[1] if qty else None
            kind = (
                {"Бетон": "slab", "Газоблок": "masonry", "Кирпич": "masonry", "Арматура": "rebar"}.get(goods)
                if p.has("done", "start") or unit in ("м³", "т")
                else None
            )
        if (
            not kind
            and things
            and qty
            and not p.has("done", "start", "take")
            and (when and when.value != "сегодня" or qty[0].value[1] in ("поддон", "мешок"))
        ):
            r.needs += _goods(p, when.value if when else None)  # «ещё пять поддонов газоблока на завтра»
            continue
        if not kind or not (p.has("done", "start", "take", "undone", "num") or qty):
            continue
        main = [t for t in qty if not (left_at and t.a > left_at.a)]
        rest = [t for t in qty if left_at and t.a > left_at.a]
        q = next((t.value for t in main if t.value[1] == KINDS[kind][1]), main[0].value if main else (None, None))
        if q[0] is None and (
            bare := [t for t in p if t.kind == "num" and not (left_at and t.a > left_at.a)]
        ):  # «пятый штукатурка двести»
            q = (bare[-1].value, KINDS[kind][1])
        state = "start" if p.has("start") else "part" if p.has("undone") or rest else "done"
        fl = [] if kind in ("roof", "earth") else list(floors)
        more = (
            rest[0].value[0]
            if rest
            else next((t.value for t in p if t.kind == "num" and left_at and t.a > left_at.a), None)
        )
        r.works.append(Work(kind, block, fl, q[0], q[1], "part" if more else state, more))
    for a, b in zip(
        r.works, r.works[1:]
    ):  # «ушло 55 кубов бетона, залили перекрытие третьего этажа»: одна работа в двух кусках
        if (
            a.kind == b.kind
            and (a.qty is None) != (b.qty is None)
            and (not a.floors or not b.floors or a.floors == b.floors)
            and (not a.block or not b.block or a.block == b.block)
        ):
            b.qty, b.unit = (a.qty, a.unit) if b.qty is None else (b.qty, b.unit)
            b.block, b.floors, a.kind = b.block or a.block, b.floors or a.floors, ""
    r.works = [w for w in r.works if w.kind]
    named = {t.value for t in toks if t.kind == "block"}
    if len(named) == 1:  # блок назвали один раз: он про все работы фразы
        for w in r.works:
            w.block = w.block or block
    r.block, r.floors = block, list(floors)
    return r


def _goods(p: _Part, when: str | None) -> list[Item]:
    """Материалы и количества рядом с ними: «арматура пять тонн и проволока», «двадцать мешков клея»."""
    out: list[Item] = []
    wait = None
    for t in p:
        if t.kind == "thing" and t.value[1]:
            it = Item(t.value[1], when=when)
            if wait:
                it.qty, it.unit, wait = *wait, None
            out.append(it)
        elif t.kind == "qty":
            if out and out[-1].qty is None:
                out[-1].qty, out[-1].unit = t.value
            else:
                wait = t.value
    return out
