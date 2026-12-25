-- Роль для вопросов директора. Модель пишет запрос, база разрешает только чтение и только этих таблиц.
do $$ begin if not exists (select from pg_roles where rolname = 'reader') then create role reader login password 'reader'; end if; end $$;
grant usage on schema public to reader;
grant select on objects, plan, schedule, reports, done, stops, needs, contracts, prices, docs, doc_lines, verdicts, findings, payments, progress, late to reader;
alter role reader set default_transaction_read_only = on;
alter role reader set statement_timeout = '3s';
