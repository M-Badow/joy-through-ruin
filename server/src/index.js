// Joy Through Ruin - world server (Cloudflare Worker + Durable Object)
// Relays players, runs shared monster health/kills, parties, whispers and trades.
import { DurableObject } from "cloudflare:workers";
import { BOSSES, LOOTIT } from "./bossloot.js";
import { QUESTS, ACHK } from "./progress.js";

const SB_URL = "https://vnnegkglkcsstjsugrdn.supabase.co";
const SB_KEY = "sb_publishable_apQZr2oZdfVt86t3dRirqg_9L4vhDv6";
const HDR = { "access-control-allow-origin": "*", "content-type": "text/plain" };
// v0.10.0 dungeon finder: groups of three (one tank, one healer, one damage) for the dungeons open at the level cap
const LFG = { "Cinder Hollow": { lvl: 10, hx: true, hxLvl: 40 }, "Goblin Underground": { lvl: 10, hx: false }, "Copperback Depths": { lvl: 22, hx: false }, "Sunken Temple": { lvl: 32, hx: false }, "Whisperpine Stronghold": { lvl: 42, hx: false }, "Emberfall Fortress": { lvl: 58, hx: false }, "Rimeheart Caves": { lvl: 55, hx: false } };
const LFG_NEED = { tank: 1, heal: 1, dps: 1 }, LFG_SIZE = 3, LFG_ACCEPT = 30000;
// Legacy clients have no access mask. A new client advertises quest unlocks with its level.
function canQueue(state, dungeon, heroic) {
  const rule = LFG[dungeon];
  if (!rule || !state || (state.l || 1) < (heroic ? rule.hxLvl : rule.lvl) || (heroic && !rule.hx)) return false;
  const needed = heroic ? 3 : 1;
  return dungeon !== "Cinder Hollow" || state.access == null || (state.access & needed) === needed;
}
// v0.12.5: a party can become a raid of up to 10; the Shattered Crown raid needs one, at level 60, with a weekly lockout
const RAID_MAX = 10, RAID_D = "Shattered Crown", RAID_LVL = 60, weekNo = () => Math.floor((Date.now() - 345600000) / 604800000);
const pmax = p => (p && p.raid ? RAID_MAX : PARTY_MAX);
// v0.12.6: world bosses wake every two hours (the Outlands one an hour later) for 40 minutes; their health is kept here
const WB = { thornmaw: { x: -40, z: -115, swing:30, off: 0, max: 40000, n: "Thornmaw the Ancient" }, vaelzhar: { x: -1115, z: 30, swing:90, off: 1, max: 150000, n: "Vael'zhar, the Storm Tyrant" } }, WB_EVERY = 7200000, WB_UP = 2400000;
// wbNow: the world-boss clock; WB_SHIFT (local test servers only) moves it so a test can run inside a boss's window
const wbNow = () => Date.now() + (globalThis.__wbShift || 0);
const wbCycle = b => Math.floor((wbNow() - WB[b].off * 3600000) / WB_EVERY), wbUp = (b, c) => wbNow() < c * WB_EVERY + WB[b].off * 3600000 + WB_UP;
const GPG_D = "Guild Proving Grounds", PIT_D = "Ember Pit";
// v0.12.8: the Cinder Fields battleground, 5 against 5. Three braziers: a team holding one scores 1 point a second; a kill
// scores 10. First to BG_WIN, or the higher score after 12 minutes, wins. BG_MIN / BG_WAIT / BG_WIN can be lowered by
// local test servers only.
const BG_D = "Cinder Fields", BG_TEAM = 5, BG_TIME = 720000, BG_KILL = 10, BG_CAP = 5000;
const BG_PTS = [[2974, -67], [3000, -67], [3026, -67]], BG_SPAWN = { r: [3000, -104], b: [3000, -30] }, BG_EXIT = [-40, 24];
const PARTY_MAX = 5, SHARE_RANGE = 60, TRADE_RANGE = 25, GUILD_MAX = 50, DUEL_RANGE = 50, DUEL_TIME = 120000;
const ARENA = { x: -30, z: 40, r: 12 };
// Anti-cheat: legitimate teleport destinations (shrine, dungeon doors, waygates, boat, arena gate)
const TP = [[0, 6], [600, 8], [0, -121], [10, 88], [10, 47.5], [-1000, -116], [9, -31], [800, 6], [1000, 6], [1200, 6], [1400, 6], [1400, -56], [1400, -118], [1400, -176], [-960, -128], [1600, 6], [1600, -56], [1600, -120], [1600, -176], [62, -84], [1800, 6], [1800, -56], [1800, -120], [1800, -176], [-85, -102], [2000, 6], [2000, -56], [2000, -120], [2000, -176], [-1060, -14], [2200, 6], [2200, -56], [2200, -120], [2200, -176], [130, 24], [2400, 6], [2400, -56], [2400, -134], [2400, -214], [2400, -296], [-1120, -49], [2600, 6], [-70, 36], [2800, 6], [-52, 46], [3000, 6], [3000, -30], [3000, -104], [-40, 24], [-900, -38], [-1100, 118], [-30, 25]];
const MAX_SPEED = 24, BURST = 16, MAX_HITS_PER_SEC = 14;
// v0.15.0: server version, the newest client and the oldest client still allowed to connect
const SERVER_V = "0.17.0", CLIENT_LATEST = "0.17.0", CLIENT_MIN = "0.13.0";
// v0.16.1: position updates at full rate within NEAR_POS metres (and to party members), every FAR_POS ms beyond
const NEAR_POS = 240, FAR_POS = 3000;
// v0.16.2: the transaction log keeps the last TX_KEEP entries in pages of TX_PAGE
const TX_PAGE = 50, TX_KEEP = 2000;
// v0.15.2 boss loot: the same boss gives one player loot at most once in BL_CD (blocks fake "boss" kills being
// repeated), and at most BL_DAY boss loots a day
const BL_CD = 600000, BL_DAY = 60;
// v0.15.1: daily snapshots of everything the world server stores, under "bak/<day>/<key>", kept BAK_KEEP days
const BAK_KEEP = 7, bakDay = t => new Date(t).toISOString().slice(0, 10);
const vcmp = (a, b) => { const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number); for (let i = 0; i < 3; i++) { const d = (x[i] || 0) - (y[i] || 0); if (d) return d < 0 ? -1 : 1; } return 0; };
// v0.15.0: each connection may send RATE_PER messages a second on average, in bursts up to RATE_BURST; extra ones are
// dropped, and a connection that keeps flooding (RATE_KICK dropped within 10 s) is closed.
const RATE_PER = 40, RATE_BURST = 80, RATE_KICK = 200, STAT_WIN = 600000;
const hitCap = lvl => 350 + Math.max(1, lvl) * 30;
const inArena = s => s && Math.hypot(s.x - ARENA.x, s.z - ARENA.z) <= ARENA.r + 1;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const world = env.WORLD.get(env.WORLD.idFromName("main"));
    if (url.pathname === "/ws") {
      if (req.headers.get("Upgrade") !== "websocket") return new Response("Expected a WebSocket", { status: 426, headers: HDR });
      return world.fetch(req);
    }
    if (url.pathname === "/count") return world.fetch(new Request("https://world/count"));
    if (url.pathname === "/health") return world.fetch(new Request("https://world/health"));
    if (url.pathname === "/") return new Response("Joy Through Ruin world server is running.", { headers: HDR });
    return new Response("Not found", { status: 404, headers: HDR });
  },
  // Daily keep-alive so the free Supabase project never pauses for inactivity.
  async scheduled(event, env, ctx) {
    ctx.waitUntil(env.WORLD.get(env.WORLD.idFromName("main")).fetch(new Request("https://world/backup", { method: "POST" })).catch(() => {}));
    ctx.waitUntil(Promise.all([
      fetch(SB_URL + "/auth/v1/health", { headers: { apikey: SB_KEY } }),
      fetch(SB_URL + "/rest/v1/players?select=id&limit=1", { headers: { apikey: SB_KEY } }),
    ]).catch(() => {}));
  },
};

const num = v => (typeof v === "number" && isFinite(v) ? Math.round(v * 100) / 100 : 0);
const int = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.floor(typeof v === "number" && isFinite(v) ? v : 0)));
const str = (v, l) => (typeof v === "string" ? v.slice(0, l) : "");
const now0 = () => Date.now();
const txt = (v, l) => str(v, 400).replace(/[\u0000-\u001f\u007f]/g, "").trim().slice(0, l);
function clean(s) {
  return { x: num(s.x), z: num(s.z), y: num(s.y), f: num(s.f), m: s.m ? 1 : 0, a: str(s.a, 8), k: num(s.k) | 0,
    c: str(s.c, 12), l: num(s.l) | 0, w: str(s.w, 24), h: str(s.h, 24), b: str(s.b, 24), o: str(s.o, 24), d: s.d ? 1 : 0,
    hp: int(s.hp, 0, 1e6), mh: int(s.mh, 1, 1e6), r: str(s.r, 24), p: str(s.p, 12), lk: /^\d{5}$/.test(s.lk) ? s.lk : "", g: "",
    // v0.10.0 party frames: shielded, healing over time, and debuffs (poison, bleed, burn)
    access: s.access == null ? null : int(s.access,0,3), ab: s.ab ? 1 : 0, ho: s.ho ? 1 : 0, rs: int(s.rs, 0, 100), db: str(s.db, 40).split(",").filter(k => ["poison", "bleed", "burn"].includes(k)).join(",") };
}
const MK_TAX = 0.05, MK_LIFE = 3 * 864e5, MK_PER = 10, MK_MAX = 400, EMPTY = () => ({ items: {}, gold: 0 });
// v0.11.0: an item is a base id, or an instance "base#uid.e3.r4.gruby.n2.b" carrying its own record (b = soulbound)
const itemId = v => /^[a-z0-9_]{2,24}(#[a-z0-9_.]{1,64})?$/.test(String(v || "")) ? String(v) : "";
const isInst = id => id.includes("#"), isBound = id => /#[^#]*\.b(\.|$)/.test(id);
function cleanOffer(o) {
  const items = {};
  let n = 0;
  if (o && typeof o.items === "object") for (const k in o.items) {
    if (n >= 12) break;
    const id = itemId(k), c = int(o.items[k], 0, isInst(k) ? 1 : 99999);
    if (id && !isBound(id) && c > 0) { items[id] = c; n++; }
  }
  return { items, gold: int(o && o.gold, 0, 1e9) };
}

export class World extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.boot = Date.now(); this.stw = null; this.stwPrev = null; this.rl = new WeakMap(); this.curT = "?";
    this.mons = new Map();    // sid (world) or "instanceId:sid" (dungeon instance) -> {hp,max,dead,until,owner,dmg,x,z}
    // v0.10.0: private dungeon instances. One per party (or solo player), dungeon and difficulty.
    this.insts = new Map();   // instance id -> {d, hx, key, gate:{sid:1}, empty, created}
    this.ikey = new Map();    // "p<party>|dungeon|hx" or "u<uid>|dungeon|hx" -> instance id
    this.igrace = new Map();  // uid -> {id, until}: a player who drops out returns to the same instance
    this.isw = 0;
    this.parties = new Map(); // pid -> {leader, m:[uid]}
    this.rlk = new Map(); this.wb = {}; globalThis.__wbShift = Number(env.WB_SHIFT) || 0;
    this.bgq = []; this.bgs = new Map(); this.bgOf = new Map(); this.bgCfg = { min: Number(env.BG_MIN) || 3, wait: env.BG_WAIT != null ? Number(env.BG_WAIT) : 60000, win: Number(env.BG_WIN) || 600 }; // uid -> raid lockout {w: week, i: instance, b: [boss sids]}
    this.pof = new Map();     // uid -> pid
    this.inv = new Map();     // invitee uid -> inviter uid
    this.treq = new Map();    // target uid -> requester uid
    this.trades = new Map();  // tid -> {a,b,off:{},acc:{}}
    this.tof = new Map();     // uid -> tid
    this.seq = 1;
    this.lfg = new Map();     // queue entry id -> {id, m:[uid], roles:{uid:[role]}, ds:[dungeon], hx, t, pid, prop}
    this.lfgOf = new Map();   // uid -> entry id
    this.props = new Map();   // proposal id -> {id, es:[entry id], d, hx, as:{uid:role}, acc:{uid:1}, until}
    this.duels = new Map();   // uid -> {o, start}
    this.dreq = new Map();    // target uid -> requester uid
    this.mkt = null;          // player market {ls:[listings], os:[buy orders]}, loaded from storage when first used
    this.mc = new Map();      // cid -> pending market commit {k, u, ...}
    this.mcu = new Map();     // uid -> cid (one market action at a time)
    this.mres = new Map();    // lid/oid -> quantity reserved by pending commits
    this.ginv = new Map();    // invitee uid -> {gid, from}
    this.guilds = {};         // gid -> {n, tag, leader, motd, m:{uid:{n,r}}}
    this.soc = new Map();     // uid -> {fr:{uid:name}, bl:{uid:name}}  (friends and blocks, loaded on sign-in)
    this.commits = new Map(); // tid -> timeout for the final trade check
    ctx.blockConcurrencyWhile(async () => {
      this.guilds = (await ctx.storage.get("guilds")) || {};
      this.mutes = (await ctx.storage.get("mutes")) || {};
      this.mods = (await ctx.storage.get("mods")) || {};
      // v0.10.0: parties and dungeon instances survive the object hibernating while every player is idle
      const pt = await this.readSnapshot();
      if (pt) {
        this.seq = Math.max(this.seq, pt.seq || 1);
        for (const [pid, p] of pt.parties || []) { p.rc = null; this.parties.set(pid, p); for (const u of p.m) this.pof.set(u, pid); }
        for (const [id, I] of pt.insts || []) {
          this.insts.set(id, I);
          // bosses killed in an instance stay dead for the life of the instance
          for (const sid in I.gate || {}) this.mons.set(id + ":" + sid, { hp: 0, max: 1, dead: true, until: Infinity, rt: 999999, owner: null, dmg: {}, part: {}, x: 0, z: 0, thr: {} });
        }
        for (const [k, v] of pt.ikey || []) if (this.insts.has(v)) this.ikey.set(k, v);
        for (const [k, v] of pt.igrace || []) this.igrace.set(k, v);
        for (const b in pt.wb || {}) if (WB[b]) this.wb[b] = this.restoreBoss(pt.wb[b]);
        this.ptLast = JSON.stringify(pt); this.ptRestored = Date.now();
      }
    });
  }

  // ---------- guilds ----------
  gidOf(uid) { for (const g in this.guilds) if (this.guilds[g].m[uid]) return g; return null; }
  tagOf(uid) { const g = this.gidOf(uid); return g ? this.guilds[g].tag : ""; }
  async gsave() { await this.ctx.storage.put("guilds", this.guilds); }
  gview(gid) {
    const g = this.guilds[gid];
    if (!g) return null;
    const on = new Set(this.users().map(w => this.att(w).id));
    return { id: gid, n: g.n, tag: g.tag, leader: g.leader, motd: g.motd || "", gb: g.gb || null, m: Object.entries(g.m).map(([id, v]) => ({ id, n: v.n, r: v.r, on: on.has(id) })) };
  }
  gsend(gid) { const g = this.guilds[gid]; if (!g) return; const v = this.gview(gid); for (const u in g.m) this.to(u, { t: "guild", g: v }); }
  gsys(gid, m) { const g = this.guilds[gid]; if (g) for (const u in g.m) this.sys(u, "[Guild] " + m); }
  rank(gid, uid) { const g = this.guilds[gid]; return g && g.m[uid] ? g.m[uid].r : null; }

  // ---------- duels ----------
  duelEnd(uid, msg) {
    const d = this.duels.get(uid);
    if (!d) return;
    this.duels.delete(uid); this.duels.delete(d.o);
    for (const u of [uid, d.o]) this.to(u, { t: "duelend" });
    if (msg) this.all({ t: "sys", m: msg });
  }

  async fetch(req) {
    // reachable only from this Worker's own cron: the public routes above never forward /backup
    if (new URL(req.url).pathname === "/backup" && req.method === "POST") {
      const r = await this.backup(false);
      return new Response(JSON.stringify(r), { headers: { ...HDR, "content-type": "application/json" } });
    }
    if (new URL(req.url).pathname === "/health") {
      const w = this.statWin(), n = Object.values(w.t).reduce((a, x) => a + x.n, 0), ms = Object.values(w.t).reduce((a, x) => a + x.ms, 0);
      return new Response(JSON.stringify({ ok: true, v: SERVER_V, client: CLIENT_LATEST, online: this.users().length, up: Math.round((Date.now() - this.boot) / 1000), msgs: n, avgMs: n ? Math.round(ms / n * 100) / 100 : 0, errors: w.e, dropped: w.d, since: w.since }), { headers: { ...HDR, "content-type": "application/json", "cache-control": "no-store" } });
    }
    if (new URL(req.url).pathname === "/count") {
      return new Response(JSON.stringify({ online: this.users().length }), { headers: { ...HDR, "content-type": "application/json" } });
    }
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    (this.ac && this.ac.delete(server), server.serializeAttachment({ id: null }));
    return new Response(null, { status: 101, webSocket: client });
  }

  // ---------- helpers ----------
  att(w) { this.ac = this.ac || new WeakMap(); let a = this.ac.get(w); if (!a) { a = w.deserializeAttachment() || {}; this.ac.set(w, a); } return a; }
  users(except) { return this.ctx.getWebSockets().filter(w => w !== except && this.att(w).id); }
  sock(uid) { return this.users().find(w => this.att(w).id === uid); }
  byName(n) { n = String(n || "").toLowerCase(); return this.users().find(w => (this.att(w).n || "").toLowerCase() === n); }
  name(uid) { const w = this.sock(uid); return w ? this.att(w).n : "Someone"; }
  pos(uid) { const w = this.sock(uid); const s = w && this.att(w).s; return s ? s : null; }
  dist(a, b) { return a && b ? Math.hypot(a.x - b.x, a.z - b.z) : 1e9; }
  to(uid, msg) { const w = this.sock(uid); if (w) try { w.send(JSON.stringify(msg)); } catch (e) {} }
  all(msg, except) { const d = JSON.stringify(msg); for (const w of this.users(except)) try { w.send(d); } catch (e) {} }
  sys(uid, m) { this.to(uid, { t: "sys", m }); }
  // ----- social: friends, blocks, presence -----
  so(uid) { let x = this.soc.get(uid); if (!x) { x = { fr: {}, bl: {} }; this.soc.set(uid, x); } return x; }
  blocks(by, who) { const x = this.soc.get(by); return !!(x && x.bl[who]); }
  async soSave(uid) { await this.ctx.storage.put("soc:" + uid, this.so(uid)); }
  soSend(uid) { const x = this.so(uid), on = new Set(this.users().map(w => this.att(w).id));
    this.to(uid, { t: "soc", fr: Object.entries(x.fr).map(([id, n]) => ({ id, n, on: on.has(id) })), bl: Object.entries(x.bl).map(([id, n]) => ({ id, n })) }); }
  // memory can be cleared when the world server sleeps, so lists are reloaded from storage when missing
  async soLoad(uid) { if (!this.soc.has(uid)) this.soc.set(uid, Object.assign({ fr: {}, bl: {} }, (await this.ctx.storage.get("soc:" + uid)) || {})); return this.soc.get(uid); }
  async socAll() { for (const w of this.users()) { const id = this.att(w).id; if (id && !this.soc.has(id)) await this.soLoad(id); } }
  async presence(uid, n, on) { await this.socAll(); for (const w of this.users()) { const o = this.att(w).id, x = this.soc.get(o); if (o !== uid && x && x.fr[uid]) this.to(o, { t: "fon", id: uid, n, on }); } }
  muted(uid) { const u = this.mutes[uid]; return u && u > Date.now() ? Math.ceil((u - Date.now()) / 60000) : 0; }
  isMod(uid) { return !!this.mods[uid] || String(this.env.ADMINS || "").split(",").map(x => x.trim()).includes(uid); }
  // ----- v0.15.0 monitoring: message counts and handling times per type in 10-minute windows, errors, dropped messages -----
  statWin() { const now = Date.now(); if (!this.stw || now - this.stw.since >= STAT_WIN) { this.stwPrev = this.stw; this.stw = { since: now, t: {}, e: 0, d: 0 }; } return this.stw; }
  track(ty, ms) { const w = this.statWin(), k = String(ty || "?").slice(0, 12), x = w.t[k] || (w.t[k] = { n: 0, ms: 0, max: 0 }); x.n++; x.ms += ms; if (ms > x.max) x.max = ms; }
  async errLog(ws, raw, e) {
    this.statWin().e++;
    const a = ws ? this.att(ws) : {}, item = { t: Date.now(), u: a.id || "", ty: this.curT, m: String(e && e.message || e).slice(0, 200), st: String(e && e.stack || "").split("\n").slice(1, 4).map(x => x.trim()).join(" | ").slice(0, 400), len: typeof raw === "string" ? raw.length : 0 };
    console.error("jtr error", item.ty, item.m);
    try { await this.logPush("errs", item, 300); } catch (x) {}
  }
  rate(ws) {
    const now = Date.now(); let r = this.rl.get(ws);
    if (!r) { r = { tok: RATE_BURST, at: now, drop: 0, dropAt: now, told: 0 }; this.rl.set(ws, r); }
    r.tok = Math.min(RATE_BURST, r.tok + (now - r.at) / 1000 * RATE_PER); r.at = now;
    if (r.tok >= 1) { r.tok -= 1; return true; }
    this.statWin().d++;
    if (now - r.dropAt > 10000) { r.drop = 0; r.dropAt = now; }
    if (++r.drop >= RATE_KICK) { try { ws.close(4008, "Too many messages"); } catch (x) {} return false; }
    if (now - r.told > 10000) { r.told = now; try { ws.send(JSON.stringify({ t: "sys", m: "You are sending actions too fast; some were ignored." })); } catch (x) {} }
    return false;
  }
  // ----- v0.15.1 backups: copy every stored key to bak/<day>/<key>; keep BAK_KEEP days; restore single keys or prefixes -----
  async backup(force) {
    const day = bakDay(Date.now()), idx = (await this.ctx.storage.get("bakidx")) || [];
    if (!force && idx.some(b => b.day === day)) return { ok: true, day, skipped: true };
    let n = 0, bytes = 0, batch = {}, k = 0;
    const all = await this.ctx.storage.list();
    for (const [key, val] of all) {
      if (key.startsWith("bak/") || key === "bakidx" || key === "bakundo") continue;
      batch["bak/" + day + "/" + key] = val; n++; k++;
      try { bytes += JSON.stringify(val).length; } catch (e) {}
      if (k >= 100) { await this.ctx.storage.put(batch); batch = {}; k = 0; }
    }
    if (k) await this.ctx.storage.put(batch);
    const next = idx.filter(b => b.day !== day).concat([{ day, n, bytes, at: Date.now() }]).sort((a, b) => a.day < b.day ? -1 : 1);
    while (next.length > BAK_KEEP) { const old = next.shift(); await this.bakDrop(old.day); }
    await this.ctx.storage.put("bakidx", next);
    return { ok: true, day, n, bytes };
  }
  async bakDrop(day) {
    const keys = [...(await this.ctx.storage.list({ prefix: "bak/" + day + "/" })).keys()];
    for (let i = 0; i < keys.length; i += 100) await this.ctx.storage.delete(keys.slice(i, i + 100));
  }
  // put back keys from one day's snapshot (a single key, or every key under a prefix ending in ":"), then reload what is cached
  // the entries it replaces are kept first under bak/u<time>/ (an "undo point", itself restorable; the last 10 are kept)
  async restore(day, key) {
    const pre = "bak/" + day + "/", src = key.endsWith(":") ? await this.ctx.storage.list({ prefix: pre + key }) : new Map([[pre + key, await this.ctx.storage.get(pre + key)]]);
    const put = {}; let n = 0;
    for (const [bk, v] of src) { if (v === undefined) continue; put[bk.slice(pre.length)] = v; n++; }
    const ks = Object.keys(put), undo = "u" + Date.now(), keep = {};
    for (const x of ks) { const cur = await this.ctx.storage.get(x); if (cur !== undefined) keep["bak/" + undo + "/" + x] = cur; }
    const kk = Object.keys(keep);
    for (let i = 0; i < kk.length; i += 100) { const o = {}; for (const x of kk.slice(i, i + 100)) o[x] = keep[x]; await this.ctx.storage.put(o); }
    const ul = ((await this.ctx.storage.get("bakundo")) || []).concat([{ day: undo, from: day, key, n: kk.length, at: Date.now() }]);
    while (ul.length > 10) await this.bakDrop(ul.shift().day);
    await this.ctx.storage.put("bakundo", ul);
    this.lastUndo = undo;
    for (let i = 0; i < ks.length; i += 100) { const o = {}; for (const x of ks.slice(i, i + 100)) o[x] = put[x]; await this.ctx.storage.put(o); }
    if (put.guilds) this.guilds = put.guilds;
    if (put.mutes) this.mutes = put.mutes;
    if (put.mods) this.mods = put.mods;
    if (put.mkt) this.mkt = null;
    if (ks.some(x => x === "tx" || x.startsWith("txp:"))) this.txs = null;
    for (const x of ks) if (x.startsWith("soc:")) this.soc.delete(x.slice(4));
    return n;
  }
  isAdmin(uid) { return String(this.env.ADMINS || "").split(",").map(x => x.trim()).includes(uid); }
  // v0.16.2: the transaction log in pages of TX_PAGE entries ("txp:000001"...), newest page last
  async txLoad() {
    if (this.txs) return this.txs;
    const old = await this.ctx.storage.get("tx");
    if (Array.isArray(old)) {   // the log of v0.16.1 and earlier, or one put back by /restore
      const have = [...(await this.ctx.storage.list({ prefix: "txp:" })).keys()], seen = have.length ? Number(have[have.length - 1].slice(4)) : 0;
      const pages = {}; let no = seen;
      for (let i = 0; i < old.length; i += TX_PAGE) pages["txp:" + String(++no).padStart(6, "0")] = old.slice(i, i + TX_PAGE);
      const kk = Object.keys(pages); for (let i = 0; i < kk.length; i += 100) await this.ctx.storage.put(Object.fromEntries(kk.slice(i, i + 100).map(k => [k, pages[k]])));
      await this.ctx.storage.delete("tx");
    }
    const all = await this.ctx.storage.list({ prefix: "txp:" }), keys = [...all.keys()], last = keys[keys.length - 1];
    this.txs = { keys, no: last ? Number(last.slice(4)) : 0, page: last ? all.get(last) : [] };
    return this.txs;
  }
  async txAdd(e) {
    const T = await this.txLoad();
    if (!T.keys.length || T.page.length >= TX_PAGE) { T.no++; T.page = []; T.keys.push("txp:" + String(T.no).padStart(6, "0")); }
    T.page.push(e); await this.ctx.storage.put(T.keys[T.keys.length - 1], T.page);
    while (T.keys.length > TX_KEEP / TX_PAGE + 1) await this.ctx.storage.delete(T.keys.shift());
  }
  async txAll() { await this.txLoad(); return [...(await this.ctx.storage.list({ prefix: "txp:" })).values()].flat().sort((a, b) => (a.t || 0) - (b.t || 0)).slice(-TX_KEEP); }
  async logPush(key, item, cap) { const l = (await this.ctx.storage.get(key)) || []; l.push(item); while (l.length > cap) l.shift(); await this.ctx.storage.put(key, l); return l.length; }
  // ----- trades: deliveries are stored until each side confirms, so a disconnect can never lose or duplicate items -----
  // v0.9.14: every delivery that brings gold or items carries a receipt signed with RCPT_KEY (a Worker secret). The save
  // check in the database verifies it, so income from trades and the market is never refused as "too fast".
  async sign(msg) {
    const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(this.env.RCPT_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(msg)));
    return [...sig].map(b => b.toString(16).padStart(2, "0")).join("");
  }
  // Sign before the retryable transaction. No network sends, RNG or cache
  // mutations in its callback. Pending receipts remain replayable after restart.
  async settle(entries, { market, histories = [], lock } = {}) {
    for (const [uid,d] of entries) {
      const g = int(d.get && d.get.gold, 0, 1e12), i = Object.values((d.get && d.get.items) || {}).reduce((a, b) => a + int(b, 0, 1e9), 0);
      if (this.env.RCPT_KEY && (g > 0 || i > 0)) { const ts = Date.now(); d.rc = { t: d.tid, g, i, ts, s: await this.sign(`${uid}|${d.tid}|${g}|${i}|${ts}`) }; }
    }
    const ts = now0();
    const committed = await this.ctx.storage.transaction(async tx => {
      if (lock) {
        const previous = await tx.get(lock.key);
        if (JSON.stringify(previous) !== lock.before) throw Error("Lockout changed");
        await tx.put(lock.key, lock.next);
      }
      if (market) {
        const current = await tx.get("mkt");
        if ((current?.rev || 0) !== (market.rev || 0)) throw Error("Market changed");
        await tx.put("mkt", { ...market, rev: (market.rev || 0) + 1 });
      }
      const rows = [];
      for (const [uid,d] of entries) {
        const key = "pend:" + uid, pending = await tx.get(key) || [];
        const old = pending.find(x => x.tid === d.tid);
        if (!old) await tx.put(key, [...pending, d]);
        rows.push([uid, old || d, !!old]);
      }
      for (const [uid,item] of histories) {
        const key = "mh:" + uid, history = await tx.get(key) || [];
        await tx.put(key, [...history, {t:ts,...item}].slice(-40));
      }
      return rows;
    });
    if (market) this.mkt = {...market, rev: (market.rev || 0) + 1};
    // A notification/log failure must never turn a successful commit into a cancellation.
    for (const [uid,d,duplicate] of committed) {
      try { this.to(uid, {...d,t:"tdone"}); } catch (err) { console.error("Delivery queued",err); }
      if (!duplicate) try {
        await this.txAdd({ t: Date.now(), u: uid, tid: d.tid, n: d.n || "", mk: d.mk || "trade", give: d.give, get: d.get });
      } catch (err) { console.error("Settlement log failed",err); }
    }
    if (market) this.all({ t:"mchg" });
  }

  // ----- v0.15.2 boss loot, rolled on the server -----
  // Checks that the kill fits the boss (its full health, and raid, guild and world bosses only where they live),
  // applies each player's lockouts, rolls with the game's own chances for that player's class, and delivers the loot
  // with a signed receipt. Gear arrives as its base id; the client gives it its random stats, as it always has.
  bossRoll(B, ty, cls, hx) {
    const items = {}, add = (id, n) => { if (id && LOOTIT[id]) items[id] = (items[id] || 0) + (n || 1); };
    const R = Math.random, pick = a => a[Math.floor(R() * a.length)], me = id => !!(LOOTIT[id] && LOOTIT[id][1].includes(cls));
    const cat = id => (LOOTIT[id] ? LOOTIT[id][0] : ""), P0 = B.p, k = hx ? 1.5 : 1, pool = B.loot || [], out = [];
    if (pool.length) {
      if (!B.cls) out.push(pick(pool));
      else {
        const W = pool.filter(id => cat(id) === "weapon"), A = pool.filter(id => cat(id) === "armour"), C = pool.filter(id => cat(id) === "acc"), X = pool.filter(id => cat(id) === "special");
        const myW = W.filter(me), myA = A.filter(me), myC = C.filter(me), offW = W.filter(id => !me(id));
        if (X.length && R() < Math.min(1, (P0.special || 0) * k)) out.push(pick(X));
        else if (myW.length) out.push(pick(myW));
        if (myA.length && ((!myW.length && !out.length) || R() < Math.min(1, P0.armour * k))) out.push(pick(myA));
        if (myC.length && (!out.length || R() < Math.min(1, P0.acc * k))) out.push(pick(myC));
        if (offW.length && R() < Math.min(1, P0.rare * k)) out.push(pick(offW));
        if (!out.length) out.push(pick(pool));
      }
    }
    for (const id of out) add(id);
    if (B.dl) add(B.dl[0], B.dl[1]);
    for (const [id, ch] of B.sp || []) if (R() < ch) add(id);
    if (hx) { for (const [id, ch] of B.hx || []) { if (cat(id) === "weapon" && !me(id)) continue; if (R() < ch) add(id); } add("emberheart"); }
    if (B.wb && B.wbr && R() < 0.03) add(B.wbr);
    return items;
  }
  async bossLoot(by, ty, o) {
    const B = BOSSES[ty]; if (!B) return;
    const I = o.I || null, d = I ? I.d : null;
    if (B.wb ? !o.wb : o.wb) return;
    if ((o.max || 0) < B.hp * 0.9) return;
    if (B.raid && d !== RAID_D) return;
    if (B.gb && d !== GPG_D) return;
    const hx = !!(I && I.hx), now = Date.now(), day = Math.floor(now / 864e5), wk = weekNo();
    for (const u of by) {
      const w = this.sock(u); if (!w) continue;
      const cls = String((this.att(w).s && this.att(w).s.c) || ""), k = "blk:" + u;
      const previous = await this.ctx.storage.get(k), before = JSON.stringify(previous);
      let L = previous || {};
      if (L.d !== day) { L.d = day; L.n = 0; L.wb = {}; }
      if (L.w !== wk) { L.w = wk; L.r = {}; L.gb = 0; }
      L.cd = L.cd || {}; for (const t in L.cd) if (now - L.cd[t] > BL_CD) delete L.cd[t];
      const why = B.raid && L.r[ty] ? `You already looted ${B.n} this week.` : B.wb && L.wb[ty] ? `You already looted ${B.n} today.` : B.gb && L.gb ? `Your loot from ${B.n} this week is already taken.` : L.cd[ty] ? `${B.n} gave you loot a few minutes ago.` : L.n >= BL_DAY ? "You have had the most boss loot for today." : "";
      if (why) { if (!B.raid && !B.wb && !B.gb) this.to(u, { t: "sys", m: why + " No loot this time." }); continue; }
      const items = this.bossRoll(B, ty, cls, hx);
      if (B.raid) L.r[ty] = 1; if (B.wb) L.wb[ty] = 1; if (B.gb) L.gb = 1;
      L.cd[ty] = now; L.n++;
      const lock = { key:k, before, next:L };
      if (!Object.keys(items).length) { await this.settle([], {lock}); continue; }
      const tid = "bl" + now.toString(36) + "_" + (this.seq++) + "_" + u.slice(0, 8);
      await this.settle([[u, { tid, n: B.n, mk: "boss", ty, hx: hx ? 1 : 0, give: { items: {}, gold: 0 }, get: { items, gold: 0 } }]], {lock});
    }
  }

  // ----- v0.11.2 reward inbox: rewards that fit neither the bag nor the bank wait here, on the server, until claimed -----
  // Entries: { iid, src, n, items, gold, ts, sv }. sv = 1 when the server itself paid the reward (trade, market,
  // compensation); only those carry a signed receipt when claimed. Claiming moves an entry into the delivery queue in
  // one storage write, so a reward is never lost or paid twice.
  ibxItems(v, cap) {
    const o = {}; let k = 0;
    for (const [id, n] of Object.entries(v && typeof v === "object" ? v : {})) {
      const i = itemId(id), c = int(n, 0, cap); if (!i || !c) continue; o[i] = c; if (++k >= 30) break;
    }
    return o;
  }
  async ibxSend(uid, init, nw) {
    const l = (await this.ctx.storage.get("ibx:" + uid)) || [];
    this.to(uid, { t: "ibx", init: init ? 1 : 0, nw: nw ? 1 : 0, l: l.map(e => ({ iid: e.iid, src: e.src, n: e.n || "", items: e.items, gold: e.gold || 0, ts: e.ts, bg: e.bg || e.mk === "boss" ? 1 : undefined })) });
  }
  async ibxPut(uid, e) {   // used for compensation; trade and market overflow goes through "tack"
    const k = "ibx:" + uid, l = (await this.ctx.storage.get(k)) || [];
    if (l.some(x => x.iid === e.iid)) return true;
    if (l.length >= 300) return false;
    l.push(e); await this.ctx.storage.put(k, l); return true;
  }

  // ----- player market: every change of hands goes through settle(), so it survives disconnects and reaches offline sellers -----
  async mkLoad() { if (!this.mkt) this.mkt = Object.assign({ ls: [], os: [] }, (await this.ctx.storage.get("mkt")) || {}); return this.mkt; }
  async marketWrite(fn) {
    const work = (this.marketTail || Promise.resolve()).then(fn);
    this.marketTail = work.catch(() => {});
    return work;
  }
  async commitMarket(M, rows, history) {
    await this.settle(rows, {market:M, histories:history});
  }
  avail(x) { return x.n - (this.mres.get(x.lid || x.oid) || 0); }
  async mkSweep() { // expire individually so each refund and removal are indivisible
    const cut = now0() - MK_LIFE, previous = await this.mkLoad();
    for (const x of [...previous.ls, ...previous.os]) {
      const ref = x.lid || x.oid;
      if (x.t >= cut || this.mres.get(ref)) continue;
      const M = structuredClone(await this.mkLoad()), list = x.lid ? M.ls : M.os;
      const i = list.findIndex(y => (y.lid || y.oid) === ref);
      if (i < 0) continue;
      list.splice(i, 1);
      const gold = x.lid ? 0 : x.n * x.p, mk = x.lid ? "expired" : "oexpired";
      const d = {tid:"mx:"+ref, give:EMPTY(), get:{items:x.lid ? {[x.id]:x.n} : {},gold}, n:"the Ember Exchange",mk,id:x.id,q:x.n};
      await this.commitMarket(M, [[x.u,d]], [[x.u,{k:mk,id:x.id,n:x.n,g:gold}]]);
    }
  }
  async mkState(uid) { const M = await this.mkLoad();
    this.to(uid, { t: "mstate", ls: M.ls.map(L => ({ lid: L.lid, sn: L.sn, id: L.id, n: this.avail(L), p: L.p, t: L.t, mine: L.u === uid })).filter(L => L.n > 0 || L.mine),
      os: M.os.map(O => ({ oid: O.oid, bn: O.bn, id: O.id, n: this.avail(O), p: O.p, t: O.t, mine: O.u === uid })).filter(O => O.n > 0 || O.mine), h: ((await this.ctx.storage.get("mh:" + uid)) || []).slice(-20).reverse(), tax: MK_TAX, life: MK_LIFE }); }
  mcStart(uid, c, give, get) { const cid = "c" + (this.seq++) + "_" + now0().toString(36); c.u = uid; this.mc.set(cid, c); this.mcu.set(uid, cid);
    if (c.ref) this.mres.set(c.ref, (this.mres.get(c.ref) || 0) + c.n);
    c.timer = setTimeout(() => { if (this.mc.get(cid) === c) { this.mcEnd(cid); this.sys(uid, "The market did not hear back in time. Nothing changed hands."); } }, 10000);
    this.to(uid, { t: "mcommit", cid, k: c.k, id: c.id, q: c.n, give, get }); }
  mcEnd(cid) { const c = this.mc.get(cid); if (!c) return null; clearTimeout(c.timer); this.mc.delete(cid); if (this.mcu.get(c.u) === cid) this.mcu.delete(c.u);
    if (c.ref) { const r = (this.mres.get(c.ref) || 0) - c.n; if (r > 0) this.mres.set(c.ref, r); else this.mres.delete(c.ref); } return c; }

  // ---------- dungeon instances ----------
  idle() { return int(Number(this.env.INST_IDLE_MS) || 600000, 1000, 864e5); }
  mk(a, sid) { return a && a.inst ? a.inst + ":" + sid : sid; }            // monster key for the sender's instance
  kInst(key) { return typeof key === "string" ? key.slice(0, key.indexOf(":")) : null; }
  kSid(key) { return typeof key === "string" ? +key.slice(key.indexOf(":") + 1) : key; }
  room(inst, msg, except) { const d = JSON.stringify(msg); for (const w of this.users(except)) if ((this.att(w).inst || null) === (inst || null)) try { w.send(d); } catch (e) {} }
  roomPos(a, me, s, except) {
    const d = JSON.stringify({ t: "s", id: me, s }), now = Date.now(), p = this.partyOf(me);
    this.fpos = this.fpos || new Map();
    const far = now - (this.fpos.get(me) || 0) >= FAR_POS; if (far) this.fpos.set(me, now);
    let near = 0;
    for (const w of this.users(except)) {
      const b = this.att(w); if ((b.inst || null) !== (a.inst || null)) continue;
      const q = b.s, close = !!q && Math.abs(q.x - s.x) <= NEAR_POS && Math.abs(q.z - s.z) <= NEAR_POS && Math.hypot(q.x - s.x, q.z - s.z) <= NEAR_POS;
      if (close) near++;
      if (!far && !close && !(p && p.m.includes(b.id))) continue;
      if (b.sb) this.posQ(w, me, s); else try { w.send(d); } catch (e) {}
    }
    // how often this player should send: five a second with someone in view, once a second when alone (told on change)
    const r = near ? 5 : 1; this.prate = this.prate || new Map();
    if (this.prate.get(me) !== r) { this.prate.set(me, r); try { except.send(JSON.stringify({ t: "pr", r })); } catch (e) {} }
  }
  // v0.16.1: positions for v0.16.1+ clients go out together every 100 ms, one frame per player instead of one per mover
  posQ(w, id, s) {
    this.pq = this.pq || new Map(); let q = this.pq.get(w); if (!q) { q = new Map(); this.pq.set(w, q); }
    q.set(id, s);
    if (!this.pqT) this.pqT = setTimeout(() => this.posFlush(), 100);
  }
  posFlush() {
    this.pqT = null; const pq = this.pq; this.pq = new Map(); if (!pq || !pq.size) return;
    const byId = new Map(); for (const w of this.users()) byId.set(this.att(w).id, w);
    for (const [w, q] of pq) {
      const b = this.att(w); if (!b.id) continue;
      const l = [];
      for (const [id, s] of q) { const sw = byId.get(id); if (sw && (this.att(sw).inst || null) === (b.inst || null)) l.push([id, s]); }   // no ghosts of players who left or moved away
      if (l.length) try { w.send(JSON.stringify({ t: "sb", l })); } catch (e) {}
    }
  }
  roomOf(uid) { const w = this.sock(uid); return w ? this.att(w).inst || null : null; }
  members(inst) { return this.users().filter(w => this.att(w).inst === inst); }
  isweep(force) {
    // after a restart, members of restored parties who have not come back within two minutes leave their party
    if (this.ptRestored && Date.now() - this.ptRestored > 120000) {
      this.ptRestored = 0;
      for (const [u] of [...this.pof]) if (!this.sock(u)) this.leaveParty(u, "left the game");
    }
    const now = Date.now(); if (!force && now - this.isw < 15000) return; this.isw = now;
    for (const [u, g] of this.igrace) if (g.until < now) this.igrace.delete(u);
    for (const [id, I] of this.insts) {
      if (this.members(id).length) { I.empty = 0; continue; }
      if (!I.empty) { I.empty = now; continue; }
      if (now - I.empty < this.idle()) continue;
      this.insts.delete(id); for (const [k, v] of this.ikey) if (v === id) this.ikey.delete(k);
      for (const k of [...this.mons.keys()]) if (this.kInst(k) === id) this.mons.delete(k);
    }
  }
  visList(inst, except) { return this.users(except).map(w => this.att(w)).filter(b => (b.inst || null) === (inst || null)).map(b => ({ id: b.id, n: b.n, s: b.s })); }
  setRoom(ws, a, inst) {
    const old = a.inst || null; if (old === (inst || null)) return;
    a.inst = inst || null; ws.serializeAttachment(a);
    this.room(old, { t: "hide", id: a.id }, ws);        // players in the old place stop seeing this player
    for (const [k, e] of this.mons) if (e.owner === a.id && !e.dead && this.kInst(k) === old) { e.owner = null; e.hp = e.max; e.dmg = {}; this.room(old, { t: "mhp", id: this.kSid(k), hp: e.hp, o: null }); }
  }

  // ---------- threat (v0.10.0) ----------
  // Every monster keeps a threat table: damage (x2 for warriors, more in Shield Wall; half for summons), healing
  // (half, spread over the fights of the player healed), taunts. The monster attacks the player at the top; a new
  // player takes it over only with 10% more threat than the current target. Taunt forces the target for 4 seconds.
  addThr(e, u, v) { if (!(v > 0)) return; e.thr = e.thr || {}; e.thr[u] = (e.thr[u] || 0) + v; }
  pickAgg(key, e) {
    if (e.dead) return;
    const inst = this.kInst(key), now = Date.now();
    const ok = u => { const w = this.sock(u); const b = w && this.att(w); return b && (b.inst || null) === (inst || null) && b.s && !b.s.d && this.dist(b.s, e.seen ? e : b.s) <= 60; };
    let top = null;
    if (e.taunt && e.taunt.until > now && ok(e.taunt.u)) top = e.taunt.u;
    else {
      const cur = e.agg && ok(e.agg) ? e.agg : null, cv = cur ? (e.thr || {})[cur] || 0 : 0;
      let best = cur, bv = cv * 1.1;
      for (const [u, v] of Object.entries(e.thr || {})) if (u !== cur && v > bv && ok(u)) { best = u; bv = v; }
      top = best || (e.owner && ok(e.owner) ? e.owner : null);
    }
    if (top !== e.agg) { e.agg = top; this.room(inst, { t: "magg", id: this.kSid(key), u: top }); }
    // the threat list for target frames, at most once a second; a change inside that second is sent when it ends
    const send = () => {
      e.thrT = Date.now(); e.thrQ = false;
      const l = Object.entries(e.thr || {}).sort((x, y) => y[1] - x[1]).slice(0, 5), mx = l.length ? l[0][1] : 1;
      this.room(inst, { t: "mthr", id: this.kSid(key), l: l.map(([u, v]) => [u, Math.round(v / mx * 100)]) });
    };
    if (!e.thrT || now - e.thrT > 1000) send();
    else if (!e.thrQ) { e.thrQ = true; setTimeout(() => { if (e.thrQ) send(); }, 1000 - (now - e.thrT) + 20); }
  }
  thrReset(e) { e.thr = {}; e.agg = null; e.taunt = null; e.thrQ = false; }

  // ---------- monsters ----------
  mon(sid, max) {
    let e = this.mons.get(sid);
    const now = Date.now();
    if (!e) { e = { hp: max, max, dead: false, until: 0, owner: null, dmg: {}, x: 0, z: 0 }; this.mons.set(sid, e); }
    if (e.dead && now >= e.until) { e.dead = false; e.hp = e.max; e.dmg = {}; e.part = {}; e.owner = null; e.seen = false; this.thrReset(e); }
    if (!e.part) e.part = {};
    return e;
  }
  // v0.9.14: who took part in a fight: damage, tanking (damage taken), healing and crowd control, with the last time
  part(e, uid, k, v) { const p = e.part[uid] || (e.part[uid] = { d: 0, t: 0, h: 0, c: 0, last: 0 }); p[k] += v; p.last = Date.now(); }
  // a player is credited for a kill only if they did something real in the last 2 minutes and are near the monster
  eligible(e, where) {
    const now = Date.now(), need = Math.max(1, e.max * 0.01), out = [];
    for (const [u, p] of Object.entries(e.part || {})) {
      if (now - p.last > 120000) continue;
      if (p.d + p.t + p.h < need && p.c < 1) continue;
      if (this.dist(this.pos(u), where) > SHARE_RANGE) continue;
      out.push(u);
    }
    return out;
  }
  monList(inst) {
    const now = Date.now(), out = [];
    for (const [key, e] of this.mons) {
      if ((this.kInst(key) || null) !== (inst || null)) continue;
      const sid = this.kSid(key);
      if (e.dead && now >= e.until) { this.mons.delete(key); continue; }
      if (e.dead) out.push([sid, 0, e.max, Math.min(999999, Math.ceil((e.until - now) / 1000)), null]);
      else if (e.owner || e.hp < e.max) out.push([sid, Math.ceil(e.hp), e.max, 0, e.owner]);
    }
    return out;
  }
  release(uid) {
    for (const [key, e] of this.mons) if (e.owner === uid && !e.dead) {
      e.owner = null; e.hp = e.max; e.dmg = {}; this.thrReset(e);
      this.room(this.kInst(key), { t: "mhp", id: this.kSid(key), hp: e.hp, o: null });
    }
  }

  // Long fights can hold many small contributions. Keep the compact party
  // record compatible with older worlds and persist overflow in the same write.
  async readSnapshot() {
    const pt = await this.ctx.storage.get("pt");
    if (!pt?.wbPages) return pt;
    const parts = [];
    for (let i=0;i<pt.wbPages;i++) parts.push(await this.ctx.storage.get("wbc:"+i));
    pt.wb = JSON.parse(parts.join(""));
    delete pt.wbPages;
    return pt;
  }
  async writeSnapshot(pt) {
    const credits = JSON.stringify(pt.wb);
    if (credits.length < 24000) return this.ctx.storage.put("pt",pt);
    const compact = {};
    for (const [b,e] of Object.entries(pt.wb)) compact[b] = {...e,credit:{}};
    const data = {pt:{...pt,wb:compact,wbPages:Math.ceil(credits.length/48000)}};
    for (let i=0;i<data.pt.wbPages;i++) data["wbc:"+i] = credits.slice(i*48000,(i+1)*48000);
    await this.ctx.storage.put(data);
  }
  async ptSave(ty) {
    if (["s", "ping", "wbhit", "wbtank", "hack"].includes(ty) && Date.now() - (this.ptAt || 0) < 1000 && !Object.values(this.wb).some(e => e.dead && !e.sv)) return;   // frequent and small: at most once a second; a boss's death is saved at once
    const pt = { seq: this.seq, parties: [...this.parties].map(([k, p]) => [k, Object.assign({}, p, { rc: null })]), insts: [...this.insts], ikey: [...this.ikey], igrace: [...this.igrace], wb: this.wbSnap() }, j = JSON.stringify(pt);
    this.ptAt = Date.now();
    if (j !== this.ptLast) { await this.writeSnapshot(pt); this.ptLast = j; }
    for (const b in this.wb) if (this.wb[b].dead) this.wb[b].sv = 1;
  }

  // ---------- parties ----------
  async rlGet(uid) {
    let l = this.rlk.get(uid);
    if (!l) l = (await this.ctx.storage.get("rlk:" + uid)) || null;
    if (!l || l.w !== weekNo()) l = { w: weekNo(), i: null, b: [] };
    this.rlk.set(uid, l); return l;
  }
  wbGet(b) { const c = wbCycle(b); let e = this.wb[b]; if (!e || e.c !== c) e = this.wb[b] = { c, hp: WB[b].max, max: WB[b].max, dead: false, credit: {}, bc: 0 }; return e; }
  restoreBoss(saved) {
    // Old snapshots have no timestamps. Preserve boss health without reviving stale credit.
    return {c:saved.c, hp:saved.hp, max:saved.max, dead:saved.dead, bc:0, credit:saved.credit || {}};
  }
  wbSnap() {
    const out = {};
    for (const [b,e] of Object.entries(this.wb)) {
      out[b] = {c:e.c,hp:e.hp,max:e.max,dead:e.dead,credit:e.dead ? {} : e.credit};
    }
    return out;
  }
  wbCredit(e, uid, amount, now) {
    if (!(amount > 0)) return;
    const q = e.credit[uid] ||= [];
    q.push([now, amount]);
    // Only the shortest recent suffix covering the threshold can affect future eligibility.
    let sum = 0, i = q.length;
    while (i && sum < e.max * .005 && now - q[i-1][0] < 180000) sum += q[--i][1];
    if (i) q.splice(0,i);
  }
  wbEligible(e, now) {
    return Object.keys(e.credit).filter(uid => e.credit[uid].reduce(
      (n,[t,v]) => n + (now-t < 180000 ? v : 0),0) >= e.max * .005);
  }
  wbList() { return Object.keys(WB).map(b => { const e = this.wbGet(b); return [b, e.c, Math.ceil(e.hp), e.max, e.dead ? 1 : 0]; }); }
  // ----- the Cinder Fields battleground -----
  bgMatch() {
    const now = Date.now(), C = this.bgCfg;
    this.bgq = this.bgq.filter(q => this.sock(q.u) && !this.bgOf.has(q.u));
    if (this.bgq.length < 2 * C.min) return;
    if (this.bgq.length < 2 * BG_TEAM && now - this.bgq[0].t < C.wait) return;
    const n = Math.min(2 * BG_TEAM, this.bgq.length - (this.bgq.length % 2)), pick = this.bgq.splice(0, n).sort((x, y) => y.l - x.l);
    const id = "bg" + (this.seq++) + "_" + now.toString(36), teams = {}, names = {};
    pick.forEach((q, i) => { teams[q.u] = (i % 4 === 0 || i % 4 === 3) ? "r" : "b"; names[q.u] = this.name(q.u); });   // levels spread evenly: r b b r r b b r ...
    this.insts.set(id, { d: BG_D, hx: 0, key: "bg|" + id, gate: {}, empty: 0, created: now });
    const M = { id, teams, names, s: { r: 0, b: 0 }, own: [null, null, null], cap: [null, null, null], start: now, end: now + BG_TIME, last: now, k: {} };
    this.bgs.set(id, M);
    for (const u in teams) { this.bgOf.set(u, id); const sp = BG_SPAWN[teams[u]]; this.to(u, { t: "bgstart", id, team: teams[u], teams, names, x: sp[0], z: sp[1], end: M.end, win: C.win }); }
  }
  bgState(M) { return { t: "bgst", s: M.s, own: M.own, cap: M.cap.map(c => c ? [c.tm, Math.min(1, (Date.now() - c.t) / BG_CAP)] : null), end: M.end, n: { r: Object.values(M.teams).filter(x => x === "r").length, b: Object.values(M.teams).filter(x => x === "b").length } }; }
  bgTick(id, force) {
    const M = this.bgs.get(id); if (!M) return;
    const now = Date.now(); if (!force && now - M.last < 1000) return;
    const dt = (now - M.last) / 1000; M.last = now;
    M.own.forEach(o => { if (o) M.s[o] += dt; });
    BG_PTS.forEach(([x, z], i) => {
      let r = 0, b = 0;
      for (const u in M.teams) { const w = this.sock(u), a = w && this.att(w); if (!a || a.inst !== id || !a.s || a.s.dead) continue; if (Math.hypot(a.s.x - x, a.s.z - z) <= 7) { if (M.teams[u] === "r") r++; else b++; } }
      const tm = r > b ? "r" : b > r ? "b" : null;
      if (!tm || tm === M.own[i]) { M.cap[i] = null; return; }
      if (!M.cap[i] || M.cap[i].tm !== tm) M.cap[i] = { tm, t: now };
      else if (now - M.cap[i].t >= BG_CAP) { M.own[i] = tm; M.cap[i] = null; this.room(id, { t: "bgev", m: `${tm === "r" ? "Red" : "Blue"} team took the ${["west", "centre", "east"][i]} brazier!` }); }
    });
    M.s.r = Math.min(this.bgCfg.win, M.s.r); M.s.b = Math.min(this.bgCfg.win, M.s.b);
    if (M.s.r >= this.bgCfg.win || M.s.b >= this.bgCfg.win || now >= M.end) { this.bgEnd(M); return; }
    this.room(id, Object.assign(this.bgState(M), { s: { r: Math.floor(M.s.r), b: Math.floor(M.s.b) } }));
  }
  bgEnd(M, why) {
    const win = M.s.r === M.s.b ? null : M.s.r > M.s.b ? "r" : "b", s = { r: Math.floor(M.s.r), b: Math.floor(M.s.b) };
    for (const u in M.teams) { this.bgOf.delete(u); this.to(u, { t: "bgend", win, s, team: M.teams[u], why: why || "", k: M.k[u] || 0 }); }
    this.bgs.delete(M.id);
  }
  bgLeave(uid, why) {
    const id = this.bgOf.get(uid), M = id && this.bgs.get(id); this.bgq = this.bgq.filter(q => q.u !== uid);
    if (!M) return; this.bgOf.delete(uid); const tm = M.teams[uid]; delete M.teams[uid];
    this.room(id, { t: "bgev", m: `${M.names[uid] || "A player"} ${why}.` });
    const left = Object.values(M.teams);
    if (!left.includes("r") || !left.includes("b")) { if (left.length) { M.s[tm] = 0; this.bgEnd(M, "The other team has no players left."); } else this.bgs.delete(M.id); return; }
    this.room(id, this.bgState(M));
  }
  partyOf(uid) { const p = this.pof.get(uid); return p ? this.parties.get(p) : null; }
  partySend(pid) {
    const p = this.parties.get(pid);
    if (!p) return;
    const msg = { t: "party", id: pid, leader: p.leader, m: p.m.map(u => ({ id: u, n: this.name(u) })), roles: p.roles || {}, hx: p.hx ? 1 : 0, raid: p.raid ? 1 : 0, rc: p.rc ? { ans: p.rc.ans, left: Math.max(0, Math.round((p.rc.until - Date.now()) / 1000)) } : null };
    for (const u of p.m) this.to(u, msg);
  }
  // ---------- dungeon finder ----------
  lfgStatus(e) {
    const msg = { t: "lfgst", q: true, ds: e.ds, hx: e.hx, since: e.t, n: this.lfg.size, prop: !!e.prop };
    for (const u of e.m) this.to(u, msg);
  }
  lfgDrop(eid, why) {
    const e = this.lfg.get(eid); if (!e) return;
    this.lfg.delete(eid); for (const u of e.m) { if (this.lfgOf.get(u) === eid) this.lfgOf.delete(u); this.to(u, { t: "lfgst", q: false, why: why || "" }); }
  }
  lfgFind() {   // oldest entry first; try to build a full group for one of its dungeons
    const es = [...this.lfg.values()].filter(e => !e.prop).sort((x, y) => x.t - y.t);
    for (const first of es) for (const d of first.ds) {
      const pool = es.filter(e => e !== first && e.hx === first.hx && e.ds.includes(d));
      const pick = [first], need = Object.assign({}, LFG_NEED);
      const assign = (list, as) => {   // give every member one of their roles so the needs are met exactly
        const us = list.flatMap(e => e.m.map(u => [u, e.roles[u] || []]));
        const go = (i, left) => {
          if (i === us.length) return Object.values(left).every(v => v === 0) ? {} : null;
          for (const r of us[i][1]) if (left[r] > 0) { left[r]--; const rest = go(i + 1, left); left[r]++; if (rest) return Object.assign(rest, { [us[i][0]]: r }); }
          return null;
        };
        if (us.length > LFG_SIZE) return null;
        if (us.length < LFG_SIZE) {   // partial: just check the roles so far fit
          const fit = (i, left) => i === us.length || us[i][1].some(r => { if (left[r] > 0) { left[r]--; const ok = fit(i + 1, left); left[r]++; return ok; } return false; });
          return fit(0, Object.assign({}, need)) ? "partial" : null;
        }
        return go(0, Object.assign({}, need));
      };
      if (!assign(pick)) continue;
      const grow = (i, cur) => {
        const r = assign(cur);
        if (r && r !== "partial") return { list: cur, as: r };
        if (!r) return null;
        for (let j = i; j < pool.length; j++) { const res = grow(j + 1, cur.concat([pool[j]])); if (res) return res; }
        return null;
      };
      const g = grow(0, pick);
      if (g) { this.lfgPropose(g.list, d, first.hx, g.as); return this.lfgFind(); }
    }
  }
  lfgPropose(list, d, hx, as) {
    const id = "g" + this.seq++, until = Date.now() + LFG_ACCEPT;
    const P = { id, es: list.map(e => e.id), d, hx, as, acc: {}, until };
    this.props.set(id, P);
    for (const e of list) { e.prop = id; for (const u of e.m) this.to(u, { t: "lfgprop", id, d, hx, role: as[u], sec: LFG_ACCEPT / 1000, m: Object.keys(as).map(u => ({ n: this.name(u), r: as[u] })) }); }
    setTimeout(() => this.lfgDecide(id, true), LFG_ACCEPT + 500);
  }
  lfgDecide(id, timeUp, decliner) {
    const P = this.props.get(id); if (!P) return;
    const us = Object.keys(P.as);
    if (!decliner && !timeUp && !us.every(u => P.acc[u])) return;
    this.props.delete(id);
    const out = decliner ? [decliner] : us.filter(u => !P.acc[u]);
    if (out.length) {   // someone declined or did not answer: they leave the queue, everyone else goes back in it
      for (const eid of P.es) {
        const e = this.lfg.get(eid); if (!e) continue; e.prop = null;
        if (e.m.some(u => out.includes(u))) this.lfgDrop(eid, out.includes(e.m[0]) && e.m.length === 1 ? "You declined or did not answer, so you left the queue." : "A member of your group declined, so your group left the queue.");
        else { for (const u of e.m) this.sys(u, "Someone declined the group. You keep your place in the queue."); this.lfgStatus(e); }
      }
      this.lfgFind();
      return;
    }
    // everyone accepted: one party (a queued party is kept and the others join it), roles and difficulty set, then in
    const es = P.es.map(k => this.lfg.get(k)).filter(Boolean);
    for (const e of es) { this.lfg.delete(e.id); for (const u of e.m) this.lfgOf.delete(u); }
    const keep = es.find(e => e.pid && this.parties.get(e.pid));
    let pid;
    if (keep) pid = keep.pid;
    else { const lead = us.find(u => P.as[u] === "tank") || us[0]; for (const u of [lead]) if (this.pof.get(u)) this.leaveParty(u, "joined a dungeon finder group"); pid = "p" + this.seq++; this.parties.set(pid, { leader: lead, m: [lead], roles: {}, hx: 0 }); this.pof.set(lead, pid); }
    const p = this.parties.get(pid);
    for (const u of us) if (!p.m.includes(u)) { if (this.pof.get(u)) this.leaveParty(u, "joined a dungeon finder group"); p.m.push(u); this.pof.set(u, pid); }
    p.roles = Object.assign(p.roles || {}, P.as); p.hx = P.hx ? 1 : 0; p.lfg = P.d;
    this.partySend(pid);
    for (const u of us) this.to(u, { t: "lfggo", d: P.d, hx: P.hx });
  }
  pcast(p, msg, except) { for (const u of p.m) if (u !== except) this.to(u, msg); }
  rcCheck(pid, timeUp) {   // a ready check ends when everyone has answered or after 30 seconds
    const p = this.parties.get(pid); if (!p || !p.rc) return;
    if (!timeUp && !p.m.every(u => u in p.rc.ans)) return;
    const ans = p.rc.ans; p.rc = null;
    this.pcast(p, { t: "rcdone", ans, m: p.m.map(u => ({ id: u, n: this.name(u) })) });
    this.partySend(pid);
  }
  leaveParty(uid, why, nm) {
    nm = nm || this.name(uid);
    const pid = this.pof.get(uid);
    if (!pid) return;
    const p = this.parties.get(pid);
    this.pof.delete(uid);
    this.to(uid, { t: "party", m: [] });
    if (!p) return;
    { const eid = this.lfgOf.get(uid), e = eid && this.lfg.get(eid); if (e && e.m.length > 1) { if (e.prop) this.lfgDecide(e.prop, false, uid); this.lfgDrop(eid, `${nm} left the party, so the group left the queue.`); } }
    p.m = p.m.filter(u => u !== uid); if (p.roles) delete p.roles[uid];
    if (p.rc) { delete p.rc.ans[uid]; this.rcCheck(pid); }
    for (const u of p.m) this.sys(u, `${nm} ${why || "left the party"}.`);
    if (p.m.length < 2) {
      for (const u of p.m) { this.pof.delete(u); this.to(u, { t: "party", m: [] }); this.sys(u, "Your party has disbanded."); }
      this.parties.delete(pid);
      return;
    }
    if (p.leader === uid) { p.leader = p.m[0]; for (const u of p.m) this.sys(u, `${this.name(p.leader)} is now the party leader.`); }
    this.partySend(pid);
  }

  // ---------- trades ----------
  tradeSend(tid) {
    const t = this.trades.get(tid);
    if (!t) return;
    for (const u of [t.a, t.b]) this.to(u, { t: "tstate", mine: t.off[u], theirs: t.off[u === t.a ? t.b : t.a], acc: { me: !!t.acc[u], them: !!t.acc[u === t.a ? t.b : t.a] } });
  }
  tradeEnd(uid, why) {
    { const tid = this.tof.get(uid); if (tid && this.commits.has(tid)) { clearTimeout(this.commits.get(tid)); this.commits.delete(tid); } }
    const tid = this.tof.get(uid);
    if (!tid) return;
    const t = this.trades.get(tid);
    if (t && t.settling) return;
    this.trades.delete(tid);
    if (!t) { this.tof.delete(uid); return; }
    for (const u of [t.a, t.b]) { this.tof.delete(u); this.to(u, { t: "tclose", why }); }
  }

  // ---------- messages ----------
  async webSocketMessage(ws, raw) {
    const t0 = Date.now(); this.curT = "?";
    try { await this.onMsg(ws, raw); } catch (e) { await this.errLog(ws, raw, e); }
    finally { this.track(this.curT, Date.now() - t0); try { await this.ptSave(this.curT); } catch (e) { await this.errLog(ws, "", e); } }
  }
  async onMsg(ws, raw) {
    if (typeof raw !== "string" || raw.length > 6000) return;
    let m;
    try { m = JSON.parse(raw); } catch (e) { this.curT = "bad"; return; }
    // v0.15.0: only plain objects with a short text type are messages; anything else is ignored
    if (!m || typeof m !== "object" || Array.isArray(m) || typeof m.t !== "string" || m.t.length > 12) { this.curT = "bad"; return; }
    this.curT = m.t;
    if (!this.rate(ws)) return;
    const a = this.att(ws);

    if (!a.id) {
      if (m.t !== "auth" || typeof m.token !== "string") { ws.close(4001, "Sign in first"); return; }
      // v0.15.0: clients older than CLIENT_MIN must reload before they can play online (clients before v0.15.0 send no version)
      const cv = /^\d+\.\d+\.\d+$/.test(str(m.v, 12)) ? str(m.v, 12) : "";
      if (cv && vcmp(cv, CLIENT_MIN) < 0) { ws.send(JSON.stringify({ t: "ver", sv: SERVER_V, latest: CLIENT_LATEST, min: CLIENT_MIN, old: 1 })); ws.close(4009, "Please reload the game"); return; }
      let u;
      if (this.env.DEV_AUTH === "1" && m.token.startsWith("dev:")) {
        const [, id, nm] = m.token.split(":"); u = { id, user_metadata: { display: nm } };
      } else {
        const r = await fetch(SB_URL + "/auth/v1/user", { headers: { apikey: SB_KEY, Authorization: "Bearer " + m.token } });
        if (!r.ok) { ws.close(4001, "Invalid sign-in"); return; }
        u = await r.json();
      }
      const md = u.user_metadata || {};
      const name = String(md.display || md.username || "Player").slice(0, 16);
      for (const w of this.users(ws)) if (this.att(w).id === u.id) { try { w.close(4002, "Signed in elsewhere"); } catch (e) {} }
      (this.ac && this.ac.delete(ws), this.prate && this.prate.delete(u.id), ws.serializeAttachment({ id: u.id, n: name, s: null, lc: 0, sb: cv && vcmp(cv, "0.16.1") >= 0 ? 1 : 0 }));
      const players = this.users(ws).map(w => this.att(w)).filter(b => b.id !== u.id && !b.inst).map(b => ({ id: b.id, n: b.n, s: b.s }));
      ws.send(JSON.stringify({ t: "w", id: u.id, n: name, players, mons: this.monList(null), now: wbNow() }));
      const myg = this.gidOf(u.id);
      if (myg) { this.guilds[myg].m[u.id].n = name; this.gsend(myg); }
      this.all({ t: "j", id: u.id, n: name }, ws);
      this.soc.delete(u.id); await this.soLoad(u.id);
      this.soSend(u.id); await this.presence(u.id, name, true);
      { const pid = this.pof.get(u.id); if (pid && this.parties.has(pid)) this.partySend(pid); }   // party kept across a server restart
      for (const d of (await this.ctx.storage.get("pend:" + u.id)) || []) ws.send(JSON.stringify(Object.assign({ t: "tdone" }, d)));
      await this.ibxSend(u.id, true);
      ws.send(JSON.stringify({ t: "wbst", l: this.wbList() }));
      ws.send(JSON.stringify({ t: "ver", sv: SERVER_V, latest: CLIENT_LATEST, min: CLIENT_MIN }));
      if (this.isMod(u.id)) ws.send(JSON.stringify({ t: "mod" }));
      return;
    }
    const me = a.id;
    if (["c", "wh", "pc", "gc", "treq", "pinv", "dreq", "fadd", "badd", "frem", "brem"].includes(m.t)) await this.socAll();

    switch (m.t) {
      case "boom": if (this.env.DEV_AUTH === "1") throw new Error("test error (local servers only)"); return;
      case "mbak": {
        // moderators: the list of snapshots (and, on local test servers, take one now)
        if (!this.isMod(me)) return;
        if (m.now && this.env.DEV_AUTH === "1") await this.backup(true);
        ws.send(JSON.stringify({ t: "mbak", l: (await this.ctx.storage.get("bakidx")) || [], undo: (await this.ctx.storage.get("bakundo")) || [], admin: this.isAdmin(me) }));
        return;
      }
      case "mrestore": {
        // owners only (the ADMINS setting, never a moderator added in game): put back one key or prefix from a snapshot
        if (!this.isAdmin(me)) return;
        const day = /^(\d{4}-\d{2}-\d{2}|u\d{10,15})$/.test(str(m.day, 16)) ? str(m.day, 16) : "", key = str(m.key, 80);
        if (!day || !/^[a-z]+(:[A-Za-z0-9_.:-]*)?$/.test(key) || key.startsWith("bak")) { this.sys(me, "Restore: give a day (YYYY-MM-DD) and a key such as guilds, mkt, soc:<id> or soc:"); return; }
        if (!((await this.ctx.storage.get("bakidx")) || []).concat((await this.ctx.storage.get("bakundo")) || []).some(b => b.day === day)) { this.sys(me, "There is no snapshot for " + day + "."); return; }
        const n = await this.restore(day, key);
        await this.txAdd({ t: Date.now(), u: me, tid: "restore", n: "Restore " + key + " from " + day + " by " + (a.n || "an owner"), mk: "restore", give: {}, get: {} });
        this.sys(me, n ? `Restored ${n} stored entr${n === 1 ? "y" : "ies"} (${key}) from ${day}. What it replaced is kept as undo point ${this.lastUndo} (/restore ${this.lastUndo} ${key} puts it back).` : `Nothing stored under ${key} on ${day}.`);
        return;
      }
      case "mtx": {
        // moderators: the transaction log (trades, market, inbox, compensation, restores), optionally for one player
        if (!this.isMod(me)) return;
        const who = str(m.who, 40).toLowerCase(), all = await this.txAll();
        let uid = "";
        if (who) { const w = this.byName(who); uid = w ? this.att(w).id : (/^[0-9a-f-]{36}$/.test(who) ? who : ""); if (!uid) { for (const g of Object.values(this.guilds)) for (const [id, x] of Object.entries(g.m || {})) if ((x.n || "").toLowerCase() === who) uid = id; } }
        const l = (who ? all.filter(e => e.u === uid) : all).slice(-60).reverse();
        const pr = uid ? await this.ctx.storage.get("prog:" + uid) : null;
        const prog = pr ? { nq: Object.keys(pr.q).length, na: Object.keys(pr.a).length, odd: pr.odd.slice(-20).reverse(), last: [...Object.entries(pr.q).map(([k, t]) => ["quest " + k, t]), ...Object.entries(pr.a).map(([k, t]) => ["achievement " + k, t])].sort((x, y) => y[1] - x[1]).slice(0, 12) } : null;
        ws.send(JSON.stringify({ t: "mtx", who, uid, n: all.length, l, prog, mh: uid ? ((await this.ctx.storage.get("mh:" + uid)) || []).slice(-20).reverse() : [] }));
        return;
      }
      case "prog": {
        // v0.15.3 progress ledger: the first time each finished quest and earned achievement was reported, and anything
        // out of order (for moderators; the database refuses impossible saves on its own)
        const qs = (Array.isArray(m.q) ? m.q : []).slice(0, 100).map(x => str(x, 12)).filter(x => QUESTS[x]);
        const as = (Array.isArray(m.a) ? m.a : []).slice(0, 300).map(x => str(x, 32)).filter(x => /^[a-z0-9_]+$/.test(x));
        const k = "prog:" + me, L = (await this.ctx.storage.get(k)) || { q: {}, a: {}, odd: [] }, now = Date.now(), done = new Set(qs);
        let ch = false;
        for (const id of qs) if (!L.q[id]) {
          L.q[id] = now; ch = true;
          const miss = QUESTS[id].q.filter(x => !done.has(x));
          if (miss.length) L.odd.push({ t: now, k: "quest " + id, why: "finished without " + miss.join(", ") });
        }
        for (const id of as) if (!L.a[id] && Object.keys(L.a).length < 300) {
          L.a[id] = now; ch = true;
          const r = ACHK[id], nq = qs.length, all = Object.keys(QUESTS).length;
          if (r && ((r[0] === "q" && nq < r[1]) || (r[0] === "qevery" && nq < all) || (r[0] === "qall" && Object.entries(QUESTS).some(([q, x]) => x.main && q !== "q32" && !done.has(q)))))
            L.odd.push({ t: now, k: "achievement " + id, why: `earned with ${nq} quests finished` });
        }
        if (L.odd.length > 50) L.odd = L.odd.slice(-50);
        if (ch) await this.ctx.storage.put(k, L);
        return;
      }
      case "ping": ws.send(JSON.stringify({ t: "pong", k: int(m.k, 0, 1e9) })); return;
      case "mstat": {
        if (!this.isMod(me)) return;
        const w = this.statWin(), types = Object.entries(w.t).map(([k, x]) => [k, x.n, Math.round(x.ms / x.n * 100) / 100, x.max]).sort((p, q) => q[1] - p[1]).slice(0, 30);
        ws.send(JSON.stringify({ t: "mstat", sv: SERVER_V, up: Math.round((Date.now() - this.boot) / 1000), online: this.users().length, since: w.since, e: w.e, d: w.d, types, prev: this.stwPrev ? { e: this.stwPrev.e, d: this.stwPrev.d, n: Object.values(this.stwPrev.t).reduce((a, x) => a + x.n, 0) } : null, errs: ((await this.ctx.storage.get("errs")) || []).slice(-20).reverse(), insts: this.insts.size, parties: this.parties.size }));
        return;
      }
      case "s": {
        if (!m.s || typeof m.s !== "object") return;
        const s = clean(m.s), now = Date.now();
        s.g = this.tagOf(me);
        const prev = a.s;
        if (prev && a.pt) {
          const dt = Math.max(0.05, (now - a.pt) / 1000), d = Math.hypot(s.x - prev.x, s.z - prev.z);
          if (d > MAX_SPEED * dt + BURST && !TP.some(p => Math.hypot(s.x - p[0], s.z - p[1]) < 10)) {
            a.strikes = (a.strikes || 0) + 1; ws.serializeAttachment(a);
            ws.send(JSON.stringify({ t: "rb", x: prev.x, z: prev.z, why: "move" }));
            if (a.strikes >= 12) ws.close(4003, "Disconnected for impossible movement");
            return;
          }
          // A level can rise by at most 10 per update, so a big quest reward (e.g. 6,000 class XP) settles over a couple of
          // updates instead of freezing the shown level and piling up strikes. Saved XP is checked by the database rule.
          if (s.l > prev.l + 10) s.l = prev.l + 10;
        }
        a.pt = now;
        a.s = s; ws.serializeAttachment(a);
        const d = this.duels.get(me);
        if (d && (this.dist(s, this.pos(d.o)) > DUEL_RANGE || Date.now() - d.start > DUEL_TIME)) this.duelEnd(me, `The duel between ${a.n} and ${this.name(d.o)} ended in a draw.`);
        this.roomPos(a, me, s, ws);
        { const bid = this.bgOf.get(me); if (bid) this.bgTick(bid); else if (this.bgq.length) this.bgMatch(); }
        this.isweep();
        return;
      }
      case "c": {
        const text = txt(m.m, 160), now = Date.now();
        if (!text || now - (a.lc || 0) < 600) return;
        a.lc = now; ws.serializeAttachment(a);
        const mu = this.muted(me); if (mu) { this.sys(me, `You are muted for ${mu} more minute${mu > 1 ? "s" : ""}.`); return; }
        const msg = JSON.stringify({ t: "c", id: me, n: a.n, m: text });
        for (const w of this.users()) if (!this.blocks(this.att(w).id, me)) try { w.send(msg); } catch (e) {}
        return;
      }
      case "e": this.room(a.inst, { t: "e", id: me, n: a.n, e: txt(m.e, 80) }, ws); return;
      case "bm": {
        const k = m.k === "safe" ? "safe" : m.k === "soak" ? "soak" : "c";
        this.room(a.inst, Object.assign({ t: "bm", k, x: num(m.x), z: num(m.z), r: Math.min(30, Math.max(1, num(m.r))), delay: Math.min(8, Math.max(.5, num(m.delay))), dmg: int(m.dmg, 0, 3000), col: int(m.col, 0, 0xffffff) }, k === "soak" ? { need: int(m.need, 1, 10), fail: int(m.fail, 0, 3000) } : {}), ws);
        return;
      }
      case "heal": {
        const tid = str(m.id, 64), p = this.partyOf(me);
        if (!p || !p.m.includes(tid) || tid === me) return;
        if (this.dist(this.pos(me), this.pos(tid)) > 35) return;
        const hv = int(m.h, 0, 5000);
        this.to(tid, { t: "healed", from: me, n: a.n, h: hv });
        // healing someone who is fighting counts as taking part in that fight
        if (hv > 0) {
          const fights = [...this.mons].filter(([k, e]) => (this.kInst(k) || null) === (a.inst || null) && !e.dead && e.part && e.part[tid] && Date.now() - e.part[tid].last < 30000);
          for (const [k, e] of fights) { this.part(e, me, "h", hv); this.addThr(e, me, hv * 0.5 / fights.length); this.pickAgg(k, e); }
        }
        return;
      }

      case "sup": {
        // v0.10.0 support spells on a party member: shield (sh), heal over time (hot), cleanse (cl), resurrect (rez)
        const tid = str(m.id, 64), k = str(m.k, 4), p = this.partyOf(me);
        if (!["sh", "hot", "cl", "rez"].includes(k) || !p || !p.m.includes(tid) || tid === me) return;
        const tw = this.sock(tid), tb = tw && this.att(tw);
        if (!tb || (tb.inst || null) !== (a.inst || null) || this.dist(this.pos(me), this.pos(tid)) > 35) return;
        const now = Date.now(); a.supT = a.supT || {};
        if (now - (a.supT[k] || 0) < (k === "rez" ? 15000 : 1500)) return;
        if (k === "rez" && !(tb.s && tb.s.d)) return;
        if (a.s && a.s.d) return;
        a.supT[k] = now; ws.serializeAttachment(a);
        const v = k === "sh" ? int(m.v, 0, 6000) : k === "hot" ? int(m.v, 0, 8000) : 0;
        this.to(tid, { t: "sup", from: me, n: a.n, k, v });
        // shields and heals over time on someone who is fighting count as healing for threat and taking part
        const tv = k === "hot" ? v * 0.5 : k === "sh" ? v * 0.25 : 0;
        if (tv > 0) {
          const fights = [...this.mons].filter(([kk, e]) => (this.kInst(kk) || null) === (a.inst || null) && !e.dead && e.part && e.part[tid] && now - e.part[tid].last < 30000);
          for (const [kk, e] of fights) { this.part(e, me, "h", tv * 2); this.addThr(e, me, tv / fights.length); this.pickAgg(kk, e); }
        }
        return;
      }
      case "feast": {
        // v0.11.1 a cooked feast is shared with party members within 35 m in the same place (Well fed buff)
        const k = str(m.k, 24), p = this.partyOf(me);
        if (!["hearth_feast", "abyssal_feast"].includes(k) || !p) return;
        const now = Date.now(); if (now - (a.feastT || 0) < 5000) return;
        if (a.s && a.s.d) return;
        a.feastT = now; ws.serializeAttachment(a);
        for (const tid of p.m) {
          if (tid === me) continue;
          const tw = this.sock(tid), tb = tw && this.att(tw);
          if (!tb || (tb.inst || null) !== (a.inst || null) || this.dist(this.pos(me), this.pos(tid)) > 35) continue;
          this.to(tid, { t: "feast", from: me, n: a.n, k });
        }
        return;
      }
      case "hack": {
        // the receiver of a heal or shield reports how much was needed (effective), wasted (overheal) and absorbed
        const to = str(m.to, 64), p = this.partyOf(me);
        if (!p || !p.m.includes(to) || to === me) return;
        const now = Date.now();
        if (!a.inst && !this.roomOf(to) && this.dist(this.pos(me),this.pos(to)) <= 35) {
          for (const [b,e] of Object.entries(this.wb)) {
            if (e.dead || e.c !== wbCycle(b) || !wbUp(b,e.c) || this.dist(this.pos(to),WB[b]) > 60) continue;
            const latest = e.credit[me]?.at(-1);
            if (latest && now-latest[0] < 30000 && (m.e>0 || m.a>0) && now-((this.wbAck ||= new Map()).get(me+'>'+to)||0) >= 400) {
              if (this.wbAck.size > 2000) this.wbAck.clear(); this.wbAck.set(me+'>'+to, now);
              this.wbCredit(e,to,Math.min(a.s?.mh||1,int(m.e,0,5000)+int(m.a,0,6000)),now);
            }
          }
        }
        this.to(to, { t: "hack", e: int(m.e, 0, 100000), o: int(m.o, 0, 100000), a: int(m.a, 0, 100000) });
        return;
      }

      // ----- monsters -----
      case "mhit": {
        const sid = int(m.id, 0, 99999), max = int(m.max, 1, 1e6), lvl = (a.s && a.s.l) || 1, now = Date.now();
        let d = int(m.d, 0, 100000);
        if (now - (a.hw || 0) > 1000) { a.hw = now; a.hc = 0; }
        a.hc = (a.hc || 0) + 1; ws.serializeAttachment(a);
        if (a.hc > MAX_HITS_PER_SEC) return;
        if (d > hitCap(lvl)) d = hitCap(lvl);
        const key = this.mk(a, sid), e = this.mon(key, max);
        if (m.b) e.boss = true;
        if (m.b && !e.ty && BOSSES[m.ty] && !BOSSES[m.ty].wb) e.ty = m.ty;
        if (e.dead || !d) return;
        // v0.9.13: the largest health and respawn time any player reports wins, so one modified client cannot
        // shrink a monster or make a boss respawn in seconds; and hits must come from near the monster
        if (max > e.max) { e.hp += max - e.max; e.max = max; }
        e.rtc = Math.max(e.rtc || 0, int(m.rt, 5, 600));
        const at = this.pos(me);
        if (e.seen && at && this.dist(at, e) > 45) return;
        e.hp -= d; e.dmg[me] = (e.dmg[me] || 0) + d; this.part(e, me, "d", d);
        if (!e.owner) e.owner = me;
        this.addThr(e, me, d * Math.min(4, Math.max(0.1, num(m.k) || 1)));
        this.pickAgg(key, e);
        if (e.hp > 0) { this.room(a.inst, { t: "mhp", id: sid, hp: Math.ceil(e.hp), o: e.owner }); return; }
        e.dead = true; e.hp = 0; e.owner = null;
        // in a dungeon instance a boss stays dead for the life of the instance (no farming by waiting or reconnecting)
        const I = a.inst && this.insts.get(a.inst), keep = !!(I && e.boss);
        const rt = keep ? 999999 : Math.max(int(m.rt, 5, 600), e.rtc || 0);
        e.until = keep ? Infinity : Date.now() + rt * 1000;
        if (keep) I.gate[sid] = 1;
        if (keep && I.d === GPG_D) {
          const gid = String(I.key || "").split("|")[0].slice(1), G = this.guilds[gid];
          if (G) { G.gb = { w: weekNo(), k: ((G.gb && G.gb.k) || 0) + 1 }; this.gsys(gid, `Your guild defeated Grimhorn the Trial-Beast! (${G.gb.k} time${G.gb.k > 1 ? "s" : ""})`); await this.gsave(); this.gsend(gid); }
        }
        if (keep && I.d === RAID_D) for (const u of new Set([...this.eligible(e, e.seen ? e : (this.pos(me) || e)), me])) {
          const l = await this.rlGet(u); l.i = a.inst; if (!l.b.includes(sid)) l.b.push(sid); await this.ctx.storage.put("rlk:" + u, l);
        }
        // v0.9.14: credit goes to real participants near the monster (not everyone near whoever landed the last hit);
        // gates also open for their party members, never for unrelated players
        const where = e.seen ? e : (this.pos(me) || e);
        const by = new Set(this.eligible(e, where).filter(u => (this.roomOf(u)||null) === (a.inst||null))); by.add(me);
        const gate = new Set(by);
        for (const u of by) { const p = this.partyOf(u); if (p) for (const v of p.m) gate.add(v); }
        this.room(a.inst, { t: "mdie", id: sid, by: [...by], gate: [...gate], dmg: e.dmg, rt });
        if (e.ty) await this.bossLoot([...by], e.ty, { max: e.max, I, sid });
        e.dmg = {}; e.part = {}; this.thrReset(e);
        return;
      }
      case "wbtank": {
        const b = str(m.b,16), W = WB[b], now = Date.now();
        if (!Object.hasOwn(WB,b) || a.inst || a.s?.d || this.dist(this.pos(me),W)>60 || now-(a.wt || 0)<900) return;
        const e = this.wbGet(b);
        if (e.dead || !wbUp(b,e.c) || e.hp>=e.max) return;
        a.wt=now; ws.serializeAttachment(a);
        this.wbCredit(e,me,int(m.d,0,Math.min(Math.ceil(W.swing * 1.6),a.s?.mh || 1)),now);
        return;
      }
      case "wbhit": {
        // a hit on a world boss: the same per-second limit and damage cap as monsters, from near the boss, while it is awake
        const b = str(m.b, 16), W = WB[b], lvl = (a.s && a.s.l) || 1, now = Date.now();
        if (!Object.hasOwn(WB,b) || a.inst) return;
        if (now - (a.hw || 0) > 1000) { a.hw = now; a.hc = 0; }
        a.hc = (a.hc || 0) + 1; ws.serializeAttachment(a);
        if (a.hc > MAX_HITS_PER_SEC) return;
        const e = this.wbGet(b); if (e.dead || !wbUp(b, e.c)) return;
        const at = this.pos(me); if (!at || this.dist(at, W) > 60) return;
        const d = Math.min(int(m.d, 0, 100000), hitCap(lvl)); if (!d) return;
        this.wbCredit(e,me,Math.min(e.hp,d),now); e.hp -= d;
        if (e.hp > 0) { if (now - e.bc > 400) { e.bc = now; this.all({ t: "wbhp", b, c: e.c, hp: Math.ceil(e.hp), max: e.max }); } return; }
        e.dead = true; e.hp = 0;
        const by = this.wbEligible(e,now);
        e.credit = {};
        this.all({ t: "wbdie", b, c: e.c, by, n: by.length });
        if (BOSSES[b]) await this.bossLoot(by, b, { max: e.max, wb: 1 });
        return;
      }
      case "mclaim": {
        const sid = int(m.id, 0, 99999), e = this.mon(this.mk(a, sid), int(m.max, 1, 1e6));
        if (e.dead) return;
        if (!e.owner) { e.owner = me; this.room(a.inst, { t: "mown", id: sid, o: me }); }
        else if (e.owner !== me) ws.send(JSON.stringify({ t: "mown", id: sid, o: e.owner }));
        return;
      }
      case "mcc": {
        // crowd control (root or stun) from any player, passed to the player who runs this monster
        const sid = int(m.id, 0, 99999), e = this.mons.get(this.mk(a, sid)), k = m.k === "stun" ? "stun" : m.k === "root" ? "root" : "";
        if (!k || !e || e.dead || !e.owner || e.owner === me) return;
        if (this.dist(this.pos(me), e) > 40) return;
        if (e.part) this.part(e, me, "c", 1);
        this.to(e.owner, { t: "mcc", id: sid, k, d: Math.min(8, Math.max(0, num(m.d))) });
        return;
      }
      case "mpart": {
        if (!Array.isArray(m.l)) return;
        if (now0() - (a.pw || 0) < 1500) return; a.pw = now0(); ws.serializeAttachment(a);
        const at = this.pos(me);
        for (const r of m.l.slice(0, 20)) {
          if (!Array.isArray(r)) continue;
          const e = this.mons.get(this.mk(a, int(r[0], 0, 99999)));
          if (!e || e.dead || !e.part) continue;
          if (e.seen && at && this.dist(at, e) > 45) continue;
          const cap = Math.max(50, e.max * 0.25);
          const t = Math.min(cap, int(r[1], 0, 1e7)), h = Math.min(cap, int(r[2], 0, 1e7));
          if (t) this.part(e, me, "t", t);
          if (h) { this.part(e, me, "h", h); this.addThr(e, me, h * 0.5); this.pickAgg(this.mk(a, int(r[0], 0, 99999)), e); }
        }
        return;
      }
      case "daily": {
        // v0.9.14: daily rewards are claimed through the server, once per server day (00:00 UTC)
        const k = m.k === "bty" ? "bty" : ""; if (!k) return;
        const now = Date.now(), day = Math.floor(now / 864e5), key = "daily:" + me, d = (await this.ctx.storage.get(key)) || {};
        if (d[k] === day) { ws.send(JSON.stringify({ t: "daily", k, ok: false, day, now })); return; }
        d[k] = day; await this.ctx.storage.put(key, d);
        ws.send(JSON.stringify({ t: "daily", k, ok: true, day, now }));
        return;
      }
      case "mtaunt": {
        const sid = int(m.id, 0, 99999), key = this.mk(a, sid), e = this.mons.get(key);
        if (!e || e.dead || (e.seen && this.dist(this.pos(me), e) > 30)) return;
        const mx = Math.max(0, ...Object.values(e.thr || {}));
        e.thr = e.thr || {}; e.thr[me] = Math.max(e.thr[me] || 0, mx * 1.1 + 1); e.taunt = { u: me, until: Date.now() + 4000 };
        this.part(e, me, "c", 1); this.pickAgg(key, e);
        return;
      }
      case "mthrdrop": {
        const f = Math.min(1, Math.max(0, num(m.f)));
        for (const [k, e] of this.mons) if ((this.kInst(k) || null) === (a.inst || null) && e.thr && e.thr[me]) {
          e.thr[me] *= f; if (e.taunt && e.taunt.u === me) e.taunt = null; this.pickAgg(k, e);
        }
        return;
      }
      case "mswing": {
        // the player who runs a monster reports its hit on another player; the server checks it and passes it on
        const sid = int(m.id, 0, 99999), key = this.mk(a, sid), e = this.mons.get(key), u = str(m.u, 64);
        if (!e || e.dead || e.owner !== me || !u || u === me || e.agg !== u) return;
        const now = Date.now(); if (now - (e.swT || 0) < 900) return; e.swT = now;
        const tp = this.pos(u); if (!tp || (this.roomOf(u) || null) !== (a.inst || null) || this.dist(tp, e.seen ? e : this.pos(me)) > 12) return;
        const x = ["poison", "bleed", "burn"].includes(m.x) ? m.x : undefined;
        this.to(u, { t: "mhurt", id: sid, d: int(m.d, 0, 5000), n: txt(m.n, 30), x });
        return;
      }
      case "ienter": {
        const dn = txt(m.d, 40); if (!dn) return;
        if (dn === BG_D) {
          const id = this.bgOf.get(me), M = id && this.bgs.get(id);
          if (!M) { ws.send(JSON.stringify({ t: "ideny", d: dn, m: "You are not in a Cinder Fields match. Join the queue at the Battlemaster in west Ashford." })); return; }
          this.insts.get(id).empty = 0; this.setRoom(ws, a, id);
          ws.send(JSON.stringify({ t: "inst", id, d: dn, hx: 0, how: "new", mons: [], gate: [], players: this.visList(id, ws) }));
          ws.send(JSON.stringify(Object.assign(this.bgState(M), { s: { r: Math.floor(M.s.r), b: Math.floor(M.s.b) } })));
          return;
        }
        const pp = this.partyOf(me), hx = pp ? (pp.hx && dn === "Cinder Hollow" ? 1 : 0) : (m.hx && dn === "Cinder Hollow" ? 1 : 0);
        if (Object.hasOwn(LFG,dn) && a.s && !canQueue(a.s,dn,hx)) {
          ws.send(JSON.stringify({t:"ideny",d:dn,m:"Check the level and quest requirements for this dungeon."}));
          return;
        }
        this.isweep(true);
        const now = Date.now(); let id = null, how = "new";
        const gid0 = dn === GPG_D ? this.gidOf(me) : null;
        if (dn === GPG_D && !gid0) { ws.send(JSON.stringify({ t: "ideny", d: dn, m: "The Guild Proving Grounds are for guilds. Join or found a guild first." })); return; }
        const g = this.igrace.get(me), gi = g && this.insts.get(g.id);
        if (g && g.until > now && gi && gi.d === dn && gi.hx === hx && gi.key === (gid0 ? "g" + gid0 : this.pof.get(me) ? "p" + this.pof.get(me) : "u" + me) + "|" + dn + "|" + hx) { id = g.id; how = "back"; }   // only back into a copy of the same group: someone who changed group does not slip into the old group's copy
        if (!id) {
          const pid = this.pof.get(me), key = (gid0 ? "g" + gid0 : pid ? "p" + pid : "u" + me) + "|" + dn + "|" + hx, ex = this.ikey.get(key);
          // a party member who is already inside this dungeon (same difficulty) decides the party's instance
          const p = gid0 ? null : this.partyOf(me), mate = p && p.m.map(u => this.roomOf(u)).find(i => i && this.insts.has(i) && this.insts.get(i).d === dn && this.insts.get(i).hx === hx);
          if (mate) { id = mate; how = "party"; this.ikey.set(key, mate); }
          else if (ex && this.insts.has(ex)) { id = ex; how = pid ? "party" : "back"; }
          else { id = "i" + (this.seq++) + "_" + now.toString(36); this.insts.set(id, { d: dn, hx, key, gate: {}, empty: 0, created: now }); this.ikey.set(key, id); }
        }
        let rl = null;
        if (dn === RAID_D) {
          const deny = t => { if (how === "new") { this.insts.delete(id); for (const [k, v] of this.ikey) if (v === id) this.ikey.delete(k); } ws.send(JSON.stringify({ t: "ideny", d: dn, m: t })); };
          if (((a.s && a.s.l) || 1) < RAID_LVL) { deny(`The Shattered Crown is a raid for level ${RAID_LVL}.`); return; }
          if (!pp || !pp.raid) { deny("The Shattered Crown needs a raid group: form a party, then choose Convert to raid in the party menu."); return; }
          const l = await this.rlGet(me);
          if (l.b.length && l.i && l.i !== id && this.insts.has(l.i)) { deny(`You are saved to another Shattered Crown this week (${l.b.length} boss${l.b.length > 1 ? "es" : ""} down). Join that raid, or wait for the weekly reset on Monday 00:00 UTC.`); return; }
          rl = l.b;
        }
        const I = this.insts.get(id); I.empty = 0;
        this.setRoom(ws, a, id); this.igrace.set(me, { id, until: now + this.idle() });
        ws.send(JSON.stringify({ t: "inst", id, d: dn, hx, how, rl, mons: this.monList(id), gate: Object.keys(I.gate).map(Number), players: this.visList(id, ws) }));
        return;
      }
      case "ileave": {
        if (!a.inst) return;
        if (this.bgs.has(a.inst)) this.bgLeave(me, "left the battle");
        this.igrace.set(me, { id: a.inst, until: Date.now() + this.idle() });
        this.setRoom(ws, a, null);
        ws.send(JSON.stringify({ t: "inst", id: null, mons: this.monList(null), players: this.visList(null, ws) }));
        this.isweep(true);
        return;
      }
      case "mrel": {
        const sid = int(m.id, 0, 99999), e = this.mons.get(this.mk(a, sid));
        if (!e || e.owner !== me || e.dead) return;
        e.owner = null; e.hp = e.max; e.dmg = {}; this.thrReset(e);
        this.room(a.inst, { t: "mhp", id: sid, hp: e.hp, o: null });
        return;
      }
      case "mpos": {
        if (!Array.isArray(m.l)) return;
        const l = [];
        for (const r of m.l.slice(0, 40)) {
          if (!Array.isArray(r)) continue;
          const sid = int(r[0], 0, 99999), e = this.mons.get(this.mk(a, sid));
          if (!e || e.owner !== me || e.dead) continue;
          e.x = num(r[1]); e.z = num(r[2]); e.seen = true;
          l.push([sid, e.x, e.z, num(r[3]), int(r[4], 0, 9), int(r[5], 0, 1e6)]);
        }
        if (l.length) this.room(a.inst, { t: "mpos", o: me, l }, ws);
        return;
      }

      // ----- whispers & party -----
      case "wh": {
        const w = this.byName(m.to), text = txt(m.m, 160);
        if (!text) return;
        if (!w) { this.sys(me, `No player called "${str(m.to, 16)}" is online.`); return; }
        if (this.muted(me)) { this.sys(me, "You are muted."); return; }
        if (this.blocks(this.att(w).id, me)) { this.sys(me, `${this.att(w).n} is not accepting messages from you.`); return; }
        const tid = this.att(w).id, msg = { t: "c", ch: "w", id: me, n: a.n, to: this.att(w).n, m: text };
        this.to(tid, msg); if (tid !== me) ws.send(JSON.stringify(msg));
        return;
      }
      case "pc": {
        const p = this.partyOf(me), text = txt(m.m, 160);
        if (!text) return;
        if (!p) { this.sys(me, "You are not in a party."); return; }
        if (this.muted(me)) { this.sys(me, "You are muted."); return; }
        for (const u of p.m) if (!this.blocks(u, me)) this.to(u, { t: "c", ch: "p", id: me, n: a.n, m: text });
        return;
      }
      case "pinv": {
        const w = m.id ? this.sock(str(m.id, 64)) : this.byName(m.to);
        if (!w) { this.sys(me, "That player is not online."); return; }
        const tid = this.att(w).id;
        if (tid === me) return;
        if (this.blocks(tid, me)) { this.sys(me, `${this.att(w).n} is not accepting invites from you.`); return; }
        if (this.pof.get(tid)) { this.sys(me, `${this.att(w).n} is already in a party.`); return; }
        const p = this.partyOf(me);
        if (p && p.leader !== me) { this.sys(me, "Only the party leader can invite."); return; }
        if (p && p.m.length >= pmax(p)) { this.sys(me, p.raid ? `Raids hold up to ${RAID_MAX} players.` : `Parties hold up to ${PARTY_MAX} players. Convert the party to a raid for up to ${RAID_MAX}.`); return; }
        this.inv.set(tid, me);
        this.to(tid, { t: "pinv", from: me, n: a.n });
        this.sys(me, `Party invite sent to ${this.att(w).n}.`);
        return;
      }
      case "pacc": {
        const from = this.inv.get(me);
        this.inv.delete(me);
        if (!from || !this.sock(from)) { this.sys(me, "That invite has expired."); return; }
        if (this.pof.get(me)) return;
        let pid = this.pof.get(from);
        if (!pid) { pid = "p" + this.seq++; this.parties.set(pid, { leader: from, m: [from], roles: {}, hx: 0 }); this.pof.set(from, pid); }
        const p = this.parties.get(pid);
        if (p.m.length >= pmax(p)) { this.sys(me, p.raid ? "That raid is full." : "That party is full."); return; }
        p.m.push(me); this.pof.set(me, pid);
        for (const u of p.m) if (u !== me) this.sys(u, `${a.n} joined the party.`);
        this.partySend(pid);
        return;
      }
      case "pdec": {
        const from = this.inv.get(me);
        this.inv.delete(me);
        if (from) this.sys(from, `${a.n} declined your party invite.`);
        return;
      }
      case "pleave": this.leaveParty(me); return;
      // v0.10.0 dungeon finder
      case "lfgq": {
        const p = this.partyOf(me), mem = p ? p.m : [me];
        if (p && p.leader !== me) { this.sys(me, "Only the party leader can queue the party."); return; }
        if (mem.some(u => this.lfgOf.has(u))) return;
        if (mem.length >= LFG_SIZE) { this.sys(me, `A finder group has ${LFG_SIZE} players; your party is already full.`); return; }
        const hx = m.hx ? 1 : 0, ds = [...new Set((Array.isArray(m.ds) ? m.ds : []).map(d => txt(d,40)).filter(d => Object.hasOwn(LFG,d) && (!hx || LFG[d].hx)))];
        if (!ds.length) { this.sys(me, "Choose a dungeon you can enter."); return; }
        const roles = {};
        for (const u of mem) {
          const w = this.sock(u), b = w && this.att(w);
          if (!b) { this.sys(me, `${this.name(u)} must be online to queue.`); return; }
          const lvl = (b.s && b.s.l) || 1, low = ds.filter(d => lvl < (hx && LFG[d].hxLvl || LFG[d].lvl));
          if (low.length === ds.length) { this.sys(me, `${b.n} is below the level for ${ds.join(" and ")}.`); return; }
          const want = u === me && Array.isArray(m.roles) ? m.roles : p && p.roles && p.roles[u] ? [p.roles[u]] : ["dps"];
          roles[u] = want.filter(r => r in LFG_NEED); if (!roles[u].length) roles[u] = ["dps"];
        }
        const okDs = ds.filter(d => mem.every(u => canQueue(this.att(this.sock(u)).s,d,hx)));
        if (!okDs.length) return this.sys(me, "Your party has no shared eligible dungeon.");
        if (m.random) for (let i=okDs.length-1;i>0;i--) { const j=Math.floor(Math.random()*(i+1)); [okDs[i],okDs[j]]=[okDs[j],okDs[i]]; }
        const id = "q" + this.seq++, e = { id, m: mem.slice(), roles, ds:okDs, hx, t:Date.now(), pid:p ? this.pof.get(me) : null, prop:null };
        this.lfg.set(id, e); for (const u of mem) this.lfgOf.set(u, id);
        this.lfgStatus(e); this.lfgFind();
        return;
      }
      case "lfgleave": {
        const eid = this.lfgOf.get(me); if (!eid) return;
        const e = this.lfg.get(eid); if (e && e.prop) { this.lfgDecide(e.prop, false, me); return; }
        this.lfgDrop(eid, `${a.n} left the queue.`);
        return;
      }
      case "lfgacc": {
        const P = this.props.get(str(m.id, 20)); if (!P || !(me in P.as)) return;
        if (!m.ok) { this.lfgDecide(P.id, false, me); return; }
        P.acc[me] = 1; for (const u of Object.keys(P.as)) this.to(u, { t: "lfgacc", n: Object.keys(P.acc).length, of: Object.keys(P.as).length });
        this.lfgDecide(P.id);
        return;
      }

      // v0.10.0 party management
      case "plead": {
        const p = this.partyOf(me), uid = str(m.id, 64);
        if (!p || p.leader !== me || uid === me || !p.m.includes(uid)) return;
        p.leader = uid; this.pcast(p, { t: "sys", m: `${this.name(uid)} is now the party leader.` }); this.partySend(this.pof.get(me));
        return;
      }
      case "prole": {
        const p = this.partyOf(me), r = str(m.r, 4);
        if (!p || !["tank", "heal", "dps"].includes(r)) return;
        p.roles = p.roles || {}; if (p.roles[me] === r) return; p.roles[me] = r; this.partySend(this.pof.get(me));
        return;
      }
      case "pdiff": {
        const p = this.partyOf(me), hx = m.hx ? 1 : 0;
        if (!p || p.leader !== me || (p.hx ? 1 : 0) === hx) return;
        if (p.m.some(u => { const w = this.sock(u); return w && this.att(w).inst; })) { this.sys(me, "Everyone must leave the dungeon before the difficulty changes."); return; }
        p.hx = hx; this.pcast(p, { t: "sys", m: hx ? "Party difficulty: Heroic. The Cinder Hollow becomes a level 40-45 dungeon with new boss mechanics and heroic gear." : "Party difficulty: Normal." });
        this.partySend(this.pof.get(me));
        return;
      }
      case "praid": {
        const p = this.partyOf(me), on = m.on ? 1 : 0;
        if (!p || p.leader !== me || (p.raid ? 1 : 0) === on) return;
        if (!on && p.m.length > PARTY_MAX) { this.sys(me, `A raid with more than ${PARTY_MAX} players cannot become a party.`); return; }
        p.raid = on; this.pcast(p, { t: "sys", m: on ? `The party is now a raid (up to ${RAID_MAX} players).` : "The raid is now a party (up to 5 players)." });
        this.partySend(this.pof.get(me));
        return;
      }
      case "coop": {
        // v0.12.7: gathering or crafting beside party members: tell the party where (at most every 1.5 s)
        const p = this.partyOf(me), k = m.k === "c" ? "c" : "g", now = Date.now();
        if (!p || now - (a.cpT || 0) < 1500) return;
        a.cpT = now; ws.serializeAttachment(a);
        this.pcast(p, { t: "coop", from: me, k, x: num(m.x), z: num(m.z) }, me);
        return;
      }
      case "wv": {
        // v0.12.7: the Ember Pit. Wave starts and hits are passed to the others in the same pit; hits are capped like
        // monster hits, and only the group leader (or a player alone) starts waves.
        const I = a.inst && this.insts.get(a.inst);
        if (!I || I.d !== PIT_D) return;
        const w = int(m.w, 1, 999);
        if (m.k === "start") {
          const p = this.partyOf(me); if (p && p.leader !== me) return;
          this.room(a.inst, { t: "wv", k: "start", w, l: int(m.l, 1, 60) }, ws); return;
        }
        if (m.k !== "hit") return;
        const now = Date.now(), lvl = (a.s && a.s.l) || 1;
        if (now - (a.hw || 0) > 1000) { a.hw = now; a.hc = 0; }
        a.hc = (a.hc || 0) + 1; ws.serializeAttachment(a);
        if (a.hc > MAX_HITS_PER_SEC) return;
        this.room(a.inst, { t: "wv", k: "hit", w, i: int(m.i, 0, 99), d: Math.min(int(m.d, 0, 100000), hitCap(lvl)) }, ws);
        return;
      }
      case "bgp": { const bid = this.bgOf.get(me); if (bid) this.bgTick(bid); return; }   // players in a match ping once a second, so the score keeps time
      case "bgq": {
        if (m.on) {
          if (this.bgOf.has(me)) { this.sys(me, "You are already in a Cinder Fields match."); return; }
          if (((a.s && a.s.l) || 1) < 10) { this.sys(me, "The Cinder Fields are for level 10 and up."); return; }
          if (!this.bgq.some(q => q.u === me)) this.bgq.push({ u: me, t: Date.now(), l: (a.s && a.s.l) || 1 });
          this.to(me, { t: "bgq", on: 1, n: this.bgq.length });
          this.bgMatch();
        } else { this.bgq = this.bgq.filter(q => q.u !== me); this.to(me, { t: "bgq", on: 0, n: this.bgq.length }); }
        return;
      }
      case "pready": {
        const p = this.partyOf(me), pid = this.pof.get(me);
        if (!p || p.leader !== me || p.rc) return;
        p.rc = { until: Date.now() + 30000, ans: { [me]: 1 } };
        this.pcast(p, { t: "rcheck", by: me, n: a.n, sec: 30 }, me);
        this.partySend(pid);
        setTimeout(() => this.rcCheck(pid, true), 30500);
        return;
      }
      case "prdy": {
        const p = this.partyOf(me), pid = this.pof.get(me);
        if (!p || !p.rc || me in p.rc.ans) return;
        p.rc.ans[me] = m.ok ? 1 : 0; this.partySend(pid); this.rcCheck(pid);
        return;
      }
      case "pmark": {   // raid markers on monsters: skull, cross, star, moon (0 clears)
        const p = this.partyOf(me), k = int(m.k, 0, 4), sid = int(m.id, 0, 99999), now = Date.now();
        if (!p) return; if (now - (a.mkT || 0) < 250) return; a.mkT = now; ws.serializeAttachment(a);
        this.pcast(p, { t: "pmark", id: sid, k, by: me, n: a.n });
        return;
      }
      case "pping": {
        const p = this.partyOf(me), now = Date.now();
        if (!p || now - (a.pgT || 0) < 1000) return; a.pgT = now; ws.serializeAttachment(a);
        this.pcast(p, { t: "pping", x: num(m.x), z: num(m.z), n: a.n, by: me });
        return;
      }
      case "pstat": {   // damage and healing meter: each member reports their own totals
        const p = this.partyOf(me), now = Date.now();
        if (!p || now - (a.psT || 0) < 1500) return; a.psT = now; ws.serializeAttachment(a);
        this.pcast(p, { t: "pstat", id: me, d: int(m.d, 0, 1e9), h: int(m.h, 0, 1e9), tk: int(m.tk, 0, 1e9), dd: int(m.dd, 0, 999) }, me);
        return;
      }
      case "pmreset": {
        const p = this.partyOf(me);
        if (!p || p.leader !== me) return;
        this.pcast(p, { t: "pmreset", n: a.n });
        return;
      }
      case "pkick": {
        const p = this.partyOf(me), uid = str(m.id, 64);
        if (!p || p.leader !== me || uid === me || !p.m.includes(uid)) return;
        this.sys(uid, "You were removed from the party.");
        this.leaveParty(uid, "was removed from the party");
        return;
      }

      // ----- trading -----
      case "treq": {
        const w = m.id ? this.sock(str(m.id, 64)) : this.byName(m.to);
        if (!w) { this.sys(me, "That player is not online."); return; }
        const tid = this.att(w).id;
        if (tid === me) return;
        if (this.blocks(tid, me)) { this.sys(me, `${this.att(w).n} is not accepting trades from you.`); return; }
        if (this.tof.get(me) || this.tof.get(tid)) { this.sys(me, "One of you is already trading."); return; }
        if (this.dist(this.pos(me), this.pos(tid)) > TRADE_RANGE) { this.sys(me, `Move closer to ${this.att(w).n} to trade (within ${TRADE_RANGE} m).`); return; }
        this.treq.set(tid, me);
        this.to(tid, { t: "treq", from: me, n: a.n });
        this.sys(me, `Trade request sent to ${this.att(w).n}.`);
        return;
      }
      case "tacc": {
        const from = this.treq.get(me);
        this.treq.delete(me);
        if (!from || !this.sock(from)) { this.sys(me, "That trade request has expired."); return; }
        if (this.tof.get(me) || this.tof.get(from)) return;
        const tid = "t" + this.seq++;
        this.trades.set(tid, { a: from, b: me, off: { [from]: { items: {}, gold: 0 }, [me]: { items: {}, gold: 0 } }, acc: {} });
        this.tof.set(from, tid); this.tof.set(me, tid);
        this.to(from, { t: "topen", id: me, n: a.n });
        ws.send(JSON.stringify({ t: "topen", id: from, n: this.name(from) }));
        this.tradeSend(tid);
        return;
      }
      case "tdec": {
        const from = this.treq.get(me);
        this.treq.delete(me);
        if (from) this.sys(from, `${a.n} declined your trade request.`);
        return;
      }
      case "toffer": {
        const tid = this.tof.get(me), t = tid && this.trades.get(tid);
        if (!t || t.phase) return;
        t.off[me] = cleanOffer(m.o); t.acc = {};
        this.tradeSend(tid);
        return;
      }
      case "tok": {
        const tid = this.tof.get(me), t = tid && this.trades.get(tid);
        if (!t) return;
        if (t.phase) return;
        t.acc[me] = true;
        if (t.acc[t.a] && t.acc[t.b]) {
          // both accepted: ask each side to confirm it still holds what it offers and has room for what it gets
          t.phase = "commit"; t.cok = {};
          for (const u of [t.a, t.b]) { const o = u === t.a ? t.b : t.a; this.to(u, { t: "tcommit", tid, give: t.off[u], get: t.off[o] }); }
          this.commits.set(tid, setTimeout(() => { if (this.trades.get(tid) === t) this.tradeEnd(t.a, "The trade timed out while finishing. Nothing changed hands."); }, 10000));
          return;
        }
        this.tradeSend(tid);
        return;
      }
      case "tcancel": this.tradeEnd(me, `${a.n} cancelled the trade.`); return;
      case "tcok": {
        const tid = this.tof.get(me), t = tid && this.trades.get(tid);
        if (!t || t.settling || t.phase !== "commit" || m.tid !== tid) return;
        t.cok[me] = true;
        if (!(t.cok[t.a] && t.cok[t.b])) return;
        clearTimeout(this.commits.get(tid)); this.commits.delete(tid);
        t.settling = true;
        const na = this.name(t.a), nb = this.name(t.b), gid = tid + ":" + Date.now();
        try {
          await this.settle([
            [t.a, { tid:gid, give:t.off[t.a], get:t.off[t.b], n:nb }],
            [t.b, { tid:gid, give:t.off[t.b], get:t.off[t.a], n:na }]
          ]);
        } catch (err) {
          t.settling = false;
          this.tradeEnd(me, "Trade could not be saved. No exchange was committed.");
          throw err;
        }
        this.trades.delete(tid); this.tof.delete(t.a); this.tof.delete(t.b);
        return;
      }
      case "tcfail": { const tid = this.tof.get(me); if (tid) { clearTimeout(this.commits.get(tid)); this.commits.delete(tid); } this.tradeEnd(me, `The trade could not finish: ${txt(m.why, 120) || "something changed"}. Nothing changed hands.`); return; }
      case "tack": {
        const k = "pend:" + me, l = (await this.ctx.storage.get(k)) || [], d = l.find(x => x.tid === m.tid), left = l.filter(x => x.tid !== m.tid);
        const ov = m.ovf ? this.ibxItems(m.ovf, 1e9) : null;
        if (d && ov && Object.keys(ov).length) {
          // v0.11.2 what did not fit goes to the reward inbox in the same write that clears the delivery (never more than it brought)
          const got = (d.get && d.get.items) || {}, items = {};
          for (const id in ov) { const n = Math.min(ov[id], int(got[id], 0, 1e9)); if (n > 0) items[id] = n; }
          const bk = "ibx:" + me, b = (await this.ctx.storage.get(bk)) || [];
          if (Object.keys(items).length && !b.some(e => e.iid === "d:" + d.tid))
            b.push({ iid: "d:" + d.tid, src: d.mk === "boss" || d.bg ? "Boss loot" : d.mk === "inbox" ? "Reward inbox" : d.mk ? "Market" : "Trade", n: d.n || "", items, gold: 0, ts: Date.now(), sv: 1, mk: d.mk || "trade", ...(d.mk === "boss" || d.bg ? { bg: 1, hx: d.hx ? 1 : 0 } : {}) });
          await this.ctx.storage.put({ [k]: left, [bk]: b });
          this.to(me, { t: "tackd", tid: m.tid }); await this.ibxSend(me, false, true);
          return;
        }
        if (left.length !== l.length) { if (left.length) await this.ctx.storage.put(k, left); else await this.ctx.storage.delete(k); }
        if (m.ovf) this.to(me, { t: "tackd", tid: str(m.tid, 80) });
        return;
      }

      // ----- v0.11.2 reward inbox -----
      case "ibx": await this.ibxSend(me); return;
      case "iput": {   // a reward the game gave (quest, dungeon) that did not fit: kept on the server until claimed
        const iid = str(m.iid, 40), items = this.ibxItems(m.items, 1e6);
        if (!/^c[a-z0-9]{6,39}$/.test(iid) || !Object.keys(items).length) return;
        const ok = await this.ibxPut(me, { iid, src: str(m.src, 24) || "Reward", n: "", items, gold: 0, ts: Date.now(), sv: 0 });
        if (ok) { this.to(me, { t: "iputd", iid }); await this.ibxSend(me, false, true); }
        else this.sys(me, "Your reward inbox is full (300 rewards). Claim some first; this one stays in your save meanwhile.");
        return;
      }
      case "iclaim": {
        const iid = str(m.iid, 48), bk = "ibx:" + me, b = (await this.ctx.storage.get(bk)) || [], e = b.find(x => x.iid === iid);
        if (!e) { await this.ibxSend(me); return; }
        const tid = "ib:" + iid, k = "pend:" + me, l = (await this.ctx.storage.get(k)) || [];
        if (l.some(x => x.tid === tid)) return;
        const d = { tid, give: EMPTY(), get: { items: e.items || {}, gold: int(e.gold, 0, 1e9) }, n: "Reward inbox", mk: "inbox" };
        if (e.bg || e.mk === "boss") { d.bg = 1; d.hx = e.hx ? 1 : 0; }   // boss gear gets its random stats when it is claimed
        if (e.sv && this.env.RCPT_KEY) {
          const g = d.get.gold, i = Object.values(d.get.items).reduce((a, x) => a + int(x, 0, 1e9), 0), ts = Date.now();
          if (g > 0 || i > 0) d.rc = { t: tid, g, i, ts, s: await this.sign(`${me}|${tid}|${g}|${i}|${ts}`) };
        }
        l.push(d);
        await this.ctx.storage.put({ [k]: l, [bk]: b.filter(x => x !== e) });
        await this.txAdd({ t: Date.now(), u: me, tid, n: "Reward inbox", mk: "inbox", give: d.give, get: d.get });
        this.to(me, Object.assign({ t: "tdone" }, d)); await this.ibxSend(me);
        return;
      }

      // ----- player market -----
      case "mopen": await this.marketWrite(() => this.mkSweep()); await this.mkState(me); return;
      case "mlist": case "mord": {
        if (this.mcu.has(me)) return this.sys(me, "Wait for your last market action to finish.");
        const id = itemId(m.id), n = int(m.n, 1, 9999), p = int(m.p, 1, 1e6), M = await this.mkLoad(), ord = m.t === "mord", arr = ord ? M.os : M.ls;
        if (!id || !n || !p) return this.sys(me, "That listing is not valid.");
        if (isBound(id)) return this.sys(me, "Soulbound items cannot be sold.");
        if (isInst(id) && (ord || n !== 1)) return this.sys(me, ord ? "Buy orders are for ordinary items, not a particular copy." : "A particular copy of an item is listed one at a time.");
        if (arr.filter(x => x.u === me).length >= MK_PER) return this.sys(me, `You can have at most ${MK_PER} ${ord ? "buy orders" : "listings"} at once.`);
        if (arr.length >= MK_MAX) return this.sys(me, "The market is full right now. Try again later.");
        if (n * p > 1e9) return this.sys(me, "That is too much gold for one listing.");
        this.mcStart(me, { k: ord ? "ord" : "list", id, n, p }, ord ? { items: {}, gold: n * p } : { items: { [id]: n }, gold: 0 }, EMPTY());
        return;
      }
      case "mbuy": case "mfill": {
        if (this.mcu.has(me)) return this.sys(me, "Wait for your last market action to finish.");
        const M = await this.mkLoad(), fill = m.t === "mfill", x = fill ? M.os.find(O => O.oid === m.ref) : M.ls.find(L => L.lid === m.ref);
        if (!x) { await this.mkState(me); return this.sys(me, fill ? "That order is gone." : "That listing is gone."); }
        if (x.u === me) return this.sys(me, fill ? "You cannot fill your own order." : "You cannot buy your own listing. Cancel it instead.");
        const n = Math.min(int(m.n, 1, 9999), this.avail(x));
        if (n < 1) { await this.mkState(me); return this.sys(me, "Someone else got there first."); }
        const g = n * x.p, net = g - Math.ceil(g * MK_TAX);
        this.mcStart(me, { k: fill ? "fill" : "buy", ref: x.lid || x.oid, id: x.id, n, p: x.p },
          fill ? { items: { [x.id]: n }, gold: 0 } : { items: {}, gold: g }, fill ? { items: {}, gold: net } : { items: { [x.id]: n }, gold: 0 });
        return;
      }
      case "mcfail": { const c = this.mcu.get(me) === m.cid && this.mcEnd(m.cid); if (c) this.sys(me, `The market action could not finish: ${txt(m.why, 120) || "something changed"}. Nothing changed hands.`); return; }
      case "mcok": return this.marketWrite(async () => {
        if (this.mcu.get(me) !== m.cid) return;
        const c = this.mcEnd(m.cid);
        if (!c) return;
        const M = structuredClone(await this.mkLoad()), rows = [], history = [], id = c.id, n = c.n, tid = "m:" + m.cid;
        if (c.k === "list") {
          M.ls.push({ lid: "L" + m.cid, u: me, sn: a.n, id, n, p: c.p, t: now0() });
          rows.push([me, { tid, give: { items: { [id]: n }, gold: 0 }, get: EMPTY(), n: "the Ember Exchange", mk: "list", id, q: n }]);
          history.push([me, { k: "list", id, n, g: c.p }]);
        } else if (c.k === "ord") {
          M.os.push({ oid: "O" + m.cid, u: me, bn: a.n, id, n, p: c.p, t: now0() });
          rows.push([me, { tid, give: { items: {}, gold: n * c.p }, get: EMPTY(), n: "the Ember Exchange", mk: "ord", id, q: n }]);
          history.push([me, { k: "ord", id, n, g: c.p }]);
        } else {
          const fill = c.k === "fill", arr = fill ? M.os : M.ls, x = arr.find(y => (y.lid || y.oid) === c.ref);
          if (!x || x.n < n) { this.sys(me, "That offer changed before it finished. Nothing changed hands."); await this.mkState(me); return; }
          x.n -= n; if (x.n <= 0) arr.splice(arr.indexOf(x), 1);
          const g = n * c.p, tax = Math.ceil(g * MK_TAX);
          if (fill) { // the filler gets gold now; the order's gold was taken when it was placed
            rows.push([me, { tid, give: { items: { [id]: n }, gold: 0 }, get: { items: {}, gold: g - tax }, n: x.bn, mk: "fill", id, q: n, tax }]);
            rows.push([x.u, { tid: tid + ":o", give: EMPTY(), get: { items: { [id]: n }, gold: 0 }, n: a.n, mk: "ofilled", id, q: n }]);
            history.push([me, { k: "fill", id, n, g: g - tax, w: x.bn }]); history.push([x.u, { k: "ofilled", id, n, g, w: a.n }]);
          } else {
            rows.push([me, { tid, give: { items: {}, gold: g }, get: { items: { [id]: n }, gold: 0 }, n: x.sn, mk: "buy", id, q: n }]);
            rows.push([x.u, { tid: tid + ":s", give: EMPTY(), get: { items: {}, gold: g - tax }, n: a.n, mk: "sold", id, q: n, tax }]);
            history.push([me, { k: "buy", id, n, g, w: x.sn }]); history.push([x.u, { k: "sold", id, n, g: g - tax, w: a.n }]);
          }
        }
        await this.commitMarket(M, rows, history); await this.mkState(me);
        return;
      });
      case "mcancel": return this.marketWrite(async () => {
        const M = structuredClone(await this.mkLoad()), rows = [], history = [], L = M.ls.find(x => x.lid === m.ref && x.u === me), O = !L && M.os.find(x => x.oid === m.ref && x.u === me), x = L || O;
        if (!x) return;
        if (this.mres.get(m.ref)) return this.sys(me, "Someone is buying from that right now. Try again in a moment.");
        if (L) M.ls.splice(M.ls.indexOf(L), 1); else M.os.splice(M.os.indexOf(O), 1);
        rows.push([me, { tid: "mc:" + m.ref, give: EMPTY(), get: L ? { items: { [x.id]: x.n }, gold: 0 } : { items: {}, gold: x.n * x.p }, n: "the Ember Exchange", mk: L ? "cancel" : "ocancel", id: x.id, q: x.n }]);
        history.push([me, { k: L ? "cancel" : "ocancel", id: x.id, n: x.n, g: L ? 0 : x.n * x.p }]);
        await this.commitMarket(M, rows, history); await this.mkState(me);
        return;
      });

      // ----- friends, blocks, reports -----
      case "fadd": case "badd": {
        const w = m.id ? this.sock(str(m.id, 64)) : this.byName(m.to);
        if (!w) { this.sys(me, "That player is not online. You can add friends and blocks while they are online."); return; }
        const tid = this.att(w).id, x = this.so(me);
        if (tid === me) return;
        if (m.t === "fadd") { if (Object.keys(x.fr).length >= 100) { this.sys(me, "Your friends list is full (100)."); return; } x.fr[tid] = this.att(w).n; delete x.bl[tid]; this.sys(me, `${this.att(w).n} added to your friends.`); }
        else { if (Object.keys(x.bl).length >= 200) { this.sys(me, "Your block list is full (200)."); return; } x.bl[tid] = this.att(w).n; delete x.fr[tid]; this.sys(me, `${this.att(w).n} is blocked. You will not see their chat, whispers, trades or invites.`); }
        await this.soSave(me); this.soSend(me);
        return;
      }
      case "frem": case "brem": {
        const x = this.so(me), id = str(m.id, 64);
        if (m.t === "frem") delete x.fr[id]; else delete x.bl[id];
        await this.soSave(me); this.soSend(me);
        return;
      }
      case "rep": {
        const w = m.id ? this.sock(str(m.id, 64)) : this.byName(m.to), tid = w ? this.att(w).id : str(m.id, 64), whon = w ? this.att(w).n : str(m.to, 16);
        if (!tid && !whon) return;
        if (now0() - (a.rt || 0) < 20000) { this.sys(me, "Please wait a moment before sending another report."); return; }
        a.rt = now0(); ws.serializeAttachment(a);
        await this.logPush("reports", { t: now0(), by: me, byn: a.n, who: tid, whon, why: txt(m.why, 40), note: txt(m.note, 300), chat: (Array.isArray(m.chat) ? m.chat : []).slice(-12).map(c => txt(c, 200)), pos: a.s ? [a.s.x, a.s.z] : null }, 500);
        this.sys(me, `Thank you. Your report about ${whon || "that player"} was sent to the moderators.`);
        return;
      }
      case "bug": {
        if (now0() - (a.bt || 0) < 15000) return;
        a.bt = now0(); ws.serializeAttachment(a);
        await this.logPush("bugs", { t: now0(), by: me, byn: a.n, v: str(m.v, 20), note: txt(m.note, 600), errs: (Array.isArray(m.errs) ? m.errs : []).slice(-10).map(e => txt(e, 300)), pos: a.s ? [a.s.x, a.s.z] : null }, 300);
        this.sys(me, "Thank you. Your problem report was sent.");
        return;
      }
      case "mod": {
        if (!this.isMod(me)) return;
        const cmd = str(m.cmd, 12), w = m.to ? this.byName(m.to) : null, tid = w ? this.att(w).id : null;
        if (cmd === "mute" && tid) { const mins = int(m.mins, 1, 10080); this.mutes[tid] = Date.now() + mins * 60000; await this.ctx.storage.put("mutes", this.mutes); this.sys(tid, `A moderator muted you for ${mins} minutes.`); this.sys(me, `${this.att(w).n} muted for ${mins} minutes.`); }
        else if (cmd === "unmute" && tid) { delete this.mutes[tid]; await this.ctx.storage.put("mutes", this.mutes); this.sys(me, `${this.att(w).n} unmuted.`); }
        else if (cmd === "kick" && tid) { this.sys(me, `${this.att(w).n} was removed from the world.`); try { w.close(4004, "Removed by a moderator"); } catch (e) {} }
        else if (cmd === "tx") { const l = await this.txAll(); this.to(me, { t: "modlist", kind: "tx", l: l.slice(-25).reverse() }); }
        else if (cmd === "reports" || cmd === "bugs") { const l = (await this.ctx.storage.get(cmd)) || []; this.to(me, { t: "modlist", kind: cmd, l: l.slice(-25).reverse() }); }
        else if (cmd === "addmod" && tid) { this.mods[tid] = this.att(w).n; await this.ctx.storage.put("mods", this.mods); this.to(tid, { t: "mod" }); this.sys(me, `${this.att(w).n} is now a moderator.`); }
        else if (cmd === "comp" && tid) {   // v0.11.2 compensation goes to the player's reward inbox
          const items = this.ibxItems(m.items, 1e5), gold = int(m.gold, 0, 1e7);
          if (!Object.keys(items).length && !gold) return this.sys(me, "Nothing to send.");
          const ok = await this.ibxPut(tid, { iid: "m" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7), src: "Compensation", n: str(m.why, 60), items, gold, ts: Date.now(), sv: 1 });
          if (ok) await this.txAdd({ t: Date.now(), u: tid, tid: "comp", n: "Compensation by " + (a.n || "a moderator"), mk: "comp", give: EMPTY(), get: { items, gold } });
          if (ok) { this.sys(me, `Compensation sent to ${this.att(w).n}'s reward inbox.`); await this.ibxSend(tid, false, true); this.sys(tid, "A moderator sent you compensation. It is waiting in your reward inbox."); }
          else this.sys(me, "That player's reward inbox is full.");
        }
        else this.sys(me, "Moderator commands: /mute name minutes, /unmute name, /remove name, /reports, /bugs, /addmod name, /compensate name item amount [gold] [reason]");
        return;
      }

      // ----- PvP: duels and the Ember Arena -----
      case "dreq": {
        const w = m.id ? this.sock(str(m.id, 64)) : this.byName(m.to);
        if (!w) { this.sys(me, "That player is not online."); return; }
        if (this.blocks(this.att(w).id, me)) { this.sys(me, `${this.att(w).n} is not accepting duels from you.`); return; }
        const tid = this.att(w).id;
        if (tid === me) return;
        if (this.duels.get(me) || this.duels.get(tid)) { this.sys(me, "One of you is already in a duel."); return; }
        if (this.dist(this.pos(me), this.pos(tid)) > 30) { this.sys(me, `Move closer to ${this.att(w).n} to duel (within 30 m).`); return; }
        this.dreq.set(tid, me);
        this.to(tid, { t: "dreq", from: me, n: a.n });
        this.sys(me, `Duel challenge sent to ${this.att(w).n}.`);
        return;
      }
      case "dacc": {
        const from = this.dreq.get(me);
        this.dreq.delete(me);
        if (!from || !this.sock(from) || this.duels.get(me) || this.duels.get(from)) { this.sys(me, "That challenge has expired."); return; }
        const start = Date.now() + 3000;
        this.duels.set(me, { o: from, start }); this.duels.set(from, { o: me, start });
        this.to(me, { t: "duel", id: from, n: this.name(from), in: 3 });
        this.to(from, { t: "duel", id: me, n: a.n, in: 3 });
        return;
      }
      case "ddec": { const from = this.dreq.get(me); this.dreq.delete(me); if (from) this.sys(from, `${a.n} declined your duel.`); return; }
      case "pvp": {
        const tid = str(m.id, 64), d = Math.min(int(m.d, 0, 3000), hitCap((a.s && a.s.l) || 1)), w = this.sock(tid);
        if (!w || !d || tid === me) return;
        const duel = this.duels.get(me), now = Date.now();
        const okDuel = duel && duel.o === tid && now >= duel.start;
        const okArena = inArena(this.pos(me)) && inArena(this.pos(tid)) && !this.duels.get(me) && !this.duels.get(tid);
        const bid = this.bgOf.get(me), BM = bid && this.bgs.get(bid), okBg = BM && this.bgOf.get(tid) === bid && BM.teams[me] !== BM.teams[tid] && a.inst === bid && this.roomOf(tid) === bid;
        if (!okDuel && !okArena && !okBg) return;
        if (this.dist(this.pos(me), this.pos(tid)) > 40) return;
        this.to(tid, { t: "phit", from: me, n: a.n, d });
        return;
      }
      case "pdown": {
        const by = str(m.by, 64), duel = this.duels.get(me);
        if (duel && duel.o === by) { this.duelEnd(me, `${this.name(by)} won a duel against ${a.n}!`); return; }
        { const bid = this.bgOf.get(me), BM = bid && this.bgs.get(bid);
          if (BM && this.bgOf.get(by) === bid && BM.teams[by] !== BM.teams[me]) { BM.s[BM.teams[by]] += BG_KILL; BM.k[by] = (BM.k[by] || 0) + 1; this.room(bid, { t: "bgev", m: `${this.name(by)} defeated ${a.n} (+${BG_KILL} for ${BM.teams[by] === "r" ? "Red" : "Blue"}).` }); this.bgTick(bid, true); return; } }
        if (inArena(this.pos(me))) this.all({ t: "sys", m: `${this.name(by)} defeated ${a.n} in the Ember Arena.` });
        return;
      }

      // ----- guilds -----
      case "gcreate": {
        if (this.gidOf(me)) { this.sys(me, "You are already in a guild."); return; }
        const n = txt(m.n, 24), tag = txt(m.tag, 4).toUpperCase();
        if (!/^[A-Za-z0-9 ']{3,24}$/.test(n) || !/^[A-Z0-9]{2,4}$/.test(tag)) { this.sys(me, "Guild names need 3-24 letters or numbers; tags need 2-4 letters or numbers."); return; }
        for (const g of Object.values(this.guilds)) if (g.n.toLowerCase() === n.toLowerCase() || g.tag === tag) { this.sys(me, "That guild name or tag is already taken."); return; }
        const gid = "g" + Date.now().toString(36);
        this.guilds[gid] = { n, tag, leader: me, motd: "Welcome to " + n + "!", m: { [me]: { n: a.n, r: "leader" } } };
        await this.gsave();
        this.to(me, { t: "gcreated" });
        this.gsend(gid);
        this.all({ t: "sys", m: `${a.n} founded the guild ${n} <${tag}>.` });
        return;
      }
      case "ginv": {
        const gid = this.gidOf(me), rk = this.rank(gid, me);
        if (!gid || rk === "member") { this.sys(me, "Only guild officers and the leader can invite."); return; }
        const w = this.byName(m.to);
        if (!w) { this.sys(me, "That player is not online."); return; }
        const tid = this.att(w).id;
        if (this.gidOf(tid)) { this.sys(me, `${this.att(w).n} is already in a guild.`); return; }
        if (Object.keys(this.guilds[gid].m).length >= GUILD_MAX) { this.sys(me, "Your guild is full."); return; }
        this.ginv.set(tid, { gid, from: me });
        this.to(tid, { t: "ginv", n: a.n, g: this.guilds[gid].n, tag: this.guilds[gid].tag });
        this.sys(me, `Guild invite sent to ${this.att(w).n}.`);
        return;
      }
      case "gacc": {
        const iv = this.ginv.get(me); this.ginv.delete(me);
        if (!iv || !this.guilds[iv.gid] || this.gidOf(me)) { this.sys(me, "That guild invite has expired."); return; }
        this.guilds[iv.gid].m[me] = { n: a.n, r: "member" };
        await this.gsave();
        this.gsys(iv.gid, `${a.n} joined the guild.`);
        this.gsend(iv.gid);
        return;
      }
      case "gdec": { const iv = this.ginv.get(me); this.ginv.delete(me); if (iv) this.sys(iv.from, `${a.n} declined your guild invite.`); return; }
      case "gleave": {
        const gid = this.gidOf(me);
        if (!gid) return;
        const g = this.guilds[gid];
        delete g.m[me];
        this.to(me, { t: "guild", g: null });
        const left = Object.keys(g.m);
        if (!left.length) { delete this.guilds[gid]; await this.gsave(); return; }
        if (g.leader === me) { const nl = left.find(u => g.m[u].r === "officer") || left[0]; g.leader = nl; g.m[nl].r = "leader"; this.gsys(gid, `${g.m[nl].n} is now the guild leader.`); }
        await this.gsave();
        this.gsys(gid, `${a.n} left the guild.`);
        this.gsend(gid);
        return;
      }
      case "gkick": case "gpromote": case "gdemote": {
        const gid = this.gidOf(me), g = gid && this.guilds[gid], rk = this.rank(gid, me);
        if (!g) return;
        const tid = Object.keys(g.m).find(u => g.m[u].n.toLowerCase() === String(m.to || "").toLowerCase());
        if (!tid || tid === me) { this.sys(me, "No guild member with that name."); return; }
        const tr = g.m[tid].r;
        if (m.t === "gkick") {
          if (!(rk === "leader" || (rk === "officer" && tr === "member"))) { this.sys(me, "You can't remove that member."); return; }
          delete g.m[tid]; this.to(tid, { t: "guild", g: null }); this.sys(tid, `You were removed from ${g.n}.`);
          this.gsys(gid, `${a.n} removed ${this.name(tid) === "Someone" ? "a member" : this.name(tid)} from the guild.`);
        } else {
          if (rk !== "leader") { this.sys(me, "Only the guild leader can change ranks."); return; }
          g.m[tid].r = m.t === "gpromote" ? "officer" : "member";
          this.gsys(gid, `${g.m[tid].n} is now ${m.t === "gpromote" ? "an officer" : "a member"}.`);
        }
        await this.gsave(); this.gsend(gid);
        return;
      }
      case "gmotd": {
        const gid = this.gidOf(me);
        if (!gid || this.rank(gid, me) === "member") return;
        this.guilds[gid].motd = txt(m.m, 140);
        await this.gsave(); this.gsend(gid);
        return;
      }
      case "gc": {
        const gid = this.gidOf(me), text = txt(m.m, 160);
        if (!text) return;
        if (!gid) { this.sys(me, "You are not in a guild."); return; }
        if (this.muted(me)) { this.sys(me, "You are muted."); return; }
        for (const u in this.guilds[gid].m) if (!this.blocks(u, me)) this.to(u, { t: "c", ch: "g", id: me, n: a.n, m: text });
        return;
      }
    }
  }

  async webSocketClose(ws, code) { try { await this.onClose(ws, code); } finally { await this.ptSave(); } }
  async onClose(ws, code) {
    const a = this.att(ws);
    if (a.id && !this.users(ws).some(w => this.att(w).id === a.id)) {
      if (a.inst) this.igrace.set(a.id, { id: a.inst, until: Date.now() + this.idle() });
      this.tradeEnd(a.id, `${a.n} left the game, so the trade was cancelled.`);
      { const eid = this.lfgOf.get(a.id), e = eid && this.lfg.get(eid); if (e) { if (e.prop) this.lfgDecide(e.prop, false, a.id); this.lfgDrop(eid, `${a.n} left the game, so the group left the queue.`); } }
      this.leaveParty(a.id, "left the game", a.n);
      this.release(a.id);
      { const cid = this.mcu.get(a.id); if (cid) this.mcEnd(cid); }
      this.inv.delete(a.id); this.treq.delete(a.id); this.dreq.delete(a.id); this.ginv.delete(a.id);
      this.duelEnd(a.id, `${a.n} left the game, so the duel was cancelled.`);
      this.bgLeave(a.id, "left the game");
      const g = this.gidOf(a.id);
      if (g) setTimeout(() => this.gsend(g), 50);
      this.all({ t: "l", id: a.id }, ws);
      this.isweep(true);
      await this.presence(a.id, a.n, false); this.soc.delete(a.id);
    }
    try { ws.close(code === 1005 || code === 1006 ? 1000 : code, "bye"); } catch (e) {}
  }

  async webSocketError(ws) { await this.webSocketClose(ws, 1011); }
}
