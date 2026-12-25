"""Буква блока. «Бэ» и «вэ» на слух похожи, а от буквы зависит, кому засчитают работу.

Считаем, насколько программа в ней уверена, и сверяем с планом: кладку на готовом этаже второй раз не сдают.
Не помогло и это: спрашиваем человека.
"""

from __future__ import annotations

import re

import numpy as np

from .hear import KINDS, hear
from .site import Site

SPOT = re.compile(r"\bблок\w* (?P<a>бэ|вэ|[абв])\b|\b(?P<b>бэ|вэ|[абв]) бло[кг]\w*")
SURE, MAYBE = 0.9, 0.003  # выше первой верим, ниже второй не рассматриваем


def odds(logp: np.ndarray, vocab: list[str], text: str) -> dict[str, float]:
    """Вероятность букв А, Б и В на этом месте, если остальной текст расслышан верно. Пусто, когда буквы нет или их несколько."""
    if len(list(SPOT.finditer(text))) != 1:
        return {}
    score = np.array([_fit(logp, [vocab.index(c) for c in put(text, b)]) for b in "АБВ"])
    p = np.exp(score - score.max())
    return dict(zip("АБВ", (p / p.sum()).tolist()))


def put(text: str, block: str) -> str:
    """Тот же текст с другой буквой блока."""
    m = SPOT.search(text)
    i, j = m.span("a" if m["a"] else "b")
    return text[:i] + (block.lower() + "э" if j - i == 2 and block != "А" else block.lower()) + text[j:]


def settle(text: str, p: dict[str, float], site: Site) -> tuple[str, str, bool]:
    """(текст, пояснение, спросить ли человека)."""
    if not p:
        return text, "", False
    heard = max(p, key=p.get)
    if p[heard] >= SURE:
        return put(text, heard), "", False
    can = [b for b in p if p[b] >= MAYBE and fits(put(text, b), site)]
    if len(can) == 1:
        return put(text, can[0]), "букву блока уточнила по плану", False
    m = SPOT.search(text)
    return " ".join(f"{text[: m.start()]} {text[m.end() :]}".split()), "", True


def fits(text: str, site: Site) -> bool:
    """Осталось ли по плану столько работы, сколько назвали."""
    for w in hear(text).works:
        left = site.planned(w.block, w.floors, w.kind) - site.confirmed(w.block, w.floors, w.kind)
        if left <= 0 or w.qty and w.unit == KINDS[w.kind][1] and w.qty > left + 0.5:
            return False
    return True


def _fit(logp: np.ndarray, ids: list[int]) -> float:
    """Насколько звук похож на этот текст: сумма по всем способам разложить буквы по кадрам (CTC)."""
    blank, n = logp.shape[1] - 1, 2 * len(ids) + 1
    lab = np.full(n, blank)
    lab[1::2] = ids
    skip = np.zeros(n, bool)  # между разными буквами пустой кадр не обязателен
    skip[3::2] = lab[3::2] != lab[1:-2:2]
    a = np.full(n, -1e9)
    a[:2] = logp[0, lab[:2]]
    for row in logp[1:]:
        one, two = np.r_[-1e9, a[:-1]], np.r_[-1e9, -1e9, a[:-2]]
        a = np.logaddexp(np.logaddexp(a, one), np.where(skip, two, -1e9)) + row[lab]
    return float(np.logaddexp(a[-1], a[-2]))
