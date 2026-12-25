import sys

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from s2p.hear import hear

for t in open(sys.argv[1] if len(sys.argv) > 1 else "bench/phrases_dev.txt", encoding="utf-8"):
    if not t.strip():
        continue
    r = hear(t)
    print("•", t.strip())
    for w in r.works:
        print(
            "    работа:",
            w.title,
            "| блок",
            w.block,
            "| этаж",
            w.floors,
            "|",
            w.qty,
            w.unit,
            "|",
            w.state,
            f"| осталось {w.left}" if w.left else "",
        )
    for n in r.needs:
        print("    нужно:", n.name, n.qty, n.unit, n.when)
    for n in r.took:
        print("    принято:", n.name, n.qty, n.unit)
    for s in r.stops:
        print("    простой:", s.who, s.hours, s.why)
    if r.people:
        print("    людей:", r.people)
