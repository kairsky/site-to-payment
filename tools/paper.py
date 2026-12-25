"""Бланки документов: акты, счета, накладные. Одни и те же данные в разных вёрстках, как в жизни."""

from __future__ import annotations

import random
from html import escape

from s2p.schema import Doc

from .words import spell, tenge

MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
CSS = """*{box-sizing:border-box}@page{size:A4;margin:0}body{margin:0;background:#fff;color:#111;-webkit-print-color-adjust:exact}
.a4{position:relative;width:794px;min-height:1122px;padding:54px 52px 40px 66px;font:13.5px/1.34 Arial,sans-serif;overflow:hidden}
.times{font-family:"Times New Roman",serif;font-size:15px}h1{font-size:19px;margin:0 0 4px}.c{text-align:center}.r{text-align:right}.b{font-weight:700}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #222;padding:5px 6px;vertical-align:top}th{font-weight:700;text-align:center;font-size:12.5px}.n td,.n{border:0}.no td{border:0;padding:3px 0}
.rr td:nth-child(n+5),.num{text-align:right;white-space:nowrap}.sig{position:relative;display:flex;gap:46px;margin-top:44px}.sig>div{flex:1;position:relative}.line{border-bottom:1px solid #222;height:30px;margin-bottom:3px}
.seal{position:absolute;pointer-events:none}.small{font-size:11px;color:#333}.gap{height:14px}"""


def day(iso: str, words: bool = True) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y} г." if words else f"{d}.{m}.{y}"


def n(v: float | None, d: int = 2) -> str:
    return "" if v is None else f"{v:,.{d}f}".replace(",", " ").replace(".", ",")


def q(v: float) -> str:
    return f"{v:,.3f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def seal(name: str, rnd: random.Random, x: int, y: int, size: int = 132) -> str:
    core = name.replace("ТОО", "").strip(" «»")
    a = rnd.uniform(-24, 24)
    i = rnd.randrange(10**6)
    return f"""<svg class="seal" style="left:{x}px;top:{y}px;transform:rotate({a:.0f}deg);opacity:.72" width="{size}" height="{size}" viewBox="0 0 140 140" fill="none" stroke="#2b46b8">
<circle cx="70" cy="70" r="66" stroke-width="2.6"/><circle cx="70" cy="70" r="46" stroke-width="1.4"/><path id="p{i}" d="M70 70m-52 0a52 52 0 1 1 104 0a52 52 0 1 1 -104 0" stroke="none"/>
<text font-size="10.4" font-family="Arial" fill="#2b46b8" stroke="none" letter-spacing=".6"><textPath href="#p{i}">Республика Казахстан • город Астана • ТОО • Республика Казахстан •</textPath></text>
<text x="70" y="66" font-size="11.5" font-weight="700" text-anchor="middle" font-family="Arial" fill="#2b46b8" stroke="none">{escape(" ".join(core.split()[:2]))}</text><text x="70" y="82" font-size="11.5" font-weight="700" text-anchor="middle" font-family="Arial" fill="#2b46b8" stroke="none">{escape(" ".join(core.split()[2:]))}</text></svg>"""


def sign(rnd: random.Random, x: int, y: int) -> str:
    p, cx = [f"M{8} {34 + rnd.randint(-6, 6)}"], 8
    for _ in range(rnd.randint(5, 8)):
        nx = cx + rnd.randint(8, 24)
        p.append(
            f"C{cx + rnd.randint(0, 14)} {rnd.randint(2, 20)} {nx - rnd.randint(0, 10)} {rnd.randint(36, 56)} {nx} {rnd.randint(18, 42)}"
        )
        cx = nx
    p.append(f"S{cx + 34} {rnd.randint(8, 24)} {cx + 62} {rnd.randint(20, 40)}")
    return f'<svg class="seal" style="left:{x}px;top:{y}px" width="210" height="62" fill="none" stroke="#1f3fae" stroke-width="2" stroke-linecap="round"><path d="{" ".join(p)}"/></svg>'


def _page(body: str, cls: str = "") -> str:
    return f'<!doctype html><html lang="ru"><meta charset="utf-8"><style>{CSS}</style><body><div class="a4 {cls}">{body}</div></body></html>'


def _tail(d: Doc, vat: float) -> str:
    rows = f'<tr><td class="r b">Итого:</td><td class="num b" style="width:150px">{n(d.total)}</td></tr><tr><td class="r">В том числе НДС {vat:g} %:</td><td class="num">{n(d.vat)}</td></tr>'
    if d.advance:
        rows += f'<tr><td class="r">Зачтён аванс:</td><td class="num">{n(d.advance)}</td></tr>'
    if d.to_pay is not None:
        rows += f'<tr><td class="r b">К оплате:</td><td class="num b">{n(d.to_pay)}</td></tr>'
    return f'<table class="no" style="margin-top:8px">{rows}</table>'


def act_a(d: Doc, ctx: dict, rnd: random.Random) -> str:
    rows = "".join(
        f'<tr><td class="c">{i}</td><td>{escape(x.name)}</td><td>{escape(x.place or "")}</td><td class="c">{x.unit}</td><td class="num">{q(x.qty)}</td><td class="num">{n(x.price)}</td><td class="num">{n(x.sum)}</td></tr>'
        for i, x in enumerate(d.lines, 1)
    )
    return _page(
        f"""<div class="c"><h1 class="b">АКТ № {escape(d.number)}</h1><div class="b">приёмки выполненных работ</div><div>от {day(d.date)}</div></div><div class="gap"></div>
<table class="no"><tr><td style="width:120px" class="b">Подрядчик:</td><td>{escape(d.supplier)}, БИН {d.bin}<br>ИИК {d.iban}</td></tr><tr><td class="b">Заказчик:</td><td>{escape(ctx["buyer"])}, БИН {ctx["buyer_bin"]}</td></tr>
<tr><td class="b">Договор:</td><td>№ {escape(d.contract or "")} от {day(ctx["contract_date"], False)}</td></tr><tr><td class="b">Объект:</td><td>{escape(d.object or "")}</td></tr></table><div class="gap"></div>
<table><tr><th style="width:28px">№</th><th>Наименование работ</th><th style="width:150px">Место</th><th>Ед.</th><th>Объём</th><th>Цена, ₸</th><th>Сумма, ₸</th></tr>{rows}</table>{_tail(d, ctx["vat"])}
<p>Всего на сумму: <b>{tenge(d.total)}</b></p><p>Работы выполнены в полном объёме и в срок. Заказчик претензий по объёму, качеству и срокам не имеет.</p>
<div class="sig"><div>Сдал подрядчик<div class="line"></div><span class="small">подпись, М. П.</span>{sign(rnd, 20, 6)}{seal(d.supplier, rnd, 100, -10)}</div><div>Принял заказчик<div class="line"></div><span class="small">подпись, М. П.</span></div></div>""",
        "times",
    )


def act_b(d: Doc, ctx: dict, rnd: random.Random) -> str:
    rows = "".join(
        f'<tr><td>{escape(x.name)}. {escape(x.place or "")}</td><td class="num">{q(x.qty)}</td><td class="c">{x.unit}</td><td class="num">{n(x.price, 0)}</td><td class="num">{n(x.sum)}</td></tr>'
        for x in d.lines
    )
    return _page(f"""<table class="no"><tr><td><b>{escape(d.supplier)}</b><br>БИН {d.bin}<br>Счёт {d.iban}</td><td class="r">Заказчик: {escape(ctx["buyer"])}<br>Основание: договор {escape(d.contract or "")} от {day(ctx["contract_date"], False)}</td></tr></table>
<div class="gap"></div><h1>Акт выполненных работ {escape(d.number)}</h1><div>{day(d.date, False)}, {escape(d.object or "")}</div><div class="gap"></div>
<table><tr><th>Вид работ и место</th><th>Кол-во</th><th>Ед. изм.</th><th>Расценка</th><th>Стоимость с НДС</th></tr>{rows}<tr><td colspan="4" class="r b">Всего к приёмке</td><td class="num b">{n(d.total)}</td></tr><tr><td colspan="4" class="r">НДС {ctx["vat"]:g} % в сумме</td><td class="num">{n(d.vat)}</td></tr>
{f'<tr><td colspan="4" class="r">Удержан аванс по договору</td><td class="num">{n(d.advance)}</td></tr>' if d.advance else ""}{f'<tr><td colspan="4" class="r b">Сумма к перечислению</td><td class="num b">{n(d.to_pay)}</td></tr>' if d.to_pay is not None else ""}</table>
<div class="sig" style="margin-top:70px"><div>Подрядчик<div class="line"></div>{sign(rnd, 30, 4)}{seal(d.supplier, rnd, 130, -30)}</div><div>Заказчик<div class="line"></div></div></div>""")


def invoice_a(d: Doc, ctx: dict, rnd: random.Random) -> str:
    rows = "".join(
        f'<tr><td class="c">{i}</td><td>{escape(x.name)}</td><td class="num">{q(x.qty)}</td><td class="c">{x.unit}</td><td class="num">{n(x.price)}</td><td class="num">{n(x.sum)}</td></tr>'
        for i, x in enumerate(d.lines, 1)
    )
    return _page(f"""<div class="small c">Внимание! Оплата данного счета означает согласие с условиями поставки товара. Уведомление об оплате обязательно.</div><div class="gap"></div><b>Образец платежного поручения</b>
<table><tr><td style="width:52%"><b>Бенефициар:</b><br>{escape(d.supplier)}<br>БИН: {d.bin}</td><td class="c"><b>ИИК</b><br>{d.iban}</td><td class="c"><b>Кбе</b><br>17</td></tr><tr><td>Банк бенефициара:<br>АО «Банк {rnd.randint(1, 9)}»</td><td class="c"><b>БИК</b><br>XXXXKZKX</td><td class="c"><b>Код назначения платежа</b><br>710</td></tr></table>
<div class="gap"></div><h1 style="border-bottom:3px solid #111;padding-bottom:8px">Счет на оплату № {escape(d.number)} от {day(d.date)}</h1><div class="gap"></div>
<table class="no"><tr><td style="width:96px">Поставщик:</td><td class="b">БИН / ИИН {d.bin}, {escape(d.supplier)}, Республика Казахстан, г. Астана</td></tr><tr><td>Покупатель:</td><td class="b">БИН / ИИН {ctx["buyer_bin"]}, {escape(ctx["buyer"])}, Республика Казахстан, г. Астана</td></tr><tr><td>Договор:</td><td class="b">Договор № {escape(d.contract or "")} от {day(ctx["contract_date"], False)}</td></tr></table><div class="gap"></div>
<table class="rr"><tr><th>№</th><th>Наименование</th><th>Кол-во</th><th>Ед.</th><th>Цена</th><th>Сумма</th></tr>{rows}</table>{_tail(d, ctx["vat"])}
<p>Всего наименований {len(d.lines)}, на сумму {n(d.total)} KZT<br><b>Всего к оплате: {tenge(d.due)}</b></p><div style="border-top:3px solid #111"></div>
<div class="sig" style="margin-top:26px"><div><b>Исполнитель</b><div class="line"></div>{sign(rnd, 90, -2)}{seal(d.supplier, rnd, 190, -26)}</div><div></div></div>""")


def invoice_b(d: Doc, ctx: dict, rnd: random.Random) -> str:
    rows = "".join(
        f'<tr><td style="border-width:0 0 1px">{escape(x.name)}</td><td class="num" style="border-width:0 0 1px">{q(x.qty)} {x.unit}</td><td class="num" style="border-width:0 0 1px">{n(x.price, 0)}</td><td class="num" style="border-width:0 0 1px">{n(x.sum, 0)}</td></tr>'
        for x in d.lines
    )
    return _page(f"""<div style="display:flex;justify-content:space-between"><div><div style="font-size:25px" class="b">Счёт {escape(d.number)}</div>{day(d.date)}</div><div class="r">{escape(d.supplier)}<br>БИН {d.bin}</div></div><div class="gap"></div><div class="gap"></div>
<div>Плательщик: {escape(ctx["buyer"])}, БИН {ctx["buyer_bin"]}</div><div>Основание: договор № {escape(d.contract or "")}</div><div>Реквизиты для оплаты: {d.iban}</div><div class="gap"></div><div class="gap"></div>
<table><tr style="background:#eee"><th style="border:0;text-align:left">Товар</th><th style="border:0" class="r">Количество</th><th style="border:0" class="r">Цена с НДС, ₸</th><th style="border:0" class="r">Сумма, ₸</th></tr>{rows}</table>
<div class="r" style="margin-top:16px;font-size:19px"><b>Итого {n(d.total, 0)} ₸</b></div><div class="r">в том числе НДС {ctx["vat"]:g} %: {n(d.vat)} ₸</div><p>{tenge(d.total)}</p>
<div class="sig"><div>Директор<div class="line"></div>{sign(rnd, 50, 2)}{seal(d.supplier, rnd, 150, -20)}</div><div></div></div>""")


def waybill_a(d: Doc, ctx: dict, rnd: random.Random) -> str:
    rows = "".join(
        f'<tr><td class="c">{i}</td><td>{escape(x.name)}</td><td></td><td class="c">{x.unit}</td><td class="num">{q(x.qty)}</td><td class="num">{q(x.qty)}</td><td class="num">{n(x.price)}</td><td class="num">{n(x.sum)}</td><td class="num">{n(round(x.sum * ctx["vat"] / (100 + ctx["vat"]), 2))}</td></tr>'
        for i, x in enumerate(d.lines, 1)
    )
    total = sum(x.qty for x in d.lines)
    return _page(f"""<table class="no"><tr><td>Организация (ИП): <b>{escape(d.supplier)}</b></td><td class="r">БИН {d.bin}</td></tr></table><div class="gap"></div>
<table style="width:330px;margin-left:auto"><tr><th>Номер документа</th><th>Дата составления</th></tr><tr><td class="c b">{escape(d.number)}</td><td class="c b">{day(d.date, False)}</td></tr></table>
<h1 class="c" style="margin:16px 0">НАКЛАДНАЯ НА ОТПУСК ЗАПАСОВ НА СТОРОНУ</h1>
<table><tr><th>Организация-отправитель</th><th>Организация-получатель</th><th>Основание</th><th>Транспорт</th></tr><tr><td>{escape(d.supplier)}</td><td>{escape(ctx["buyer"])}, {escape(d.object or "")}</td><td>Договор № {escape(d.contract or "")}</td><td>{ctx["truck"]}</td></tr></table><div class="gap"></div>
<table style="font-size:12px"><tr><th rowspan="2">№</th><th rowspan="2">Наименование, характеристика</th><th rowspan="2">Номенкл. номер</th><th rowspan="2">Ед. изм.</th><th colspan="2">Количество</th><th rowspan="2">Цена за единицу, в тенге</th><th rowspan="2">Сумма с НДС, в тенге</th><th rowspan="2">Сумма НДС, в тенге</th></tr><tr><th>подлежит отпуску</th><th>отпущено</th></tr>{rows}
<tr><td colspan="4" class="r b">Итого</td><td class="num b">{q(total)}</td><td class="num b">{q(total)}</td><td class="c">х</td><td class="num b">{n(d.total)}</td><td class="num b">{n(d.vat)}</td></tr></table>
<p>Всего отпущено количество запасов (прописью): <b>{spell(int(total)) if total == int(total) else q(total)}</b> на сумму: <b>{tenge(d.total)}</b></p>
<div class="sig"><div>Отпуск разрешил<div class="line"></div>{sign(rnd, 40, 4)}</div><div>Главный бухгалтер<div class="line"></div></div></div><div class="sig" style="margin-top:22px"><div>Отпустил<div class="line"></div>{sign(rnd, 60, 4)}{seal(d.supplier, rnd, ctx.get("seal_x", 180), ctx.get("seal_y", -40))}</div><div>Запасы получил<div class="line"></div>{sign(rnd, 40, 4)}</div></div>""")


def waybill_b(d: Doc, ctx: dict, rnd: random.Random) -> str:
    x = d.lines[0]
    cell = lambda k, v: f'<tr><td style="width:44%">{k}</td><td class="b">{v}</td></tr>'
    more = "".join(
        cell("Материал", escape(y.name))
        + cell("Количество", f"{q(y.qty)} {y.unit}")
        + cell("Цена, ₸", n(y.price))
        + cell("Сумма, ₸", n(y.sum))
        for y in d.lines[1:]
    )
    return _page(f"""<div class="b" style="font-size:18px">{escape(d.supplier)}</div><div>БИН {d.bin}</div><div class="gap"></div><h1 style="font-size:24px">Товарная накладная № {escape(d.number)}</h1><div>от {day(d.date)}</div><div class="gap"></div>
<table style="font-size:15px">{cell("Грузополучатель", escape(ctx["buyer"]))}{cell("Договор", "№ " + escape(d.contract or ""))}{cell("Адрес доставки", escape(d.object or ""))}{cell("Машина", ctx["truck"])}{cell("Выезд / прибытие", ctx["trip"])}{cell("Материал", escape(x.name))}{cell("Количество", f"{q(x.qty)} {x.unit}")}{cell("Цена за единицу, ₸", n(x.price))}{cell("Сумма, ₸", n(x.sum))}{more}{cell("Всего с НДС, ₸", n(d.total))}{cell(f"НДС {ctx['vat']:g} %, ₸", n(d.vat))}</table>
<div class="sig" style="margin-top:56px"><div>Водитель<div class="line"></div>{sign(rnd, 40, 4)}</div><div>Принял на объекте<div class="line"></div>{sign(rnd, 60, 4)}{seal(d.supplier, rnd, 150, -46)}</div></div>""")


def net_c(d: Doc, ctx: dict, rnd: random.Random) -> str:
    """Бланк, где цены без НДС, а налог прибавлен снизу. Годится для счёта и для акта."""
    act = d.type == "act"
    head = "Акт приема-передачи работ" if act else "СЧЁТ"
    s = round(sum(x.sum for x in d.lines), 2)
    rows = "".join(
        f'<tr><td class="c">{x.unit}</td><td class="num">{q(x.qty)}</td><td>{escape(x.name)}{"<br><i>" + escape(x.place) + "</i>" if x.place else ""}</td><td class="num">{n(x.price)}</td><td class="num">{n(x.sum)}</td></tr>'
        for x in d.lines
    )
    adv = f'<tr><td class="r">Минус аванс</td><td class="num">{n(d.advance)}</td></tr>' if d.advance else ""
    pay = (
        f'<tr><td class="r b">К перечислению</td><td class="num b">{n(d.to_pay)}</td></tr>'
        if d.to_pay is not None
        else ""
    )
    return _page(f"""<div style="background:#1d3557;color:#fff;margin:-54px -52px 26px -66px;padding:26px 52px 22px 66px;display:flex;justify-content:space-between"><div style="font-size:23px" class="b">{head} № {escape(d.number)}</div><div class="r">{day(d.date, False)}<br>договор {escape(d.contract or "")}</div></div>
<div style="display:flex;gap:30px"><div style="flex:1"><span class="small">{"Исполнитель" if act else "Продавец"}</span><br><b>{escape(d.supplier)}</b><br>БИН {d.bin}<br>IBAN {d.iban}</div><div style="flex:1"><span class="small">{"Заказчик" if act else "Покупатель"}</span><br><b>{escape(ctx["buyer"])}</b><br>БИН {ctx["buyer_bin"]}<br>{escape(d.object or "")}</div></div><div class="gap"></div><div class="gap"></div>
<table><tr><th>Ед.</th><th>Кол.</th><th>{"Работа" if act else "Наименование"}</th><th>Цена без НДС</th><th>Сумма без НДС</th></tr>{rows}</table>
<table class="no" style="margin-top:12px"><tr><td class="r">Сумма без НДС</td><td class="num" style="width:160px">{n(s)}</td></tr><tr><td class="r">НДС {ctx["vat"]:g} %</td><td class="num">{n(d.vat)}</td></tr><tr><td class="r b">Всего с НДС</td><td class="num b">{n(d.total)}</td></tr>{adv}{pay}</table>
<div class="sig" style="margin-top:60px"><div>{"Работы сдал" if act else "Руководитель"}<div class="line"></div>{sign(rnd, 40, 4)}{seal(d.supplier, rnd, 140, -24)}</div><div>{"Работы принял" if act else "Бухгалтер"}<div class="line"></div></div></div>""")


FORMS = {"act": [act_a, act_b, net_c], "invoice": [invoice_a, invoice_b, net_c], "waybill": [waybill_a, waybill_b]}


def html(d: Doc, ctx: dict, form: int, seed: int) -> str:
    return FORMS[d.type][form](d, ctx, random.Random(seed))
