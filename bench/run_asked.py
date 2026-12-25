"""Вопросы голосом: python -m bench.run_asked <папка с записями №.wav> director [показать]

Каждый вопрос звучит дважды: чисто и с шумом, речь громче шума на 10 дБ. Верно, если ответ на услышанное такой же, как ответ на написанное.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

from s2p.ask import answer
from s2p.day import Day
from s2p.listen import asked, level, mend
from s2p.voice import RATE, Speech

from .run_questions import FOLDER
from .run_voice import site_noise


def main() -> None:
    folder, name, show = Path(sys.argv[1]), sys.argv[2], len(sys.argv) > 3
    items = [
        x
        for x in json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
        if (folder / f"{x['id']}.wav").exists()
    ]
    speech, day = Speech(threads=6), Day()
    day.morning()
    for kind, snr in (("чисто", None), ("шум", 10)):

        def heard(x: dict) -> str:
            pcm, r = sf.read(folder / f"{x['id']}.wav", dtype="float32")
            pcm = np.interp(np.arange(0, len(pcm), r / RATE), np.arange(len(pcm)), pcm).astype(np.float32)
            if snr is not None:
                pcm = pcm + site_noise(len(pcm), np.random.default_rng(x["id"])).astype(
                    np.float32
                ) * pcm.std() / 10 ** (snr / 20)
            return mend(speech.text(level(pcm), asked()))

        with ThreadPoolExecutor(4) as ex:
            texts = list(ex.map(heard, items))
        by: dict[str, list[int]] = {}
        for x, text in zip(items, texts):
            a, b = answer(x["q"], day), answer(text, day)
            same = (a and a.text) == (b and b.text)
            for k in ("всего", x["lang"]):
                by.setdefault(k, [0, 0])
                by[k][0] += same
                by[k][1] += 1
            if show and not same:
                print(
                    f"{x['id']} {kind}\n   сказано:  {x['q']}\n   услышано: {text}\n   надо: {a and a.text}\n   ответ: {b and b.text}"
                )
        print(kind, {k: f"{v[0]} из {v[1]}" for k, v in by.items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
