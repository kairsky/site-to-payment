import json, sys, time, httpx, re

sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from s2p.read_docs import RULES, SCHEMA, text_of, Reader
from s2p.schema import Doc

U = "http://127.0.0.1:11500"


def call(f, mode):
    t = text_of(f)
    c = Reader._content(f, t)
    t0 = time.time()
    msgs = [
        {
            "role": "system",
            "content": RULES
            + (
                "\nОтвет: один JSON в одну строку, без пояснений и без пробелов между полями. Чего нет в "
                "документе, пиши null, unsure: []."
                if mode != "schema"
                else ""
            ),
        },
        {"role": "user", "content": c},
    ]
    body = {"model": "qwen3.5:9b", "temperature": 0, "max_tokens": 1500, "reasoning_effort": "none", "messages": msgs}
    if mode == "schema":
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "doc", "strict": True, "schema": SCHEMA},
        }
    if mode == "object":
        body["response_format"] = {"type": "json_object"}
    j = httpx.post(U + "/v1/chat/completions", json=body, timeout=40).json()
    s = j["choices"][0]["message"]["content"]
    dt = time.time() - t0
    try:
        d = Doc.model_validate(json.loads(re.search(r"\{.*\}", s, re.S)[0]))
        ok = "ок"
    except Exception as e:
        ok = repr(e)[:160]
    return dt, j["usage"]["completion_tokens"], ok, s[:200].replace("\n", " ")


for g in ("27-*.pdf", "12-*.jpg", "11-*.jpg"):
    f = next(Path("data/day/files").glob(g))
    for m in ("free", "schema", "free", "object"):
        dt, n, ok, s = call(f, m)
        print(g, f"{m:7} {dt:5.2f} с {n} ток. {n / dt:5.0f} ток/с {ok} {s if m == 'free' else ''}", flush=True)
