"""Как прораб говорит на самом деле: без точек, с ошибками распознавания, на двух языках."""

import pytest

from s2p.hear import hear


def works(r):
    return [(w.kind, w.block, w.floors, w.qty, w.unit) for w in r.works]


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            "Школа, блок Б, третий этаж. Сегодня залили перекрытие, сто двадцать кубов бетона.",
            [("slab", "Б", [3], 120, "м³")],
        ),
        (
            "кладку на втором этаже закончили сорок восемь кубов работали девять каменщиков",
            [("masonry", None, [2], 48, "м³")],
        ),
        ("в блоке в залили колонны первого этажа двадцать один куб", [("columns", "В", [1], 21, "м³")]),
        ("блок а оштукатурили первый и второй этаж шестьсот квадратов", [("plaster", "А", [1, 2], 600, "м²")]),
        ("на первом этаже начали штукатурку сделали триста двадцать квадратов", [("plaster", None, [1], 320, "м²")]),
        (
            "спортзал кровля уложили утеплетель двести шестьдесят квадратов осталось сто сорок",
            [("roof", "спортзал", [], 260, "м²")],
        ),
        ("а полубку в блоке априняли технадзор замечания не дал", [("formwork", "А", [], None, None)]),
        (
            "Б блогы екінші қабат қалауды бітірдік қырық сегіз текше он екі адам жұмыс істеді",
            [("masonry", "Б", [2], 48, "м³")],
        ),
        ("А блогында үшінші қабатта бетон құйдық жүз жиырма текше метр", [("slab", "А", [3], 120, "м³")]),
        ("б блок екінші қабат кладканы бітірдік қырық куб", [("masonry", "Б", [2], 40, "м³")]),
    ],
)
def test_work(text, expected):
    assert works(hear(text)) == expected


def test_whole_day_in_one_breath():
    r = hear(
        "блок б второй этаж кладку закончили сорок восемь кубов работали двенадцать человек кран стоял "
        "два часа из за ветра завтра нужно двадцать поддонов газоблока"
    )
    assert works(r) == [("masonry", "Б", [2], 48, "м³")]
    assert r.people == 12
    assert [(s.who, s.hours, s.why) for s in r.stops] == [("Кран", 2, "ветер")]
    assert [(n.name, n.qty, n.unit, n.when) for n in r.needs] == [("Газоблок", 20, "поддон", "завтра")]


def test_left_to_do():
    w = hear("кровля уложили утеплитель двести шестьдесят квадратов осталось сто сорок").works[0]
    assert (w.qty, w.left, w.state) == (260, 140, "part")


@pytest.mark.parametrize(
    "text, name, qty, unit, when",
    [
        ("завтра нужна арматура двенадцатый диаметр пять тонн и вязальная проволока", "Арматура", 5, "т", "завтра"),
        ("ертең арматура керек бес тонна", "Арматура", 5, "т", "завтра"),
        ("закажите на завтра бетон сорок кубов", "Бетон", 40, "м³", "завтра"),
    ],
)
def test_need(text, name, qty, unit, when):
    n = hear(text).needs[0]
    assert (n.name, n.qty, n.unit, n.when) == (name, qty, unit, when)


@pytest.mark.parametrize(
    "text, who, hours, why",
    [
        ("кран стоял два часа из за ветра монтаж колон не закончили", "Кран", 2, "ветер"),
        ("кран екі сағат тұрды желден", "Кран", 2, "ветер"),
        ("газоблок не привезли бригада простоивает с обеда", "Бригада", None, "нет газоблока"),
        ("газоблок келмеді бригада тұр", "Бригада", None, "нет газоблока"),
        ("сварщик не вышел монтаж лестницы переносим на четверг", "Сварщик", None, "не вышел"),
    ],
)
def test_stop(text, who, hours, why):
    s = hear(text).stops[0]
    assert (s.who, s.hours, s.why) == (who, hours, why)


def test_delivery_is_not_a_work():
    r = hear("бетон приняли по трем накладным всего тридцать шесть кубов марка триста пятьдесят")
    assert not r.works and [(t.name, t.qty, t.unit) for t in r.took] == [("Бетон", 36, "м³")]


@pytest.mark.parametrize("text", ["", "алло", "меня слышно", "добрый день коллеги"])
def test_nothing_to_hear(text):
    r = hear(text)
    assert not (r.works or r.needs or r.stops or r.took)


def test_place_is_known_before_the_work_is_named():
    r = hear("блок б второй этаж")
    assert (r.block, r.floors, r.works) == ("Б", [2], [])
    r = hear("блок б второй этаж кладка сорок кубов блок а третий этаж окна двенадцать штук")
    assert (r.block, r.floors) == ("А", [3]) and len(r.works) == 2


def test_kazakh_phrase_as_the_speech_model_writes_it():
    """Модель слышит «поддон» как «падон», а причину простоя говорят раньше, чем называют кран."""
    r = hear(
        "б блогы екінші қабат қалауды бітірдік қырық сегіз текше метр он екі адам жұмыс істеді желден "
        "кран екі сағат тұрды ертең жиырма падон газоблок керек"
    )
    assert (r.works[0].block, r.works[0].floors, r.works[0].qty, r.people) == ("Б", [2], 48, 12)
    assert (r.stops[0].who, r.stops[0].hours, r.stops[0].why) == ("Кран", 2, "ветер")
    assert (r.needs[0].name, r.needs[0].qty, r.needs[0].unit, r.needs[0].when) == ("Газоблок", 20, "поддон", "завтра")


@pytest.mark.parametrize(
    "text, kind, qty",
    [("блок а третий этаж поставили двенадцать окон", "windows", 12), ("блок б смонтировали 2 лестницы", "stairs", 2)],
)
def test_pieces_without_a_unit(text, kind, qty):
    w = hear(text).works[0]
    assert (w.kind, w.qty, w.unit) == (kind, qty, "шт")


def test_ordered_windows_have_a_quantity():
    n = hear("завтра нужно восемь окон").needs[0]
    assert (n.name, n.qty, n.unit, n.when) == ("Окна", 8, "шт", "завтра")
