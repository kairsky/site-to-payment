"""Файлы документов: PDF печатает Chrome, фото накладной делаем из страницы, акт в Excel пишем сами."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from PIL import Image, ImageFilter

from s2p.schema import Doc

ROOT = Path(__file__).resolve().parent.parent


def print_all(jobs: list[dict]) -> None:
    """jobs: html, pdf и/или png. Всё печатает один запущенный браузер."""
    p = ROOT / "web" / "scripts" / "print.mjs"
    r = subprocess.run(
        ["node", str(p)], input=json.dumps(jobs), text=True, encoding="utf-8", capture_output=True, cwd=ROOT / "web"
    )
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])


def _warp(img: np.ndarray, quad: np.ndarray, w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Кладёт прямоугольный лист в четырёхугольник на столе: обычная перспектива."""
    H, W = img.shape[:2]
    src = np.array([[0, 0], [W, 0], [W, H], [0, H]], float)
    a = []
    for (x, y), (u, v) in zip(quad, src):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    k = np.append(np.linalg.solve(np.array(a), src.reshape(-1)), 1).reshape(3, 3)
    yy, xx = np.mgrid[0:h, 0:w]
    z = k[2, 0] * xx + k[2, 1] * yy + 1
    u, v = (k[0, 0] * xx + k[0, 1] * yy + k[0, 2]) / z, (k[1, 0] * xx + k[1, 1] * yy + k[1, 2]) / z
    ok = (u >= 0) & (u < W - 1) & (v >= 0) & (v < H - 1)
    u, v = np.where(ok, u, 0), np.where(ok, v, 0)
    x0, y0 = u.astype(int), v.astype(int)
    fx, fy = (u - x0)[..., None], (v - y0)[..., None]
    out = (
        img[y0, x0] * (1 - fx) * (1 - fy)
        + img[y0, x0 + 1] * fx * (1 - fy)
        + img[y0 + 1, x0] * (1 - fx) * fy
        + img[y0 + 1, x0 + 1] * fx * fy
    )
    return out, ok


def photo(
    png: Path, out: Path, seed: int, spot: tuple[float, float, float, float] | None = None, w: int = 1500
) -> None:
    """Снимок бумаги на столе телефоном: наклон, тень, сгиб, шум, сжатие. spot: блик, который прячет цифры."""
    r = np.random.default_rng(seed)
    page = np.asarray(Image.open(png).convert("RGB"), float)
    H, W = page.shape[:2]
    # сгибы и неровный свет на самой бумаге
    yy, xx = np.mgrid[0:H, 0:W]
    light = 1 - 0.05 * np.abs(np.sin(yy / H * 3.1 * r.uniform(0.7, 1.4) + r.uniform(0, 3)))
    for y in (H * r.uniform(0.32, 0.36), H * r.uniform(0.64, 0.68)):
        light = light - 0.10 * np.exp(-(((yy - y) / 2.2) ** 2)) + 0.05 * np.exp(-(((yy - y - 7) / 5) ** 2))
    page = page * light[..., None] * np.array([1.0, 0.985, 0.95])
    if spot:
        sx, sy, rx, ry = spot
        g = np.exp(-((((xx / W - sx) / rx) ** 2 + ((yy / H - sy) / ry) ** 2) ** 1.6))
        page = page * (1 - g[..., None]) + 255 * g[..., None]
    h = int(w * 1.33)
    m = w * 0.055
    j = lambda s: r.uniform(-s, s)
    quad = np.array(
        [
            [m + j(26), m * 1.1 + j(26)],
            [w - m + j(26), m * 1.1 + j(30)],
            [w - m * 0.7 + j(22), h - m * 0.9 + j(24)],
            [m * 0.7 + j(22), h - m * 0.9 + j(24)],
        ]
    )
    warped, ok = _warp(page, quad, w, h)
    yy, xx = np.mgrid[0:h, 0:w]
    tone = np.array([[118, 92, 66], [92, 98, 104], [140, 128, 112], [70, 78, 74]][seed % 4], float)
    grain = np.sin(xx * 0.004 + np.sin(yy * 0.03) * 0.8 + r.uniform(0, 6)) * 9 + np.sin(yy * 0.21 + xx * 0.002) * 4
    desk = tone + grain[..., None]
    mask = Image.fromarray((ok * 255).astype(np.uint8))
    shadow = np.asarray(mask.filter(ImageFilter.GaussianBlur(22)), float)[..., None] / 255
    soft = np.asarray(mask.filter(ImageFilter.GaussianBlur(1.1)), float)[..., None] / 255
    img = desk * (1 - 0.5 * shadow) * (1 - soft) + warped * soft
    ang = r.uniform(0, 6.28)
    ramp = ((xx / w - 0.5) * np.cos(ang) + (yy / h - 0.5) * np.sin(ang)) * r.uniform(0.18, 0.42)
    img = img * (0.90 + ramp)[..., None] + r.normal(0, 4.2, img.shape)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r.uniform(0.35, 0.9))).save(
        out, quality=int(r.uniform(66, 82))
    )


def excel(d: Doc, ctx: dict, out: Path) -> None:
    """Акт таблицей: шапка сверху, строки, итоги формулами, как присылают подрядчики."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Акт"
    thin = Border(*[Side(style="thin")] * 4)
    ws["A1"] = f"АКТ № {d.number} выполненных работ"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "Дата"
    ws["B2"] = ".".join(reversed(d.date.split("-")))
    for r, (k, v) in enumerate(
        [
            ("Подрядчик", f"{d.supplier}, БИН {d.bin}"),
            ("ИИК", d.iban),
            ("Заказчик", ctx["buyer"]),
            ("Договор", f"№ {d.contract}"),
            ("Объект", d.object),
        ],
        3,
    ):
        ws.cell(r, 1, k)
        ws.cell(r, 2, v)
    head = ["№", "Наименование работ", "Блок, этаж", "Ед. изм.", "Количество", "Цена с НДС, тенге", "Сумма, тенге"]
    for c, t in enumerate(head, 1):
        x = ws.cell(9, c, t)
        x.font = Font(bold=True)
        x.border = thin
        x.alignment = Alignment(wrap_text=True, horizontal="center")
    for i, ln in enumerate(d.lines):
        r = 10 + i
        for c, v in enumerate([i + 1, ln.name, ln.place, ln.unit, ln.qty, ln.price, ln.sum], 1):
            x = ws.cell(r, c, v)
            x.border = thin
            if c > 5:
                x.number_format = "# ##0.00"
    r = 10 + len(d.lines)
    for k, v in [
        ("Итого с НДС", d.total),
        (f"в том числе НДС {ctx['vat']:g} %", d.vat),
        ("Зачтён аванс", d.advance),
        ("К оплате", d.to_pay),
    ]:
        if v is not None:
            ws.cell(r, 6, k).font = Font(bold=True)
            ws.cell(r, 7, v).number_format = "# ##0.00"
            r += 1
    ws.cell(r + 1, 1, "Сдал подрядчик ____________")
    ws.cell(r + 1, 5, "Принял заказчик ____________")
    for c, w in zip("ABCDEFG", (13, 44, 20, 9, 12, 22, 18)):
        ws.column_dimensions[c].width = w
    wb.save(out)
