# Joy Through Ruin (JTR)

A low-poly fantasy RPG prototype that runs in the browser. It combines real-time combat and dungeons with independent skill progression, gathering, crafting and trading.

**Current version: v0.5**

## Play

- **Latest version online:** open the GitHub Pages link for this repository (Settings → Pages).
- **Older versions:** each release is kept in the `versions` folder and can be played at `<pages link>/versions/v0.1/`, `<pages link>/versions/v0.2/` and so on.
- **Offline copy:** download `index.html` (or any version's `index.html`) and open it in Chrome, Edge or Firefox. An internet connection is still needed, because the 3D library (three.js) loads from a CDN.

## Versions

| Version | Folder | Highlights |
|---|---|---|
| v0.5 | [versions/v0.5](versions/v0.5/) | Shared monsters and loot, parties, trading, whispers |
| v0.4 | [versions/v0.4](versions/v0.4/) | Multiplayer: see other real players, chat |
| v0.3 | [versions/v0.3](versions/v0.3/) | Accounts and online saves, skill guides, bot players, quest markers |
| v0.2 | [versions/v0.2](versions/v0.2/) | Storyline quests, click-to-move pathfinding, OSRS-style levelling |
| v0.1 | [versions/v0.1](versions/v0.1/) | First playable build: 6 classes, 24 skills, toolbelt, dungeon |

Each release is also tagged in the Git history (`v0.1`, `v0.2`, `v0.3`, `v0.4`, `v0.5`).

## Changelog

### v0.5
- **Shared monsters:** everyone online fights the same monsters. Health, kills and respawns are kept by the world server; a monster's movement and attacks are driven by the player it is fighting and shown to everyone else.
- **Fair loot:** every player who hit a monster gets kill credit, quest credit and their own loot roll.
- **Parties (up to 5):** click a player or type `/invite name`. Party frames show members' health; party members are purple on the map. Members within 60 m of a kill get quest credit, their own loot and half the kill's experience. `/p` party chat, `/leave`, `/kick name`.
- **Trading:** click a player (or `/trade name`) when within 25 m. Both sides add items and gold, and the trade happens only when both press Accept; changing an offer resets both accepts.
- **Whispers:** `/w name message`, `/r` to reply, `/who` lists who is online.
- **Database keep-alive:** the world server pings Supabase once a day so the free project never pauses.
- Bots no longer hunt monsters while you are online, so they don't steal shared kills.
- Known limit: boss mechanics (ground circles) only target the player the boss is fighting; boss adds are not shared.


### v0.4
- **Multiplayer:** signed-in players now see each other in the world in real time, with their name, class, level and equipped gear, and with walking, jumping, attacking and gathering animations. Real players have green names and green dots on the minimap.
- **Chat:** press Enter (or the Chat button) to talk to everyone online. Join, leave and level-up messages appear in the chat.
- **World server:** a small Cloudflare Worker with a Durable Object (`server/` folder) relays positions and chat. It checks each player's login with Supabase. Cloudflare redeploys it automatically when the `server` folder changes on GitHub.
- Monsters and loot are still separate for each player; shared monsters come later.
- The sign-in error now tells new players to click Create account.


### v0.3
- **Accounts and online saves:** a login screen with username and password. Each player's character is stored in an online database (Supabase): levels and XP, bag, equipment, toolbelt, gold, quest progress, house, farm and the spot where they logged out. It saves every few seconds and when the game is closed, so players can continue on any computer or phone.
- **Offline play** is still available from the login screen; offline progress stays in that browser.
- **Skill guides:** clicking a skill opens a page showing how to train it and what each level unlocks.
- **Bot players:** 12 computer-controlled players who gather, hunt, chat, congratulate level-ups and sell items at the market.
- **Quest markers:** golden ! = new quest, silver ? = quest in progress, golden ? = ready to hand in.
- Database setup for the game owner: `supabase_setup.sql`.


### v0.2
- **Storyline quests:** all 20 quests rewritten as a connected story ("The Ember Shrine is dying"). Quests have several steps: talking to villagers, travelling, investigating clues, crafting or delivering items, and fighting named enemies.
- **Real rewards:** 25 unique items, recipes taught by quests (iron, emberite and legendary crafting), and new areas unlocked by the story (Ashwood Grove, the Cinder Hollow, Glimmer Isle).
- **New villagers:** Brother Aldous, Sela the Herbalist and Old Wren. Quest markers (! and ?) appear over villagers' heads.
- **New area:** Glimmer Isle in Mirrorglass Lake, reached by Wren's boat, with starlight eels.
- **Pathfinding:** click-to-move now walks around buildings, trees, walls and water.
- **OSRS-style levelling:** the Old School RuneScape XP table (99 = 13,034,431 XP) and RuneScape-like combat XP rates.
- **Note:** quest progress from v0.1 saves is reset, and levels drop because of the larger XP table. Items, gold and tools are kept.

### v0.1
- First playable build: 6 classes (Warrior, Mage, Ranger, Priest, Assassin, Necromancer), 24 skills to level 99, toolbelt, farming, housing, alchemy, enchanting, engineering, 10 monster types, 1 dungeon with 3 bosses, simulated market, item tooltips, ground loot, level-based monster aggression.

## Controls

| Key | Action |
|---|---|
| W A S D | Move |
| Space | Jump |
| Mouse drag / scroll | Turn and zoom the camera |
| Click | Target a monster (click again to attack), walk, or interact |
| Tab | Next target |
| 1–4 | Class abilities |
| 5 / 6 / 7 | Eat / drink healing draught / throw bomb |
| E | Interact |
| I · T · K · L · M · H | Hero · Toolbelt · Skills · Quests · Map · Help |

## Notes for testers

- Signed-in players share one world (green names, purple for your party). Bots (blue names) keep the world lively.
- Sign in to save online. Offline progress is saved in your own browser (local storage), and clearing site data deletes it.
- Usernames have no password reset. If a friend forgets their password, the game owner can reset it in the Supabase dashboard (Authentication → Users).
- Please report bugs and balance feedback as GitHub issues, and mention which version you played.
