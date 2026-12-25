"""Собирает папку с показом, которую можно скопировать на любой ноутбук с Windows: python -m tools.pack <папка> <распакованный python embed> [папка с PDF]

Внутри свой Python, библиотеки, модели речи и смысла, собранный показ и копия кода. Устанавливать ничего не надо.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBS = ROOT / ".venv" / "Lib" / "site-packages"
# только то, что нужно показу: без базы, чтения PDF и Excel
NEED = [
    "fastapi",
    "starlette",
    "uvicorn",
    "pydantic",
    "pydantic_core",
    "annotated_types",
    "annotated_doc",
    "typing_extensions.py",
    "typing_inspection",
    "anyio",
    "idna",
    "sniffio",
    "click",
    "colorama",
    "h11",
    "websockets",
    "python_multipart",
    "multipart",
    "numpy",
    "numpy.libs",
    "onnxruntime",
    "tokenizers",
    "opentelemetry",
    "importlib_metadata",
    "zipp",
    "httptools",
]
SKIP = shutil.ignore_patterns(
    "__pycache__",
    "*.pyi",
    "tests",
    "test",
    "*.pdb",
    "*.lib",
    "*.h",
    "include",
    "f2py",
    "transformers",
    "quantization",
    "tools",
    "datasets",
    "backend",
)
# чего нет в копии кода: паролей, скачанных библиотек, моделей (они лежат рядом, в app/models) и следов работы
NOT_CODE = shutil.ignore_patterns(
    ".env", ".git", ".venv", ".pytest_cache", "__pycache__", "node_modules", "models", "out", "tmp", "personal", "*.log"
)
RUNTIME = [
    "msvcp140.dll",
    "msvcp140_1.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "concrt140.dll",
]  # на чистой Windows их может не быть


def put(src: Path, dst: Path, ignore=None) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def main(out: Path, embed: Path, papers: Path | None = None) -> None:
    put(embed, out / "python")
    (out / "python" / "python314._pth").write_text("python314.zip\n.\n..\\lib\n..\\app\n", encoding="ascii")
    for name in RUNTIME:
        src = Path(r"C:\Windows\System32") / name
        if src.exists() and not (out / "python" / name).exists():
            shutil.copy2(src, out / "python" / name)
    for name in NEED:
        if (LIBS / name).exists():
            put(LIBS / name, out / "lib" / name, SKIP)
    for info in LIBS.glob("*.dist-info"):  # некоторые библиотеки спрашивают свою версию
        if any(info.name.lower().replace("-", "_").startswith(n.split(".")[0].lower() + "_") for n in NEED):
            put(info, out / "lib" / info.name)
    app = out / "app"
    put(ROOT / "s2p", app / "s2p", SKIP)
    put(ROOT / "web" / "dist" / "show.html", app / "web" / "dist" / "show.html")
    for f in (
        "object.json",
        "contracts.json",
        "reports.json",
        "topics.npz",
        "day/docs.json",
        *(q.name for q in (ROOT / "data").glob("questions*.txt")),
    ):
        put(ROOT / "data" / f, app / "data" / f)
    for f in ("speech/front.npz", "speech/speech-int8.onnx", "meaning/meaning-int8.onnx", "meaning/tokenizer.json"):
        put(ROOT / "models" / f, app / "models" / f)
    put(ROOT / "pack" / "start.py", app / "start.py")
    put(ROOT / "pack" / "start.bat", out / "start.bat")
    put(ROOT / "web" / "dist" / "show.html", out / "Запасной показ.html")
    put(ROOT, out / "Код проекта", NOT_CODE)
    for f in papers.glob("*.pdf") if papers else []:
        put(f, out / f.name)
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"{out}: {size / 1048576:.0f} МБ, файлов {sum(1 for f in out.rglob('*') if f.is_file())}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*map(Path, sys.argv[1:4]))
