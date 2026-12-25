import pytest

from s2p.checks import check, place
from s2p.hear import hear
from s2p.known import load_known, make_bin, make_iban
from s2p.schema import Doc, Line, bin_ok, iban_ok, to_number


def doc(known, no, lines, type="act", number="1", date="2026-09-24", **more):
    c = known.contracts[no]
    ls = [Line(name=n, place=p, unit=u, qty=q, price=r, sum=round(q * r, 2)) for n, p, u, q, r in lines]
    total = round(sum(x.sum for x in ls), 2)
    d = Doc(
        type=type,
        number=number,
        date=date,
        supplier=c.supplier,
        bin=c.bin,
        iban=None if type == "waybill" else c.iban,
        contract=no,
        lines=ls,
        vat=round(total * 16 / 116, 2),
        total=total,
    )
    d = d.model_copy(update=more)
    known.docs.append(d)
    return d


def codes(v):
    return [f.code for f in v.findings]


WALL = "Кладка стен из газоблока, с материалом"


@pytest.fixture
def known():
    return load_known()


def test_act_for_three_floors_when_two_are_built(known):
    known.sites["school"].apply(hear("блок б второй этаж кладку закончили сорок восемь кубов"))
    v = check(doc(known, "14-С", [(WALL, "Блок Б, этажи 1–3", "м³", 372, 48000)]), known)
    assert (v.status, v.hold, v.pay, codes(v)) == ("part", 5_952_000, 11_904_000, ["volume"])


def test_words_on_site_change_the_money(known):
    known.sites["school"].apply(hear("блок б второй этаж кладка тридцать кубов"))
    v = check(doc(known, "14-С", [(WALL, "Блок Б, этажи 1–3", "м³", 372, 48000)]), known)
    assert v.hold == (372 - 230) * 48000


def test_honest_act_is_paid(known):
    v = check(doc(known, "14-С", [(WALL, "Блок А, этажи 1–2", "м³", 248, 48000)]), known)
    assert (v.status, v.hold, v.pay) == ("pay", 0, 248 * 48000)


def test_same_floor_twice_in_two_acts(known):
    doc(known, "14-С", [(WALL, "Блок А, этажи 1–3", "м³", 372, 48000)], number="1")
    v = check(doc(known, "14-С", [(WALL, "Блок А, 2 этаж", "м³", 124, 48000)], number="2"), known)
    assert codes(v) == ["volume"] and v.pay == 0


def test_billed_more_than_delivered(known):
    b = "Бетон М350 (В25), с доставкой"
    for i in range(7):
        doc(known, "07-П", [(b, None, "м³", 12, 36500)], "waybill", number=f"н{i}")
    v = check(doc(known, "07-П", [(b, None, "м³", 96, 36500)], "invoice"), known)
    assert (codes(v), v.hold) == (["delivered"], 12 * 36500)


def test_duplicate_iban_price_advance(known):
    a = doc(known, "09-П", [("Газоблок D600, 600×300×200", None, "м³", 60, 34800)], "invoice", number="87")
    b = doc(known, "09-П", [("Газоблок D600, 600×300×200", None, "м³", 60, 34800)], "invoice", number="87")
    assert check(a, known).status == "pay" and codes(check(b, known)) == ["duplicate"] and check(b, known).pay == 0
    v = check(
        doc(known, "03-П", [("Арматура А500С, 12 мм", None, "т", 18, 345000)], "invoice", iban=make_iban(3, 5)), known
    )
    assert (codes(v), v.status, v.pay) == (["iban"], "stop", 0)
    v = check(doc(known, "25-С", [("Штукатурка стен", "Блок А, 1 этаж", "м²", 1240, 4900)]), known)
    assert (codes(v), v.hold) == (["price"], 1240 * 700)
    v = check(doc(known, "21-С", [("Устройство кровли с утеплением", "Блок А", "м²", 972, 21500)]), known)
    assert (codes(v), v.hold) == (["advance"], round(972 * 21500 * 0.3, 2))


def test_arithmetic(known):
    d = doc(known, "18-С", [("Окно 2100×1800 с монтажом", None, "шт", 18, 168000)], "invoice")
    d.lines[0].sum = d.total = 3_204_000
    d.vat = round(d.total * 16 / 116, 2)
    v = check(d, known)
    assert (codes(v), v.hold) == (["math"], 180_000)
    d.vat = 1
    assert "vat" in codes(check(d, known)) and check(d, known).status == "ask"


def test_unread_digit_goes_to_a_person(known):
    v = check(
        doc(
            known, "07-П", [("Бетон М350 (В25), с доставкой", None, "м³", 12, 36500)], "waybill", unsure=["количество"]
        ),
        known,
    )
    assert (v.status, v.findings[0].severity) == ("ask", "ask")


def test_unknown_contract_and_wrong_bin(known):
    d = doc(known, "14-С", [(WALL, "Блок А, 1 этаж", "м³", 10, 48000)], bin="270140000019", contract="99-Х")
    assert {"contract", "bin"} <= set(codes(check(d, known)))


@pytest.mark.parametrize(
    "text, want",
    [
        ("Блок Б, этажи 1–3", ("Б", [1, 2, 3])),
        ("Блок А, 2 этаж", ("А", [2])),
        ("Блок В, 1-2 этажи", ("В", [1, 2])),
        ("Спортзал", ("спортзал", [])),
        ("блок Б, 1 и 2 этаж", ("Б", [1, 2])),
    ],
)
def test_place(text, want):
    assert place(Line(name="Кладка стен", place=text, unit="м³", qty=1, price=1, sum=1))[:2] == want


@pytest.mark.parametrize(
    "text, want",
    [
        ("17 856 000,00 ₸", 17856000),
        ("1.234.567,8", 1234567.8),
        ("4,900.50", 4900.5),
        ("372", 372),
        ("12,5", 12.5),
        (None, None),
        ("−5", -5),
    ],
)
def test_number(text, want):
    assert to_number(text) == want


def test_ids():
    assert all(bin_ok(make_bin(i)) for i in range(1, 60)) and all(
        iban_ok(make_iban(i, s)) for i in range(1, 30) for s in range(5)
    )
    assert bin_ok("270140000007") and not bin_ok("270140000008")


def test_vat_on_top_is_not_an_error(known):
    c = known.contracts["09-П"]
    net = round(34800 / 1.16, 2)
    ls = [Line(name="Газоблок D600, 600×300×200", unit="м³", qty=60, price=net, sum=round(60 * net, 2))]
    s = ls[0].sum
    d = Doc(
        type="invoice",
        number="5",
        date="2026-09-24",
        supplier=c.supplier,
        bin=c.bin,
        iban=c.iban,
        contract=c.no,
        lines=ls,
        vat=round(s * 0.16, 2),
        total=round(s * 1.16, 2),
    )
    assert check(d, known).status == "pay"
    d.lines[0].price = 32000
    d.lines[0].sum = 60 * 32000
    d.vat, d.total = round(60 * 32000 * 0.16, 2), round(60 * 32000 * 1.16, 2)
    v = check(d, known)
    assert codes(v) == ["price"] and v.hold == round((32000 * 1.16 - 34800) * 60, 2)


def test_zero_to_pay_is_not_an_amount(known):
    c = known.contracts["03-П"]
    d = Doc(
        type="invoice",
        number="1",
        date="2026-09-24",
        supplier=c.supplier,
        bin=c.bin,
        iban=make_iban(3, 5),
        contract=c.no,
        lines=[Line(name="Арматура А500С, 12 мм", unit="т", qty=18, price=345000, sum=6210000)],
        total=6210000,
        to_pay=0,
        advance=0,
    )
    v = check(d, known)
    assert d.to_pay is None and (v.status, v.hold) == ("stop", 6_210_000)


def test_contract_number_with_a_typo(known):
    d = doc(known, "09-П", [("Газоблок D600, 600×300×200", None, "м³", 6, 34800)], "invoice")
    d.contract = "09-II"
    assert check(d, known).status == "pay"
    d.contract = "77/2025"
    assert "contract" in codes(check(d, known))
