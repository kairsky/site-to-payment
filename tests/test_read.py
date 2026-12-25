import json
from pathlib import Path

import httpx
import pytest

from s2p.read_docs import Reader, doubts, settle, text_of, type_of
from s2p.schema import Doc, Line

F = Path(__file__).resolve().parent.parent / "data" / "day" / "files"


def make(**k):
    base = dict(
        type="waybill",
        number="1",
        date="2026-09-24",
        supplier="ТОО «А»",
        bin="270140000007",
        lines=[Line(name="Клей", unit="мешок", qty=180, price=2950, sum=531000)],
        vat=73241.38,
        total=531000,
    )
    return Doc(**{**base, **k})


@pytest.mark.skipif(not F.exists(), reason="документы дня не созданы")
def test_table_cell_in_two_lines_stays_whole():
    t = text_of(next(F.glob("*акт-17.pdf")))
    row = next(x for x in t.split("\n") if x.startswith("1 |"))
    assert "Кладка стен из газоблока, с материалом" in row and "Блок Б, этажи 1–3" in row and "372" in row
    assert type_of(t) == "act" and type_of(text_of(next(F.glob("*счет-33.pdf")))) == "invoice"


@pytest.mark.skipif(not F.exists(), reason="документы дня не созданы")
def test_title_tells_the_type_of_every_file():
    """Строка реквизитов «Счёт KZ…» стоит выше заголовка и не должна сделать из акта счёт."""
    truth = json.loads((F.parent / "truth.json").read_text(encoding="utf-8"))
    seen = {t["file"]: (type_of(x), t["doc"]["type"]) for t in truth if (x := text_of(F / t["file"]))}
    assert len(seen) >= 15 and {k: v for k, v in seen.items() if v[0] != v[1]} == {}


def test_two_readings():
    ok = make()
    assert doubts(ok) == [] and settle(make(total=1), ok) is ok
    a, b = make(), make()
    a.lines = [Line(name="Клей", unit="мешок", qty=100, price=2950, sum=531000)]
    b.lines = [Line(name="Клей", unit="мешок", qty=190, price=2950, sum=531000)]
    assert settle(a, b).unsure == ["количество и сумма"]
    same = settle(a, a.model_copy(deep=True))
    assert same.unsure == []  # ошибка в самом документе, её найдёт сверка


def test_total_with_vat_added_twice_is_doubtful():
    assert "итог" in doubts(make(total=round(531000 + 73241.38, 2)))


def _reader(answers):
    """Читатель, которому вместо модели отвечает список готовых ответов."""
    r = Reader("http://model/v1")
    r.pause = 0
    r.http = httpx.Client(base_url="http://model/v1/", transport=httpx.MockTransport(lambda q: answers.pop(0)))
    return r


def _said(d: Doc) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": d.model_dump_json()}}]})


def test_model_server_error_is_retried():
    bad = httpx.Response(500, text="busy")
    assert (
        _reader([bad, httpx.Response(200, json={"choices": [{"message": {"content": "{"}}]}), _said(make())])
        .ask("x")
        .total
        == 531000
    )
    with pytest.raises(httpx.HTTPStatusError):
        _reader([bad, bad, bad]).ask("x")


def test_wrong_request_is_not_repeated():
    left = [httpx.Response(400, text="no such model"), _said(make())]
    with pytest.raises(httpx.HTTPStatusError):
        _reader(left).ask("x")
    assert len(left) == 1
