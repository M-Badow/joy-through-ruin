// v0.16.0 Phase 10 part 2: load test for the world server. Headless bots (plain WebSocket clients, no browser) sign in
// to a local world server started with DEV_AUTH, and play the way the game's network code does:
//   - position updates five times a second, pings every 2 s (round-trip time), a chat line now and then
//   - parties of 1-5 that enter a dungeon instance together and kill monsters (every member must get the credit)
//   - one 10-player raid that kills a raid boss (every member credited and given boss loot once)
//   - direct trades between pairs, and the market: listings, many buyers racing for the same listing, cancels
//   - random disconnects and reconnects (pending deliveries are sent again; none may arrive twice after it was acknowledged)
// Every bot keeps a ledger of its items and gold, changed only by deliveries (tdone). At the end all listings are
// cancelled and the totals are compared with the start: items must match exactly and gold must equal the start minus the
// market tax. The result is written as JSON.
//
//   node tests/load/bots.mjs --n 50 --secs 600 --out /tmp/load50.json [--url ws://127.0.0.1:8787/ws] [--churn 0.05]
const A = Object.fromEntries(process.argv.slice(2).reduce((o, x, i, a) => (x.startsWith("--") && o.push([x.slice(2), a[i + 1]]), o), []));
const N = +(A.n || 20), SECS = +(A.secs || 120), URL = A.url || "ws://127.0.0.1:8787/ws", OUT = A.out || "/tmp/load.json";
const SPREAD = A.spread || "hubs", HUBS = SPREAD === "one" ? [[0, 5]] : [[0, 5], [320, 0], [-320, 0], [0, 320], [0, -320], [320, 320], [-320, 320], [320, -320], [-320, -320], [160, -160]];
const SOAK = A.soak === "1"; let bucket = [], active = 0; const stalls = [], windows = [], ledger = [];
const CHURN = +(A.churn ?? 0.05), RAID = A.raid !== "0" && N >= 10, BASE = +(A.base || 5000), HEALTH = URL.replace(/^ws/, "http").replace(/\/ws$/, "/health");
const MK_TAX = 0.05, ITEM_A = "copper_ore", ITEM_B = "pine_log", START = { items: { [ITEM_A]: A.soak === "1" ? 20000 : 200, [ITEM_B]: A.soak === "1" ? 20000 : 200 }, gold: A.soak === "1" ? 1000000 : 100000 };
const sleep = ms => new Promise(r => setTimeout(r, ms)), until = async (f, ms) => { const e = Date.now() + ms; while (Date.now() < e) { if (f()) return true; await sleep(100); } return !!f(); }, now = () => Date.now(), rnd = (a, b) => a + Math.random() * (b - a);
const T0 = now(), stats = { rtt: [], sent: 0, recv: 0, closes: {}, connects: 0, reconnects: 0, rollbacks: 0, errors: [], sys: {},
  trades: { tried: 0, done: 0 }, market: { listed: 0, bought: 0, raced: 0, cancelled: 0, failed: 0 },
  kills: { party: 0, partyFull: 0, partyMissing: 0, raid: 0, raidFull: 0, raidLoot: 0 }, deliveries: 0, redelivered: 0, dupAfterAck: 0, health: [] };
const pct = (a, p) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p / 100 * s.length))]; };
const add = (o, k, v) => { o[k] = (o[k] || 0) + v; };

class Bot {
  constructor(i) {
    this.i = i; this.id = "00000000-0000-4000-8000-" + String(BASE + i).padStart(12, "0"); this.n = "Bot" + i;
    this.inv = { ...START.items }; this.gold = START.gold; this.seen = new Set(); this.acked = new Set(); this.held = {};
    this.hub = RAID && i < 10 ? 0 : i % HUBS.length; this.ang = rnd(0, 6.28); this.r = rnd(3, 9); this.cx = HUBS[this.hub][0] + rnd(-4, 4); this.cz = HUBS[this.hub][1] + rnd(-3, 3); this.lvl = 60;
    this.party = null; this.inst = null; this.alive = false; this.wait = {}; this.mine = [];
  }
  pos() { return { x: this.cx + Math.cos(this.ang) * this.r, z: this.cz + Math.sin(this.ang) * this.r }; }
  send(m) { if (this.ws && this.ws.readyState === 1) { this.ws.send(JSON.stringify(m)); stats.sent++; } }
  connect() {
    return new Promise(res => {
      const ws = new WebSocket(URL); this.ws = ws; let done = false;
      ws.onopen = () => { this.rate = 5; this.send({ t: "auth", token: `dev:${this.id}:${this.n}`, v: "0.16.2" }); };
      ws.onmessage = e => { stats.recv++; let m; try { m = JSON.parse(e.data); } catch (x) { return; } if (m.t === "w" && !done) { done = true; this.alive = true; stats.connects++; res(true); } this.on(m); };
      ws.onclose = e => { if (this.ws === ws) this.alive = false;   // a late close of an old connection says nothing about the new one
        add(stats.closes, String(e.code), 1); if (!done) { done = true; res(false); } };
      ws.onerror = () => {};
      setTimeout(() => { if (!done) { done = true; res(false); } }, 15000);
    });
  }
  state() {
    const p = this.pos();
    this.send({ t: "s", s: { x: +p.x.toFixed(2), z: +p.z.toFixed(2), y: 0, f: +this.ang.toFixed(2), m: 1, a: "", k: 0, c: "warrior", l: this.lvl, w: "", h: "", b: "", o: "", d: 0, hp: 900, mh: 900, rs: 50, ab: 0, ho: 0, db: "", r: "", p: "", lk: "" } });
  }
  on(m) {
    if (!["s", "sb", "pong", "c", "hide", "j"].includes(m.t)) { (this.log = this.log || []).push(Math.round((now() - T0) / 100) / 10 + " " + JSON.stringify(m).slice(0, 160)); if (this.log.length > 25) this.log.shift(); }
    const W = this.wait[m.t]; if (W) { delete this.wait[m.t]; W(m); }
    if (A.trace && +A.trace === this.i && !["s", "sb", "pong", "c"].includes(m.t)) console.error("TRACE", this.i, JSON.stringify(m).slice(0, 220));
    switch (m.t) {
      case "pr": this.rate = m.r; break;
      case "sb": stats.posFrames = (stats.posFrames || 0) + 1; stats.posItems = (stats.posItems || 0) + m.l.length; break;   // the world server sets how often to send position, as for the game
      case "pong": if (this.pingAt && m.k === this.pingK) { const d = now() - this.pingAt; stats.rtt.push(d); if (SOAK) bucket.push(d); } break;
      case "rb": stats.rollbacks++; break;
      case "sys": add(stats.sys, String(m.m).replace(/[0-9]+/g, "#").slice(0, 70), 1); break;
      case "pinv": this.send({ t: "pacc" }); break;
      case "treq": this.send({ t: "tacc" }); break;
      case "party": this.party = m; break;
      case "mcommit": {   // the market asks: do you still hold what you give?
        const ok = this.has(m.give);
        this.send(ok ? { t: "mcok", cid: m.cid } : { t: "mcfail", cid: m.cid, why: "not enough" });
        if (!ok) stats.market.failed++;
        break;
      }
      case "tcommit": this.send(this.has(m.give) ? { t: "tcok", tid: m.tid } : { t: "tcfail", why: "not enough" }); break;
      case "tdone": this.delivery(m); break;
      case "mstate": this.mk = m; this.mine = (m.ls || []).filter(L => L.mine).map(L => L.lid).concat((m.os || []).filter(O => O.mine).map(O => O.oid)); break;
      case "inst": this.inst = m.id; break;
    }
  }
  has(g) { if (!g) return true; if ((g.gold || 0) > this.gold) return false; for (const k in g.items || {}) if ((this.inv[k] || 0) < g.items[k]) return false; return true; }
  delivery(m) {
    stats.deliveries++;
    if (this.acked.has(m.tid)) { stats.dupAfterAck++; stats.errors.push(`${this.n}: ${m.tid} delivered again after it was acknowledged`); return; }
    if (this.seen.has(m.tid)) { stats.redelivered++; setTimeout(() => this.ack(m.tid), 50); return; }   // sent again before our ack: the game ignores it too
    this.seen.add(m.tid);
    const g = m.give || {}, t = m.get || {};
    this.gold -= g.gold || 0; for (const k in g.items || {}) this.inv[k] = (this.inv[k] || 0) - g.items[k];
    this.gold += t.gold || 0; for (const k in t.items || {}) this.inv[k] = (this.inv[k] || 0) + t.items[k];
    if (m.mk === "boss") stats.kills.raidLoot++;
    if (m.mk === "sold" || m.mk === "fill") { stats.market.bought++; stats.tax = (stats.tax || 0) + (m.tax || 0); }
    if (m.mk === "cancel" || m.mk === "ocancel") stats.market.cancelled++;
    if (!m.mk) stats.trades.done += 0.5;
    if (this.gold < 0 || Object.values(this.inv).some(v => v < 0)) stats.errors.push(`${this.n}: ledger went negative after ${m.tid}`);
    setTimeout(() => this.ack(m.tid), rnd(80, 400));   // the game acknowledges once the save is stored
  }
  ack(tid) { if (!this.alive) return; this.send({ t: "tack", tid }); this.acked.add(tid); }
  next(t, ms = 8000) { return new Promise(r => { const to = setTimeout(() => { delete this.wait[t]; r(null); }, ms); this.wait[t] = m => { clearTimeout(to); r(m); }; }); }
}

const bots = Array.from({ length: N }, (_, i) => new Bot(i));
const ticks = [];
async function loops(b) {
  let n = 0; ticks.push(setInterval(() => { if (b.alive) { b.ang += 0.04; if ((b.rate || 5) >= 5 || ++n % 5 === 0) b.state(); } }, 200));
  ticks.push(setInterval(() => { if (b.alive) { b.pingK = now() % 1e9; b.pingAt = now(); b.send({ t: "ping", k: b.pingK }); } }, 2000));
  ticks.push(setInterval(() => { if (b.alive && Math.random() < 0.15) b.send({ t: "c", m: "load test line " + Math.floor(rnd(0, 1e6)) }); }, 5000));
}
async function health() { try { const r = await fetch(HEALTH); const h = await r.json(); stats.health.push({ t: Math.round((now() - T0) / 1000), ...h }); } catch (e) { stats.health.push({ t: Math.round((now() - T0) / 1000), err: String(e) }); } }

// ---------- scenarios ----------
async function partyRound(group) {           // a party of 1-5 enters an instance and kills a monster together
  const L = group[0];
  for (const b of group.slice(1)) { L.send({ t: "pinv", id: b.id }); await sleep(150); }
  // everyone is in the party before anyone enters, and everyone is in the leader's copy of the dungeon before the fight
  if (group.length > 1 && !(await until(() => L.party && L.party.m && L.party.m.length === group.length, 20000))) stats.kills.partyFormSlow = (stats.kills.partyFormSlow || 0) + 1;
  L.inst = null; L.send({ t: "ienter", d: "Cinder Hollow", hx: 0 });
  await until(() => L.inst, 15000);
  for (const b of group.slice(1)) { b.inst = null; b.send({ t: "ienter", d: "Cinder Hollow", hx: 0 }); }
  if (!(await until(() => group.every(b => b.inst && b.inst === L.inst), 20000))) stats.kills.instSlow = (stats.kills.instSlow || 0) + 1;
  const sid = 1000 + Math.floor(rnd(0, 98000)), got = Promise.race([L.next("mdie", 15000)]);
  for (let k = 0; k < 6; k++) for (const b of group) { b.send({ t: "mhit", id: sid, d: 300, max: 1500, rt: 25, b: 0, k: 1 }); await sleep(40); }
  const m = await got; stats.kills.party++;
  if (m && group.every(b => m.by.includes(b.id))) stats.kills.partyFull++;
  else { stats.kills.partyMissing++; (stats.partyDetail = stats.partyDetail || []).length < 12 && stats.partyDetail.push({ size: group.length, died: !!m, sid, t: Math.round((now() - T0) / 100) / 10, log: (L.log || []).slice(-14), missing: group.filter(b => !m || !m.by.includes(b.id)).map(b => ({ i: b.i, alive: b.alive, inst: b.inst === L.inst, party: !!(b.party && b.party.m && b.party.m.length) })) }); }
  for (const b of group) { b.send({ t: "ileave" }); b.send({ t: "pleave" }); }
  await sleep(500);
}
async function raidRound(group) {            // ten players: party, raid, raid instance, a raid boss
  const L = group[0];
  for (const b of group.slice(1, 5)) { L.send({ t: "pinv", id: b.id }); await sleep(150); }
  await sleep(500); L.send({ t: "praid", on: 1 }); await sleep(500);
  for (const b of group.slice(5)) { L.send({ t: "pinv", id: b.id }); await sleep(150); }
  await sleep(800);
  for (const b of group) b.send({ t: "ienter", d: "Shattered Crown", hx: 0 });
  await sleep(1500);
  const loot0 = stats.kills.raidLoot, got = L.next("mdie", 30000), sid = 8800;
  for (let k = 0; k < 14; k++) for (const b of group) { b.send({ t: "mhit", id: sid, d: 2000, max: 42000, rt: 150, b: 1, k: 1, ty: "vorn" }); await sleep(30); }
  const m = await got; stats.kills.raid++;
  if (m && group.every(b => m.by.includes(b.id))) stats.kills.raidFull++;
  await sleep(4000);
  if (!stats.raid) stats.raid = { members: group.length, credited: m ? m.by.length : 0, lootDeliveries: stats.kills.raidLoot - loot0 };
  for (const b of group) { b.send({ t: "ileave" }); b.send({ t: "pleave" }); }
}
async function tradeRound(a, b) {
  stats.trades.tried++;
  a.send({ t: "treq", id: b.id });
  const o1 = await a.next("topen", 5000); if (!o1) return;
  await sleep(200);
  a.send({ t: "toffer", o: { items: { [ITEM_A]: 3 }, gold: 25 } }); await sleep(150);
  b.send({ t: "toffer", o: { items: { [ITEM_B]: 2 }, gold: 10 } }); await sleep(400);
  a.send({ t: "tok" }); b.send({ t: "tok" });
  await sleep(1500);
}
async function marketRound(seller, buyers) {
  seller.send({ t: "mlist", id: ITEM_A, n: 5, p: 12 });
  await sleep(1200); stats.market.listed++;
  seller.send({ t: "mopen" }); const st = await seller.next("mstate", 5000);
  const L = st && (st.ls || []).filter(x => x.mine && x.n > 0).pop(); if (!L) return;
  // several buyers race for the same five items, two at a time
  await Promise.all(buyers.map(async b => { await sleep(rnd(0, 120)); stats.market.raced++; b.send({ t: "mbuy", ref: L.lid, n: 2 }); }));
  await sleep(2500);
  if (SOAK) { seller.send({ t: "mcancel", ref: L.lid }); await sleep(800); }
}
async function churn() {
  if (SOAK) for (const b of bots) { if (b.alive) b.downAt = 0; else if (!b.downAt) b.downAt = now(); else if (now() - b.downAt > 20000) { b.downAt = 0; stats.lateReconnects = (stats.lateReconnects || 0) + 1; b.connect().then(ok => { if (ok) stats.reconnects++; }); } }                    // random disconnects; the bot comes back 1-3 s later
  for (const b of bots) if (b.alive && Math.random() < CHURN && !b.busy) {
    try { b.ws.close(); } catch (e) {}
    setTimeout(async () => { if (await b.connect()) { stats.reconnects++; } }, rnd(1000, 3000));
  }
}

let finished = false;
setTimeout(() => { if (!finished) { stats.errors.push("wind-down did not finish in time; results written as they stood"); report(true); } }, (SECS + (SOAK ? 86400 : 240)) * 1000);
async function main() {
  // connect in waves of ten
  for (let i = 0; i < N; i += 10) { await Promise.all(bots.slice(i, i + 10).map(b => b.connect())); await sleep(300); }
  const up = bots.filter(b => b.alive).length; stats.connected = up;
  for (const b of bots) loops(b);
  await health();
  const end = T0 + SECS * 1000; let round = 0;
  const raiders = RAID ? bots.slice(0, 10) : [], rest = bots.slice(raiders.length);
  if (RAID) { raiders.forEach(b => b.busy = true); raidRound(raiders).finally(() => raiders.forEach(b => b.busy = false)); }
  let lastWin = 0, lastLedger = 0, lastRaid = 0;
  if (SOAK) {
    // only time the machine really ran counts: a paused machine shows up as a gap, not as test time
    let last = now(); setInterval(() => { const g = (now() - last) / 1000; last = now(); active += Math.min(g, 3); if (g > 5) stalls.push({ at_active_s: Math.round(active), gap_s: Math.round(g) }); }, 1000);
  }
  while (SOAK ? active < SECS : now() < end) {
    round++;
    if (SOAK && active - lastWin >= (+A.win || 600)) {
      lastWin = active; await health(); const h = stats.health[stats.health.length - 1] || {};
      windows.push({ min: Math.round(active / 60), alive: bots.filter(b => b.alive).length, raids: stats.kills.raid, raids_full: stats.kills.raidFull, n: bucket.length, p50: pct(bucket, 50), p99: pct(bucket, 99), avgMs: h.avgMs, errors: h.errors, dropped: h.dropped, trades: stats.trades.done, buys: stats.market.bought, party: stats.kills.party, missing: stats.kills.partyMissing, dup: stats.dupAfterAck, reconnects: stats.reconnects }); bucket = [];
      fs.writeFileSync(OUT + ".progress", JSON.stringify({ active_s: Math.round(active), windows, ledger, stalls, parties: stats.kills, raid: stats.raid, errors: stats.errors.slice(0, 20), sys: stats.sys }, null, 1));
    }
    if (SOAK && active - lastLedger >= (+A.led || 3600)) {   // hourly: everyone idle, nothing listed, all deliveries in: totals must match
      lastLedger = active;
      for (const b of bots) if (!b.alive) await b.connect();
      await sleep(4000); await until(() => bots.every(b => [...b.seen].every(t => b.acked.has(t))), 30000);
      const sum = k => bots.reduce((a, b) => a + (b.inv[k] || 0), 0);
      ledger.push({ min: Math.round(active / 60), [ITEM_A]: sum(ITEM_A) - START.items[ITEM_A] * N, [ITEM_B]: sum(ITEM_B) - START.items[ITEM_B] * N, gold: bots.reduce((a, b) => a + b.gold, 0) - START.gold * N + (stats.tax || 0) });
    }
    if (SOAK && RAID && active - lastRaid >= (+A.rd || 1800) && raiders.every(b => b.alive && !b.busy)) { lastRaid = active; raiders.forEach(b => b.busy = true); raidRound(raiders).finally(() => raiders.forEach(b => b.busy = false)); }
    const pool = rest.filter(b => b.alive && !b.busy).sort(() => Math.random() - 0.5), jobs = [];
    const free = pool.sort((x, y) => x.hub - y.hub);   // neighbours in the list stand in the same hub
    const same = g => g.every(b => b.hub === g[0].hub);
    let i = 0;
    // one market race per round (first, so it always has players)
    if (i + 4 <= free.length && same(free.slice(i, i + 4))) { const g = free.slice(i, i + 4); i += 4; g.forEach(b => b.busy = true); jobs.push(marketRound(g[0], g.slice(1)).finally(() => g.forEach(b => b.busy = false))); }
    // parties of 1-5
    for (let size = 1; size <= 5 && i + size <= free.length * 0.5; size++) { while (i + size <= free.length && !same(free.slice(i, i + size))) i++; if (i + size > free.length) break; const g = free.slice(i, i + size); i += size; g.forEach(b => b.busy = true); jobs.push(partyRound(g).finally(() => g.forEach(b => b.busy = false))); }
    // trades in pairs
    for (let k = 0; k < 3 && i + 2 <= free.length; k++) { while (i + 2 <= free.length && !same(free.slice(i, i + 2))) i++; if (i + 2 > free.length) break; const [a, b] = free.slice(i, i + 2); i += 2; a.busy = b.busy = true; jobs.push(tradeRound(a, b).finally(() => { a.busy = b.busy = false; })); }
    await Promise.all(jobs);
    await churn();
    if (!SOAK && round % 3 === 0) await health();
    await sleep(500);
  }
  await health();
  // wind down: reconnect everyone, cancel every listing, let deliveries and acknowledgements settle
  await Promise.all(bots.filter(b => !b.alive).map(b => b.connect()));
  await sleep(2000);
  // every bot reads its own listings and cancels the ones still holding items, until none are left (or 3 passes)
  for (let pass = 0; pass < 3; pass++) {
    let open = 0;
    await Promise.all(bots.map(async b => {
      b.send({ t: "mopen" }); const st = await b.next("mstate", 20000); if (!st) return;
      for (const L of (st.ls || []).filter(x => x.mine && x.n > 0)) { open++; b.send({ t: "mcancel", ref: L.lid }); await sleep(300); }
      for (const O of (st.os || []).filter(x => x.mine && x.n > 0)) { open++; b.send({ t: "mcancel", ref: O.oid }); await sleep(300); }
    }));
    stats.cancelPass = (stats.cancelPass || []).concat(open);
    if (!open) break;
    await sleep(5000);
  }
  // let every delivery arrive and be acknowledged
  await until(() => bots.every(b => [...b.seen].every(t => b.acked.has(t))), 60000); await sleep(2000);
  await Promise.all(bots.map(async b => { b.send({ t: "mopen" }); const st = await b.next("mstate", 20000); b.mine = st ? (st.ls || []).filter(x => x.mine && x.n > 0).map(x => x.lid) : ["?"]; }));
  report(false);
}
function report(timedOut) {
  if (finished) return; finished = true;
  // conservation: items exactly, gold minus the market tax that was charged
  const tot = { items: {}, gold: 0 }; let tax = 0; const up = bots.filter(b => b.alive).length;
  for (const b of bots) { tot.gold += b.gold; for (const k in b.inv) add(tot.items, k, b.inv[k]); }
  const expItems = Object.fromEntries(Object.entries(START.items).map(([k, v]) => [k, v * N]));
  const itemDiff = Object.fromEntries(Object.keys(expItems).map(k => [k, (tot.items[k] || 0) - expItems[k]]));
  const goldDiff = tot.gold - START.gold * N;
  tax = stats.tax || 0;   // the market tax is the only gold that may leave the players
  const left = bots.reduce((a, b) => a + b.mine.length, 0);
  for (const t of ticks) clearInterval(t);
  for (const b of bots) try { b.ws.close(); } catch (e) {}
  const out = {
    active_seconds: SOAK ? Math.round(active) : SECS, windows, ledger, stalls,
    players: N, seconds: SECS, spread: SPREAD, timed_out: timedOut, alive_at_end: up, connected: stats.connected, connects: stats.connects, reconnects: stats.reconnects,
    rtt_ms: { n: stats.rtt.length, p50: pct(stats.rtt, 50), p95: pct(stats.rtt, 95), p99: pct(stats.rtt, 99), max: stats.rtt.length ? stats.rtt.reduce((a, b) => Math.max(a, b), 0) : null },
    positions: { batched_frames: stats.posFrames || 0, players_per_frame: stats.posFrames ? +(stats.posItems / stats.posFrames).toFixed(1) : 0 },
    messages: { sent: stats.sent, received: stats.recv, per_sec_in: Math.round(stats.sent / SECS), per_sec_out: Math.round(stats.recv / SECS) },
    late_reconnects: stats.lateReconnects || 0, closes: stats.closes, rollbacks: stats.rollbacks, parties: stats.kills, raid: stats.raid || null, trades: stats.trades, market: stats.market,
    party_detail: stats.partyDetail || [], cancel_passes: stats.cancelPass || [],
    deliveries: stats.deliveries, redelivered_before_ack: stats.redelivered, duplicate_after_ack: stats.dupAfterAck,
    items_lost_or_made: itemDiff, gold_change: goldDiff, market_tax: tax, gold_unaccounted: goldDiff + tax, listings_left: left, errors: stats.errors.slice(0, 20), sys: stats.sys,
    health: stats.health
  };
  require_fs().writeFileSync(OUT, JSON.stringify(out, null, 1));
  console.log(JSON.stringify({ players: N, connected: out.connected, rtt: out.rtt_ms, dup: out.duplicate_after_ack, items: itemDiff, gold_unaccounted: goldDiff + tax, parties: out.parties, trades: out.trades, market: out.market, closes: out.closes }));
  process.exit(0);
}
import * as fs from "node:fs"; const require_fs = () => fs;
main();
