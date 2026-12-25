"""Живой голос через сервер: звук идёт в реальном времени, печатаем, когда пришло каждое уточнение."""

import asyncio, json, sys, time
import numpy as np, soundfile as sf, websockets

sys.stdout.reconfigure(encoding="utf-8")


def load(p):
    x, r = sf.read(p, dtype="float32")
    x = x if x.ndim == 1 else x.mean(1)
    if r != 16000:
        x = np.interp(np.arange(0, len(x), r / 16000), np.arange(len(x)), x).astype(np.float32)
    return (np.clip(x, -1, 1) * 32767).astype(np.int16)


async def run(url, path, speed=1.0, loud=True):
    pcm = load(path)
    out = []
    async with websockets.connect(url) as ws:
        t0 = time.time()

        async def push():
            for i in range(0, len(pcm), 1600):
                await ws.send(pcm[i : i + 1600].tobytes())
                await asyncio.sleep(max(0, t0 + (i + 1600) / 16000 / speed - time.time()))
            await ws.send("stop")

        p = asyncio.create_task(push())
        async for m in ws:
            m = json.loads(m)
            out.append((round(time.time() - t0, 2), m))
            if loud:
                print(f"{out[-1][0]:5.1f} с  {m['text'][-90:]}", "ИТОГ" if m.get("final") else "")
        await p
    return out, len(pcm) / 16000


if __name__ == "__main__":
    o, sec = asyncio.run(run(sys.argv[1], sys.argv[2]))
    f = o[-1][1]["report"]
    print(f"звук {sec:.1f} с, уточнений {len(o)}, итог через {o[-1][0] - sec:.2f} с после конца")
    print({k: f[k] for k in ("works", "stops", "needs", "people")})
