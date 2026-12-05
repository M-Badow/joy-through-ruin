-- Joy Through Ruin: player saves
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run

create table if not exists public.players (
  id         uuid primary key references auth.users(id) on delete cascade,
  username   text unique not null,
  data       jsonb not null,
  updated_at timestamptz not null default now()
);

alter table public.players enable row level security;

drop policy if exists "read own save"   on public.players;
drop policy if exists "create own save" on public.players;
drop policy if exists "update own save" on public.players;
drop policy if exists "delete own save" on public.players;

create policy "read own save"   on public.players for select to authenticated using (auth.uid() = id);
create policy "create own save" on public.players for insert to authenticated with check (auth.uid() = id);
create policy "update own save" on public.players for update to authenticated using (auth.uid() = id) with check (auth.uid() = id);
create policy "delete own save" on public.players for delete to authenticated using (auth.uid() = id);

grant select, insert, update, delete on public.players to authenticated;
revoke all on public.players from anon;
