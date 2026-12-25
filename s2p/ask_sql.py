"""Вопрос к живой базе: модель пишет запрос, база выполняет его под ролью, которой разрешено только чтение.

Здесь, в отличие от ask.py, числа берутся не из учебного дня, а из того, что реально лежит в PostgreSQL.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date

import httpx
import psycopg
from psycopg.rows import dict_row

TABLES = """
payments(doc_id, number, date, supplier, bin, iban, contract_no, object, due, pay, hold, status, decision, why)
  Деньги. Одна строка на акт или счёт, накладных здесь нет. due: сколько просят. pay: сколько платим. hold: сколько остановили, то есть сколько переплатили бы без проверки, бывает и при status 'part'.
  status: 'pay' платить, 'part' платить часть, 'stop' не платить, 'ask' ждёт решения человека. object: название словами, ищи object ilike '%школа%' или object ilike '%бизнес%'.
findings(doc_id, n, code, severity, title, doc_says, truth_says, source, amount)
  Ошибки в документах. amount: сколько тенге остановлено из-за этой ошибки. doc_says: что в документе. truth_says: как на самом деле.
  code: 'volume' объём больше, чем на площадке, 'delivered' привезли меньше, 'duplicate' прислали повторно, 'iban' чужой расчётный счёт, 'price' цена выше договора, 'advance' не вычли аванс, 'math' арифметика, 'unsure' не прочиталось.
docs(id, type, number, date, supplier, bin, iban, contract_no, object_id, vat, total, advance, to_pay)
  Все документы. type: 'act' акт, 'invoice' счёт, 'waybill' накладная. Спросили про счета, акты или накладные: отбирай по type.
doc_lines(doc_id, n, name, place, unit, qty, price, sum)
  Строки документов: что, где, сколько, почём.
progress(object_id, block, floor, kind, unit, plan, done, left_qty)
  Готовность работ, строка на каждый этаж. plan: по проекту, done: сделано, left_qty: осталось. Процент готовности: sum(done) / sum(plan).
late(object_id, block, floor, kind, ends, left_qty, unit)
  Незаконченные работы и срок по графику. Отстаём там, где ends < current_date.
stops(object_id, who, hours, why, at)
  Простои: кто или что стояло, сколько часов, почему.
needs(object_id, item, qty, unit, due, status)
  Заявки с площадки: что заказали, что нужно привезти. due это текст: 'завтра', 'сегодня'.
reports(id, object_id, said_at, who, text)
  Отчёты прорабов.
contracts(no, supplier, bin, iban, object_id, starts, ends, advance)
  Договоры и их сроки. no: номер договора, в других таблицах этот столбец называется contract_no.
prices(contract_no, kind, name, unit, price)
  Цены по договорам.
objects(id, name, due)
  Объекты. due: срок сдачи.
"""

RULES = """
object_id, objects.id: 'school' школа, 'tower' бизнес-центр. Эти коды есть только в столбцах object_id и objects.id.
block: 'А', 'Б', 'В', 'спортзал', 'башня'. Буквы кириллицей. Башня и бизнес-центр это одно и то же. Этажи у каждого блока свои: вместе с floor показывай block.
progress.kind, late.kind: 'masonry' кладка, 'slab' перекрытие, 'columns' колонны, 'plaster' штукатурка, 'screed' стяжка, 'roof' кровля, 'windows' окна, 'facade' фасад.
1. Бери как можно меньше таблиц. Всё про «должны, просят, платим, остановили» есть в одной payments.
2. Отбирай только по тому, что назвали в вопросе. Лишних условий не добавляй.
3. «Сколько» это одна строка с sum или count, без списка.
4. Номер документа это number, текст: number = '17'. Столбцы id и doc_id только для соединения таблиц.
5. Слова сравнивай через ilike: who ilike '%кран%'. Поставщика и товар пиши так, как в списках ниже.
6. Спросили «кто», «кому», «у кого»: покажи supplier.
7. Даты считай от current_date.
8. Столбцам дай короткие русские имена в двойных кавычках. Не больше 50 строк.
"""

EXAMPLES = [
    (
        "Сколько колонн осталось сделать на башне?",
        "Осталось: left_qty в progress, башня, колонны, одна сумма.",
        "select sum(left_qty) as \"Осталось\", unit as \"Единица\" from progress where block = 'башня' and kind = 'columns' group by unit",
    ),
    (
        "Кто ошибся в арифметике и на сколько?",
        "Ошибка 'math' в findings, поставщик в docs, спросили кто и сколько.",
        'select d.supplier as "Поставщик", d.number as "Документ", f.amount as "Сумма ошибки" from findings f join docs d on d.id = f.doc_id where f.code = \'math\'',
    ),
    (
        "Самая большая накладная",
        "Накладная: docs с type 'waybill', самая большая это order by total и limit 1.",
        'select number as "Накладная", supplier as "Поставщик", total as "Сумма" from docs where type = \'waybill\' order by total desc limit 1',
    ),
    (
        "Сколько просит каждый поставщик?",
        "Просит: due в payments, по поставщикам.",
        'select supplier as "Поставщик", sum(due) as "Просит" from payments group by supplier order by sum(due) desc',
    ),
]
SYSTEM = f"Ты пишешь один запрос PostgreSQL по вопросу директора стройки. Только select.\n\nТаблицы:{TABLES}\nПравила:{RULES}"


def write_sql(question: str, names: str = "", wrong: tuple[str, str] | None = None) -> str:
    """names: как в базе пишутся поставщики и товары. wrong: прошлый запрос и что на него ответила база."""
    url, model = os.environ.get("LLM_URL", "http://127.0.0.1:11434/v1"), os.environ.get("LLM_MODEL", "qwen3.5:9b")
    say = lambda plan, sql: json.dumps({"plan": plan, "sql": sql}, ensure_ascii=False)
    talk = [{"role": "system", "content": f"{SYSTEM}{names}\nСегодня {date.today().isoformat()}."}]
    for q, plan, sql in EXAMPLES:
        talk += [{"role": "user", "content": q}, {"role": "assistant", "content": say(plan, sql)}]
    talk.append({"role": "user", "content": question})
    if wrong:
        talk += [
            {"role": "assistant", "content": say("", wrong[0])},
            {"role": "user", "content": f"База ответила: {wrong[1]}. Напиши другой запрос, проще. Вопрос: {question}"},
        ]
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": 3000,
        "reasoning_effort": "low",  # пусть подумает: 2 секунды вместо одной, а ошибок вдвое меньше
        "messages": talk,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "sql",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {"plan": {"type": "string"}, "sql": {"type": "string"}},
                    "required": ["plan", "sql"],  # сначала одной фразой что искать, потом запрос: так ошибок меньше
                    "additionalProperties": False,
                },
            },
        },
    }
    r = httpx.post(
        url.rstrip("/") + "/chat/completions",
        json=body,
        timeout=60,
        headers={"Authorization": f"Bearer {os.environ.get('LLM_KEY', 'local')}"},
    )
    r.raise_for_status()
    return safe(json.loads(r.json()["choices"][0]["message"]["content"])["sql"])


def safe(sql: str) -> str:
    """Один select и ничего больше. Вторая защита, первая стоит в базе: роль reader ничего не меняет."""
    s = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip().rstrip("};").strip()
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


def names(db: psycopg.Connection) -> str:
    """Как в базе пишутся поставщики и товары. Человек скажет «Фасада Севера», а искать надо «Фасад Север 6»."""
    who = db.execute("select distinct supplier from contracts order by 1 limit 60").fetchall()
    what = db.execute("select distinct name from prices order by 1 limit 60").fetchall()
    return "\n".join(
        [
            "",
            "Поставщики:",
            *(r["supplier"] for r in who),
            "",
            "Товары и работы в prices.name:",
            *(r["name"] for r in what),
        ]
    )


def ask_database(question: str, dsn: str) -> dict:
    """Вопрос → запрос → строки. База не приняла запрос: одна попытка исправить."""
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        known, wrong = names(db), None
        for _ in range(2):
            sql = write_sql(question, known, wrong)
            try:
                return {"sql": sql, "rows": db.execute(sql).fetchmany(50)}
            except psycopg.Error as e:
                wrong = (sql, str(e).split("\n")[0])
    return {"sql": sql, "error": wrong[1], "rows": []}
