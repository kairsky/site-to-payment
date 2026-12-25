"""Запуск показа на любом ноутбуке с Windows: сервер на этом же компьютере и окно браузера во весь экран.

Интернет не нужен. Сервер слышит только этот компьютер. Закрыли окно показа: через несколько секунд сервер выключается сам.
"""

from __future__ import annotations

import ctypes
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE = Path(tempfile.gettempdir()) / "odin-den-stroyki"
BROWSERS = [r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"]


def say(text: str) -> None:
    print(text, flush=True)


def find_browser() -> str | None:
    """Сначала Chrome, потом Edge: он есть в каждой Windows. Другой браузер можно задать в SHOW_BROWSER."""
    if os.environ.get("SHOW_BROWSER"):
        return os.environ["SHOW_BROWSER"]
    for name in BROWSERS:
        for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            p = Path(os.environ.get(root, "")) / name
            if os.environ.get(root) and p.exists():
                return str(p)
    return None


def healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
            return "voice" in json.load(r)
    except Exception:
        return False


def free_port(first: int = 8777) -> int:
    for port in range(first, first + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)):
                return port
    raise SystemExit("Нет свободного порта")


def profile(ports: range) -> Path:
    """Отдельный профиль браузера: без закладок и личных вкладок. Микрофон для этой страницы разрешён заранее."""
    f = PROFILE / "Default" / "Preferences"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        allow = {f"http://127.0.0.1:{p},*": {"setting": 1} for p in ports}
        f.write_text(
            json.dumps(
                {
                    "profile": {"content_settings": {"exceptions": {"media_stream_mic": allow}}},
                    "translate": {"enabled": False},
                    "browser": {"has_seen_welcome_page": True},
                }
            ),
            encoding="utf-8",
        )
    return PROFILE


def show(url: str, more: list[str]) -> subprocess.Popen | None:
    exe = find_browser()
    if not exe:
        os.startfile(url)
        return None
    return subprocess.Popen(
        [
            exe,
            f"--app={url}",
            "--start-fullscreen",
            f"--user-data-dir={profile(range(8777, 8797))}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-features=Translate",
            "--autoplay-policy=no-user-gesture-required",
            "--hide-crash-restore-bubble",
            *more,
        ]
    )


def fold() -> None:
    """Сворачиваем чёрное окно запуска, не отбирая внимание у показа."""
    if hasattr(ctypes, "windll"):
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 7)


def wait_closed(state: dict, first: float = 60, gap: float = 5) -> None:
    """Ждём, пока закроют страницу показа. За самим браузером следить нельзя: Edge может перезапустить себя и продолжить."""
    came, last = False, time.time()
    while time.time() - last < (gap if came else first):
        if state["here"]:
            if not came:
                fold()
            came, last = True, time.time()
        time.sleep(0.25)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    more = [a for a in sys.argv[1:] if a.startswith("--")]
    if hasattr(ctypes, "windll"):
        ctypes.windll.kernel32.SetConsoleTitleW("Один день стройки школы")
    say("Один день стройки школы\n\nЗапускаю, это до 20 секунд...")
    os.environ.setdefault("WEB_DIR", str(HERE / "web" / "dist"))
    os.environ.pop("DATABASE_URL", None)  # показу база не нужна
    port = free_port()
    import uvicorn

    server = uvicorn.Server(uvicorn.Config("s2p.api:app", host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(240):
        if healthy(port) or not t.is_alive():
            break
        time.sleep(0.25)
    if not healthy(port):  # сервер не поднялся: показываем запасной файл, голос в нём записан
        say("Сервер не запустился. Открываю запасной показ, голос в нём записан.")
        w = show((HERE.parent / "Запасной показ.html").as_uri(), more)
        if w:
            w.wait()
        return
    say(
        f"Готово. Адрес: http://127.0.0.1:{port}\n\nЭто окно не закрывайте, пока идёт показ.\nЧтобы закончить, закройте показ: Alt+F4."
    )
    show(f"http://127.0.0.1:{port}/", more)
    from s2p.api import STATE

    wait_closed(STATE)
    server.should_exit = True
    t.join()


if __name__ == "__main__":
    main()
