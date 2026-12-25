import numpy as np
import pytest

from s2p.day import Day
from s2p.letter import fits, odds, put, settle

TEXT = "блок б второй этаж кладка сорок восемь кубов"


@pytest.fixture()
def site():
    return Day(docs=False).known.sites["school"]


def sound(text: str, vocab: list[str], also: dict[int, tuple[str, float]] | None = None) -> np.ndarray:
    """Кадры, в которых каждая буква звучит чётко, а на указанных местах ещё и другая с такой-то долей."""
    rows = []
    for i, c in enumerate(text):
        row = np.full(len(vocab) + 1, 1e-6)
        other, part = (also or {}).get(i, (c, 0))
        row[vocab.index(c)] = 1 - part
        row[vocab.index(other)] = max(row[vocab.index(other)], part)
        empty = np.full(len(vocab) + 1, 1e-6)
        empty[-1] = 1
        rows += [row, empty]
    return np.log(np.array(rows))


VOCAB = sorted(set(TEXT + "абвэ"))


def test_clear_letter(site):
    p = odds(sound(TEXT, VOCAB), VOCAB, TEXT)
    assert p["Б"] > 0.99 and settle(TEXT, p, site) == (TEXT, "", False)


def test_doubt_asks(site):
    """Поровну «б» и «в», по плану подходят обе: спрашиваем."""
    p = odds(sound(TEXT, VOCAB, {5: ("в", 0.45)}), VOCAB, TEXT)
    assert p["Б"] == pytest.approx(0.55, abs=0.02)
    text, why, ask = settle(TEXT, p, site)
    assert ask and "блок" not in text and "второй этаж" in text


def test_plan_helps(site):
    """Поровну «б» и «а», но кладка в блоке А давно готова: значит, Б."""
    wrong = put(TEXT, "А")
    p = odds(sound(wrong, VOCAB, {5: ("б", 0.45)}), VOCAB, wrong)
    assert p["А"] > p["Б"] and not fits(wrong, site)
    assert settle(wrong, p, site) == (TEXT, "букву блока уточнила по плану", False)


@pytest.mark.parametrize(
    "text, block, out",
    [
        ("в блогы екінші қабат", "Б", "б блогы екінші қабат"),
        ("на блоке бэ залили", "В", "на блоке вэ залили"),
        ("на блоке бэ залили", "А", "на блоке а залили"),
    ],
)
def test_put(text, block, out):
    assert put(text, block) == out


@pytest.mark.parametrize("text", ["кран стоял два часа", "блок а и блок б готовы"])
def test_no_single_letter(text):
    """Буквы нет или их несколько: ничего не трогаем."""
    assert odds(np.zeros((3, 40)), list("абвгдежзийклмнопрстуфхцчшщъыьэюя "), text) == {}
