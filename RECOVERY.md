# Joy Through Ruin: backups and recovery

This is what to do when something goes wrong: a player loses progress, the world server's data is damaged, or a release has to be taken back.

## Where data lives

| Data | Where | Backups |
|---|---|---|
| Player saves (characters, bags, bank, quests) | Supabase table `players` | Daily history in `players_history`, kept 14 days (`supabase_backup_daily.sql`). Each player's game also keeps local backups (Settings → Backups) and can export a save file. |
| Save audit trail (large gains and losses, receipts, new sign-ins) | Supabase table `jtr_audit` | Kept 60 days |
| World data (guilds, market, friends lists, reward inboxes, market history, trade deliveries, moderators, mutes, transaction log) | Cloudflare Durable Object storage of the world server | Daily snapshot at 03:17 UTC, kept 7 days (`bak/<day>/…`), plus an undo point for each restore |
| The game itself | GitHub (`main`, one tag per release, `versions/` folder) | Every release is tagged |

## One-time setup

Run these in Supabase (SQL Editor → New query → paste → Run), in this order. Take a copy first with `supabase_backup.sql`.

1. `supabase_rules_0151.sql`: the save rules (refuses impossible values, keeps the audit trail).
2. `supabase_backup_daily.sql`: the daily save history and the restore function.
   - If it reports that pg_cron is missing: turn it on under Database → Extensions → pg_cron, then run the file again.

3. `supabase_rules_0152.sql` (v0.15.2, optional): the same rules, plus an audit note when a save's boss items rise by more than its receipts cover.
   Query: `select * from jtr_audit where note like 'boss items%' order by at desc;`
4. `supabase_rules_0153.sql` (v0.15.3): the same rules, plus progression checks (quests out of order or below their level, achievements a save does not meet). It needs file 1 first.
   A player whose save is refused for this sees "The server refused to save this progress (…)" in the game. Check the moderators' Transactions view (Progress ledger) and the save in Supabase.

If the new rules cause any problem, run `supabase_rollback_0153.sql` (back to the v0.15.2 rules), `supabase_rollback_0152.sql` (back to the v0.15.1 rules) or `supabase_rollback_0151.sql` (back to the v0.9.14 rule exactly).

## A player says they lost progress

1. **Look at what happened.**
   - In Supabase: `select * from jtr_audit where uid = (select id from players where username = 'name') order by at desc limit 50;`
   - In the game, as a moderator: Social → Moderation → Transactions, search the player. This shows trades, market sales, the reward inbox, compensation and restores.
2. **Small, known loss:** send it back with `/compensate name item_id amount [gold] [reason]`. It arrives in their reward inbox and is logged.
3. **Bigger loss:** restore a daily copy of the save.
   - `select * from jtr_history('name');` lists the copies, newest first, with experience and gold.
   - Ask the player to close the game, then run `select jtr_restore_player('name', '2026-12-24 03:30+00');`
   - The save it replaces is kept in the history (marked "before restore"), so this can be undone the same way.
   - Saves still on their way from an open window are refused, because the restored save's number jumps ahead.
4. **The player has a local backup or an exported file** that is newer than the daily copy: they can load it from Settings → Backups.

## World data is damaged (guilds, market, friends, inboxes)

The owner's account (the `ADMINS` setting of the world server) can restore from a snapshot in game:

- Social → Moderation → Backups lists the snapshots and undo points.
- `/restore YYYY-MM-DD key` restores one stored entry or a group:
  - `guilds`: every guild.
  - `mkt`: the market. Check the market history first: restoring an old market can bring back listings that were already sold.
  - `soc:<player id>`: one friends list. `soc:` restores every friends list.
  - `ibx:<player id>`: one reward inbox.
- Each restore keeps what it replaced as an undo point (`u` followed by numbers). `/restore u… key` puts it back.

Moderators added in game can see the Backups list but cannot restore.

## A release has to be taken back

1. In GitHub Desktop: History → right-click the release commit → Revert changes in commit → Push origin.
   - GitHub Pages serves the previous game within a few minutes.
   - The world server redeploys from `main` by itself.
2. Any earlier version stays playable at `/versions/vX.Y.Z/`.
3. If the release ran a Supabase script, run that script's rollback (`supabase_rollback_0151.sql` for v0.15.1).

## Checking that everything is healthy

- `https://jtr-server.mr-mohd-badow.workers.dev/health` shows the world server version, players online, uptime, message counts and errors.
- In game, as a moderator: Social → Moderation → Server status shows message counts and timings for the last 10 minutes, plus the most recent errors.
