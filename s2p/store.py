"""PostgreSQL: всё, что сказали, прислали и проверили."""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .checks import Contract, Known, Verdict, check
from .hear import KINDS, Report, hear
from .known import load_known
from .schema import Doc, Line
from .site import Change, Site

DSN = os.environ.get("DATABASE_URL", "postgresql://s2p:s2p@127.0.0.1:5440/s2p")
SQL = Path(__file__).resolve().parent.parent / "sql"


class Store:
    def __init__(self, dsn: str = DSN):
        self.db = psycopg.connect(dsn, autocommit=True, row_factory=dict_row)

    def create(self) -> None:
        for f in sorted(SQL.glob("*.sql")):
            self.db.execute(f.read_text(encoding="utf-8"))
        if p := os.environ.get("READER_PASSWORD"):
            self.db.execute(sql.SQL("alter role reader password {}").format(sql.Literal(p)))

    def seed(self, known: Known) -> None:
        """Объекты, проектные объёмы, график и договоры. Повторный запуск ничего не портит."""
        if self.db.execute("select 1 from objects limit 1").fetchone():
            return
        with self.db.transaction():
            for s in known.sites.values():
                self.db.execute("insert into objects values (%s, %s, %s)", (s.id, s.name, s.due))
                with self.db.cursor() as c:
                    c.executemany(
                        "insert into plan values (%s, %s, %s, %s, %s, %s)",
                        [(s.id, b, f, k, KINDS[k][1], q) for (b, f, k), q in s.plan.items()],
                    )
                    c.executemany(
                        "insert into done (object_id, block, floor, kind, qty) values (%s, %s, %s, %s, %s)",
                        [(s.id, b, f, k, q) for (b, f, k), q in s.done.items() if q],
                    )
                    c.executemany(
                        "insert into schedule values (%s, %s, %s, %s, %s)",
                        [(s.id, x["block"], x["floor"], x["kind"], x["end"]) for x in s.schedule],
                    )
            for c in known.contracts.values():
                self.db.execute(
                    "insert into contracts values (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (c.no, c.supplier, c.bin, c.iban, c.object, c.start, c.end, c.advance),
                )
                for p in c.prices:
                    self.db.execute(
                        "insert into prices values (%s, %s, %s, %s, %s)",
                        (c.no, p["kind"], p["name"], p["unit"], p["price"]),
                    )

    # ---------- площадка ----------
    def add_report(
        self, object_id: str, text: str, who: str | None = None, day: date | None = None
    ) -> tuple[Report, list[Change]]:
        r = hear(text)
        with self.db.transaction():
            site = self._site(object_id)
            changes = site.apply(r)
            rid = self.db.execute(
                "insert into reports (object_id, who, text, parsed) values (%s, %s, %s, %s) returning id",
                (object_id, who, text, json.dumps(r.as_dict(), ensure_ascii=False)),
            ).fetchone()["id"]
            for c in changes:
                self.db.execute(
                    "insert into done (object_id, block, floor, kind, qty, report_id) values (%s, %s, %s, %s, %s, %s)",
                    (object_id, c.block, c.floor, c.kind, c.after - c.before, rid),
                )
            for s in r.stops:
                self.db.execute(
                    "insert into stops (object_id, report_id, who, hours, why, at) values (%s, %s, %s, %s, %s, %s)",
                    (object_id, rid, s.who, s.hours, s.why, day or site.today),
                )
            for n in r.needs:
                self.db.execute(
                    "insert into needs (object_id, report_id, item, qty, unit, due) values (%s, %s, %s, %s, %s, %s)",
                    (object_id, rid, n.name, n.qty, n.unit, n.when),
                )
        return r, changes

    def _site(self, object_id: str) -> Site:
        o = self.db.execute("select * from objects where id = %s", (object_id,)).fetchone()
        rows = self.db.execute("select * from progress where object_id = %s", (object_id,)).fetchall()
        s = Site.__new__(Site)
        s.id, s.name, s.due, s.today, s.schedule = o["id"], o["name"], o["due"], date.today(), []
        s.plan = {(r["block"], r["floor"], r["kind"]): float(r["plan"]) for r in rows}
        s.done = {(r["block"], r["floor"], r["kind"]): float(r["done"]) for r in rows}
        s.floors = {}
        for b, f, _ in s.plan:
            s.floors[b] = max(s.floors.get(b, 0), f or 0)
        return s

    # ---------- документы ----------
    def known(self) -> Known:
        """Договоры, площадки и все документы из базы: с этим сверяем новый документ."""
        prices: dict[str, list] = {}
        for p in self.db.execute("select * from prices").fetchall():
            prices.setdefault(p["contract_no"], []).append(
                {"kind": p["kind"], "name": p["name"], "unit": p["unit"], "price": float(p["price"])}
            )
        cs = {
            c["no"]: Contract(
                c["no"],
                c["supplier"],
                c["bin"],
                c["iban"],
                c["object_id"],
                c["starts"],
                c["ends"],
                float(c["advance"]),
                prices.get(c["no"], []),
            )
            for c in self.db.execute("select * from contracts").fetchall()
        }
        sites = {o["id"]: self._site(o["id"]) for o in self.db.execute("select id from objects").fetchall()}
        return Known(cs, sites, [d for _, d in self.docs()], today=date.today())

    def docs(self) -> list[tuple[int, Doc]]:
        lines: dict[int, list] = {}
        for x in self.db.execute("select * from doc_lines order by doc_id, n").fetchall():
            lines.setdefault(x["doc_id"], []).append(
                Line(
                    name=x["name"],
                    place=x["place"],
                    unit=x["unit"],
                    qty=float(x["qty"]),
                    price=float(x["price"]),
                    sum=float(x["sum"]),
                )
            )
        f = lambda v: None if v is None else float(v)
        return [
            (
                d["id"],
                Doc(
                    type=d["type"],
                    number=d["number"],
                    date=d["date"].isoformat(),
                    supplier=d["supplier"],
                    bin=d["bin"],
                    iban=d["iban"],
                    contract=d["contract_no"],
                    lines=lines.get(d["id"], []),
                    vat=f(d["vat"]),
                    total=f(d["total"]),
                    advance=f(d["advance"]),
                    to_pay=f(d["to_pay"]),
                    unsure=d["unsure"],
                ),
            )
            for d in self.db.execute("select * from docs order by id").fetchall()
        ]

    def add_doc(self, d: Doc, file: str | None = None, sha256: str | None = None) -> tuple[int, Verdict]:
        """Записывает документ и сразу сверяет. Один и тот же файл второй раз не принимает."""
        if sha256 and (old := self.db.execute("select id from docs where sha256 = %s", (sha256,)).fetchone()):
            return old["id"], self.verdict(old["id"])
        with self.db.transaction():
            obj = self.db.execute("select object_id from contracts where no = %s", (d.contract,)).fetchone()
            i = self.db.execute(
                "insert into docs (type, number, date, supplier, bin, iban, contract_no, object_id, vat, total, "
                "advance, to_pay, unsure, file, sha256) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "returning id",
                (
                    d.type,
                    d.number,
                    d.date,
                    d.supplier,
                    d.bin,
                    d.iban,
                    d.contract,
                    obj["object_id"] if obj else None,
                    d.vat,
                    d.total,
                    d.advance,
                    d.to_pay,
                    d.unsure,
                    file,
                    sha256,
                ),
            ).fetchone()["id"]
            with self.db.cursor() as c:
                c.executemany(
                    "insert into doc_lines values (%s, %s, %s, %s, %s, %s, %s, %s)",
                    [(i, n, x.name, x.place, x.unit, x.qty, x.price, x.sum) for n, x in enumerate(d.lines, 1)],
                )
            return i, self.recheck(i)

    def recheck(self, doc_id: int) -> Verdict:
        k = self.known()
        ids = [i for i, _ in self.docs()]
        v = check(k.docs[ids.index(doc_id)], k)
        with self.db.transaction():
            self.db.execute("delete from findings where doc_id = %s", (doc_id,))
            self.db.execute(
                "insert into verdicts (doc_id, status, due, pay, hold) values (%s, %s, %s, %s, %s) on conflict "
                "(doc_id) do update set status = excluded.status, due = excluded.due, pay = excluded.pay, hold = "
                "excluded.hold, checked_at = now()",
                (doc_id, v.status, v.due, v.pay, v.hold),
            )
            for n, f in enumerate(v.findings, 1):
                self.db.execute(
                    "insert into findings values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        doc_id,
                        n,
                        f.code,
                        f.severity,
                        f.title,
                        f.doc_says,
                        f.truth_says,
                        f.source,
                        f.amount,
                        json.dumps(f.where, ensure_ascii=False) if f.where else None,
                    ),
                )
        return v

    def recheck_all(self) -> None:
        """После нового отчёта с площадки или новой накладной прежние решения могли измениться."""
        for r in self.db.execute(
            "select doc_id from verdicts where decision is null and doc_id in (select id from docs where "
            "type <> 'waybill') order by doc_id"
        ).fetchall():
            self.recheck(r["doc_id"])

    def verdict(self, doc_id: int) -> Verdict:
        from .checks import Finding

        v = self.db.execute("select * from verdicts where doc_id = %s", (doc_id,)).fetchone()
        fs = self.db.execute("select * from findings where doc_id = %s order by n", (doc_id,)).fetchall()
        return Verdict(
            v["status"],
            float(v["due"]),
            float(v["pay"]),
            float(v["hold"]),
            [
                Finding(
                    f["code"],
                    f["severity"],
                    f["title"],
                    f["doc_says"],
                    f["truth_says"],
                    f["source"],
                    float(f["amount"]),
                    f["place"],
                )
                for f in fs
            ],
        )

    def decide(self, doc_id: int, decision: str, who: str) -> None:
        self.db.execute(
            "update verdicts set decision = %s, decided_by = %s, decided_at = now() where doc_id = %s",
            (decision, who, doc_id),
        )

    def payments(self) -> list[dict]:
        return self.db.execute("select * from payments order by doc_id").fetchall()


def fresh(dsn: str = DSN) -> Store:
    s = Store(dsn)
    s.create()
    s.seed(load_known())
    return s
