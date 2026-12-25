-- Joy Through Ruin: roll back the v0.15.1 save rules to the v0.9.14 rule (Phase 9 part 2)
-- Run in Supabase (SQL Editor -> New query -> paste -> Run) only if supabase_rules_0151.sql causes a problem.
-- It puts back exactly the v0.9.14 check. The audit table (public.jtr_audit) and the save history
-- (supabase_backup_daily.sql) are left in place; they do no harm. To remove them as well:
--   drop table if exists public.jtr_audit;
-- Note: jtr_restore_player needs the v0.15.1 rule; after this rollback a restore may be refused by the older checks.

create or replace function public.jtr_check_save() returns trigger
language plpgsql security definer set search_path = public, extensions as $$
declare
  oxp numeric := 0; nxp numeric := 0; og numeric := 0; ng numeric := 0; oit numeric := 0; nit numeric := 0; secs numeric;
  cg numeric := 0; ci numeric := 0; k text; r jsonb; osq numeric; nsq numeric;
begin
  new.updated_at := now();
  select coalesce(sum(value::numeric), 0) into nxp from jsonb_each_text(coalesce(new.data->'cx', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  nxp := nxp + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(new.data->'sx', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  ng := coalesce((new.data->>'gold')::numeric, 0);
  select coalesce(sum(value::numeric), 0) into nit from jsonb_each_text(coalesce(new.data->'inv', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  nit := nit + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(new.data->'bank', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  if tg_op = 'INSERT' then
    -- the game saves with "insert, or update if it exists"; PostgreSQL runs this insert check for that too, so an
    -- existing character is left to the update check below (which compares with its stored save)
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
  -- an older save that arrives after a newer one is refused
  osq := case when coalesce(old.data->>'sq', '') ~ '^[0-9]+$' then (old.data->>'sq')::numeric else 0 end;
  nsq := case when coalesce(new.data->>'sq', '') ~ '^[0-9]+$' then (new.data->>'sq')::numeric else 0 end;
  if coalesce(new.data->>'claim', '') <> '1' and nsq > 0 and osq > nsq then
    raise exception 'jtr_rejected: stale save';
  end if;
  -- income paid by the world server: count each correctly signed receipt once
  select v into k from public.jtr_secret where jtr_secret.k = 'rcpt';
  if k is not null and jsonb_typeof(new.data->'rcpt') = 'array' then
    for r in select * from jsonb_array_elements(new.data->'rcpt') loop
      continue when coalesce(r->>'t', '') = '' or coalesce(r->>'s', '') = '';
      continue when coalesce(r->>'g', '') !~ '^[0-9]+$' or coalesce(r->>'i', '') !~ '^[0-9]+$' or coalesce(r->>'ts', '') !~ '^[0-9]+$';
      continue when encode(hmac(new.id::text || '|' || (r->>'t') || '|' || (r->>'g') || '|' || (r->>'i') || '|' || (r->>'ts'), k, 'sha256'), 'hex') <> (r->>'s');
      insert into public.jtr_used_receipts (uid, tid, g, i) values (new.id, r->>'t', (r->>'g')::numeric, (r->>'i')::numeric)
        on conflict do nothing;
      if found then cg := cg + (r->>'g')::numeric; ci := ci + (r->>'i')::numeric; end if;
    end loop;
  end if;
  select coalesce(sum(value::numeric), 0) into oxp from jsonb_each_text(coalesce(old.data->'cx', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  oxp := oxp + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(old.data->'sx', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  og := coalesce((old.data->>'gold')::numeric, 0);
  select coalesce(sum(value::numeric), 0) into oit from jsonb_each_text(coalesce(old.data->'inv', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$';
  oit := oit + (select coalesce(sum(value::numeric), 0) from jsonb_each_text(coalesce(old.data->'bank', '{}'::jsonb)) where value ~ '^[0-9]+(\.[0-9]+)?$');
  secs := greatest(1, extract(epoch from (now() - old.updated_at)));
  if nxp - oxp > 650000 + 600 * secs then
    raise exception 'jtr_rejected: experience rose faster than the game allows';
  end if;
  if ng - og > 150000 + 600 * secs + cg then
    raise exception 'jtr_rejected: gold rose faster than the game allows';
  end if;
  if nit - oit > 20000 + 40 * secs + ci then
    raise exception 'jtr_rejected: items rose faster than the game allows';
  end if;
  return new;
end $$;

drop trigger if exists jtr_check on public.players;
create trigger jtr_check before insert or update on public.players
  for each row execute function public.jtr_check_save();
