"""То, что прочитала модель, в файл для показа: data/day/docs.json. Правду туда не подставляем."""

import json
from pathlib import Path

D = Path("data/day")
read = {r["id"]: r for r in json.loads((D / "read.json").read_text(encoding="utf-8"))}
truth = json.loads((D / "truth.json").read_text(encoding="utf-8"))
(D / "docs.json").write_text(
    json.dumps(
        [{"id": t["id"], "file": t["file"], "sec": read[t["id"]]["sec"], "doc": read[t["id"]]["doc"]} for t in truth],
        ensure_ascii=False,
        indent=1,
    ),
    encoding="utf-8",
)
