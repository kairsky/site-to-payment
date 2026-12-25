"""Как получены две модели в папке models. Для работы программы этот файл не нужен: он на случай, если модели надо собрать заново.

python -m tools.export_models speech <папка>             распознавание речи GigaAM-Multilingual (Сбер, лицензия MIT)
python -m tools.export_models meaning <model.onnx>       смысл фразы multilingual-e5-base (Microsoft, лицензия MIT)

Нужны ещё библиотеки: torch, transformers, onnx. Веса сжимаются с 32 бит до 8: файл меньше в четыре раза, и видеокарта не нужна.
Сжимаем в числа без знака (QUInt8): так ответы одинаковы и на старых процессорах.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parent.parent / "models"


def speech(folder: Path) -> None:
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModel

    folder.mkdir(parents=True, exist_ok=True)
    whole = AutoModel.from_pretrained("ai-sage/GigaAM-Multilingual", revision="ctc", trust_remote_code=True).eval()
    model = getattr(whole, "model", whole)
    # как модель превращает звук в картинку частот: повторяем это на numpy в s2p/voice.py
    sound = model.preprocessor.featurizer[0]
    (MODELS / "speech").mkdir(parents=True, exist_ok=True)
    np.savez(
        MODELS / "speech" / "front.npz",
        window=sound.spectrogram.window.numpy(),
        mel=sound.mel_scale.fb.numpy(),
        vocab=np.array(list(model.cfg.decoding.vocabulary)),
    )
    whole.to_onnx(str(folder))
    source = next(f for f in folder.iterdir() if f.suffix == ".onnx")
    quantize_dynamic(
        source, MODELS / "speech" / "speech-int8.onnx", weight_type=QuantType.QUInt8, op_types_to_quantize=["MatMul"]
    )


def meaning(source: Path) -> None:
    """Готовый model.onnx и tokenizer.json лежат в репозитории intfloat/multilingual-e5-base, папка onnx."""
    from onnxruntime.quantization import QuantType, quantize_dynamic

    (MODELS / "meaning").mkdir(parents=True, exist_ok=True)
    quantize_dynamic(source, MODELS / "meaning" / "meaning-int8.onnx", weight_type=QuantType.QUInt8)
    shutil.copy2(source.with_name("tokenizer.json"), MODELS / "meaning" / "tokenizer.json")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"speech": speech, "meaning": meaning}[sys.argv[1]](Path(sys.argv[2]))
