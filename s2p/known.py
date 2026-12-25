"""Справочники показа: договоры, реквизиты, объекты."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .checks import Contract, Known
from .site import DATA, load_sites


def make_bin(i: int) -> str:
    """БИН с верной контрольной цифрой и годом регистрации 2027: у живой компании такого быть не может."""
    for tail in range(1000):
        d = [int(c) for c in f"270{1 + i % 9}40{i:03d}{tail:02d}"[:11]]
        k = sum(x * (n + 1) for n, x in enumerate(d)) % 11
        if k == 10:
            k = sum(x * w for x, w in zip(d, (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2))) % 11
        if k < 10:
            return "".join(map(str, d)) + str(k)
    raise ValueError(i)


def make_iban(i: int, salt: int = 0) -> str:
    """Счёт с верным контрольным числом и кодом банка 000, которого нет."""
    body = f"000KZT{(i * 7919 + 104729 * (salt + 1)) % 10**10:010d}"
    n = int("".join(str(int(c, 36)) for c in body + "KZ00"))
    return f"KZ{98 - n % 97:02d}{body}"


def load_contracts(path: Path = DATA / "contracts.json") -> dict[str, Contract]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    names = list(dict.fromkeys(c["supplier"] for c in spec["contracts"]))
    out = {}
    for c in spec["contracts"]:
        i = names.index(c["supplier"]) + 1
        out[c["no"]] = Contract(
            c["no"],
            c["supplier"],
            make_bin(i),
            make_iban(i),
            c["object"],
            date.fromisoformat(c["from"]),
            date.fromisoformat(c["to"]),
            c["advance"],
            c["prices"],
        )
    return out


def load_known() -> Known:
    sites = load_sites()
    return Known(load_contracts(), sites, [], 16, next(iter(sites.values())).today)
