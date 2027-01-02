# JTR development checkpoint

Branch: `dev-0.17.0` (from dev-0.16.5, which is released as v0.16.5, main 2b97ecf, 2 Jan 2027 01:07). Release of v0.17.0 approved 2 Jan 2027.
Last updated: 2 Jan 2027 (Bahrain time).

## Progress

| Phase | Status | Completion | Tests passed | Outstanding issues |
|---|---|---:|---:|---|
| 1. Critical fixes (v0.9.14) | Released | 100% | 618/618 | None open |
| 2. Multiplayer infrastructure (v0.10.0) | Released | 100% | all suites | None open |
| 3. Combat and equipment (v0.11.0) | Released | 100% | 829/829 | None open |
| 4. Skills and economy (v0.11.1) | Released 16 Dec 10:06 (main 3a3b897, tag v0.11.1, world server 01d8e3c5) | 100% | 867/867 (37 suites and 2 unit tests, including 38 new checks) | guild facilities were put off and never built (open) |
| 5. Inventory, banking and rewards (v0.11.2) | Released 16 Dec 15:14 (main 5df0140, tag v0.11.2) | 100% | 912/912 (39 suites and 2 unit tests, including 45 new checks) | compensation reaches online players only |
| 6. Combat content (v0.12.0) | Part 1 released 16 Dec 21:08 (main c9d7d46, tag v0.12.0); part 2 released 17 Dec 09:27 (main ad1bbc7, tag v0.12.1); part 3 released 17 Dec 16:00 (main 128b7da, tag v0.12.2); part 4 released 17 Dec 20:49 (main 756f3fb, tag v0.12.3); part 5 released 18 Dec 09:35 (main c074810, tag v0.12.4); part 6 released 18 Dec 16:53 (main 91e97e2, tag v0.12.5); part 7 released 19 Dec 05:27 (main 7125bc7, tag v0.12.6); part 8 released 19 Dec 14:02 (main 44735c0, tag v0.12.7); part 9 released 19 Dec 23:12 (main 0651278, tag v0.12.8) | 100% | 1096/1096 (54 suites and 2 unit tests, including 18 new checks) | all Phase 6 items built |
| 7. Quests and story (v0.13.0–) | Part 1 released 20 Dec 08:15 (main 5f7d1d9, tag v0.13.0); part 2 released 20 Dec 22:05 (main 9a97758, tag v0.13.1); part 3 released 21 Dec 08:10 (main aa8fad6, tag v0.13.2); Phase 7 complete | 100% | 1159/1159 (57 suites and 2 unit tests) | parts 2–3: class, profession and group quests; epilogue; cut-scenes and NPC polish |
| 8. Graphics and interface (v0.14.0–v0.14.4) | Parts 1–4a released 24 Dec 08:45 (main 93585c4, tag v0.14.3); part 4b released 24 Dec 21:49 (main b223ea5, tag v0.14.4); Phase 8 complete | 100% | 1254 / 1254 (62 suites + 2 unit tests) | party mana bar needs a server field (Phase 9) |
| 9. Server and performance (v0.15.0–) | Part 1 released 25 Dec 10:08 (main 694cd26, tag v0.15.0, world server deployed); part 2 released 25 Dec ~22:35 (main 5efeb19, tag v0.15.1); part 3a released 26 Dec 10:17 (main 06e0e3d, tag v0.15.2, world server deployed); part 3b released 27 Dec 10:08 (main 3b8c7ac, tag v0.15.3, world server deployed); Phase 9 complete | 100% | v0.15.3: 1324 / 1324 (66 suites + 2 unit tests) | all Supabase scripts (0151, daily backup, 0152, 0153) run by the owner on 1 Jan 2027; a live save was accepted afterwards |
| 10. Final verification | Part 1 released 28 Dec 08:52 (main abc0711, tag v0.16.0, world server deployed); part 2 released 29 Dec 09:57 (main 6efebd0, tag v0.16.1, world server deployed); part 3 released 30 Dec 16:46 (main 0978370, tag v0.16.2, world server deployed; eight-hour stability run passed); part 4 released 31 Dec 09:23 (main a72fc90, tag v0.16.3, world server deployed); part 5 released 1 Jan 2027 11:04 (main 4d1d79f, tag v0.16.4, world server deployed); desktop frame rate 60 fps, target met; phone not measured at the owner's request | 100% | v0.16.4: 1140 / 1140 (53 suites + 3 unit tests); v0.16.3: 492 / 492 (25 suites + 3 unit tests); v0.16.2: 433 / 433 online, database, sweep and unit tests (offline suites last run on v0.16.1: 1355 / 1355) | FPS needs real hardware |

## v0.17.0: graphics part 1, the world

- Target set by the owner: the look and animation of WoW Forever. Client only; no save, rule or database change.
- `index.html`: `FV` (shared mist and sun scatter), `NOISE`, `groundMat`, river water, `GX` (sky dome, light rays, bloom, grading; off on Low), `MOOD`, `VCM` (painted buildings) and `VCC` (characters and monsters), `FOL`/`treeGeo`/`treeSet` (trees), `LAWN` (grass around the player).
- 385 / 385 checks in 13 suites. The other suites were not run. Frame rate on the owner's computer not reported yet.
- Next: smoother characters, faces and armour, then animation, then monsters.

## v0.16.5: outside audit

- ChatGPT audited v0.16.4 and wrote the fixes on a branch (`fixes/v0.16.5`, one commit). Merged after review, with two changes: `ptSave` saves `wbhit`, `wbtank` and `hack` at most once a second (a boss's death at once), and the support-credit times are kept in memory (`this.wbAck`) instead of the connection attachment.
- Server: `settle(entries,{market,histories,lock})` replaces `deliver` (one storage transaction); `marketWrite` runs market changes one at a time; world boss credit is a list of [time, amount] (`wbCredit`, `wbEligible`, 3 minutes); `canQueue` checks level and quest access (`s.access`) for the finder and for entering a dungeon; the boss record is split into pages when large.
- Client: `localRun` (offline dungeon runs), `noteParticipants` (group quests and group achievement), `collectItem`/`recoverCollections`, `fitChat`, `wbtank`.
- Tests: p16, p26, p56, p5, p41, p2, p18, p19, p54, p36, p40, p12, p24, p31, p46, p48, p50, p60, p39, p1, p55, p57, p58, p22, p23 and the unit tests; p22, p46 and p48 updated for the new credit rules.
- No database change.

## Phase 10 — part 5 (v0.16.4): portrait and banner

- Client (`p88_client.py`): `portrait` every 3 s or when class, look, gear or the figure changes; `renderer.shadowMap.autoUpdate` off while the small pictures (portrait, dialogue head, hero preview) are drawn; `#wbbar` placed between the player frame and the minimap and moved below `#tf` by a ResizeObserver; `#tracker` starts below the clock (ResizeObserver on `#mm`). Server (`s98_server.py`): version only.
- Test: `test_p60_hud.py` (18): portrait, and overlaps at six window sizes with and without a target.
- Regression: 53 suites (every offline suite except p29, plus the main online ones and the full sweep) and 3 unit tests, 1140/1140. The other 16 suites last passed on v0.16.2 or v0.16.3; the server differs from v0.16.3 only in its version number.
- Released 1 Jan 2027 11:04 (main 4d1d79f). Final report written. The phone frame rate is left out at the owner's request.
- Known: in windows narrower than about 1300 px the chat covers the first slots of the action bar.

## Phase 10 — part 4 (v0.16.3): boss gear from the reward inbox

- Cause: `tradeDone` sent overflow back as base ids and only rolled gear for `mk:'boss'`; an inbox claim arrives as `mk:'inbox'`, so the gear was added without stats.
- Server (`s97_server.py`): the inbox entry carries `bg` (boss gear) and `hx`; `iclaim` puts them on the delivery; overflow of a claim keeps them; entries stored by older versions are recognised by `mk:'boss'`. Client (`p87_client.py`): `tradeDone` rolls gear when `m.bg` is set; the inbox shows a note. Older clients ignore the new fields (gear without stats, as before).
- Regression: 25 suites that use deliveries, items, saves, bag, bank, market, raids and UI, plus the full sweep, and 3 unit tests: 492/492. The other offline suites were not rerun; they last ran on v0.16.1 (1355/1355).
- Released 31 Dec 09:23 (main a72fc90).
- Tests: `test_tx_unit.cjs` (+5, now 18), `test_p56_boss_loot.py` (+5, now 21: full bag and bank, claim, exactly one item with stats).
- Desktop frame rate measured 31 Dec: 60 fps, target met (TESTING.md). Still to do: a phone.
- Optional (branch dev-0.16.4): make the portrait cheaper (no shadow pass, redraw every few seconds or on gear change); the world boss banner covers the player frame in windows about 830 px wide.

## Phase 10 — part 3 (v0.16.2): eight-hour stability run

- Passed on bare workerd (`tests/load/world.capnp`, `run_load.py --soak 30:28800:one`); results in `TESTING.md`. `wrangler dev` cannot be used for long runs: its debugger makes workerd's async trace list grow (found with gdb samples); tracing to disk is off in `tests/mp.py` (`X_LOCAL_OBSERVABILITY=false`).
- Server (`s96_server.py`): paged transaction log `txp:<6 digits>` (50 entries a page, last 2000 kept; `txLoad` converts the old `tx` key, also one put back by `/restore`; `txAll` sorts by time); `ptSave(ty)` at most once a second after `s` and `ping`; all `ikey` entries of a closed copy removed, leftovers dropped at start. Client (`p86_client.py`): version only.
- `test_tx_unit.cjs` (13). Regression: 24 suites (online, database and the full sweep) and 3 unit tests, 433/433. The offline suites were not rerun: the game file differs from v0.16.1 only in its version number. p54 (statistics window rolled over mid-check) and p59 (threshold too tight on a slow stretch) failed once each; the tests were made robust and pass.
- Still to do: frame rates on the owner's computer and a phone.

## Phase 10 — part 2 (v0.16.1): load tests

- `tests/load/bots.mjs` (headless WebSocket bots; spread or crowd; parties, raid, trades, market races, churn, ledgers and conservation, traces with `--trace <bot>`), `tests/load/run_load.py` (fresh server per run; per-interval CPU from /proc for workerd and the bots; `players:seconds[:spread|one]`, `--soak`). Results in `TESTING.md`.
- Server fixes (`s95_server.py`): `roomPos` (full rate within NEAR_POS 240 m and to party members, else every FAR_POS 3 s); `pr` send-rate hint (5/s with someone in view, 1/s alone; reset on auth); `posQ`/`posFlush` batching every 100 ms as `sb` for clients from v0.16.1 (`sb` flag in the connection data from the auth version; flush drops senders who left or changed area); `att()` WeakMap cache (two writes of brand-new objects clear it); dungeon grace re-entry only with the same group key.
- Client (`p85_client.py`): `MPI` (seconds between position sends, set by `pr`, 0.2 on each connection), `sb` handling.
- `test_p59_net_scale.py` (11): near vs far position rates, batching, send-rate hint, dungeon copy after a group change.
- Measured (test machine): 20/50/100 players spread and crowded, no loss, no duplicates, 100 crowd p50 39 ms p99 160 ms at 70% of a core. Production ceiling: about 1,000 inbound messages a second per Durable Object, reached at about 100 players all moving in view of others.
- Regression 1355/1355 (68 suites + 2 unit). p41, p48 and p23 flaked once and passed alone; p59 had been put in the database group of the regression script by mistake (passes 11/11 in the normal group).
- Still to do: an eight-hour stability run (`run_load.py --soak 20:28800`) and frame rates on the owner's computer.

## Phase 10 — part 1 (v0.16.0): the full sweep

- `tests/test_p58_sweep.py` (20 checks) walks the game's data: every class/spec/ability cast at 60 on a target; every node, rare find and recipe (each crafted once, with tools, retrying burnt food); every quest's data and a walk of all 32 quests in prerequisite order; every item has a source (or is in the game's own `HIDE` list above the cap); every gear requirement (one level short refused, at level accepted, wrong class refused); level 60 limits (XP stops, requirements above 60 hidden, sealed dungeons closed; open-world monsters above 60 are listed, not failed: obsidian golem, fire drake, the Cinderwyrm); every achievement check runs; collections; every dungeon has a boss; every boss spawned, killable and drops real loot; every panel on phone portrait/landscape (touch), a narrow desktop window and a small laptop; every key action remapped, swap, new key works and is saved.
- Fixes (`p84_client.py`): `barFit()` shrinks the desktop action bar to the window (only when it must, so the player's own size stays exact); participation reports (`mpart`) now wait 1.7 s since the last one (checked every 0.5 s) and keep their numbers until sent, because the world server drops reports under 1.5 s apart and a late 2 s timer could land inside that; `rune_ward2` duplicate: the level 20 Rune of stone is now `stone_rune` (not `rune_stone`, which is a quest object).
- `TESTING.md`: Phase 10 coverage map.
- Test fixes: `test_p18_credit` opened fights with a full-strength hit that could kill the monster on the server outright (a critical beats 110 health); the openers are now small taps, and the healer stands beside the monster as their own screen shows it. Passed 5 runs in a row (it used to fail about one run in three).
- Next: part 2, load tests (headless bots against a local world server: 20/50/100 players, parties, a 10-player raid, simultaneous trades and market, item loss and duplicate rewards, a long stability run) and FPS measured on the owner's computer in the built-in browser.

## Phase 9 — part 3b (v0.15.3): progression checks

- Patch scripts: `s93_server.py` (world server) and `p83_client.py` (client). Generator: `tests/gen_progress.py` writes `server/src/progress.js`, `supabase_rules_0153.sql` (built on `supabase_rules_0152.sql`) and `supabase_rollback_0153.sql` from the game's quests, achievements, classes, skills and level table. `test_p57_progress.py` (17 checks).
- Database: `jtr_quests`, `jtr_achk`, `jtr_xpt` tables; `jtr_lvl(xp)` (capped like the game, LVCAP 60); `jtr_check_progress(new, old)` called from `jtr_check_save` for updates and new characters. Only quest entries absent from the old save (any state) and achievements absent from the old save are judged. Quest records are only ever created by `acceptQuest`, which already requires the same requirements, and experience never goes down, so a legitimate save always passes. Checked achievements: q1, q5, qall, qevery, c30, c60, all6, sk60, tot500 (others, such as boss kills and gold held, are not provable from a save).
- World server: `prog` message → `prog:<uid>` {q:{id:first seen}, a:{id:first seen}, odd:[...]} (quests finished without their prerequisites, quest-count achievements without the quests); `mtx` for one player returns `prog`. Client `progSend()` every 15 s when the set changes and 3 s after each connection.
- Test infrastructure: `pg_reset` applies 0153; unit tests load progress.js.

## Phase 9 — part 3a (v0.15.2): boss loot rolled by the world server

- Patch scripts: `s92_server.py` (world server) and `p82_client.py` (client). Generator: `tests/gen_bossloot.py` writes `server/src/bossloot.js`, `supabase_rules_0152.sql` and `supabase_rollback_0152.sql` from the game's data; run it after changing any boss, loot table or item. `test_p56_boss_loot.py` (16 checks) fails if they drift.
- Client: special boss drops moved into data (`BSPECIAL`, `HXLOOT` with the warden mask). `srvLoot(m)` is true online with a v0.15.2+ server for synced bosses and world bosses; then the client skips table loot, specials, dungeon rewards, heroic loot, emberheart and world-boss rares (the common drop stays local). `mhit` names the boss (`ty`). `tradeDone` with `mk:'boss'` gives gear its stats with `rollGear(..,{boss:1,hx})`, does not clear a pending trade reservation and takes no backup.
- Server: the first boss type reported for a monster sticks (`e.ty`). On death (`mdie`, `wbdie`) `bossLoot` checks max ≥ 90% of the boss's health, raid bosses only in the raid, guild boss only in the Proving Grounds, world bosses only via `wbhit`; heroic comes from the instance. Lockouts in `blk:<uid>` (raid weekly per boss, world boss daily per boss, guild boss weekly, 10-minute repeat block per boss, 60 boss loots a day). Loot goes through `deliver()` (signed receipt, tx log, pend queue).
- Database: 0152 is audit-only on purpose (offline play still rolls boss loot without receipts).
- Test infrastructure: `start_server` now copies every module in `server/src`.
- Known gap (fixed in v0.16.3): gear that overflows to the reward inbox arrives later without random stats (base copy).

## Phase 9 — part 2 (v0.15.1): data safety

- Patch scripts: `s91_server.py` (world server) and `p81_client.py` (client).
- New database scripts, for the owner to run once in Supabase (they are **not** applied by pushing): `supabase_rules_0151.sql`, `supabase_backup_daily.sql`, and `supabase_rollback_0151.sql` (puts back v0.9.14). Recovery procedures are in `RECOVERY.md`.
- World server:
  - `backup(force)` copies every stored key to `bak/<day>/<key>` in batches of 100, skipping `bak/`, `bakidx` and `bakundo`. `bakidx` lists the days (`BAK_KEEP` 7, older days are deleted with `bakDrop`).
  - The daily cron (03:17 UTC) POSTs `https://world/backup`; the public routes never forward `/backup`.
  - `restore(day,key)`: one key, or every key under a prefix ending in `:`. The entries it replaces are kept first under `bak/u<time>/` (`bakundo`, last 10), and cached guilds, mutes, mods, market and friends lists are reloaded.
  - `mbak` (moderators): the list of days and undo points; `now:1` takes a snapshot on local test servers only. `mrestore` (owners only: the `ADMINS` setting, not in-game moderators) also writes a `tx` entry. `mtx` (moderators): the last 60 `tx` entries, for one player (by name or id) or everyone, plus that player's market history.
  - `SERVER_V` / `CLIENT_LATEST` are 0.15.1.
- Database:
  - `jtr_check_save` adds impossible-value checks (gold must be numeric and not negative; no negative item counts or experience).
  - `jtr_audit` records accepted saves with |Δxp| ≥ 50000, |Δgold| ≥ 5000, |Δitems| ≥ 200, any receipt or a new sign-in. It is kept 60 days, and players have no API access to it.
  - `jtr.restore` (set only inside `jtr_restore_player`) skips the checks for that transaction.
  - `players_history` plus `jtr_daily_backup()` (pg_cron at 03:30 UTC, kept 14 days). `jtr_history(username)` lists the copies.
  - `jtr_restore_player(username, at)` keeps a "before restore" copy and sets `sq` to the higher of the two plus 1000, so late saves are refused as stale.
- Client: moderator Transactions (`render.txlog`, `/tx name`) and Backups (`render.baks`, `/backups`) views; owners use `/restore day key`.
- Tests:
  - `test_p55_data_safety.py` (20 checks: the SQL rules, history, restore and rollback on PostgreSQL; snapshots, restore and log review on the world server).
  - `tests/mp.py` `pg_reset` now applies the v0.15.1 rules and the history on top of v0.9.14, so p16 and p26 run on them.

## Phase 9 — part 1 (v0.15.0): server reliability

- Patch scripts: `s90_server.py` (world server) and `p80_client.py` (client). **The world server changes go live only when main is pushed (Workers Builds deploys it), so this release needs approval as a server change.**
- Already in place before Phase 9 (no change needed):
  - Sequenced cloud saves (`S.sq`, refused when stale) and one session per account ("signed in elsewhere").
  - Refusal of saves from newer game versions, and save backups.
  - The database save check (`jtr_check_save`) and signed receipts for trades, the market and the inbox.
  - Server-side monster health and kills with damage caps, movement checks, a transaction log (`tx`), and reports and bugs logs.
- World server:
  - `SERVER_V`, `CLIENT_LATEST` and `CLIENT_MIN` with `vcmp`. Clients send `v` in `auth`; one older than `CLIENT_MIN` gets `{t:'ver',old:1}` and close code 4009; everyone else gets `{t:'ver',sv,latest,min}` after `wbst`.
  - Only plain objects with a short text `t` count as messages (`curT="bad"` otherwise).
  - `rate(ws)`: a token bucket of `RATE_PER` 40/s with bursts up to `RATE_BURST` 80. Extra messages are dropped with one warning per 10 s; `RATE_KICK` 200 drops within 10 s closes with 4008.
  - `webSocketMessage` catches handler errors: `errLog` writes to the `errs` storage log (300 entries) and console.error, and `track(type,ms)` counts per type in 10-minute windows (`statWin`).
  - `GET /health` returns JSON with the version, players online, uptime, message count, average time, errors and dropped messages (no personal data).
  - `mstat` (moderators only) returns per-type counts and times, the previous window, the last 20 errors, and instance and party counts. `ping` answers `pong`.
  - The party state field `rs` (resource 0–100) is passed through. `boom` throws only on local dev servers (DEV_AUTH) to test the error log.
- Client:
  - `verCheck()` shows `#updban`: a soft banner (Later) when `GAME_V < latest`, or a hard one when below `min` or closed with 4009 (`VEROLD` stops reconnecting).
  - `mpLater(d)`: doubling wait up to 30 s with ±30% jitter. `mpNow()` retries at once (the `online` event, the tab becoming visible, clicking `#online`).
  - Close code 4001 calls `mpToken()` (`sb.auth.refreshSession`) before retrying; 4008 waits 10 s.
  - A heartbeat pings every 20 s; with no message from the server for 50 s the socket is closed and reconnected. `onlineCount()` shows the countdown.
  - Party frames: `rsBar(v,cls)` in the class's resource colour (`r.rs` from `mpState`; older clients send none).
  - Settings: "Sign out other devices" (`sb.auth.signOut({scope:'others'})`). Moderation: Server status (`render.srv`, from `SRVST`).
- Tests: `test_p54_server_reliability.py` (17 checks: raw sockets for malformed data, errors, flooding and old versions).
- Still to come in Phase 9: server-side loot and reward checks (kill rewards, quest rewards, achievements, daily resets), tighter database save rules, backups and recovery procedures, and transaction log review tools.

## Phase 8 — part 4b (v0.14.4): equipment screen, party frames, touch controls

- Patch script: `p79_client.py` (client only; the world server is unchanged).
- Equipment:
  - `hero()` shows a paper doll: `dollSlot(sl)` buttons (`data-act="eqslot"`) around `#hpv`. `EQL` and `EQG` hold the slot names and empty-slot glyphs.
  - `eqSlotClick(sl)`: equips the selected bag item if it fits; otherwise shows the worn item (`EQSEL`, with a Remove button) or highlights fitting bag items (`EQFIT`).
  - Mouse dragging: bag gear is `draggable`; document-level dragstart, dragover and drop call `dropEquip(id,sl)`.
  - `gsOf(id)` = power + armour + health/10; `gearScore()` sums worn items. `isUpg(id)` (usable, level allows, higher gear score) draws the ▲ badge.
- Party frames: `CCOL` class colours (`--cc`), and `pfBar(hp,mh,dead)` (green >50%, yellow >25%, red and pulsing below; text from `OPT.pfn`: pct, num or off; `#pfnsel` in Settings). Your own row shows class and level. `#party{align-content:start}` and `.pm .ic` stop rows stretching.
- A party mana/rage bar would need the world server to pass a resource field (it only passes known fields), so it is left for a later server change.
- Touch:
  - Capture-phase pointer listeners on the canvas. A touch on the left 42% (below the top 30%) moves `#joy` there (`.float`) and drives `JS` (`OPT.joyf`).
  - `TPZ`/`PINCH` handle two-finger pinch on `cam.dist`. Fingers are forgotten on any pointerup or cancel (window listener), so a joystick finger never haunts a later pinch.
  - `#tgtb` calls `tabTarget()`. `#autob` toggles `P.autorun` (forward until the joystick steers, back is pressed or a click-to-move starts).
  - `hurtPlayer` calls `navigator.vibrate(35)` for hits over 12% of max health (`OPT.vib`).
- Tests: `test_p53_gear_party_touch.py` (22 checks; the phone half uses CDP touch events at a spot clear of the buttons).
- `test_p21_support.py`: the wait for the far party member had slipped into a comment, so the check raced the network; it is now a real wait (60 s).

## Phase 8 — part 4a (v0.14.3): sound and maps

- Patch script: `p78_client.py` (client only). Part 4b (v0.14.4) will cover the equipment screen, party frames and touch controls.
- Ambience:
  - `AU.amb` is a third channel beside music and effects, with volume `AU.vol.a` (default .6, saved in `jtr-audio`) and the `#aua` slider in Settings.
  - `ambTick()` runs every 250 ms. It sets five looping noise beds (`AMB.b`: wind, rain, water, rumble, fire) from `ambTargets()`, and plays short sounds drawn from `ambPool()` (birds, crickets, owl, drip, thunder, crackle).
  - Both read `ambPlace()` (dungeon, room or outdoors; valley, tundra, badlands or void) plus `WLD.night`, `WLD.kind` and `WLD.wet`. The last 40 sounds played are kept in `AMB.log`.
- Footsteps: `stepTick()` (called from `worldTick`) plays a step every 1.7 m on foot. `stepSurf(x,z)` picks stone, grass, wood, snow or dirt. `AMB.steps` and `AMB.last` count them.
- Music:
  - `trackParams(k)` gives the night version (bpm ×0.8, density ×0.55, sine lead, no bass) for village, meadow and tundra outdoors when `WLD.night>.6`.
  - `bossFight()` switches to `TRACKS.boss`. `inCombat()` adds drums (`AU.drums`).
- Explored map:
  - `S.exp={v,o}` holds hex bit strings of 10 m cells (34×34 for the Ashford lands, 30×30 for the Outlands). `expTick()` (every 0.5 s) reveals a radius of about 2 cells.
  - `expInit()` starts new characters with Ashford revealed; saves with any XP start fully revealed. Other helpers: `expSeen(x,z)` and `expPct(w)`.
  - `expPct` counts only reachable cells (`expReach`/`expWalk`, which ignore quest locks such as the grove).
  - `drawMap` lays the fog from `expFog(w)` (a smoothed n×n canvas) and hides names and icons of places not yet seen. Quest targets and players stay visible.
  - `MAPV.hits` plus `mapTip()` show the name under the pointer in `#maptip`. `#mexp` shows the explored figure.
- Achievement `cart` (Cartographer, title "the Wayfinder") at 90% of the Ashford lands.
- Tests: `test_p52_sound_maps.py` (24 checks).
- New characters also start with the cell of every Ashford building revealed (the map test checks every service icon).
- Slow test machine: p7_replace sends both confirming clicks at once (two separate clicks could outlast the 8 s window); p46 waits for the lamp markers (they refresh once a game-second).

## Phase 8 — part 3 (v0.14.2): the world

- Patch scripts: `p76_client.py`, then `p77_client.py` (grass and flowers follow the Graphics setting; client only).
- Shared state: `WLD` holds the time, weather and world objects (`wu` shader uniforms uT, uRain and uNight; stars, moon, rain, snow, grass, flowers, corpses). `worldTick(dt,T)` runs from the main loop.
- Time: `dayT()` uses the server clock (`Date.now()+SRVDT`, `DAYLEN` 2400 s). `OPT.dn===false` fixes it at .45.
- Sky and light:
  - The sky, fog, hemisphere light and sun change with the time, outdoors only. `setEnv` still owns dungeon lighting and resets `WLD.k`.
  - `SUNV` drives the shadow direction (the moon's at night). The clock is shown in `#wclock`.
- Weather:
  - `weatherAt(x,ms)` decides it by region (`wRegion`: rain in the valley, snow below x=-400, none in dungeons) and 10-minute slot, hashed with 32% or 45% odds and a 60 s blend.
  - Rain is a LineSegments and snow a Points, both following the camera and hidden indoors. Low graphics quality draws fewer. `OPT.wx===false` turns weather off.
- Water: the shared lake and river material gets a ripple shader via `onBeforeCompile`.
- Vegetation: two InstancedMeshes (5000 grass and about 830 flowers; half on touch screens) with a wind-sway vertex shader. They are placed off water, out of buildings and away from town, and `frustumCulled` is off. `grassQ()` (called from `gfxApply`) shows all of them on High, half on Medium and none on Low (`WLD.gN`/`WLD.fN` hold the full counts).
- Monsters:
  - `m.hitT` makes a monster flinch on `dealDmg`; there is a forward lunge while swinging and a breathing scale at rest. Humanoid monsters use `poseFig`.
  - `killMon` → `corpse(m)` clones the monster without its userData; the copy topples, sinks and is removed after 2.4 s (real time).
- Telegraphs: `TELES` tracks active ones. The disc and ring pulse as they fill, and `#warnin` shows while the player is inside one.
- Tests: `test_p51_world.py` (18 checks). The night-light check turns weather off, because rain hides the stars by design.
- Slow test machine (software rendering at about 1 fps, roughly 90 s for one player to log in):
  - The online tests run at Low graphics (`build_mp`) and start each suite with fresh server state.
  - `player()` waits up to 2 minutes to enter the game, and a returning player waits for the title screen and Continue button.
  - Longer waits in p17 (300 s per quest), p28 and p39 (party invites), p1_mp (walks back into the inn), p38 (waits for each soak circle and records hits without applying them) and p39 (one more soak cast).

## Phase 8 — part 2 (v0.14.1): characters

- Patch script: `p75_client.py` (client only).
- `figure()` was rewritten:
  - The torso uses `GTorso` (a square frustum).
  - Legs: thigh, then `kneeL`/`kneeR` (shin and boot). Arms: upper arm, then `elbL`/`elbR` (forearm and hand). The weapon `hand` sits in `elbR`, `offh` in `elbL`.
  - `head` is a group with the face. `hair` is a separate group (hidden under plate helms and hoods). There are also `skirt`, `paulL`/`paulR` and `body`.
  - The userData keys used before are kept.
- Looks:
  - `HSTY` has 8 styles; `BEARDS` has 5.
  - `lk.b` is now 0–4 (older saves with `true` show as 1, full beard). `lkStr`/`lkParse` keep the 5-digit network format.
  - The Settings → Appearance section uses `data-act="look"`.
- Armour: `armKind(id)` returns plate, leather or cloth by name. `dressFig(u,{h,b},cls)` is used by `updateLook` and `mpModel`.
- Animation:
  - `poseFig(u,a)` is shared by the player (`animPlayer`), other players (`mpTick`) and NPC walking.
  - Cast or bow pose by `castCls`; gather pose by `P.gather.n.def.sk`. `P.craftT` (1.2 s) is set by `craft()`.
- NPC and monster figures fold the head and hair into the body mesh, which keeps Ashford under its draw-call budget (`test_p4`). The player and other players keep them separate (`sepHead`) so helms can hide hair.
- Tests: `test_p50_chars.py` (15 checks). `test_p2_mp` now waits up to 15 s for a friend to show as offline (slow machine).

## Phase 8 — part 1 (v0.14.0): interface

- Patch script: `p74_client.py` (client only).
- HUD layout:
  - `HUDL` lists the movable blocks: pf, tf, buffs, mm, tracker, leftcol (party), chatp, bar.
  - `OPT.lay[id]={x,y,s}`, where x and y are fractions of the viewport and s is the scale.
  - `hudApply` (also runs on resize, clamped to the screen), `hudEdit` (overlay `#hudlay` plus a `.hudh` handle per block; drag, wheel and −/+), `hudReset`.
- Panel: `OPT.pan={x,y,w,h}` and `panApply`. Drag `#ptitle`, resize with `#presz`, double-click to reset. Turned off on touch screens.
- Accessibility:
  - `OPT.fs` → `--fs` (zoom on `#pc`, `#log`, `#tracker` and the dialogue).
  - `OPT.hc`, `OPT.cb`, `OPT.rm`, `OPT.rf` → body classes `hc`, `cb`, `rm`, `rf`. `qDiff` uses colour-blind colours when `OPT.cb` is on.
  - Settings inputs with `data-opt` bind generically.
- `buffsUI` splits buffs and debuffs (`.deb`, `.sep`); `.low` marks effects with 5 s or less left.
- `flashEl('pf'|'tf')` from `hurtPlayer` and `dealDmg`.
- Tracker: a difficulty dot, and a `.tdist` line with distance and arrow, updated by `waypoint()`.
- Tests: `test_p49_ui.py` (16 checks).

## Phase 7 — part 3 (v0.13.2)

- Patch script: `p73_client.py` (client only).
- New quests:
  - q29: group quest; its kill step is the world boss Thornmaw (credit comes through `wbdie` → `killMon`).
  - q30: `seq` puzzle; the pillar heights show the order.
  - q31: investigation with `alt` rewards and greetings.
  - q32: main-story epilogue; its talk steps use `d` as a function, so the lines depend on earlier choices and flags.
- New items: heartwood_ring, frostsong_ring, wardens_seal, ember_sigil.
- New QOBJ: scarred_oak, pillar_*, waygate_log, market_ledger, qm_crate.
- `GREETP` / `qpGreet`: greetings that follow the story. Order of priority: `qcGreet` (choices), then `qpGreet`, then `GREET`.
- A `seq` step or an `inspect` step can carry `cs` (the cut-scene plays on `advance`).
- New CUTS: q14_lamps, q19_bells, q30_choir, q32_home.
- `LORE` (6 notes): `loreRead` stores to `S.lore`, and the journal shows a count and a "Lore you have found" list. Achievements: archivist, home.
- Tests: `test_p48_story.py` (15 checks). `test_p47` now expects at least 28 quests.
- Changes during the regression:
  - `qall` (Hero of Ashford) stays q1–q13; the epilogue has its own achievement, `home`.
  - market_ledger moved to (13,-6.5); it had been inside the wall of Pell's stall.
- Test fixes during the regression:
  - `test_p6` reads function dialogue and expects at least 13 main-story quests.
  - `test_p46` ends the new cut-scenes before talking.
  - `test_p3a` accepts that the tutorial's last step closes itself after 9 s.
  - `test_p40` anchors its clock at 06:00 UTC. The old version failed whenever the next two-hour window fell on the next UTC day; this was a pre-existing problem, reproduced on v0.13.1.

## Phase 7 — part 2 (v0.13.1)

- Patch script: `p72_client.py` (client only).
- Class quests q20–q25 use `req.c`, and `qVis` hides them from other classes. Each rewards a class item: wardens_aegis, runewright_staff, stag_bow, vigil_mace, quiet_dagger, barrow_staff.
- Profession quests q26–q28 unlock flags forgemark, lakeking and selawit. `PROFB` maps a skill to its flag, and `addXP` adds +10% when that flag is held.
- `seq` steps can carry their own wording: `again`, `fail0`, `fail`.
- New QOBJ: warden_shield, rune_*, track_*, white_stag, vigil, dead_drop, smuggler_cache, barrow, old_king. New GREETQ lines for q20, q22, q24, q25 and q27.
- World: rune stones, shield, barrow mound, and the white stag (shown only while `qobjNeeded('white_stag')`).
- `talkTo` and `npcMark` skip quests that `qVis` hides. A quest that is not ready yet now shows as a greeting option when the NPC offers services (Pell's market, Ilsa's heroic switch, Kaela's bounty), so it can no longer hide them.
- Tests: `test_p47_class_prof.py` (19 checks).

## Phase 7 — part 1 (v0.13.0)

- Patch script: `p71_client.py` (client only; the world server is unchanged).
- Quest fields:
  - `cat` (type, `QCAT` names it), `lvl` (recommended level) and `hid` (hidden until started).
  - `grp` (group quest; `rw.grp` is the bonus for a party of 3 or more).
  - `give` (items handed over on accept), `rw.alt[choice]` (the reward that replaces the default for that choice), `rwNote`.
  - `req.c` (class requirement).
- New step types:
  - `seq`: ordered objects. Progress is kept in `S.q[id].lit`; `qSeq` handles it, and a wrong object resets the step.
  - `visit`: several places in any order. Progress is kept in `S.q[id].v`; `checkVisit` runs from `checkGoto`.
  - `deduce`: a decision at an NPC. `qDecide` stores the choice in `S.qc[id]` and takes `need`.
  - A `talk` step can carry `dq` (lines chosen by the earlier choice).
- Consequences:
  - `qcOf`, `qRw` (alt reward and group bonus), `GREETQ` / `qcGreet` (greetings after a quest, by choice).
- Journal:
  - `QC` type filter, `qDiff` / `qDiffTag` (colour against class level), `qRec` (recommended next), `qVis` (hidden).
  - `qLoc` handles `seq`, `visit` and `deduce`, and points dungeon objectives at that dungeon's gate.
- World:
  - Lamps (`QLAMPS`, a flame shows once lit), waystones, bell posts.
  - The cracked bell: `bell_hid` starts q19 via `bellAct`; `bell_crack` finishes it.
- New QOBJ entries: lamp_*, led_*, bell_crack.
- Items: lamplighter_ring, maren_brooch, wayfarer_ring, bellringer_pendant, sela_letter.
- Achievements: bell (title "the Bellringer"), lore, qevery (every quest, title "Keeper of Tales"); qall is now the main story.
- Older tests updated for hidden quests: `test_p3d` counts visible quests, `test_p6` expects at least 19 quests (13 main story) and allows a hidden quest with no NPC.
- Tests: `test_p46_quests.py` (29 checks).

## Phase 6 — part 9 (v0.12.8)

- Patch scripts: `p70_client.py`, `p70_server.py`. Server: `BG_*` constants, `bgCfg` (BG_MIN / BG_WAIT / BG_WIN only for
  local tests), queue `bgq`, matches `bgs` / `bgOf`; `bgMatch` (teams by level r b b r ...), `bgTick` (braziers within
  7 m, 5 s to capture, 1 point a second each; driven by `bgp` pings and position updates), `bgEnd`, `bgLeave` (ileave,
  disconnect); `ienter` "Cinder Fields" only for the player's match; `pvp` allowed between the teams of one match;
  `pdown` in a match scores 10.
- Client: the Cinder Fields dx 3000 (`BG_PTS`, `BG_SPAWN`, brazier meshes `BGF` with their own materials), the
  Battlemaster `bgm` at `BG_DOOR` (-44,20); `BGQ` / `BGM`, `bgQueue`, `bgNet`, `bgTick` (banner, ping); `pvpOK` and
  `pvpHurt` know the battleground; rewards in `bgend`; valor items and recipes; achievements bg_play / bg_win / bg_10.
- Marks of valor have an item source (found by `test_p15_audit`).
- Tests: `test_p44_bg.py`, `test_p45_bg_mp.py`; `test_p1_mp` and `test_p28_feast_mp` wait for the server instead of
  fixed short delays (the test machine is slow).

## Phase 6 — part 8 (v0.12.7)

- Patch scripts: `p69_client.py`, `p69_server.py`. Server: `coop` (passed to the party, at most every 1.5 s) and `wv`
  (Ember Pit only: `start` from the group leader, `hit` capped like monster hits) relayed to the pit's instance room.
- Client: `COOP`, `coopPing` / `coopNear` (gathering in `updateGather`, crafting in `craft`); the Ember Pit dx 2800,
  `PIT_DOOR` (-52,40), brazier `pit_go`; `WV` run state, `wvBegin` / `wvStart` (waves as local adds, `m.wv` = [wave,
  index], leash centred on the pit) / `wvNet` / `wvTick` / `wvEnd`; records `S.wvb`, `S.wvw`; achievements
  wv_10 / wv_20 / wv_30, coop_g / coop_c.
- Item sources (`buildSources`) now cover boss loot, dungeon rewards and rare drops given by code; before, their
  tooltips said "no longer obtainable" (found by `test_p15_audit`).
- Tests: `test_p42_pit.py`, `test_p43_pit_mp.py`; `test_p2_mp` waits for the mute instead of a fixed delay.

## Phase 6 — part 7 (v0.12.6)

- Patch scripts: `p68_client.py`, `p68_server.py`. Server: `WB` (thornmaw, vaelzhar; position, offset hour, health),
  `wbNow` (+ `WB_SHIFT` for local tests only), `wbCycle` / `wbUp`, `wbGet` / `wbList` / `wbSnap` (kept in `pt` so it
  survives hibernation); `wbhit` (hit cap, hits per second, within 60 m, awake), `wbhp` (at most every 0.4 s),
  `wbdie` (helpers: 0.5% of health within 3 min), `wbst` at login; the Guild Proving Grounds instance key is the guild
  (`GPG_D`), players without a guild get `ideny`; a Grimhorn kill updates `guild.gb` {w, k}, shown via `gview`.
- Client: `WBOSS`, `WBM`, `WBS`, `wbTick` (each second: wake / sleep, warnings, `#wbbar`); world bosses are local copies
  (`m.wb`) that target only this player (`bossTargets`), relay no mechanics, and send hits as `wbhit`; `rlocked` also
  covers world bosses (daily, `S.wbd`) and the guild boss (weekly, `S.gbw`); offline kills recorded in `S.wbk`.
  Guild Proving Grounds dx 2600, `GUILD_DOOR` (-70,30); `#gbrec` in the guild panel.
- Tests: `test_p40_worldboss.py`, `test_p41_worldboss_mp.py`. The test helpers now wait up to two minutes per page action
  (`set_default_timeout`) because the test machine became about three times slower after restarts.

## Phase 6 — part 6 (v0.12.5)

- Patch scripts: `p67_client.py`, `p67_server.py`. Server: `RAID_MAX` 10, `pmax(p)`, `praid` (leader; back to a party
  only with 5 or fewer), `partySend` sends `raid`; `ienter` for "Shattered Crown" needs level 60 and a raid group, and
  answers `ideny`; raid lockouts `rlk:<uid>` {w, i, b} saved for every participant of a raid boss kill (`rlGet`,
  `weekNo`), `inst` carries `rl`; `bm` relays the new `soak` kind with `need` / `fail`; `TP` adds the raid points.
- Client: `PARTY.raid`, raid frames (`#party.raid`), party menu option; `soakZone` / `soakCount` (shows inside / needed);
  `DMECH` kinds `spread`, `soak` (need = min(need, players present)), `adds2`; raid dx 2400 with gates `vorn`,
  `morwen`, `gorvath`, `RAID_PILLARS`, `RAID_DOOR` (-1120,-55); bosses carry `raid:1`; `S.rlk` + `rlocked(m)` stop
  loot from a raid boss already looted this week (also offline); `ideny` sends the player back out.
- Tests: `test_p38_raid.py`, `test_p39_raid_mp.py`.

## Phase 6 — part 5 (v0.12.4)

- Patch scripts: `p66_client.py`, `p66_server.py`. Server: `LFG` adds "Goblin Underground" (10) and `hxLvl: 40` on the
  Cinder Hollow (checked when queueing for Heroic); `TP` adds the Goblin Underground's checkpoints and exit; new Heroic text.
- Goblin Underground: dx 2200, `GOB_NOOKS`, `GOB_DOOR` (130,18), `GOB_EXIT`; monsters tunnel_goblin / goblin_slinger /
  cave_rat; bosses skrag / grizzik / gutrot (entries in `DMECH`); goblin gear, goblin_cog, cog_bomb, gilded_goblin_crown (title).
- Heroic Cinder Hollow: `HX_LVL` 40; `HXS` sets each monster's level, health and damage (hx = damage multiplier);
  `HXMECH` gives gravelmaw / widow / warden group mechanics (`bossMech` uses them when hx > 1); `HOLLOW_RUNES` + `HX_RUNES`;
  `hxLoot` (magma_helm, widowsilk_pendant, Cinderbane weapons, ashen_mask); `dunComplete` counts Heroic as
  "Heroic Cinder Hollow" for rewards, weekly and group clears; adds can carry a damage target (`dm`).
- Tests: `test_p36_goblin.py`, `test_p37_heroic.py`; p6, p19, p22 updated for the new Heroic; p35 ignores the new dungeon.

## Phase 6 — part 4 (v0.12.3)

- Patch script: `p65_client.py`. Server: `LFG` adds "Emberfall Fortress" (58); `TP` adds its gate, checkpoints, exit.
- Emberfall Fortress: dx 2000, `EMBER_WARDS`, `EMBER_DOOR` (-1060,-20), `EMBER_EXIT`; monsters ember_imp / ash_cultist /
  ember_hound; bosses kael / seraphine / ignar (entries in `DMECH`); Ruinbreaker gear, Forgemaster's Helm, Ruin-King's
  Signet, ember_heartstone, rune_cinder, crown_of_cinders (title).
- Tests: `test_p35_fortress.py` 13/13; `test_p34_stronghold.py` now ignores the new dungeon's monsters.

## Phase 6 — part 3 (v0.12.2)

- Patch script: `p63_client.py`. Server: `LFG` adds "Whisperpine Stronghold" (42); `TP` adds its gate, checkpoints, exit.
- Whisperpine Stronghold: dx 1800, `WHIS_GLADES`, `WHIS_DOOR` (-85,-108), `WHIS_EXIT`; monsters bandit_archer /
  stronghold_wolf / thornling; bosses thornwood / gorrak / pine_warden (entries in `DMECH`); Pinewarden gear,
  Thornwood's Hood, Warden's Band, heartpine_resin, resin_tonic, warden_acorn (title).
- Performance (`p64_perf.py`): `DUNS[i].grp` holds each dungeon's interior and `dunCull` keeps only the one you are in
  attached to the scene; `updateMonsters` hides and skips monsters more than 150 m away unless this game simulates
  them for others or they are chasing. 0.8 to 4 fps in Ashford on the software renderer. With faster frames the
  world server rolls back long test jumps, so p21 and p28 now move players in steps.
- Tests: `test_p34_stronghold.py` 13/13; `test_p33_depths.py` now ignores the new dungeon's monsters.

## Phase 6 — part 2 (v0.12.1)

- Patch script: `p62_client.py`. Server: `LFG` adds "Copperback Depths" (22); `TP` adds its door, checkpoints, exit.
- Copperback Depths: `DUNS[5]` (dx 1600), `DEPTH_BEAMS`, `DEPTH_LAMPS`, `DEPTH_DOOR`; monsters goblin_sapper /
  rust_mite / lost_miner; bosses grizzlemaw / rust_golem / haldric; Deepdelver gear, Haldric's Seal, rust_core,
  rustcore_bomb, haldric_lantern (title). `dunAt` now finds any number of dungeons by their x offset.
- Boss mechanics table `DMECH` + `dunMech` (circles, big slam, interruptible channel, single safe circle, centre
  danger zone, one add wave, enrage) replaces the temple-only function.
- Tests: `test_p33_depths.py` 16/16; `test_p31_temple.py` now ignores the new dungeon's monsters.

## Phase 6 — what was done (part 1)

- Patch script: `p61_client.py`. Server: `LFG` adds "Sunken Temple" (level 32); `TP` adds the temple door, its four
  checkpoints and its exit.
- The Sunken Temple: `DUNS[4]` (dx 1400, `cp` checkpoints), `TEMPLE_DAIS`, monsters tide_crab / drowned_acolyte /
  temple_eel, group bosses coralback / nerith / drowned_oracle (`templeMech`; interruptible casts via `m.chan`, broken
  by a stun), gear (Tidecaller set, Oracle's Pearl), coral_shard, coral_amulet, deep_pearl (rare title).
- Checkpoints (`DCP`, `dunCP`, `wakeAfterDeath`), completion and weekly objectives (`dunComplete`, `S.wk`, `S.wkN`,
  `DUNREW`), group clears (`S.gach`), four achievements. `__bmLog` is a test hook on `bmCast`.
- Tests: `test_p31_temple.py` 16/16, `test_p32_temple_mp.py` 7/7.
- Still to do in Phase 6: Goblin Underground, Copperback Depths, Heroic Cinder Hollow (40–45), Whisperpine Stronghold,
  Emberfall Fortress, the Shattered Crown raid (10 players), more world bosses, guild bosses, group gathering and
  crafting, wave survival, 5v5 battlegrounds.

## Phase 5 — what was done

- Patch script: `p51_client.py` (client). Server: reward inbox (`ibx:<uid>`, messages `ibx`, `iput`, `iclaim`, `tack` with
  `ovf`, moderator `comp`), sent on login.
- Bank tabs (`S.btabs`, `S.btab`), placeholders (`S.bph`, `S.bphOn`), filters/sorting (`BF`, `S.bsort`), X amount (`BXN`),
  deposit worn equipment, presets (`S.presets`, `S.presetN`, keys `cls|n`), comparisons (`gstat`, `gearCmp`).
- Reward inbox: `addItem` overflow → `ibxAdd` (local `S.ibxL`, uploaded after a cloud save); delivery overflow →
  `S.ovf[tid]` → `tack` with `ovf` → server inbox in one write. Claims become deliveries (signed only for server-paid
  entries). Market purchases no longer require bag room (`tradeCheck(..., mk)`). Save version 14.
- Tests: `test_p29_bank.py` 26/26, `test_p30_inbox_mp.py` 19/19.

## Phase 4 — what was done

- Patch script: `p41_client.py` (client); server: new `feast` message (party members within 35 m, only real feasts, 5 s limit).
- Audit: unlock gaps were up to 15 levels in gathering (40→55), tailoring (45→60), and Sunfruit needed Farming 65 (above
  the cap). Now every skill has an unlock at least every 11 levels and a cape at 60; every gathering and production skill
  has two or more unlocks from 50 to 60.
- Rare finds (`RARE`, `rareRoll`), 30 new items, 27 new recipes, house stages 6–8 with gold costs, bank expansions
  (`S.bankX`, `bankSlots()`), skill capes (`S.capes`, `S.cape`, `capeP`), long buffs with real-time expiry (`S.bf`),
  enhancement +6..+10 (`enhCost`, `enhOK`), reforging (`refCost`, `refOK`). Save version 13.
- Tests: `test_p27_skills.py` 30/30, `test_p28_feast_mp.py` 8/8; older tests updated for `bankSlots()` and save v13.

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

## Phase 1 released (13 Dec 2026, approved)

v0.9.14 is live: Pages serves 0.9.14, the world server runs v0.9.14 with the runtime secret RCPT_KEY, and a live
list/cancel on the market produced a verified receipt in the database. Note: Cloudflare Workers Builds deploys the world
server automatically from GitHub main, so pushing main also deploys the server.

## Phase 2 (v0.10.0) on branch dev-0.9.14: built, not released

| Part | Test | Result |
|---|---|---|
| 2.1 private dungeon instances | test_p19_instances | 24/24 |
| 2.2 threat and tanking | test_p20_threat | 16/16 |
| 2.3 healing and support | test_p21_support | 31/31 |
| 2.4 party management | test_p22_party | 27/27 |
| 2.5 dungeon finder | test_p23_finder + test_lfg_unit.cjs | 22/22 + 12/12 |

Also fixed: parties and instances lost on world-server hibernation/restart (now saved to DO storage key "pt");
threat list updates lost inside the 1 s throttle; player state whitelist now carries ab/ho/db; Pell/help texts.
GAME_V is 0.10.0 (SAVE_V unchanged at 11, no migration). README has the v0.10.0 section. Game document change log
rows added 14 Dec 01:36 (Bahrain) and the progress table updated.
Tests run slowly here (software rendering, 2 cores): a 3-4 player suite takes 15-25 minutes; run_all timeout 2400 s.

## Full regression (14 Dec 2026): 751 / 751

22 single-player suites (524 checks), 10 multiplayer suites (215 checks), dungeon finder unit test (12). Three older
checks used fixed real-time waits and failed only because the game clock runs slowly here; they now wait for game time
(p7_replace passes alone; p11_npcwalk, p1_mp fixed). No game bugs found in the regression.

## Phase 3 (v0.11.0) on branch dev-0.11.0: built and verified (829/829), not released

| Part | Test | Result |
|---|---|---|
| 3.3 individual equipment records | test_p24_items, test_items_unit.cjs, test_p26_items_mp | 22/22, 7/7, 13/13 |
| 3.4 rarity | test_p24_items | (included) |
| 3.1 classes | test_p25_classes | 36/36 |
| 3.2 action bars | test_p25_classes, test_p13_ui | (included), 18/18 |

Item instance ids: base#uid.e<enh>.r<rarity>.g<gem>.n<enchant>.b (soulbound). ITEMS is a Proxy resolving instances to
the base item. Save v12 migration moves S.enh/S.sock/S.ench onto every owned copy (old maps kept in S.mods11) and sets
S.abOld for characters with progress (they keep their earlier abilities at any level). Server: itemId accepts instances,
cleanOffer no longer truncates ids and drops soulbound items, market lists a copy one at a time, no orders for copies.
Abilities: ABIL entries have lvl, old, spec, ult, r (range), d (description); bars in S.bars[cls].b (two rows), S.barLock;
keys s1..s10, t1..t6 (old ab1..ab6/eat/potion/bomb bindings migrate). Patch scripts: /home/claude/dev/p31-p33_client.py.

## Exact next step

v0.11.0 released 15 Dec 2026 20:44 (Bahrain): main pushed and tagged; site serves 0.11.0; world server build
6ab9facf active. Next: Phase 4 (skills and economy) on a new dev branch. Release: versions/v0.11.0, README row/tag, push main (deploys
the world server), tag v0.11.0. No database change is needed.
