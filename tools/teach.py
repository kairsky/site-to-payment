"""Учит программу узнавать тему вопроса: python -m tools.teach

Берёт примеры из data/questions*.txt, пишет веса в data/topics.npz. Занимает несколько секунд.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from s2p.day import Day
from s2p.meaning import WEIGHTS, Meaning, features
from s2p.question import hints, plain, read_places
from s2p.site import DATA


OWN, MORE = (
    ("questions.txt", "questions_talk.txt", "questions_kk.txt"),
    ("questions_more.txt",),
)  # написаны руками; пересказы, которые сделала локальная модель


def examples(path: Path) -> list[tuple[str, str]]:
    """[(тема, вопрос)]. Тема стоит в квадратных скобках над своими вопросами."""
    out, topic = [], ""
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        line = line.strip()
        if line.startswith("["):
            topic = line.strip("[]")
        elif line and not line.startswith("#"):
            out.append((topic, line))
    return out


def learn(x: np.ndarray, y: np.ndarray, weight: np.ndarray, calm: float = 0.001, steps: int = 400) -> np.ndarray:
    """Логистическая регрессия градиентным спуском. calm не даёт весам расти и заучивать примеры."""
    w, v = np.zeros((x.shape[1], y.shape[1])), 0.0
    rate = 4.0 / np.linalg.norm(x * np.sqrt(weight)[:, None], 2) ** 2 * weight.sum()
    for _ in range(steps):
        p = x @ (w + 0.9 * v)
        p = np.exp(p - p.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        g = x.T @ ((p - y) * weight[:, None]) / weight.sum() + calm * (w + 0.9 * v)
        v = 0.9 * v - rate * 0.5 * g
        w = w + v
    return w


def table(base: list[tuple[str, str]], m: Meaning, day: Day) -> tuple[np.ndarray, np.ndarray]:
    """Примеры → числа: смысл фразы и подсказки правил."""
    asked = [read_places(q, day) for _, q in base]
    text = [plain(q) for q in asked]
    vec = np.concatenate([m.embed(text[i : i + 64]) for i in range(0, len(text), 64)])
    return vec, np.stack([hints(q.text) for q in asked])


def fit(
    vec: np.ndarray, hint: np.ndarray, topics: list[str], own: int, **more
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    names = list(dict.fromkeys(topics))
    y = np.eye(len(names))[[names.index(t) for t in topics]]
    weight = (1 / y.sum(0))[y.argmax(1)] ** 0.5  # редкие темы не теряются среди частых
    weight[:own] *= 3  # своим примерам верим больше, чем пересказам
    mean = vec.mean(0)
    return learn(features(vec, hint, mean), y, weight / weight.mean(), **more), mean, names


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    base = [x for f in OWN + MORE for x in examples(DATA / f)]
    vec, hint = table(base, Meaning(weights=None), Day(docs=False))
    w, mean, names = fit(vec, hint, [t for t, _ in base], sum(len(examples(DATA / f)) for f in OWN))
    np.savez_compressed(WEIGHTS, w=w.astype(np.float32), mean=mean.astype(np.float32), topics=np.array(names))
    print(f"Примеров {len(base)}, тем {len(names)}, веса {WEIGHTS.stat().st_size / 1024:.0f} КБ")
