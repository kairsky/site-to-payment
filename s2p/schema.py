"""Документ, прочитанный моделью: одна форма для акта, счёта и накладной."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


def to_number(v) -> float | None:
    """«17 856 000,00 ₸» → 17856000.0. Модель иногда возвращает число строкой, как в документе."""
    if v is None or isinstance(v, (int, float)):
        return v
    t = re.sub(r"[^\d,.\-−]", "", str(v)).replace("−", "-")
    if not re.search(r"\d", t):
        return None
    if "," in t and "." in t:  # последняя из двух отделяет копейки
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif t.count(",") == 1:
        t = t.replace(",", ".")
    elif t.count(",") > 1 or t.count(".") > 1:
        t = t.replace(",", "").replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


LOOK = str.maketrans("ABCEHKMOPTXaceopxy", "АВСЕНКМОРТХасеорху")


def one_script(v):
    """Модель путает одинаковые на вид буквы: «TOO» латиницей вместо «ТОО». Слово с кириллицей рядом делаем кириллицей."""
    if not v or not re.search(r"[А-Яа-яЁё]", str(v)):
        return v
    v = re.sub(r"\b[ABCEHKMOPTXaceopxyА-Яа-яЁё]+\b", lambda m: m[0].translate(LOOK), str(v))
    return re.sub(r"\b[ABCEHKMOPTX](?=\d)", lambda m: m[0].translate(LOOK), v)  # «M350 (B25)»


FIELDS = {
    "количество": r"кол|объ[её]м|qty",
    "цена": r"цен|price|расцен",
    "сумма": r"сумм|стоим|sum",
    "итог": r"итог|всего|total|к оплат",
    "НДС": r"ндс|vat",
    "БИН": r"бин|bin",
    "счёт поставщика": r"сч[её]т|иик|iban",
    "номер": r"номер|number",
    "дата": r"дат|date",
    "договор": r"догов|contract",
}


class Line(BaseModel):
    name: str = Field(description="Наименование работы или товара, как в документе")
    place: str | None = Field(None, description="Место работ, если указано: блок и этажи")
    unit: str = Field(description="Единица измерения")
    qty: float = Field(description="Количество")
    price: float = Field(description="Цена за единицу")
    sum: float = Field(description="Сумма строки")

    _n = field_validator("qty", "price", "sum", mode="before")(to_number)

    @field_validator("name", mode="after")
    @classmethod
    def _title(cls, v):
        return re.sub(r"\s+", " ", one_script(v)).strip()

    @field_validator("place", mode="after")
    @classmethod
    def _place(cls, v):
        return v if v and re.search(r"блок\s|этаж|зал|кровл|фундамент|башн", v, re.I) else None


class Doc(BaseModel):
    type: Literal["act", "invoice", "waybill"] = Field(
        description="act: акт выполненных работ, invoice: счёт на оплату, waybill: накладная"
    )
    number: str = Field(description="Номер документа без знака №")
    date: str = Field(description="Дата документа, ГГГГ-ММ-ДД")
    supplier: str = Field(description="Поставщик, исполнитель или отправитель: форма и название")
    bin: str = Field(description="БИН поставщика, 12 цифр")
    iban: str | None = Field(None, description="Счёт поставщика (ИИК), начинается с KZ")
    contract: str | None = Field(None, description="Номер договора без знака №")
    object: str | None = Field(None, description="Объект строительства")
    lines: list[Line]
    vat: float | None = Field(None, description="Сумма НДС")
    total: float = Field(description="Итого по документу, с НДС")
    advance: float | None = Field(None, description="Зачтённый аванс, если есть")
    to_pay: float | None = Field(None, description="К оплате, если указано отдельно")
    unsure: list[str] = Field(default_factory=list, description="Что не удалось прочесть уверенно")

    _n = field_validator("vat", "total", "advance", "to_pay", mode="before")(to_number)

    @field_validator("bin", "iban", mode="before")
    @classmethod
    def _tight(cls, v):
        return re.sub(r"\s", "", str(v)) if v else v

    @field_validator("number", "contract", mode="before")
    @classmethod
    def _bare(cls, v):
        v = re.sub(r"^\s*(договор\w*)?\s*(№|N|No\.?)?\s*", "", str(v), flags=re.I) if v else v
        return re.sub(r"\s+от\s.*$", "", v).strip().translate(LOOK) if v else v

    @field_validator("date", mode="before")
    @classmethod
    def _iso(cls, v):
        m = re.fullmatch(r"\s*(\d{1,2})[./-](\d{1,2})[./-](\d{4})\s*", str(v or ""))
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else str(v or "").strip()

    @field_validator("unsure", mode="after")
    @classmethod
    def _known(cls, v):
        """Оставляем только поля документа: модель иногда сомневается в подписи или в должности."""
        return [n for n, rx in FIELDS.items() if any(re.search(rx, x, re.I) for x in v)]

    @field_validator("supplier", mode="before")
    @classmethod
    def _name(cls, v):
        return one_script(re.sub(r",?\s*(БИН|ИИН|ИИК)\b.*$", "", str(v)).strip())

    @model_validator(mode="after")
    def _tidy(self):
        if self.to_pay is not None and not self.advance and abs(self.to_pay - self.total) < 0.01:
            self.to_pay = None  # «к оплате» повторяет итог
        if self.advance == 0:
            self.advance = None
        if self.to_pay is not None and self.to_pay <= 0 < self.total - (self.advance or 0) - 0.01:
            self.to_pay = None  # модель ставит ноль, когда строки «к оплате» нет
        return self

    @property
    def due(self) -> float:
        """Сколько документ просит заплатить."""
        return self.to_pay if self.to_pay is not None else round(self.total - (self.advance or 0), 2)


def bin_ok(b: str) -> bool:
    """Контрольная цифра БИН: ошибка в одной цифре всегда видна."""
    if not re.fullmatch(r"\d{12}", b or ""):
        return False
    d = [int(c) for c in b]
    k = sum(x * (i + 1) for i, x in enumerate(d[:11])) % 11
    if k == 10:
        k = sum(x * w for x, w in zip(d, (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2))) % 11
    return k == d[11]


def iban_ok(v: str) -> bool:
    """Контрольное число счёта по стандарту IBAN."""
    if not re.fullmatch(r"KZ\d{2}[A-Z0-9]{16}", v or ""):
        return False
    return int("".join(str(int(c, 36)) for c in v[4:] + v[:4])) % 97 == 1
