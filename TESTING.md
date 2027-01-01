# Joy Through Ruin: testing

This file maps each Phase 10 requirement to the automated tests that check it, explains how to run them, and lists
what cannot be measured on the test machine.

## How to run

- Offline suites use `tests/harness.py`: a local copy of the game on port 8766, driven by headless Chromium.
- Online suites use `tests/mp.py` as well: a local world server (`wrangler dev` on port 8787) with its own storage.
- Database suites set `JTR_PG=1` and use a local PostgreSQL with the same save rules as Supabase (`pg_reset()` loads
  `supabase_setup.sql` and every rules file in order).
- Audit checks (v0.16.5): `node --test tests/test_audit_server.cjs` (20, the server's message handlers with failing storage) and
  `node tests/test_audit_browser.cjs` (open http://127.0.0.1:8768/, four window sizes). Both need `npm install --prefix tests three@0.128.0`.
- Unit tests: `node tests/test_lfg_unit.cjs` and `node tests/test_items_unit.cjs` (world-server logic, no browser).
- Generators: `python3 tests/gen_bossloot.py` and `python3 tests/gen_progress.py` rebuild the server tables and SQL
  rules from the game's data; `test_p56` and `test_p57` fail if anyone forgets.
- Run the suites one at a time: they share ports.

## Phase 10 coverage

| Requirement | Where it is checked |
|---|---|
| All six classes | `test_p58_sweep` (every class has specialisations and at least six abilities), `test_p25_classes`, `test_p47_class_prof` |
| All specialisations | `test_p58_sweep` (every ability of every specialisation cast at level 60), `test_p25_classes` |
| All skills | `test_p58_sweep` (every gathering node, rare find and recipe; every recipe crafted once), `test_p27_skills` |
| All quests | `test_p58_sweep` (data of every quest; every quest walked from start to reward in prerequisite order), `test_p46_quests`, `test_p48_story`, `test_p57_progress` |
| Every item source | `test_p58_sweep` (every item has a source: drops, bosses, shops, crafting, gathering, farming, quests, or hidden above the cap) |
| Every equipment requirement | `test_p58_sweep` (every piece of gear: refused one level short, accepted at its level, refused for a wrong class), `test_p24_items` |
| Every achievement | `test_p58_sweep` (every check runs; which ones quests and levels alone earn), `test_p57_progress` (the database refuses ones a save does not meet) |
| Every collection | `test_p58_sweep`, `test_p24_items` |
| Every dungeon | `test_p58_sweep` (every dungeon has a boss), `test_p19_instances`, `test_p31`–`test_p37` (one suite per dungeon), `test_p23_finder` |
| Every boss | `test_p58_sweep` (every boss spawned, killable, real loot), `test_p56_boss_loot` (server-rolled loot), `test_p38`–`test_p41` (raid, world bosses) |
| All market operations | `test_p5_market`, `test_p16_tx`, `test_p26_items_mp`, `test_p30_inbox_mp` |
| Direct trading | `test_p16_tx`, `test_p26_items_mp` |
| Inventory and bank capacity | `test_p12_bag`, `test_p14_bagmove`, `test_p29_bank`, `test_p30_inbox_mp` |
| Save upgrades | `test_p8_saves`, `test_p50_chars`, `test_p58_sweep` (the rune id fix keeps old saves whole) |
| Disconnects and reconnects | `test_p54_server_reliability`, `test_p1_mp`, `test_p2_mp` |
| Simultaneous transactions | `test_p16_tx` (saves never overlap, items set aside during a trade), `test_p26_items_mp`, load tests (part 2) |
| Database save failures | `test_p16_tx`, `test_p55_data_safety`, `test_p57_progress` |
| Party participation | `test_p18_credit`, `test_p22_party`, `test_p56_boss_loot` |
| Dungeon isolation | `test_p19_instances`, `test_p39_raid_mp` |
| Mobile layouts | `test_p58_sweep` (every panel on phone portrait and landscape with touch, a narrow desktop window and a small laptop), `test_p53_gear_party_touch`, `test_p8_saves` |
| Keyboard remapping | `test_p58_sweep` (every action bound to another key, swaps, the new key works and is saved), `test_p13_ui` |
| Level 60 restrictions | `test_p58_sweep` (XP stops at 60, no requirement above 60 that is not hidden, sealed dungeons closed), `test_p55_data_safety` |

## Load and performance (Phase 10 part 2)

`tests/load/bots.mjs` runs headless players (plain WebSocket clients) against a local world server; `tests/load/run_load.py`
starts a fresh server, runs them and samples the server's CPU and memory. Each bot moves (five updates a second, or what
the server asks for), pings every 2 s, chats, joins parties of 1–5 that enter a dungeon copy and kill a monster together,
trades with another bot, lists and races for market goods, and drops its connection now and then (5% of bots each round)
and comes back. Ten of them form a raid and kill a raid boss. Every bot keeps a ledger changed only by server deliveries;
at the end all listings are cancelled and the totals are compared with the start.

`spread` puts players in ten groups at least 300 m apart (towns and camps); `crowd` puts everyone in one town (the worst
case: everyone can see everyone).

### Results (v0.16.1, test machine: 2 cores, local `wrangler dev`)

| Players | Where | Round trip p50 / p99 | Server CPU (one core) | Parties credited in full | Raid (10) | Trades | Market buys | Items or gold lost | Duplicate deliveries |
|---|---|---|---|---|---|---|---|---|---|
| 20 | spread | 3 / 14 ms | 8% | all but a test-bot fault¹ | 10/10, loot once each | – (one bot per group) | – | none | none |
| 50 | spread | 12 / 39 ms | 34% | 480 / 480 | 10/10, loot once each | 335 / 338² | 288 / 288 | none | none |
| 50 | crowd | 13 / 40 ms | 38% | 512 / 512 | 10/10, loot once each | 330 / 333² | 333 / 333 | none | none |
| 100 | spread | 33 / 144 ms | 65% | 548 / 550 | 10/10, loot once each | 327 / 330² | 330 / 330 | none | none |
| 100 | crowd | 39 / 160 ms | 70% | 550 / 550 | 10/10, loot once each | 327 / 330² | 330 / 330 | none | none |

¹ The bots picked some monster ids above the game's limit (99999), which the server rightly ignores; fixed in the bots.
² The few trades that did not happen were refused because the two players were more than 25 m apart, as designed.

Before the fixes below, the same test at 50 players in one town gave a round trip of 116 ms (p50) and 2 s (p99), the server
stopped answering its health check after two minutes, and at 100 players no ping came back within 2 s.

### What the load test changed (v0.16.1)

- Positions go at full rate only to players within 240 m (the game draws 230 m at most) and to party members; everyone
  else gets one every 3 s.
- A player with nobody in view is told to send once a second instead of five times.
- Positions for v0.16.1 clients are gathered and sent every 100 ms as one message instead of one message per mover.
- The server keeps each connection's data in memory instead of reading it back from storage for every player on every
  position update (that read was the biggest cost: handling time per message fell from about 1.7 ms to 0.2 ms).
- A player who left a dungeon and joined another group went back into the old group's copy for up to 10 minutes. The way
  back now needs the same group, as raids already did.

### Eight-hour stability run (v0.16.2)

`python3 tests/load/run_load.py --soak 30:28800:one`: 30 players in one town, on Cloudflare's runtime (workerd) started
directly. Every hour everyone stops and all items and gold are counted. Only time the machine really ran is counted.

| Measure | Result |
|---|---|
| Running time | 8 h 0 min, no stalls |
| Round trip p50 / p99 / worst | 1 / 7 / 31 ms; p99 in the first hour 7–10 ms, in the last 5–7 ms |
| Server CPU (one core), hour by hour | 6.3, 5.9, 6.3, 6.0, 6.4, 6.2, 5.5, 5.3% |
| Server memory | 222 MB after one hour, 242 MB at the end |
| Messages in / out | 5.2 million / 7.9 million |
| Party fights credited in full | 15,042 / 15,042 |
| Raids credited in full | 16 / 16; loot once per player (weekly limit held) |
| Trades | 16,947 of 16,950 (3 refused: players too far apart, as designed) |
| Market purchases | 16,950 / 16,950 |
| Dropped connections, all recovered | 3,353 |
| Deliveries / duplicates | 73,454 / 0 |
| Items lost or made, gold unaccounted for | 0 / 0 (checked every hour) |
| Server errors | 0 |

An earlier attempt on `wrangler dev` slowed down over hours and stopped answering after about 7.5 hours (no items or gold
were lost). The cause was the development tool, not the game: `wrangler dev` always attaches a debugger, and with it
workerd keeps a trace list that grows with every message (35 of 45 samples of the busy server were in that code). The same
game code without the debugger stays level. `wrangler dev` also records a trace of every message on disk, which the test
harness now switches off.

On the same setup, 100 players in one town: round trip 5 / 68 ms (p50 / p99), 26% of a core, nothing lost (5 minutes).
The table above was measured on `wrangler dev`, so its CPU and round-trip figures are higher than the game's own.

### Production capacity

Cloudflare gives one Durable Object a soft limit of about 1,000 requests a second, and WebSocket messages count. With
100 players all moving and in view of others, the world server receives about 1,000 messages a second, so that is where
one world server reaches its limit. With players spread out (the usual case), alone players send a fifth as much.
Beyond that the world would need to be split across several server objects (for example one per region of the map).

### Frame rates

The test machine renders in software at about 1 frame per second, so frame rates are measured on real hardware.

Desktop (target 60 fps): met. Measured 31 Dec 2026 on v0.16.3, GeForce GTX 1660 Ti, 60 Hz, built-in browser of the
Claude app, Graphics "Automatic" (High), online. "Late" means more than 20 ms since the previous frame.

| Place | Window | Average fps | Late frames | Longest gap |
|---|---|---:|---:|---:|
| Ashford, standing | 833x906 | 60.0 | 12 of 720 | 26 ms |
| Walking north out of Ashford | 833x906 | 60.0 | 2 of 1440 | 21 ms |
| Copperback Mines, walking | 833x906 | 60.0 | 24 of 1199 | 27 ms |
| Copperback Depths, standing | 833x906 | 60.0 | 2 of 479 | 24 ms |
| Copperback Depths, Grizzlemaw and sappers | 833x906 | 59.9 | 43 of 1317 | 40 ms |
| Ashford, standing | 1920x1080 | 60.0 | 13 of 719 | 29 ms |
| Ashford, walking | 1920x1080 | 60.0 | 14 of 539 | 23 ms |
| Sunfield, walking | 1920x1080 | 60.0 | 10 of 599 | 30 ms |

One single gap of 95 ms was seen in the first seconds of the first dungeon fight. The dungeon was not measured at
1920x1080, and there were no other players nearby. A covered browser pane is limited to about 32 fps by the app, so the
pane must be visible while measuring. Known cost: redrawing the character portrait takes 20 to 28 ms for
that frame, twice a second on v0.16.3. On v0.16.4 (1 Jan 2027, same computer, processor time only) it still takes about
21 ms but comes every 3 seconds; 95% of frames need 7.6 ms or less.

Phone (target 30 fps): not measured, at the owner's request (1 Jan 2027).
