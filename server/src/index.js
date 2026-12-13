// Joy Through Ruin - world server (Cloudflare Worker + Durable Object)
// Relays players, runs shared monster health/kills, parties, whispers and trades.
import { DurableObject } from "cloudflare:workers";

const SB_URL = "https://vnnegkglkcsstjsugrdn.supabase.co";
const SB_KEY = "sb_publishable_apQZr2oZdfVt86t3dRirqg_9L4vhDv6";
const HDR = { "access-control-allow-origin": "*", "content-type": "text/plain" };
const PARTY_MAX = 5, SHARE_RANGE = 60, TRADE_RANGE = 25, GUILD_MAX = 50, DUEL_RANGE = 50, DUEL_TIME = 120000;
const ARENA = { x: -30, z: 40, r: 12 };
// Anti-cheat: legitimate teleport destinations (shrine, dungeon doors, waygates, boat, arena gate)
const TP = [[0, 6], [600, 8], [0, -121], [10, 88], [10, 47.5], [-1000, -116], [9, -31], [800, 6], [1000, 6], [1200, 6], [-900, -38], [-1100, 118], [-30, 25]];
const MAX_SPEED = 24, BURST = 16, MAX_HITS_PER_SEC = 14;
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
    if (url.pathname === "/") return new Response("Joy Through Ruin world server is running.", { headers: HDR });
    return new Response("Not found", { status: 404, headers: HDR });
  },
  // Daily keep-alive so the free Supabase project never pauses for inactivity.
  async scheduled(event, env, ctx) {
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
    hp: int(s.hp, 0, 1e6), mh: int(s.mh, 1, 1e6), r: str(s.r, 24), p: str(s.p, 12), lk: /^\d{5}$/.test(s.lk) ? s.lk : "", g: "" };
}
const MK_TAX = 0.05, MK_LIFE = 3 * 864e5, MK_PER = 10, MK_MAX = 400, EMPTY = () => ({ items: {}, gold: 0 });
const itemId = v => /^[a-z0-9_]{2,24}$/.test(String(v || "")) ? String(v) : "";
function cleanOffer(o) {
  const items = {};
  let n = 0;
  if (o && typeof o.items === "object") for (const k in o.items) {
    if (n >= 12) break;
    const id = str(k, 24), c = int(o.items[k], 0, 99999);
    if (id && c > 0) { items[id] = c; n++; }
  }
  return { items, gold: int(o && o.gold, 0, 1e9) };
}

export class World extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.mons = new Map();    // sid -> {hp,max,dead,until,owner,dmg,x,z}
    this.parties = new Map(); // pid -> {leader, m:[uid]}
    this.pof = new Map();     // uid -> pid
    this.inv = new Map();     // invitee uid -> inviter uid
    this.treq = new Map();    // target uid -> requester uid
    this.trades = new Map();  // tid -> {a,b,off:{},acc:{}}
    this.tof = new Map();     // uid -> tid
    this.seq = 1;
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
    return { id: gid, n: g.n, tag: g.tag, leader: g.leader, motd: g.motd || "", m: Object.entries(g.m).map(([id, v]) => ({ id, n: v.n, r: v.r, on: on.has(id) })) };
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
    if (new URL(req.url).pathname === "/count") {
      return new Response(JSON.stringify({ online: this.users().length }), { headers: { ...HDR, "content-type": "application/json" } });
    }
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    server.serializeAttachment({ id: null });
    return new Response(null, { status: 101, webSocket: client });
  }

  // ---------- helpers ----------
  att(w) { return w.deserializeAttachment() || {}; }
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
  async logPush(key, item, cap) { const l = (await this.ctx.storage.get(key)) || []; l.push(item); while (l.length > cap) l.shift(); await this.ctx.storage.put(key, l); return l.length; }
  // ----- trades: deliveries are stored until each side confirms, so a disconnect can never lose or duplicate items -----
  // v0.9.14: every delivery that brings gold or items carries a receipt signed with RCPT_KEY (a Worker secret). The save
  // check in the database verifies it, so income from trades and the market is never refused as "too fast".
  async sign(msg) {
    const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(this.env.RCPT_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(msg)));
    return [...sig].map(b => b.toString(16).padStart(2, "0")).join("");
  }
  async deliver(uid, d) {
    const k = "pend:" + uid, l = (await this.ctx.storage.get(k)) || [];
    const old = l.find(x => x.tid === d.tid);
    if (old) { this.to(uid, Object.assign({ t: "tdone" }, old)); return; }
    const g = int(d.get && d.get.gold, 0, 1e12), i = Object.values((d.get && d.get.items) || {}).reduce((a, b) => a + int(b, 0, 1e9), 0);
    if (this.env.RCPT_KEY && (g > 0 || i > 0)) { const ts = Date.now(); d.rc = { t: d.tid, g, i, ts, s: await this.sign(`${uid}|${d.tid}|${g}|${i}|${ts}`) }; }
    l.push(d); await this.ctx.storage.put(k, l);
    await this.logPush("tx", { t: Date.now(), u: uid, tid: d.tid, n: d.n || "", mk: d.mk || "trade", give: d.give, get: d.get }, 2000);
    this.to(uid, Object.assign({ t: "tdone" }, d));
  }

  // ----- player market: every change of hands goes through deliver(), so it survives disconnects and reaches offline sellers -----
  async mkLoad() { if (!this.mkt) this.mkt = Object.assign({ ls: [], os: [] }, (await this.ctx.storage.get("mkt")) || {}); return this.mkt; }
  async mkSave() { await this.ctx.storage.put("mkt", this.mkt); this.all({ t: "mchg" }); }
  async mkHist(uid, e) { await this.logPush("mh:" + uid, Object.assign({ t: now0() }, e), 40); }
  avail(x) { return x.n - (this.mres.get(x.lid || x.oid) || 0); }
  async mkSweep() { // listings and orders expire after 3 days and go back to their owner
    const M = await this.mkLoad(), cut = now0() - MK_LIFE; let ch = false;
    for (const L of M.ls.filter(L => L.t < cut && !this.mres.get(L.lid))) { M.ls = M.ls.filter(x => x !== L); ch = true;
      await this.deliver(L.u, { tid: "mx:" + L.lid, give: EMPTY(), get: { items: { [L.id]: L.n }, gold: 0 }, n: "the Ember Exchange", mk: "expired", id: L.id, q: L.n }); await this.mkHist(L.u, { k: "expired", id: L.id, n: L.n, g: 0 }); }
    for (const O of M.os.filter(O => O.t < cut && !this.mres.get(O.oid))) { M.os = M.os.filter(x => x !== O); ch = true;
      await this.deliver(O.u, { tid: "mx:" + O.oid, give: EMPTY(), get: { items: {}, gold: O.n * O.p }, n: "the Ember Exchange", mk: "oexpired", id: O.id, q: O.n }); await this.mkHist(O.u, { k: "oexpired", id: O.id, n: O.n, g: O.n * O.p }); }
    if (ch) await this.mkSave();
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

  // ---------- monsters ----------
  mon(sid, max) {
    let e = this.mons.get(sid);
    const now = Date.now();
    if (!e) { e = { hp: max, max, dead: false, until: 0, owner: null, dmg: {}, x: 0, z: 0 }; this.mons.set(sid, e); }
    if (e.dead && now >= e.until) { e.dead = false; e.hp = e.max; e.dmg = {}; e.part = {}; e.owner = null; e.seen = false; }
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
  monList() {
    const now = Date.now(), out = [];
    for (const [sid, e] of this.mons) {
      if (e.dead && now >= e.until) { this.mons.delete(sid); continue; }
      if (e.dead) out.push([sid, 0, e.max, Math.ceil((e.until - now) / 1000), null]);
      else if (e.owner || e.hp < e.max) out.push([sid, Math.ceil(e.hp), e.max, 0, e.owner]);
    }
    return out;
  }
  release(uid) {
    for (const [sid, e] of this.mons) if (e.owner === uid && !e.dead) {
      e.owner = null; e.hp = e.max; e.dmg = {};
      this.all({ t: "mhp", id: sid, hp: e.hp, o: null });
    }
  }

  // ---------- parties ----------
  partyOf(uid) { const p = this.pof.get(uid); return p ? this.parties.get(p) : null; }
  partySend(pid) {
    const p = this.parties.get(pid);
    if (!p) return;
    const msg = { t: "party", id: pid, leader: p.leader, m: p.m.map(u => ({ id: u, n: this.name(u) })) };
    for (const u of p.m) this.to(u, msg);
  }
  leaveParty(uid, why, nm) {
    nm = nm || this.name(uid);
    const pid = this.pof.get(uid);
    if (!pid) return;
    const p = this.parties.get(pid);
    this.pof.delete(uid);
    this.to(uid, { t: "party", m: [] });
    if (!p) return;
    p.m = p.m.filter(u => u !== uid);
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
    this.trades.delete(tid);
    if (!t) { this.tof.delete(uid); return; }
    for (const u of [t.a, t.b]) { this.tof.delete(u); this.to(u, { t: "tclose", why }); }
  }

  // ---------- messages ----------
  async webSocketMessage(ws, raw) {
    if (typeof raw !== "string" || raw.length > 6000) return;
    let m;
    try { m = JSON.parse(raw); } catch (e) { return; }
    const a = this.att(ws);

    if (!a.id) {
      if (m.t !== "auth" || typeof m.token !== "string") { ws.close(4001, "Sign in first"); return; }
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
      ws.serializeAttachment({ id: u.id, n: name, s: null, lc: 0 });
      const players = this.users(ws).map(w => this.att(w)).filter(b => b.id !== u.id).map(b => ({ id: b.id, n: b.n, s: b.s }));
      ws.send(JSON.stringify({ t: "w", id: u.id, n: name, players, mons: this.monList(), now: Date.now() }));
      const myg = this.gidOf(u.id);
      if (myg) { this.guilds[myg].m[u.id].n = name; this.gsend(myg); }
      this.all({ t: "j", id: u.id, n: name }, ws);
      this.soc.delete(u.id); await this.soLoad(u.id);
      this.soSend(u.id); await this.presence(u.id, name, true);
      for (const d of (await this.ctx.storage.get("pend:" + u.id)) || []) ws.send(JSON.stringify(Object.assign({ t: "tdone" }, d)));
      if (this.isMod(u.id)) ws.send(JSON.stringify({ t: "mod" }));
      return;
    }
    const me = a.id;
    if (["c", "wh", "pc", "gc", "treq", "pinv", "dreq", "fadd", "badd", "frem", "brem"].includes(m.t)) await this.socAll();

    switch (m.t) {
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
        this.all({ t: "s", id: me, s }, ws);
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
      case "e": this.all({ t: "e", id: me, n: a.n, e: txt(m.e, 80) }, ws); return;
      case "bm": {
        const k = m.k === "safe" ? "safe" : "c";
        this.all({ t: "bm", k, x: num(m.x), z: num(m.z), r: Math.min(30, Math.max(1, num(m.r))), delay: Math.min(8, Math.max(.5, num(m.delay))), dmg: int(m.dmg, 0, 3000), col: int(m.col, 0, 0xffffff) }, ws);
        return;
      }
      case "heal": {
        const tid = str(m.id, 64), p = this.partyOf(me);
        if (!p || !p.m.includes(tid) || tid === me) return;
        if (this.dist(this.pos(me), this.pos(tid)) > 35) return;
        const hv = int(m.h, 0, 5000);
        this.to(tid, { t: "healed", from: me, n: a.n, h: hv });
        // healing someone who is fighting counts as taking part in that fight
        if (hv > 0) for (const e of this.mons.values()) if (!e.dead && e.part && e.part[tid] && Date.now() - e.part[tid].last < 30000) this.part(e, me, "h", hv);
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
        const e = this.mon(sid, max);
        if (e.dead || !d) return;
        // v0.9.13: the largest health and respawn time any player reports wins, so one modified client cannot
        // shrink a monster or make a boss respawn in seconds; and hits must come from near the monster
        if (max > e.max) { e.hp += max - e.max; e.max = max; }
        e.rtc = Math.max(e.rtc || 0, int(m.rt, 5, 600));
        const at = this.pos(me);
        if (e.seen && at && this.dist(at, e) > 45) return;
        e.hp -= d; e.dmg[me] = (e.dmg[me] || 0) + d; this.part(e, me, "d", d);
        if (!e.owner) e.owner = me;
        if (e.hp > 0) { this.all({ t: "mhp", id: sid, hp: Math.ceil(e.hp), o: e.owner }); return; }
        e.dead = true; e.hp = 0; e.owner = null;
        const rt = Math.max(int(m.rt, 5, 600), e.rtc || 0);
        e.until = Date.now() + rt * 1000;
        // v0.9.14: credit goes to real participants near the monster (not everyone near whoever landed the last hit);
        // gates also open for their party members, never for unrelated players
        const where = e.seen ? e : (this.pos(me) || e);
        const by = new Set(this.eligible(e, where)); by.add(me);
        const gate = new Set(by);
        for (const u of by) { const p = this.partyOf(u); if (p) for (const v of p.m) gate.add(v); }
        this.all({ t: "mdie", id: sid, by: [...by], gate: [...gate], dmg: e.dmg, rt });
        e.dmg = {}; e.part = {};
        return;
      }
      case "mclaim": {
        const sid = int(m.id, 0, 99999), e = this.mon(sid, int(m.max, 1, 1e6));
        if (e.dead) return;
        if (!e.owner) { e.owner = me; this.all({ t: "mown", id: sid, o: me }); }
        else if (e.owner !== me) ws.send(JSON.stringify({ t: "mown", id: sid, o: e.owner }));
        return;
      }
      case "mcc": {
        // crowd control (root or stun) from any player, passed to the player who runs this monster
        const sid = int(m.id, 0, 99999), e = this.mons.get(sid), k = m.k === "stun" ? "stun" : m.k === "root" ? "root" : "";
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
          const e = this.mons.get(int(r[0], 0, 99999));
          if (!e || e.dead || !e.part) continue;
          if (e.seen && at && this.dist(at, e) > 45) continue;
          const cap = Math.max(50, e.max * 0.25);
          const t = Math.min(cap, int(r[1], 0, 1e7)), h = Math.min(cap, int(r[2], 0, 1e7));
          if (t) this.part(e, me, "t", t);
          if (h) this.part(e, me, "h", h);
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
      case "mrel": {
        const sid = int(m.id, 0, 99999), e = this.mons.get(sid);
        if (!e || e.owner !== me || e.dead) return;
        e.owner = null; e.hp = e.max; e.dmg = {};
        this.all({ t: "mhp", id: sid, hp: e.hp, o: null });
        return;
      }
      case "mpos": {
        if (!Array.isArray(m.l)) return;
        const l = [];
        for (const r of m.l.slice(0, 40)) {
          if (!Array.isArray(r)) continue;
          const sid = int(r[0], 0, 99999), e = this.mons.get(sid);
          if (!e || e.owner !== me || e.dead) continue;
          e.x = num(r[1]); e.z = num(r[2]); e.seen = true;
          l.push([sid, e.x, e.z, num(r[3]), int(r[4], 0, 9), int(r[5], 0, 1e6)]);
        }
        if (l.length) this.all({ t: "mpos", o: me, l }, ws);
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
        if (p && p.m.length >= PARTY_MAX) { this.sys(me, `Parties hold up to ${PARTY_MAX} players.`); return; }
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
        if (!pid) { pid = "p" + this.seq++; this.parties.set(pid, { leader: from, m: [from] }); this.pof.set(from, pid); }
        const p = this.parties.get(pid);
        if (p.m.length >= PARTY_MAX) { this.sys(me, "That party is full."); return; }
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
        if (!t || t.phase !== "commit" || m.tid !== tid) return;
        t.cok[me] = true;
        if (!(t.cok[t.a] && t.cok[t.b])) return;
        clearTimeout(this.commits.get(tid)); this.commits.delete(tid);
        this.trades.delete(tid); this.tof.delete(t.a); this.tof.delete(t.b);
        const na = this.name(t.a), nb = this.name(t.b), gid = tid + ":" + Date.now();
        await this.deliver(t.a, { tid: gid, give: t.off[t.a], get: t.off[t.b], n: nb });
        await this.deliver(t.b, { tid: gid, give: t.off[t.b], get: t.off[t.a], n: na });
        return;
      }
      case "tcfail": { const tid = this.tof.get(me); if (tid) { clearTimeout(this.commits.get(tid)); this.commits.delete(tid); } this.tradeEnd(me, `The trade could not finish: ${txt(m.why, 120) || "something changed"}. Nothing changed hands.`); return; }
      case "tack": {
        const k = "pend:" + me, l = (await this.ctx.storage.get(k)) || [], left = l.filter(x => x.tid !== m.tid);
        if (left.length !== l.length) { if (left.length) await this.ctx.storage.put(k, left); else await this.ctx.storage.delete(k); }
        return;
      }

      // ----- player market -----
      case "mopen": await this.mkSweep(); await this.mkState(me); return;
      case "mlist": case "mord": {
        if (this.mcu.has(me)) return this.sys(me, "Wait for your last market action to finish.");
        const id = itemId(m.id), n = int(m.n, 1, 9999), p = int(m.p, 1, 1e6), M = await this.mkLoad(), ord = m.t === "mord", arr = ord ? M.os : M.ls;
        if (!id || !n || !p) return this.sys(me, "That listing is not valid.");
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
      case "mcok": {
        if (this.mcu.get(me) !== m.cid) return;
        const c = this.mcEnd(m.cid), M = await this.mkLoad(), id = c.id, n = c.n, tid = "m:" + m.cid;
        if (c.k === "list") {
          M.ls.push({ lid: "L" + m.cid, u: me, sn: a.n, id, n, p: c.p, t: now0() });
          await this.deliver(me, { tid, give: { items: { [id]: n }, gold: 0 }, get: EMPTY(), n: "the Ember Exchange", mk: "list", id, q: n });
          await this.mkHist(me, { k: "list", id, n, g: c.p });
        } else if (c.k === "ord") {
          M.os.push({ oid: "O" + m.cid, u: me, bn: a.n, id, n, p: c.p, t: now0() });
          await this.deliver(me, { tid, give: { items: {}, gold: n * c.p }, get: EMPTY(), n: "the Ember Exchange", mk: "ord", id, q: n });
          await this.mkHist(me, { k: "ord", id, n, g: c.p });
        } else {
          const fill = c.k === "fill", arr = fill ? M.os : M.ls, x = arr.find(y => (y.lid || y.oid) === c.ref);
          if (!x || x.n < n) { this.sys(me, "That offer changed before it finished. Nothing changed hands."); await this.mkState(me); return; }
          x.n -= n; if (x.n <= 0) arr.splice(arr.indexOf(x), 1);
          const g = n * c.p, tax = Math.ceil(g * MK_TAX);
          if (fill) { // the filler gets gold now; the order's gold was taken when it was placed
            await this.deliver(me, { tid, give: { items: { [id]: n }, gold: 0 }, get: { items: {}, gold: g - tax }, n: x.bn, mk: "fill", id, q: n, tax });
            await this.deliver(x.u, { tid: tid + ":o", give: EMPTY(), get: { items: { [id]: n }, gold: 0 }, n: a.n, mk: "ofilled", id, q: n });
            await this.mkHist(me, { k: "fill", id, n, g: g - tax, w: x.bn }); await this.mkHist(x.u, { k: "ofilled", id, n, g, w: a.n });
          } else {
            await this.deliver(me, { tid, give: { items: {}, gold: g }, get: { items: { [id]: n }, gold: 0 }, n: x.sn, mk: "buy", id, q: n });
            await this.deliver(x.u, { tid: tid + ":s", give: EMPTY(), get: { items: {}, gold: g - tax }, n: a.n, mk: "sold", id, q: n, tax });
            await this.mkHist(me, { k: "buy", id, n, g, w: x.sn }); await this.mkHist(x.u, { k: "sold", id, n, g: g - tax, w: a.n });
          }
        }
        await this.mkSave(); await this.mkState(me);
        return;
      }
      case "mcancel": {
        const M = await this.mkLoad(), L = M.ls.find(x => x.lid === m.ref && x.u === me), O = !L && M.os.find(x => x.oid === m.ref && x.u === me), x = L || O;
        if (!x) return;
        if (this.mres.get(m.ref)) return this.sys(me, "Someone is buying from that right now. Try again in a moment.");
        if (L) M.ls.splice(M.ls.indexOf(L), 1); else M.os.splice(M.os.indexOf(O), 1);
        await this.deliver(me, { tid: "mc:" + m.ref, give: EMPTY(), get: L ? { items: { [x.id]: x.n }, gold: 0 } : { items: {}, gold: x.n * x.p }, n: "the Ember Exchange", mk: L ? "cancel" : "ocancel", id: x.id, q: x.n });
        await this.mkHist(me, { k: L ? "cancel" : "ocancel", id: x.id, n: x.n, g: L ? 0 : x.n * x.p });
        await this.mkSave(); await this.mkState(me);
        return;
      }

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
        else if (cmd === "tx") { const l = (await this.ctx.storage.get("tx")) || []; this.to(me, { t: "modlist", kind: "tx", l: l.slice(-25).reverse() }); }
        else if (cmd === "reports" || cmd === "bugs") { const l = (await this.ctx.storage.get(cmd)) || []; this.to(me, { t: "modlist", kind: cmd, l: l.slice(-25).reverse() }); }
        else if (cmd === "addmod" && tid) { this.mods[tid] = this.att(w).n; await this.ctx.storage.put("mods", this.mods); this.to(tid, { t: "mod" }); this.sys(me, `${this.att(w).n} is now a moderator.`); }
        else this.sys(me, "Moderator commands: /mute name minutes, /unmute name, /remove name, /reports, /bugs, /addmod name");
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
        if (!okDuel && !okArena) return;
        if (this.dist(this.pos(me), this.pos(tid)) > 40) return;
        this.to(tid, { t: "phit", from: me, n: a.n, d });
        return;
      }
      case "pdown": {
        const by = str(m.by, 64), duel = this.duels.get(me);
        if (duel && duel.o === by) { this.duelEnd(me, `${this.name(by)} won a duel against ${a.n}!`); return; }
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

  async webSocketClose(ws, code) {
    const a = this.att(ws);
    if (a.id && !this.users(ws).some(w => this.att(w).id === a.id)) {
      this.tradeEnd(a.id, `${a.n} left the game, so the trade was cancelled.`);
      this.leaveParty(a.id, "left the game", a.n);
      this.release(a.id);
      { const cid = this.mcu.get(a.id); if (cid) this.mcEnd(cid); }
      this.inv.delete(a.id); this.treq.delete(a.id); this.dreq.delete(a.id); this.ginv.delete(a.id);
      this.duelEnd(a.id, `${a.n} left the game, so the duel was cancelled.`);
      const g = this.gidOf(a.id);
      if (g) setTimeout(() => this.gsend(g), 50);
      this.all({ t: "l", id: a.id }, ws);
      await this.presence(a.id, a.n, false); this.soc.delete(a.id);
    }
    try { ws.close(code === 1005 || code === 1006 ? 1000 : code, "bye"); } catch (e) {}
  }

  async webSocketError(ws) { await this.webSocketClose(ws, 1011); }
}
