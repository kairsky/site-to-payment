"""Вопрос вдогонку: «а почему?», «а на башне?», «кто это делает?». Программа дополняет его прошлым вопросом и отвечает как на целый."""

from __future__ import annotations

import re

from .day import Day
from .hear import GOODS, KINDS, WORKS
from .numbers import ordinal
from .question import Question, _named, read_places

START = r"^((а|о|и|ну|ал|так|сонда) )+"  # «о»: так программа иногда слышит «а»
# одно вопросительное слово: весь прошлый вопрос остаётся в силе
AGAIN = (
    r"^(почему|зачем|из за чего|за что|неге|неліктен|(на )?сколько|насколько|қанша|кто|кому|кого|кім|"
    r"кімге|когда|қашан|где|қайда|какие|какой|какая|подробнее|поподробнее|толығырақ|((где|у кого|кто|"
    r"кому|какой) )?(больше|меньше) (всего|всех)|сам(ый|ая|ое|ые) (больш|крупн|дорог)\w+|(во сколько|"
    r"сколько)( это| нам)* (об|с)ошл\w+)( (именно|это|там|же|так|конкретно|еще))*$"
)
# указывают на то, о чём только что говорили: «сколько там людей», «кто его прислал»
POINT = (
    r"^(там|туда|он|она|они|это|этот|этого|этому|эту|эти|этих|его|ее|их|им|ему|ей|нем|ней|них|онда|"
    r"оған|оны|оның|оларға|бұл|бұны)$"
)
# без предмета вопрос неполный: «сколько стоит» что?
HALF = (
    r"^(сколько стоит|почем|какая цена|по какой цене|кто (делает|строит|привез|подрядчик|поставщик)|"
    r"сколько (заплатим|платим|просят|людей)|когда (закончат|закончим|доделают)|(сколько|что) "
    r"осталось|(почему|за что|неге) (не (весь|все|платим|полностью|приняли|оплат\w+)|срез\w+|"
    r"останов\w+)|кім (істейді|салады|әкелді)|қанша қалды|қашан бітеді)$"
)
TOTAL = r"^(всего|вместе|в целом|в сумме|итого|на (двух|обеих|обоих) \w+|барлығы)$"
SMALL = (
    r"(а|о|и|ну|ал|на|по|в|во|у|с|со|за|к|про|от|для|насчет|там|тут|же|что|как|ше|ла|блок\w*|этаж\w*|қабат\w*|тоо|\d+)$"
)
PLACE = r"школ|мектеп|мектеб|бизнес|центр|башн|бц$|мұнара|спортзал|блок|блог|этаж|қабат"
PAPER = {"act": "акт", "invoice": "счет", "waybill": "накладная", None: "документ"}


def follow(text: str, before: str | None, day: Day) -> str:
    """Полный вопрос возвращаем как есть, неполный дополняем. before: то, что вернула remember."""
    before, _, subject = (before or "").partition("|")
    q, old = read_places(text, day), read_places(before, day)
    short = re.sub(START, "", q.text)
    if not before or not short or len(q.words) > 6:
        return text
    if re.search(AGAIN, short):
        return f"{short}; {before}"
    if re.search(TOTAL, short):  # «а всего?»: тот же вопрос, но без места
        return " ".join(w for i, w in enumerate(old.words) if not _place(old.words, i))
    if (
        old.floors and not q.floors and (nth := next(filter(None, map(ordinal, q.words)), None)) and len(q.words) < 4
    ):  # «а со вторым?» после вопроса про третий этаж
        short = f"{nth} этаж"
        q = read_places(f"а {short}", day)
    if not (q.supplier or q.object or q.block or q.floors or q.kind or q.goods or q.doc):
        about = read_places(subject, day) if subject else old
        thing = name(
            Question("", [], block=about.block, object=about.object)
            if re.search(r"люд|адам", short) and not about.doc
            else about
        )
        if thing and (re.search(HALF, short) or any(re.search(POINT, w) for w in q.words)):
            return f"{' '.join(w for w in short.split() if not re.search(POINT, w))} {thing}"
        return text
    full = [
        w
        for i, w in enumerate(q.words)
        if i not in q.named and not re.match(SMALL, w) and not _thing(w) and not _place(q.words, i)
    ]
    if full or q.doc or not re.match(r"(а|о|и|ну|ал|на|по|в|у|с)$", q.words[0]) and q.words[-1] != "ше":
        return text
    here = q.supplier or q.object or q.block or q.floors  # «а на башне?»: место новое, остальное прежнее
    keep = [
        w
        for i, w in enumerate(old.words)
        if not (
            q.supplier
            and i in old.named
            or here
            and _place(old.words, i)
            or (q.supplier or q.kind or q.goods)
            and _thing(w)
        )
    ]
    return " ".join(keep) + " " + re.sub(r" ше$", "", short)


def remember(asked: str, answer: dict | None) -> str:
    """Что держать в памяти до следующего вопроса: сам вопрос и о чём был ответ, если он про одно место."""
    asked, look = asked.rpartition("; ")[2], (answer or {}).get("look") or {}
    if not look.get("block") or answer["intent"] not in ("late", "work", "place"):
        return asked
    return (
        f"{asked}|{name(Question('', [], block=look['block'], floors=look.get('floors') or [], kind=look.get('kind')))}"
    )


def name(q: Question) -> str:
    """О чём был вопрос, словами: документ, поставщик, работа, материал, место."""
    if q.doc:
        return f"{PAPER[q.doc[0]]} {q.doc[1]}"
    where = (
        q.block
        and (q.block if len(q.block) > 1 else f"блок {q.block}")
        or {"school": "школа", "tower": "бизнес центр"}.get(q.object, "")
    )
    parts = [
        *(w for i, w in enumerate(q.words) if i in q.named),
        KINDS[q.kind][0] if q.kind else "",
        q.goods or "",
        where,
        *(f"{f} этаж" for f in q.floors),
    ]
    return " ".join(p for p in parts if p).lower()


def _thing(w: str) -> bool:
    return bool(_named(WORKS, w) or _named(GOODS, w))


def _place(words: list[str], i: int) -> bool:
    return bool(
        re.search(PLACE, words[i])
        or ordinal(words[i])
        or words[i] in ("а", "б", "в")
        and i > 0
        and words[i - 1].startswith("блок")
        or words[i].isdigit()
        and words[i + 1 :]
        and re.match(r"этаж|қабат", words[i + 1])
    )
