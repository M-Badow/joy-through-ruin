-- Joy Through Ruin: back up every save before changing the database (run in the Supabase SQL editor).
-- Makes a dated copy of public.players and of the save rule. Safe to run more than once a day (it replaces that day's copy).
do $$
declare t text := 'players_backup_' || to_char(now() at time zone 'Asia/Bahrain', 'YYYYMMDD');
begin
  execute format('drop table if exists public.%I', t);
  execute format('create table public.%I as select * from public.players', t);
  execute format('alter table public.%I enable row level security', t);
  execute format('revoke all on public.%I from anon, authenticated', t);
  raise notice 'Backed up % saves into public.%', (select count(*) from public.players), t;
end $$;
-- To restore one player:  update public.players p set data = b.data from public.players_backup_YYYYMMDD b where p.id = b.id and p.id = '<player id>';
-- To restore everyone:    update public.players p set data = b.data from public.players_backup_YYYYMMDD b where p.id = b.id;
