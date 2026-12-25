"""Тема вопроса по смыслу, а не по совпадению слов.

Модель multilingual-e5-base (Microsoft, лицензия MIT) превращает фразу в 768 чисел: у похожих по смыслу фраз числа близкие.
Поверх неё одна таблица весов: она выучена на примерах из data/questions.txt и решает, к какой теме ближе вопрос.
Всё считает процессор ноутбука, вопрос занимает несколько миллисекунд. Как научить новому вопросу: python -m tools.teach
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from .site import DATA

PAD, LONG = 1, 64  # пустое место в пачке и самый длинный вопрос в кусочках слов
FOLDER = Path(os.environ.get("MEANING_DIR", DATA.parent / "models" / "meaning"))
WEIGHTS = DATA / "topics.npz"


class Meaning:
    def __init__(self, folder: Path | str = FOLDER, weights: Path | None = WEIGHTS):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(str(Path(folder) / "tokenizer.json")).compile()
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4) // 2))
        opt.log_severity_level = 3
        self.net = ort.InferenceSession(
            str(Path(folder) / "meaning-int8.onnx"), opt, providers=["CPUExecutionProvider"]
        )
        if weights:
            w = np.load(weights)
            self.w, self.mean, self.topics = w["w"], w["mean"], [str(t) for t in w["topics"]]

    def embed(self, texts: list[str]) -> np.ndarray:
        """Фразы → строки по 768 чисел, длина каждой строки равна 1."""
        rows = [e.ids[:LONG] for e in self.tok.encode_batch(["query: " + t for t in texts])]
        ids = np.full((len(rows), max(map(len, rows))), PAD, np.int64)
        for i, r in enumerate(rows):
            ids[i, : len(r)] = r
        mask = (ids != PAD).astype(np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        x = self.net.run(None, {i.name: feed[i.name] for i in self.net.get_inputs()})[0]
        v = (x * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def guess(self, text: str, hints: np.ndarray) -> list[tuple[str, float]]:
        """Темы от самой вероятной. hints: какие правила из question.py узнали свои слова."""
        x = features(self.embed([text]), hints[None], self.mean)
        p = x @ self.w
        p = np.exp(p[0] - p[0].max())
        p /= p.sum()
        return [(self.topics[i], float(p[i])) for i in np.argsort(-p)]


def features(vec: np.ndarray, hints: np.ndarray, mean: np.ndarray) -> np.ndarray:
    """Смысл фразы, подсказки правил и единица для сдвига."""
    return np.concatenate([(vec - mean) * 10, hints, np.ones((len(vec), 1))], axis=1)


_one: dict = {}


def meaning() -> Meaning | None:
    """Модель грузим один раз. Нет её файлов: программа работает на одних правилах."""
    if "m" not in _one:
        try:
            _one["m"] = Meaning() if (FOLDER / "meaning-int8.onnx").exists() and WEIGHTS.exists() else None
        except Exception as e:  # показ должен открыться и без неё
            print("Поиск по смыслу недоступен:", e)
            _one["m"] = None
    return _one["m"]
