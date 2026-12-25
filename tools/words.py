"""Сумма прописью: «Семнадцать миллионов восемьсот пятьдесят шесть тысяч тенге 00 тиын»."""

ONES = (
    "ноль один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать тринадцать "
    "четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать".split()
)
TENS = "- - двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто".split()
HUND = "- сто двести триста четыреста пятьсот шестьсот семьсот восемьсот девятьсот".split()


def _three(n: int, fem: bool) -> list[str]:
    out = []
    if n >= 100:
        out.append(HUND[n // 100])
    n %= 100
    if n >= 20:
        out.append(TENS[n // 10])
        n %= 10
    if n:
        out.append({1: "одна", 2: "две"}.get(n, ONES[n]) if fem else ONES[n])
    return out


def _form(n: int, one: str, few: str, many: str) -> str:
    a, b = n % 100, n % 10
    return many if 10 < a < 20 or b == 0 or b > 4 else one if b == 1 else few


def spell(n: int) -> str:
    if n == 0:
        return "ноль"
    out: list[str] = []
    for size, one, few, many, fem in (
        (10**9, "миллиард", "миллиарда", "миллиардов", False),
        (10**6, "миллион", "миллиона", "миллионов", False),
        (1000, "тысяча", "тысячи", "тысяч", True),
        (1, "", "", "", False),
    ):
        k, n = divmod(n, size)
        if k:
            out += _three(k, fem) + ([_form(k, one, few, many)] if one else [])
    return " ".join(out)


def tenge(v: float) -> str:
    whole, cents = divmod(round(v * 100), 100)
    t = spell(int(whole))
    return f"{t[0].upper()}{t[1:]} тенге {int(cents):02d} тиын"
