# Joy Through Ruin: testing

This file maps each Phase 10 requirement to the automated tests that check it, explains how to run them, and lists
what cannot be measured on the test machine.

## How to run

- Offline suites use `tests/harness.py`: a local copy of the game on port 8766, driven by headless Chromium.
- Online suites use `tests/mp.py` as well: a local world server (`wrangler dev` on port 8787) with its own storage.
- Database suites set `JTR_PG=1` and use a local PostgreSQL with the same save rules as Supabase (`pg_reset()` loads
  `supabase_setup.sql` and every rules file in order).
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

To be filled in with measured results: concurrent players (20, 50, 100), parties of 1–5, a 10-player raid, an 8-hour
stability run, item loss and duplicate rewards. Frame rates need real hardware: the test machine renders in software at
about 1 frame per second, so FPS targets are measured on the owner's computer.
