import json, sys, time, httpx

sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from s2p.read_docs import RULES, SCHEMA, text_of, Reader

f = next(Path("data/day/files").glob(sys.argv[1]))
t = text_of(f)
print(t[:900] if t else "фото", flush=True)
t0 = time.time()
body = {
    "model": "qwen3.5:9b",
    "temperature": 0,
    "max_tokens": 1500,
    "reasoning_effort": "none",
    "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": Reader._content(f, t)}],
    "response_format": {"type": "json_schema", "json_schema": {"name": "doc", "strict": True, "schema": SCHEMA}},
}
r = httpx.post("http://127.0.0.1:11434/v1/chat/completions", json=body, timeout=50)
j = r.json()
print(round(time.time() - t0, 1), "с", j.get("usage"), j.get("error"))
print(j["choices"][0]["message"] if "choices" in j else "")
