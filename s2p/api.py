"""Сервер: показ, живой голос, вопросы директора и приём документов.

uvicorn s2p.api:app            показ, всё в памяти
DATABASE_URL=... uvicorn ...   рабочая версия, всё в PostgreSQL
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import tempfile
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from pydantic import BaseModel

from .ask import answer
from .day import Day
from .follow import follow, remember
from .hear import hear
from .meaning import meaning

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parent.parent / "web" / "dist"))
STATE: dict = {"speech": None, "store": None, "here": 0}  # here: сколько страниц показа сейчас открыто


def speech():
    """Модель речи грузим один раз и только если её файлы на месте."""
    if STATE["speech"] is None:
        try:
            from .voice import FOLDER, Speech

            if not (FOLDER / "speech-int8.onnx").exists():
                raise FileNotFoundError(FOLDER)
            STATE["speech"] = Speech()
        except Exception as e:  # показ должен открыться и без голоса
            print("Голос недоступен:", e)
            STATE["speech"] = False
    return STATE["speech"] or None


@asynccontextmanager
async def life(app: FastAPI):
    if os.environ.get("DATABASE_URL"):
        from .store import fresh

        for i in range(30):
            try:
                STATE["store"] = await asyncio.to_thread(fresh, os.environ["DATABASE_URL"])
                break
            except Exception as e:
                if i == 29:
                    raise
                print("Жду базу:", str(e).split("\n")[0])
                await asyncio.sleep(1)
    await asyncio.gather(asyncio.to_thread(speech), asyncio.to_thread(meaning))
    yield


app = FastAPI(title="От слов прораба до оплаты", version="1.0", lifespan=life)


def store():
    if not STATE["store"]:
        raise HTTPException(503, "Нужна база: задайте DATABASE_URL")
    return STATE["store"]


@app.get("/api/health")
def health():
    return {"voice": bool(STATE["speech"]), "meaning": bool(meaning()), "db": bool(STATE["store"])}


@app.websocket("/api/here")
async def here(ws: WebSocket):
    """Страница держит эту связь, пока открыта. По ней pack/start.py узнаёт, что показ закрыли."""
    await ws.accept()
    STATE["here"] += 1
    try:
        while True:
            await ws.receive_text()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        STATE["here"] -= 1


# ---------- голос ----------
@app.websocket("/api/voice")
async def voice(ws: WebSocket, ask: bool = False):
    """Клиент шлёт звук 16 кГц int16. Текстом шлёт stop, чтобы закончить фразу. ask: слушаем вопрос директора."""
    await ws.accept()
    sp = speech()
    if not sp:
        await ws.send_json({"error": "Модель речи не найдена"})
        await ws.close()
        return
    from .listen import Listener

    ear, stop, wake = Listener(sp, ask), False, asyncio.Event()

    async def take():
        nonlocal stop
        try:
            while not stop:
                m = await ws.receive()
                if m["type"] == "websocket.disconnect" or m.get("text") == "stop":
                    stop = True
                elif m.get("bytes"):
                    ear.feed(m["bytes"])
                wake.set()
        except (WebSocketDisconnect, RuntimeError):
            stop = True
            wake.set()

    taker, last = asyncio.create_task(take()), None
    try:
        while True:
            await wake.wait()
            wake.clear()
            done = stop
            if not done and not ear.fresh:
                continue
            text = await asyncio.to_thread(ear.text)
            more = {}
            if done and not ask:
                text, note, doubt = await asyncio.to_thread(ear.settle, Day(docs=False).known.sites["school"])
                more = {"note": note, "doubt": doubt}  # букву блока уточнили по плану или надо спросить
            if text != last or done:
                last = text
                await ws.send_json({"text": text, "report": hear(text).as_dict(), "final": done, **more})
            if done:
                break
        await ws.close()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        taker.cancel()


class Say(BaseModel):
    text: str
    object: str = "school"
    who: str | None = None


@app.post("/api/hear")
def api_hear(s: Say):
    return hear(s.text).as_dict()


@app.post("/api/reports")
def add_report(s: Say):
    st = store()
    r, ch = st.add_report(s.object, s.text, s.who, date.today())
    st.recheck_all()
    return {"report": r.as_dict(), "changes": [c.as_dict() for c in ch]}


# ---------- вопросы ----------
class Ask(BaseModel):
    text: str
    main: str | None = None  # что сказали утром на показе: от этого зависят цифры
    before: str | None = None  # asked из прошлого ответа: «а на башне?» без него не понять


@app.post("/api/ask")
def api_ask(q: Ask):
    """Вопрос по учебному дню, который идёт на экране показа. Отвечают правила, числа считает программа."""
    d = Day()
    if q.main:
        d.say("school", q.main)
    d.morning(
        skip_main=bool(q.main) and any(w.block == "Б" and w.kind == "masonry" for w in d.said[0].report.works)
        if d.said
        else False
    )
    asked = follow(q.text, q.before, d)
    a = (r := answer(asked, d)) and r.as_dict()
    return {"asked": remember(asked, a), **(a or {"intent": None})}


class AskBase(BaseModel):
    text: str


@app.post("/api/ask/base")
def api_ask_base(q: AskBase):
    """Вопрос к живой базе. Запрос пишет модель, поэтому вместе с ответом отдаём и сам запрос: его видно и можно проверить."""
    import httpx

    from .ask_sql import ask_database

    store()
    if not (dsn := os.environ.get("READER_URL")):
        raise HTTPException(503, "Задайте READER_URL: вопросы ходят в базу только под ролью для чтения")
    try:
        return ask_database(q.text, dsn)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Модель не ответила: {type(e).__name__}") from e
    except ValueError as e:
        raise HTTPException(422, f"Запрос модели не подошёл: {e}") from e


# ---------- документы ----------
@app.post("/api/docs")
async def add_doc(file: UploadFile):
    """Файл → модель читает → программа сверяет → решение. Этот адрес вызывает n8n."""
    st, raw = store(), await file.read()
    if len(raw) > 25_000_000:
        raise HTTPException(413, "Файл больше 25 МБ")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".pdf", ".jpg", ".jpeg", ".png", ".xlsx"):
        raise HTTPException(415, "Нужен PDF, фото или Excel")

    def work():
        from .read_docs import Reader

        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / f"doc{ext}"
            p.write_bytes(raw)
            d = Reader().read(p)
        i, v = st.add_doc(d, file.filename, hashlib.sha256(raw).hexdigest())
        if d.type == "waybill":
            st.recheck_all()
        return {"id": i, "doc": d.model_dump(), "verdict": v.as_dict()}

    return await asyncio.to_thread(work)


@app.get("/api/docs")
def list_docs():
    st = store()
    return {
        "docs": [{"id": i, "doc": d.model_dump(), "verdict": st.verdict(i).as_dict()} for i, d in st.docs()],
        "payments": st.payments(),
    }


class Decision(BaseModel):
    decision: str
    who: str = "Бухгалтер"


@app.post("/api/docs/{doc_id}/decision")
def decide(doc_id: int, d: Decision):
    if d.decision not in ("approve", "reject"):
        raise HTTPException(422, "approve или reject")
    store().decide(doc_id, d.decision, d.who)
    return {"ok": True}


@app.get("/api/docs/{doc_id}/letter", response_class=PlainTextResponse)
def api_letter(doc_id: int):
    from .export import letter

    st = store()
    d = next((d for i, d in st.docs() if i == doc_id), None)
    if not d:
        raise HTTPException(404, "Нет такого документа")
    return letter(d, st.verdict(doc_id))


@app.get("/api/export/register.xlsx")
def api_register():
    from .export import register

    return Response(
        register(store().payments(), date.today()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=register.xlsx"},
    )


@app.get("/api/export/bank.txt")
def api_bank():
    from .export import bank_1c

    buyer = {
        "name": os.environ.get("BUYER_NAME", "ТОО «Ваша компания»"),
        "bin": os.environ.get("BUYER_BIN", "270140000007"),
        "iban": os.environ.get("BUYER_IBAN", "KZ00000KZT0000000000"),
    }
    return Response(
        bank_1c(store().payments(), buyer, date.today()).encode("utf-8-sig"),
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=1c_to_kl.txt"},
    )


# ---------- страницы ----------
@app.get("/", response_class=HTMLResponse)
def show():
    f = WEB / "show.html"
    if not f.exists():
        return HTMLResponse("<p>Соберите показ: cd web, npm install, npm run build</p>")
    return FileResponse(f, headers={"Cache-Control": "no-store"})
