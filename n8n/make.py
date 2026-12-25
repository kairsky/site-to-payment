"""Собирает процесс n8n: python n8n/make.py → n8n/documents.json. Так схему видно в git построчно."""

import json
from pathlib import Path

API = "http://app:8777/api"
nodes, links = [], {}


def node(name, kind, version, at, params, **more):
    nodes.append(
        {
            "parameters": params,
            "id": f"s2p-{len(nodes) + 1:02d}",
            "name": name,
            "type": f"n8n-nodes-base.{kind}",
            "typeVersion": version,
            "position": at,
            **more,
        }
    )


def link(a, b, out=0):
    outs = links.setdefault(a, {"main": []})["main"]
    while len(outs) <= out:
        outs.append([])
    outs[out].append({"node": b, "type": "main", "index": 0})


def note(text, at, w, h, color):
    nodes.append(
        {
            "parameters": {"content": text, "width": w, "height": h, "color": color},
            "id": f"s2p-note-{len(nodes)}",
            "name": f"Заметка {len(nodes)}",
            "type": "n8n-nodes-base.stickyNote",
            "typeVersion": 1,
            "position": at,
        }
    )


CSS = (
    ":root{--font-family:'Segoe "
    "UI',sans-serif;--color-background:#f4f2ed;--color-submit-btn-bg:#16181b;--color-header:#16181b}"
)
note("## Документ пришёл\nФайл читает модель, сверяет программа, спорное решает человек", [-80, -140], 1920, 560, 7)
note("## Каждый день в 18:00\nРеестр и платёжки ложатся в папку бухгалтерии", [-80, 480], 1000, 420, 4)

node(
    "Форма: загрузить файл",
    "formTrigger",
    2.5,
    [0, 60],
    {
        "path": "document",
        "formTitle": "Документ от подрядчика",
        "formDescription": "Акт, счёт или накладная: PDF, фото с телефона или Excel",
        "formFields": {
            "values": [
                {
                    "fieldLabel": "Документ",
                    "fieldName": "file",
                    "fieldType": "file",
                    "multipleFiles": False,
                    "acceptFileTypes": ".pdf,.jpg,.jpeg,.png,.xlsx",
                    "requiredField": True,
                }
            ]
        },
        "responseMode": "lastNode",
        "options": {"appendAttribution": False, "buttonLabel": "Проверить", "customCss": CSS},
    },
    webhookId="document",
)
node(
    "Почта: новое письмо",
    "emailReadImap",
    2,
    [0, 250],
    {"format": "resolved", "options": {"customEmailConfig": '["UNSEEN"]'}},
    disabled=True,
)
node(
    "Прочитать и сверить",
    "httpRequest",
    4.2,
    [260, 60],
    {
        "method": "POST",
        "url": f"{API}/docs",
        "sendBody": True,
        "contentType": "multipart-form-data",
        "bodyParameters": {
            "parameters": [{"parameterType": "formBinaryData", "name": "file", "inputDataFieldName": "file"}]
        },
        "options": {"timeout": 180000},
    },
)
node(
    "Всё сошлось?",
    "if",
    2.2,
    [500, 60],
    {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "combinator": "and",
            "conditions": [
                {
                    "id": "ok",
                    "leftValue": "={{ $json.verdict.status }}",
                    "rightValue": "pay",
                    "operator": {"type": "string", "operation": "equals"},
                }
            ],
        },
        "options": {},
    },
)
node(
    "В реестр на оплату",
    "form",
    2.3,
    [760, -30],
    {
        "operation": "completion",
        "respondWith": "text",
        "completionTitle": "Всё сошлось, документ в реестре",
        "completionMessage": "={{ $json.doc.supplier }}, № {{ $json.doc.number }}: к оплате {{ "
        "$json.verdict.pay.toLocaleString('ru-RU') }} ₸",
        "options": {"customCss": CSS},
    },
    webhookId="s2p-ok",
)
node(
    "Письмо поставщику",
    "httpRequest",
    4.2,
    [760, 170],
    {
        "url": "=" + API + "/docs/{{ $json.id }}/letter",
        "options": {"response": {"response": {"responseFormat": "text", "outputPropertyName": "letter"}}},
    },
)
node(
    "Решает бухгалтер",
    "form",
    2.3,
    [1000, 170],
    {
        "operation": "page",
        "defineForm": "fields",
        "formFields": {
            "values": [
                {
                    "fieldType": "html",
                    "elementName": "letter",
                    "html": "=<div>{{ $json.letter.replaceAll('\\n', '<br>') }}</div><br>",
                },
                {
                    "fieldLabel": "Что делаем?",
                    "fieldType": "radio",
                    "requiredField": True,
                    "fieldOptions": {
                        "values": [{"option": "Оплатить подтверждённое"}, {"option": "Не платить до ответа"}]
                    },
                },
            ]
        },
        "options": {"formTitle": "Есть расхождения", "buttonLabel": "Решить", "customCss": CSS},
    },
    webhookId="s2p-decide",
)
node(
    "Записать решение",
    "httpRequest",
    4.2,
    [1220, 170],
    {
        "method": "POST",
        "url": "=" + API + "/docs/{{ $('Прочитать и сверить').item.json.id }}/decision",
        "sendBody": True,
        "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ decision: $json['Что делаем?'].startsWith('Оплатить') ? 'approve' : "
        "'reject', who: 'Бухгалтер' }) }}",
        "options": {},
    },
)
node(
    "Письмо по почте",
    "emailSend",
    2.1,
    [1440, 170],
    {
        "subject": "=По документу № {{ $('Прочитать и сверить').item.json.doc.number }}",
        "emailFormat": "text",
        "text": "={{ $('Письмо поставщику').item.json.letter }}",
        "options": {"appendAttribution": False},
    },
    disabled=True,
    webhookId="s2p-mail",
)
node(
    "Готово",
    "form",
    2.3,
    [1660, 170],
    {
        "operation": "completion",
        "respondWith": "text",
        "completionTitle": "Решение записано",
        "completionMessage": "Оно уже в реестре на оплату",
        "options": {"customCss": CSS},
    },
    webhookId="s2p-done",
)

node(
    "Каждый день в 18:00",
    "scheduleTrigger",
    1.2,
    [0, 640],
    {"rule": {"interval": [{"field": "cronExpression", "expression": "0 18 * * 1-6"}]}},
)
FILE = {"response": {"response": {"responseFormat": "file"}}}
node("Реестр Excel", "httpRequest", 4.2, [260, 580], {"url": f"{API}/export/register.xlsx", "options": FILE})
node(
    "Реестр в папку",
    "readWriteFile",
    1,
    [520, 580],
    {
        "operation": "write",
        "fileName": "=/files/Реестр на оплату {{ $now.toFormat('yyyy-MM-dd') }}.xlsx",
        "dataPropertyName": "data",
        "options": {},
    },
)
node("Платёжки для 1С", "httpRequest", 4.2, [260, 740], {"url": f"{API}/export/bank.txt", "options": FILE})
node(
    "Платёжки в папку",
    "readWriteFile",
    1,
    [520, 740],
    {"operation": "write", "fileName": "/files/1c_to_kl.txt", "dataPropertyName": "data", "options": {}},
)

for a, b, out in [
    ("Форма: загрузить файл", "Прочитать и сверить", 0),
    ("Почта: новое письмо", "Прочитать и сверить", 0),
    ("Прочитать и сверить", "Всё сошлось?", 0),
    ("Всё сошлось?", "В реестр на оплату", 0),
    ("Всё сошлось?", "Письмо поставщику", 1),
    ("Письмо поставщику", "Решает бухгалтер", 0),
    ("Решает бухгалтер", "Записать решение", 0),
    ("Записать решение", "Письмо по почте", 0),
    ("Письмо по почте", "Готово", 0),
    ("Каждый день в 18:00", "Реестр Excel", 0),
    ("Каждый день в 18:00", "Платёжки для 1С", 0),
    ("Реестр Excel", "Реестр в папку", 0),
    ("Платёжки для 1С", "Платёжки в папку", 0),
]:
    link(a, b, out)
flow = {
    "id": "s2pDocuments0001",
    "name": "Документы: от подрядчика до 1С",
    "active": False,
    "nodes": nodes,
    "connections": links,
    "settings": {"executionOrder": "v1", "timezone": "Asia/Almaty"},
    "pinData": {},
    "meta": {},
    "tags": [],
}
Path(__file__).with_name("documents.json").write_text(
    json.dumps([flow], ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
)
print("n8n/documents.json:", sum(n["type"].endswith("stickyNote") is False for n in nodes), "шагов")
