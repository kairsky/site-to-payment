"""Вопрос, которого правила не знают: модель пишет запрос к базе, выполняет его роль, которой разрешено только чтение."""

from __future__ import annotations

import json
import os
import re

import httpx

TABLES = """objects(id, name, due). plan(object_id, block, floor, kind, unit, qty). progress(object_id, block, floor, kind, unit, plan, done, left_qty). late(object_id, block, floor, kind, ends, left_qty, unit).
reports(id, object_id, said_at, who, text). stops(object_id, report_id, who, hours, why, at). needs(object_id, item, qty, unit, due, status). contracts(no, supplier, bin, iban, object_id, starts, ends, advance). prices(contract_no, kind, name, unit, price).
docs(id, type, number, date, supplier, bin, iban, contract_no, object_id, vat, total, advance, to_pay). doc_lines(doc_id, n, name, place, unit, qty, price, sum). payments(doc_id, number, date, supplier, bin, iban, contract_no, object, due, pay, hold, status, decision, why). findings(doc_id, n, code, severity, title, doc_says, truth_says, source, amount).
object_id: 'school' школа, 'tower' бизнес-центр. block: 'А', 'Б', 'В', 'спортзал', 'башня' (кириллица). kind: masonry кладка, slab перекрытие, columns колонны, plaster штукатурка, screed стяжка, roof кровля, windows окна, facade фасад.
docs.type: 'act' акт, 'invoice' счёт, 'waybill' накладная. payments.status: 'pay' платить, 'part' платить частично, 'stop' остановлен, 'ask' нужен человек. findings.code: volume объём больше чем на площадке, delivered привезли меньше, duplicate повтор, iban другой счёт, price цена выше, advance аванс не зачтён, math арифметика, unsure не прочиталось.
payments: одна строка на документ, накладных там нет. due: сколько просят, pay: к оплате, hold: остановлено."""


def write_sql(question: str, http: httpx.Client | None = None, wrong: str = "") -> str:
    url, model = os.environ.get("LLM_URL", "http://127.0.0.1:11434/v1"), os.environ.get("LLM_MODEL", "qwen3.5:9b")
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": 500,
        "reasoning_effort": "none",
        "messages": [
            {
                "role": "system",
                "content": f"Ты пишешь один запрос PostgreSQL по вопросу директора стройки. Таблицы и представления:\n{TABLES}\nТолько select. Названия поставщиков ищи через ilike. Возвращай столбцы, которые отвечают на вопрос, с понятными русскими именами в кавычках. Не больше 50 строк.",
            },
            {
                "role": "user",
                "content": question + (f"\nПрошлый запрос не выполнился: {wrong}. Исправь." if wrong else ""),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "sql",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {"sql": {"type": "string"}},
                    "required": ["sql"],
                    "additionalProperties": False,
                },
            },
        },
    }
    r = (http or httpx).post(
        url.rstrip("/") + "/chat/completions",
        json=body,
        timeout=60,
        headers={"Authorization": f"Bearer {os.environ.get('LLM_KEY', 'local')}"},
    )
    r.raise_for_status()
    return safe(json.loads(r.json()["choices"][0]["message"]["content"])["sql"])


def safe(sql: str) -> str:
    """Один select и ничего больше. Вторая защита, первая стоит в базе: роль reader ничего не меняет."""
    s = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip().rstrip(";").strip()
    if (
        ";" in s
        or not re.match(r"(select|with)\b", s, re.I)
        or re.search(
            r"\b(insert|update|delete|drop|alter|create|grant|truncate|copy|set|call|do|pg_\w+)\b",
            re.sub(r"'[^']*'|\"[^\"]*\"", " ", s),
            re.I,
        )
    ):
        raise ValueError("разрешён только один запрос на чтение")
    return s


def ask_database(question: str, dsn: str) -> dict:
    """Вопрос → запрос → строки. Ошибся синтаксисом: одна попытка исправить."""
    import psycopg
    from psycopg.rows import dict_row

    wrong = ""
    for _ in range(2):
        sql = write_sql(question, wrong=wrong)
        try:
            with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as c:
                return {"sql": sql, "rows": c.execute(sql).fetchmany(50)}
        except psycopg.Error as e:
            wrong = str(e).split("\n")[0]
    return {"sql": sql, "error": wrong, "rows": []}
