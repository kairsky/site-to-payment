"""Буквы модели речи → слова. Там, где модель уверена, решает она. Где сомневается, выигрывает слово стройки."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from .lexicon import BLOCK, BLOCK_KK, LETTERS, WORDS

NO = -1e9


@dataclass(frozen=True)
class Book:
    """Словарь, который подсказывает распознаванию: слова целиком и их начала."""

    words: frozenset[str]
    parts: frozenset[str]

    @classmethod
    def of(cls, words: Iterable[str]) -> Book:
        words = frozenset(words)
        return cls(words, frozenset(w[:k] for w in words for k in range(1, len(w) + 1)))


SITE = Book.of(WORDS)


def _add(a: float, b: float) -> float:
    if a < b:
        a, b = b, a
    return a if b < a - 30 else a + math.log1p(math.exp(b - a))


def word_score(
    word: str, before: str, known: float, pair: float, strange: float, words: frozenset[str] = SITE.words
) -> float:
    """Премия за слово стройки, отдельно за букву рядом со словом «блок»."""
    if not word:
        return 0.0
    s = known if word in words else -strange
    if word in LETTERS:
        s = pair if before in BLOCK else 0.0
    elif word in BLOCK_KK and before in LETTERS:
        s += pair
    return s


def decode(
    logp: np.ndarray,
    vocab: list[str],
    book: Book = SITE,
    width: int = 16,
    known: float = 2.0,
    pair: float = 6.0,
    strange: float = 2.0,
    floor: float = -7.0,
) -> str:
    """logp: кадры × (буквы + пусто). Поиск по лучу: держим несколько вариантов текста и сравниваем их целиком."""
    blank = len(vocab)
    beams: dict[str, tuple[float, float]] = {"": (0.0, NO)}
    lm: dict[str, tuple[float, str, str]] = {
        "": (0.0, "", "")
    }  # текст → премия за законченные слова, прошлое слово, начатое слово

    def total(s: str, ab: tuple[float, float], last: bool = False) -> float:
        done, before, word = lm[s]
        if last:
            tail = word_score(word, before, known, pair, strange, book.words)
        else:
            tail = 0.0 if not word or word in book.parts else -strange
        return _add(*ab) + done + tail

    for row in logp:
        best = int(row.argmax())
        if best == blank and row[blank] > -0.002:
            beams = {s: (_add(a, b) + float(row[blank]), NO) for s, (a, b) in beams.items()}
            continue
        cand = [(int(i), float(row[i])) for i in np.nonzero(row > floor)[0]]
        new: dict[str, list[float]] = {}
        for s, (a, b) in beams.items():
            both, end = _add(a, b), s[-1:]
            for i, p in cand:
                if i == blank:
                    e = new.setdefault(s, [NO, NO])
                    e[0] = _add(e[0], both + p)
                    continue
                c = vocab[i]
                if c == end:
                    e = new.setdefault(s, [NO, NO])
                    e[1] = _add(e[1], b + p)
                    add = a + p
                else:
                    add = both + p
                if add < NO / 2 or c == " " and (not s or end == " "):
                    if c == " " and end != " " and not s:  # пробел в начале ничего не меняет
                        e = new.setdefault(s, [NO, NO])
                        e[0] = _add(e[0], add)
                    continue
                t = s + c
                if t not in lm:
                    done, before, word = lm[s]
                    lm[t] = (
                        (done + word_score(word, before, known, pair, strange, book.words), word, "")
                        if c == " "
                        else (done, before, word + c)
                    )
                e = new.setdefault(t, [NO, NO])
                e[1] = _add(e[1], add)
        if len(new) > width:
            keep = sorted(new, key=lambda s: -total(s, tuple(new[s])))[:width]
            beams = {s: (new[s][0], new[s][1]) for s in keep}
        else:
            beams = {s: (v[0], v[1]) for s, v in new.items()}
    s = max(beams, key=lambda s: total(s, beams[s], True))
    return " ".join(s.split())
