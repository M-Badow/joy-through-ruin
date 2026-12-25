-- Joy Through Ruin: daily save history and restore (v0.15.1, Phase 9 part 2)
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run. Run supabase_rules_0151.sql first (the restore below
-- relies on its jtr.restore switch).
--
-- What it sets up:
--  * public.players_history: a copy of every save, taken once a day at 03:30 UTC and kept for 14 days;
--  * public.jtr_daily_backup(): takes that copy now (the schedule calls it; you can also run  select jtr_daily_backup(););
--  * public.jtr_history(username): lists the copies of one player's save, newest first;
--  * public.jtr_restore_player(username, at): puts back the newest copy taken at or before "at" (a fresh copy of the
--    current save is taken first, so a restore can itself be undone). Example:
--      select * from jtr_history('mbadaw');
--      select jtr_restore_player('mbadaw', '2026-12-24 03:30+00');
--    The player should be signed out (or the game closed) while you restore; their next sign-in loads the restored save.
-- None of these can be reached by players: they are revoked from the API roles.

create table if not exists public.players_history (
  hid bigserial primary key, id uuid not null, username text, data jsonb not null, updated_at timestamptz,
  backed_up_at timestamptz not null default now(), why text not null default 'daily'
);
create index if not exists players_history_id_at on public.players_history (id, backed_up_at desc);
alter table public.players_history enable row level security;
revoke all on public.players_history from anon, authenticated;

create or replace function public.jtr_daily_backup() returns integer
language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  insert into public.players_history (id, username, data, updated_at, why)
    select id, username, data, updated_at, 'daily' from public.players;
  get diagnostics n = row_count;
  delete from public.players_history where backed_up_at < now() - interval '14 days';
  return n;
end $$;
revoke all on function public.jtr_daily_backup() from public, anon, authenticated;

create or replace function public.jtr_history(uname text)
returns table (hid bigint, backed_up_at timestamptz, why text, lvl_xp numeric, gold numeric, sq text)
language sql security definer set search_path = public as $$
  select h.hid, h.backed_up_at, h.why,
    (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(h.data->'cx', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$'),
    case when coalesce(h.data->>'gold', '') ~ '^[0-9]+(\.[0-9]+)?$' then (h.data->>'gold')::numeric else null end,
    h.data->>'sq'
  from public.players_history h where lower(h.username) = lower(uname) order by h.backed_up_at desc;
$$;
revoke all on function public.jtr_history(text) from public, anon, authenticated;

create or replace function public.jtr_restore_player(uname text, at_or_before timestamptz) returns text
language plpgsql security definer set search_path = public as $$
declare pid uuid; h record; cur record;
begin
  select id into pid from public.players where lower(username) = lower(uname);
  if pid is null then return 'No player called ' || uname; end if;
  select * into h from public.players_history where id = pid and backed_up_at <= at_or_before order by backed_up_at desc limit 1;
  if h.hid is null then return 'No copy of ' || uname || ' taken at or before ' || at_or_before; end if;
  select * into cur from public.players where id = pid;
  insert into public.players_history (id, username, data, updated_at, why) values (pid, cur.username, cur.data, cur.updated_at, 'before restore');
  perform set_config('jtr.restore', '1', true);   -- this transaction only
  -- the restored save must win over whatever the game sends next: its sequence number jumps 1000 above the current one, so
  -- saves still on their way from a window that is open are refused as stale (each save only adds 1)
  update public.players set data = jsonb_set(h.data, '{sq}', to_jsonb(greatest(
      case when coalesce(cur.data->>'sq', '') ~ '^[0-9]+$' then (cur.data->>'sq')::numeric else 0 end,
      case when coalesce(h.data->>'sq', '') ~ '^[0-9]+$' then (h.data->>'sq')::numeric else 0 end) + 1000))
    where id = pid;
  perform set_config('jtr.restore', '', true);
  return 'Restored ' || uname || ' to the copy from ' || h.backed_up_at || ' (the save before the restore was kept)';
end $$;
revoke all on function public.jtr_restore_player(text, timestamptz) from public, anon, authenticated;

-- the daily schedule (needs the pg_cron extension: Database -> Extensions -> pg_cron in Supabase)
do $$
begin
  create extension if not exists pg_cron;
  perform cron.unschedule(jobid) from cron.job where jobname = 'jtr-daily-backup';
  perform cron.schedule('jtr-daily-backup', '30 3 * * *', 'select public.jtr_daily_backup()');
  raise notice 'Daily backup scheduled at 03:30 UTC.';
exception when others then
  raise notice 'Could not schedule the daily backup automatically (%). Turn on pg_cron under Database -> Extensions, then run this file again.', sqlerrm;
end $$;

-- a first copy straight away
select public.jtr_daily_backup() as saves_copied;
