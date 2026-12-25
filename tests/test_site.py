from s2p.hear import hear
from s2p.site import load_sites


def test_report_moves_the_site():
    s = load_sites()["school"]
    assert s.confirmed("Б", [1, 2, 3], "masonry") == 200
    ch = s.apply(hear("блок б второй этаж кладку закончили сорок восемь кубов"))
    assert [(c.floor, c.before, c.after) for c in ch] == [(2, 76, 124)]
    assert s.confirmed("Б", [1, 2, 3], "masonry") == 248 and s.planned("Б", [1, 2, 3], "masonry") == 372


def test_volume_never_exceeds_the_plan():
    s = load_sites()["school"]
    s.apply(hear("блок б второй этаж кладку закончили девятьсот кубов"))
    assert s.confirmed("Б", [2], "masonry") == 124


def test_floor_is_guessed_when_not_named():
    s = load_sites()["school"]
    assert [c.floor for c in s.apply(hear("блок б кладка сорок кубов сделали"))] == [2]


def test_late_work():
    """Утром просрочены оба этажа, после отчёта прораба второй закрыт и остаётся третий."""
    s = load_sites()["school"]
    assert [(x["floor"], x["days"]) for x in s.late() if x["block"] == "Б"] == [(2, 10), (3, 4)]
    s.apply(hear("блок б второй этаж кладку закончили сорок восемь кубов"))
    late = s.late()
    assert (late[0]["block"], late[0]["floor"], late[0]["kind"], late[0]["days"]) == ("Б", 3, "masonry", 4)


def test_unknown_place_changes_nothing():
    s = load_sites()["school"]
    assert (
        s.apply(hear("кладку закончили сорок кубов")) == []
        and s.apply(hear("блок б девятый этаж кладка сорок кубов сделали")) == []
    )
