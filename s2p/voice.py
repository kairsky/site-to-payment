"""Речь в текст на обычном процессоре, без интернета.

Модель GigaAM-Multilingual (Сбер, лицензия MIT), русский и казахский, сжата до int8.
Как получить файлы модели: python -m tools.export_models speech <папка>
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from .decode import SITE, Book, decode

RATE = 16000
MAX_SECONDS = 24
HOP, WIN = 160, 320
FOLDER = Path(os.environ.get("SPEECH_DIR", Path(__file__).resolve().parent.parent / "models" / "speech"))


class Speech:
    def __init__(self, folder: Path | str = FOLDER, threads: int | None = None, file: str = "speech-int8.onnx"):
        import onnxruntime as ort

        front = np.load(Path(folder) / "front.npz")
        self.window = front["window"].astype(np.float32)
        self.mel = front["mel"].astype(np.float32)
        self.vocab = [str(c) for c in front["vocab"]]
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = threads or max(2, min(8, (os.cpu_count() or 4) // 2))
        opt.log_severity_level = 3
        self.net = ort.InferenceSession(str(Path(folder) / file), opt, providers=["CPUExecutionProvider"])

    def features(self, pcm: np.ndarray) -> np.ndarray:
        n = (len(pcm) - WIN) // HOP + 1
        frames = np.lib.stride_tricks.sliding_window_view(pcm, WIN)[::HOP][:n]
        power = np.abs(np.fft.rfft(frames * self.window, axis=1)).astype(np.float32) ** 2
        return np.log(np.clip(power @ self.mel, 1e-9, 1e9)).T[None].astype(np.float32)

    def letters(self, pcm: np.ndarray) -> np.ndarray:
        """Звук → для каждого кадра логарифмы вероятностей букв. pcm: float32, 16 кГц, моно, значения от -1 до 1."""
        pcm = np.asarray(pcm, dtype=np.float32)[: MAX_SECONDS * RATE]
        if len(pcm) < RATE // 5:
            return np.zeros((0, len(self.vocab) + 1), np.float32)
        x = self.features(pcm)
        prob, length = self.net.run(None, {"features": x, "feature_lengths": np.array([x.shape[2]], dtype=np.int64)})
        return prob[0, : int(length[0])]

    def text(self, pcm: np.ndarray, book: Book = SITE) -> str:
        return decode(self.letters(pcm), self.vocab, book)
