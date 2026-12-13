# JTR development checkpoint

Branch: `dev-0.9.14` (from v0.9.13). Nothing on this branch is published, merged or deployed.
Last updated: 13 Dec 2026 (Bahrain time).

## Progress

| Phase | Status | Completion | Tests passed | Outstanding issues |
|---|---|---:|---:|---|
| 1. Critical fixes (v0.9.14) | Built and verified on the dev branch; awaiting release approval | 100% | 618/618 (all suites) | production setup needs approval (below) |
| 2. Multiplayer infrastructure (v0.10.0) | Not started | 0% | – | private instances, threat, healing, party, dungeon finder |
| 3. Combat and equipment (v0.11.0) | Not started | 0% | – | |
| 4. Skills and economy | Not started | 0% | – | |
| 5. Inventory and banking | Not started | 0% | – | reward inbox |
| 6. Combat content (v0.12.0) | Not started | 0% | – | |
| 7. Quests and story | Not started | 0% | – | |
| 8. Graphics and interface | Not started | 0% | – | |
| 9. Server and performance | Not started | 0% | – | |
| 10. Final verification | Not started | 0% | – | load tests need a separate test server |

## Phase 1 — what was done (all verified by tests)

1. **Trades and market**: deliveries are acknowledged only after a stored save that contains them (`ackWhenSaved`,
   `flushAcks`); re-sent deliveries are applied once (by transaction id) and acknowledged only once saved; saves run one at a
   time with a rising number `S.sq` (the database refuses an older number: "stale save"); offered items and gold are set
   aside during the commit window (`resvSet`/`txHold`, 15 s); the world server keeps a transaction log (`tx`, moderators: /tx).
2. **Legitimate income**: the world server signs each delivery that brings gold or items (`rc` receipt, HMAC-SHA256 with
   the Worker secret `RCPT_KEY`); the database rule verifies it with the same secret in `public.jtr_secret` and records each
   receipt in `public.jtr_used_receipts`, so it counts once.
3. **Boss credit**: the server records damage, tanking (damage taken), healing and crowd control per player per monster;
   credit needs a real contribution (≥1% of the monster's health or a crowd-control effect) in the last 2 minutes and being
   within 60 m of the monster. Gates open for participants and their party only.
4. **Class switching**: gear the new class or level cannot use moves to bag/bank; class effects end; per-class presets.
   Saves that already wear unusable gear are corrected on load.
5. **Loot**: per-category rolls (`lootRoll`, chances in `LOOTP`).
6. **Quests**: dungeon objectives name their dungeon (`st.dun`); all 13 quests audited and completed end to end in tests.
7. **Other**: Rimeheart logout; Artisan; healing XP; overkill XP; jewellery enhancement; tooltip comparisons; `gameDay()`
   from the world server clock (00:00 UTC); server-recorded bounty claim (`daily`); Normal/Heroic monster ids (+50000).

Also found and fixed live (approved): the Supabase rule refused saves of existing characters above the new-character
limits. Backup `players_backup_20261212` (6 saves) was taken first; fix is `supabase_hotfix_0913.sql`.

## Test results (local, 13 Dec 2026)

All 27 suites pass: 618 of 618 checks.
- Single player (22 suites, 524 checks), including the new test_p17_phase1 (34).
- Multiplayer on a local world server (5 suites, 94 checks): test_p1_mp 11, test_p2_mp 25, test_p5_market 23,
  test_p16_tx 21 (runs saves through the real save rule on a local PostgreSQL), test_p18_credit 14.
- Older multiplayer checks that used fixed waits were changed to wait for the real event (they failed only on a busy machine).
- Not run here: the live Supabase and Cloudflare services (blocked from this workspace); load tests (Phase 10).

## To release v0.9.14 (each step needs approval)

1. Choose a long random secret. Cloudflare → Workers → jtr-server → Settings → Variables: add secret `RCPT_KEY`.
2. Supabase SQL editor: run `supabase_backup.sql`, then `supabase_anticheat.sql`, then
   `insert into public.jtr_secret values ('rcpt','<same secret>') on conflict (k) do update set v = excluded.v;`
   Rollback: `supabase_rollback.sql` (v0.9.13 rule).
3. Deploy `server/src/index.js` to the Worker (dashboard editor).
4. Push `index.html`, `versions/v0.9.14/`, README, server source and SQL files to main; tag v0.9.14.

## Exact next step

Phase 2.1: server-managed private dungeon instances (instance id per party/solo entry, per-instance monster state on the
world server keyed by instance, reconnect grace period, cleanup of empty instances).
