-- Joy Through Ruin: save anti-cheat
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run
-- Rejects saves where experience, gold or the number of items rise faster than the game allows,
-- stamps every save with the server's own clock, and lets an account play in
-- only one place at a time (the newest sign-in wins; older windows can no longer save).

create or replace function public.jtr_check_save() returns trigger
language plpgsql as $$
declare
  oxp numeric := 0; nxp numeric := 0; og numeric := 0; ng numeric := 0; oit numeric := 0; nit numeric := 0; secs numeric;
begin
  new.updated_at := now();
  select coalesce(sum(value::numeric), 0) into nxp from jsonb_each_text(coalesce(new.data->'cx', '{}'::jsonb));
  nxp := nxp + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(new.data->'sx', '{}'::jsonb)));
  ng := coalesce((new.data->>'gold')::numeric, 0);
  -- items in the bag and the bank (v0.9.13)
  select coalesce(sum(value::numeric), 0) into nit from jsonb_each_text(coalesce(new.data->'inv', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  nit := nit + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(new.data->'bank', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  if tg_op = 'INSERT' then
    -- hotfix 12 Dec 2026: the game saves with "insert, or update if it exists"; PostgreSQL runs this insert check for
    -- that too, so an existing character is left to the update check below
    if exists (select 1 from public.players p where p.id = new.id) then return new; end if;
    if nxp > 700000 or ng > 100000 or nit > 20000 then
      raise exception 'jtr_rejected: a new character cannot start with that much progress';
    end if;
    return new;
  end if;
  -- one place at a time: a save must come from the session that signed in last
  if coalesce(new.data->>'claim', '') <> '1'
     and coalesce(old.data->>'sess', '') <> ''
     and coalesce(new.data->>'sess', '') <> coalesce(old.data->>'sess', '') then
    raise exception 'jtr_rejected: signed in elsewhere';
  end if;
  select coalesce(sum(value::numeric), 0) into oxp from jsonb_each_text(coalesce(old.data->'cx', '{}'::jsonb));
  oxp := oxp + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(old.data->'sx', '{}'::jsonb)));
  og := coalesce((old.data->>'gold')::numeric, 0);
  select coalesce(sum(value::numeric), 0) into oit from jsonb_each_text(coalesce(old.data->'inv', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  oit := oit + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(old.data->'bank', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  secs := greatest(1, extract(epoch from (now() - old.updated_at)));
  if nxp - oxp > 650000 + 600 * secs then
    raise exception 'jtr_rejected: experience rose faster than the game allows';
  end if;
  if ng - og > 150000 + 600 * secs then
    raise exception 'jtr_rejected: gold rose faster than the game allows';
  end if;
  if nit - oit > 20000 + 40 * secs then
    raise exception 'jtr_rejected: items rose faster than the game allows';
  end if;
  return new;
end $$;

drop trigger if exists jtr_check on public.players;
create trigger jtr_check before insert or update on public.players
  for each row execute function public.jtr_check_save();
