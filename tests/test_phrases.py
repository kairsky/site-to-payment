"""178 размеченных фраз прораба, русских и казахских: 78 по шаблонам и 100, написанных отдельно от программы."""

import json
from pathlib import Path

import pytest

from bench.run_voice import facts

CASES = json.loads((Path(__file__).parent / "data" / "phrases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[str(i) for i in range(len(CASES))])
def test_phrase(case):
    assert sorted(facts(case["text"]), key=str) == sorted(case["truth"], key=str)
