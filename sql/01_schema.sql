-- Стройка и бэк-офис в одной базе. Деньги: numeric, чтобы копейки не терялись.
create table if not exists objects (
  id text primary key, name text not null, due date not null
);
create table if not exists plan (            -- проектный объём по месту и виду работ
  object_id text not null references objects(id), block text not null, floor int, kind text not null, unit text not null, qty numeric(12,3) not null
);
create unique index if not exists plan_place on plan (object_id, block, coalesce(floor, 0), kind);
create table if not exists schedule (
  object_id text not null references objects(id), block text not null, floor int, kind text not null, ends date not null
);
create table if not exists reports (         -- что сказал прораб: текст, разбор, кто и когда
  id bigint generated always as identity primary key, object_id text not null references objects(id), said_at timestamptz not null default now(), who text, text text not null, parsed jsonb not null
);
create table if not exists done (            -- подтверждённый объём, каждая строка ссылается на отчёт
  id bigint generated always as identity primary key, object_id text not null references objects(id), block text not null, floor int, kind text not null, qty numeric(12,3) not null, report_id bigint references reports(id), at timestamptz not null default now()
);
create index if not exists done_place on done (object_id, block, floor, kind);
create table if not exists stops (
  id bigint generated always as identity primary key, object_id text not null references objects(id), report_id bigint references reports(id), who text not null, hours numeric(6,2), why text, at date not null
);
create table if not exists needs (
  id bigint generated always as identity primary key, object_id text not null references objects(id), report_id bigint references reports(id), item text not null, qty numeric(12,3), unit text, due text, status text not null default 'new'
);
create table if not exists contracts (
  no text primary key, supplier text not null, bin char(12) not null, iban text not null, object_id text not null references objects(id), starts date not null, ends date not null, advance numeric(5,2) not null default 0
);
create table if not exists prices (
  contract_no text not null references contracts(no), kind text not null, name text not null, unit text not null, price numeric(14,2) not null, primary key (contract_no, kind)
);
create table if not exists docs (
  id bigint generated always as identity primary key, type text not null check (type in ('act','invoice','waybill')), number text not null, date date not null, supplier text not null, bin text not null, iban text,
  contract_no text, object_id text references objects(id), vat numeric(16,2), total numeric(16,2) not null, advance numeric(16,2), to_pay numeric(16,2), unsure text[] not null default '{}', file text, sha256 text, received_at timestamptz not null default now()
);
create index if not exists docs_same on docs (type, number, bin, date);
create unique index if not exists docs_file on docs (sha256) where sha256 is not null;
create table if not exists doc_lines (
  doc_id bigint not null references docs(id) on delete cascade, n int not null, name text not null, place text, unit text not null, qty numeric(14,3) not null, price numeric(14,2) not null, sum numeric(16,2) not null, primary key (doc_id, n)
);
create table if not exists verdicts (
  doc_id bigint primary key references docs(id) on delete cascade, status text not null check (status in ('pay','part','stop','ask')), due numeric(16,2) not null, pay numeric(16,2) not null, hold numeric(16,2) not null, checked_at timestamptz not null default now(),
  decided_by text, decided_at timestamptz, decision text check (decision in ('approve','reject'))   -- решает человек
);
create table if not exists findings (
  doc_id bigint not null references docs(id) on delete cascade, n int not null, code text not null, severity text not null, title text not null, doc_says text not null, truth_says text not null, source text not null, amount numeric(16,2) not null default 0, place jsonb, primary key (doc_id, n)
);

-- Реестр на оплату: то, что бухгалтер видит каждый день.
create or replace view payments as
select d.id as doc_id, d.number, d.date, d.supplier, d.bin, d.iban, d.contract_no, o.name as object, v.due, v.pay, v.hold, v.status, v.decision,
       (select string_agg(f.title || ': ' || f.doc_says || ', ' || f.truth_says, '; ' order by f.n) from findings f where f.doc_id = d.id) as why
from docs d join verdicts v on v.doc_id = d.id left join objects o on o.id = d.object_id where d.type <> 'waybill';

-- Готовность: проект, подтверждено, остаток.
create or replace view progress as
select p.object_id, p.block, p.floor, p.kind, p.unit, p.qty as plan, coalesce(sum(d.qty), 0) as done, p.qty - coalesce(sum(d.qty), 0) as left_qty
from plan p left join done d on d.object_id = p.object_id and d.block = p.block and d.kind = p.kind and d.floor is not distinct from p.floor
group by p.object_id, p.block, p.floor, p.kind, p.unit, p.qty;

-- Отставание от графика на дату.
create or replace view late as
select s.object_id, s.block, s.floor, s.kind, s.ends, p.left_qty, p.unit
from schedule s join progress p on p.object_id = s.object_id and p.block = s.block and p.kind = s.kind and p.floor is not distinct from s.floor where p.left_qty > 0;
