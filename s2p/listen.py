"""Живая речь: звук приходит кусками, текст и разбор уходят обратно, пока человек ещё говорит."""

from __future__ import annotations

import json
import re
from functools import lru_cache

import numpy as np

from .decode import SITE, Book, decode
from .hear import _distance, tidy
from .letter import odds, settle
from .lexicon import WORDS
from .site import DATA, Site
from .voice import RATE, Speech

LONG = 18 * RATE  # длиннее этого фразу режем в самом тихом месте


class Listener:
    """Держит звук одной фразы. Каждый раз распознаём её целиком: слова уточняются на ходу."""

    def __init__(self, speech: Speech, ask: bool = False):
        self.speech = speech
        self.ask = ask  # слушаем вопрос директора, а не отчёт прораба: словарь другой
        self.buf = np.zeros(0, np.float32)
        self.fixed: list[str] = []
        self.heard = 0  # сколько отсчётов уже распознано
        self.last: tuple[np.ndarray, str] = (np.zeros((0, 1)), "")  # вероятности букв и текст последнего куска

    def feed(self, pcm16: bytes) -> None:
        self.buf = np.concatenate([self.buf, np.frombuffer(pcm16, np.int16).astype(np.float32) / 32768])

    @property
    def fresh(self) -> bool:
        return len(self.buf) - self.heard > RATE // 5

    def text(self) -> str:
        if len(self.buf) > LONG:
            self._cut()
        self.heard = len(self.buf)
        text = " ".join(x for x in [*self.fixed, self._hear(self.buf)] if x)
        return mend(text) if self.ask else tidy(text)

    def settle(self, site: Site) -> tuple[str, str, bool]:
        """Фраза закончена. Та ли буква блока: (текст, пояснение, спросить ли человека)."""
        logp, raw = self.last
        text, why, ask = settle(raw, odds(logp, self.speech.vocab, raw), site)
        return tidy(" ".join(x for x in [*self.fixed, text] if x)), why, ask

    def _hear(self, pcm: np.ndarray) -> str:
        logp = self.speech.letters(level(pcm))
        self.last = logp, decode(logp, self.speech.vocab, asked() if self.ask else SITE)
        return self.last[1]

    def _cut(self) -> None:
        a, step = 12 * RATE, RATE // 10
        tail = self.buf[a:]
        n = len(tail) // step
        quiet = int(np.argmin([np.abs(tail[i * step : (i + 1) * step]).mean() for i in range(n)]))
        at = a + quiet * step + step // 2
        self.fixed.append(self._hear(self.buf[:at]))
        self.buf = self.buf[at:]


def level(x: np.ndarray) -> np.ndarray:
    """Тихий микрофон делаем громче, но не усиливаем пустой шум."""
    if not len(x):
        return x
    top = float(np.percentile(np.abs(x), 99.5))
    return x * min(8.0, 0.35 / top) if 0.004 < top < 0.35 else x


@lru_cache
def asked() -> Book:
    """Слова директора: всё из примеров вопросов, слова стройки и названия поставщиков в разных падежах."""
    said = (
        " ".join(f.read_text(encoding="utf-8") for f in DATA.glob("questions*.txt") if "more" not in f.name)
        .lower()
        .replace("ё", "е")
    )
    names = {
        w
        for c in json.loads((DATA / "contracts.json").read_text(encoding="utf-8"))["contracts"]
        for w in re.findall(r"[а-я]{3,}", c["supplier"].lower().replace("ё", "е"))
    }
    forms = (
        {w[:-1] + e for w in names if w[-1] in "ая" for e in ("а", "я", "у", "ю", "е", "и", "ы", "ой", "ей")}
        | {w + e for w in names if w[-1] not in "аяи" for e in ("", "а", "у", "ом", "е")}
        | names
    )
    return Book.of(WORDS | set(re.findall(r"[а-яәғқңөұүһі]+", said)) | forms)


@lru_cache(4096)
def _fix(word: str) -> str:
    """Ближайшее знакомое слово, если отличие в одну букву, а в длинном слове в две: «фасачикам» → «фасадчикам»."""
    if len(word) < 5 or word in asked().words:
        return word
    far = 2 if len(word) > 7 else 1
    near = [
        (d, w)
        for w in asked().words
        if abs(len(w) - len(word)) <= far and len(w) > 4 and (d := _distance(word, w)) <= far
    ]
    return min(near)[1] if near else word


def mend(text: str) -> str:
    """Правим слова и первую букву: «а на башне» слышится как «о на башня»."""
    said = " ".join(_fix(w) for w in text.split())
    return re.sub(
        r"\bна башня\b",
        "на башне",
        re.sub(r"^[оэ] (?=(на|в|у|по|кто|кому|что|где|почему|сколько|когда|какой|кладк\w+ плюс)\b)", "а ", said),
    )
