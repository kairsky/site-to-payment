"""Нужен PostgreSQL: docker run -d -p 127.0.0.1:5440:5432 -e POSTGRES_USER=s2p -e POSTGRES_PASSWORD=s2p -e POSTGRES_DB=s2p postgres:17-alpine"""

import io
import json
import os
from datetime import date
from pathlib import Path

import psycopg
import pytest
from openpyxl import load_workbook

from s2p.export import bank_1c, letter, register
from s2p.known import make_iban
from s2p.schema import Doc
from s2p.store import DSN, fresh

TRUTH = Path(__file__).resolve().parent.parent / "data" / "day" / "truth.json"
BUYER = {"name": "ТОО «Ваша компания»", "bin": "270140000007", "iban": make_iban(99)}


@pytest.fixture(scope="module")
def store():
    try:
        with psycopg.connect(DSN, autocommit=True, connect_timeout=2) as c:
            c.execute("drop database if exists s2p_test")
            c.execute("create database s2p_test")
    except psycopg.OperationalError:
        pytest.skip("нет PostgreSQL")
    s = fresh(DSN.rsplit("/", 1)[0] + "/s2p_test")
    s.add_report(
        "school",
        "блок б второй этаж кладку закончили сорок восемь кубов работали двенадцать человек кран стоял "
        "два часа из за ветра завтра нужно двадцать поддонов газоблока",
        "прораб",
        date(2026, 9, 24),
    )
    for t in json.loads(TRUTH.read_text(encoding="utf-8")):
        d = Doc(**t["doc"])
        if t["bad"] == "unsure":
            d.unsure = ["количество"]
        s.add_doc(d, t["file"])
    yield s
    s.db.close()


def test_report_is_stored_with_its_source(store):
    r = store.db.execute(
        "select sum(qty) q, max(report_id) r from done where object_id = 'school' and block = 'Б' and kind = 'masonry'"
    ).fetchone()
    assert (float(r["q"]), r["r"]) == (248.0, 1)
    assert store.db.execute("select who, hours, why from stops").fetchall() == [
        {"who": "Кран", "hours": 2, "why": "ветер"}
    ]
    assert store.db.execute("select item, qty::int q, unit, due from needs").fetchall() == [
        {"item": "Газоблок", "q": 20, "unit": "поддон", "due": "завтра"}
    ]


def test_day_in_the_database(store):
    r = store.db.execute("select count(*) n, sum(due) due, sum(hold) hold from payments").fetchone()
    assert (r["n"], float(r["due"])) == (20, 122_685_200)
    got = {x["code"] for x in store.db.execute("select code from findings").fetchall()}
    assert got == {"volume", "delivered", "duplicate", "iban", "price", "advance", "math", "unsure"}
    assert float(r["hold"]) == 22_144_600


def test_register_has_formulas_and_all_rows(store):
    ws = load_workbook(io.BytesIO(register(store.payments(), date(2026, 9, 24)))).active
    assert ws.max_row == 3 + 20 + 1 and ws.cell(24, 8).value == "=SUM(H4:H23)"
    assert sum(ws.cell(r, 10).value for r in range(4, 24)) == 22_144_600


def test_bank_file(store):
    t = bank_1c(store.payments(), BUYER, date(2026, 9, 24))
    assert t.startswith("1CClientBankExchange\r\n") and t.endswith("КонецФайла\r\n")
    sums = [float(x.split("=")[1]) for x in t.split("\r\n") if x.startswith("Сумма=")]
    assert sum(sums) == 122_685_200 - 22_144_600 and t.count("СекцияДокумент") == t.count("КонецДокумента") == len(sums)


def test_letter(store):
    i, d = next((i, d) for i, d in store.docs() if d.type == "act" and d.number == "17")
    t = letter(d, store.verdict(i))
    assert "372 м³" in t and "248 м³" in t and "5 952 000 ₸" in t and "11 904 000 ₸" in t


def test_same_file_is_taken_once(store):
    d = store.docs()[0][1]
    a, _ = store.add_doc(d, "a.pdf", "ab" * 32)
    b, _ = store.add_doc(d, "a.pdf", "ab" * 32)
    assert a == b
    store.db.execute("delete from docs where id = %s", (a,))


def test_new_report_changes_old_verdicts(store):
    i = next(i for i, d in store.docs() if d.type == "act" and d.number == "17")
    assert float(store.verdict(i).hold) == 5_952_000
    store.add_report("school", "блок б третий этаж кладка сто кубов сделали")
    store.recheck_all()
    assert store.verdict(i).hold == 24 * 48000


def test_question_role_only_reads(store):
    dsn = DSN.replace("s2p:s2p@", "reader:reader@").rsplit("/", 1)[0] + "/s2p_test"
    with psycopg.connect(dsn, autocommit=True) as c:
        assert c.execute("select count(*) from payments").fetchone()[0] == 20
        for bad in (
            "delete from docs",
            "update contracts set iban = 'KZ'",
            "create table x (a int)",
            "set default_transaction_read_only = off; delete from docs",
        ):
            with pytest.raises(psycopg.Error):
                c.execute(bad)


def test_human_can_refuse_what_the_program_allowed(store):
    """Решает человек: отказ убирает документ и из платёжек, и из суммы к оплате в реестре."""
    i, d = next((i, d) for i, d in store.docs() if d.type == "act" and d.number == "17")
    before = bank_1c(store.payments(), BUYER, date(2026, 9, 24)).count("СекцияДокумент")
    store.decide(i, "reject", "Бухгалтер")
    try:
        assert bank_1c(store.payments(), BUYER, date(2026, 9, 24)).count("СекцияДокумент") == before - 1
        ws = load_workbook(io.BytesIO(register(store.payments(), date(2026, 9, 24)))).active
        row = next(r for r in range(4, 24) if ws.cell(r, 1).value == "17")
        assert (ws.cell(row, 9).value, ws.cell(row, 10).value, ws.cell(row, 11).value) == (0, 17_856_000, "Отклонён")
    finally:
        store.db.execute(
            "update verdicts set decision = null, decided_by = null, decided_at = null where doc_id = %s", (i,)
        )
