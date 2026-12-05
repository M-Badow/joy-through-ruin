// Joy Through Ruin - world server (Cloudflare Worker + Durable Object)
// Relays player positions, looks and chat between everyone who is signed in.
import { DurableObject } from "cloudflare:workers";

const SB_URL = "https://vnnegkglkcsstjsugrdn.supabase.co";
const SB_KEY = "sb_publishable_apQZr2oZdfVt86t3dRirqg_9L4vhDv6";
const HDR = { "access-control-allow-origin": "*", "content-type": "text/plain" };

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
};

const num = v => (typeof v === "number" && isFinite(v) ? Math.round(v * 100) / 100 : 0);
const str = (v, l) => (typeof v === "string" ? v.slice(0, l) : "");
function clean(s) {
  return { x: num(s.x), z: num(s.z), y: num(s.y), f: num(s.f), m: s.m ? 1 : 0, a: str(s.a, 8), k: num(s.k) | 0,
    c: str(s.c, 12), l: num(s.l) | 0, w: str(s.w, 24), h: str(s.h, 24), b: str(s.b, 24), o: str(s.o, 24), d: s.d ? 1 : 0 };
}

export class World extends DurableObject {
  async fetch(req) {
    if (new URL(req.url).pathname === "/count") {
      const n = this.ctx.getWebSockets().filter(w => (w.deserializeAttachment() || {}).id).length;
      return new Response(JSON.stringify({ online: n }), { headers: { ...HDR, "content-type": "application/json" } });
    }
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    server.serializeAttachment({ id: null });
    return new Response(null, { status: 101, webSocket: client });
  }

  others(except) {
    return this.ctx.getWebSockets().filter(w => w !== except && (w.deserializeAttachment() || {}).id);
  }

  send(msg, except) {
    const data = JSON.stringify(msg);
    for (const w of this.others(except)) { try { w.send(data); } catch (e) {} }
  }

  async webSocketMessage(ws, raw) {
    if (typeof raw !== "string" || raw.length > 4000) return;
    let m;
    try { m = JSON.parse(raw); } catch (e) { return; }
    const a = ws.deserializeAttachment() || {};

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
      for (const w of this.others(ws)) {
        if (w.deserializeAttachment().id === u.id) { try { w.close(4002, "Signed in elsewhere"); } catch (e) {} }
      }
      ws.serializeAttachment({ id: u.id, n: name, s: null, lc: 0 });
      const players = this.others(ws).map(w => w.deserializeAttachment()).filter(b => b.id !== u.id).map(b => ({ id: b.id, n: b.n, s: b.s }));
      ws.send(JSON.stringify({ t: "w", id: u.id, n: name, players }));
      this.send({ t: "j", id: u.id, n: name }, ws);
      return;
    }

    if (m.t === "s" && m.s && typeof m.s === "object") {
      const s = clean(m.s);
      a.s = s; ws.serializeAttachment(a);
      this.send({ t: "s", id: a.id, s }, ws);
    } else if (m.t === "c" && typeof m.m === "string") {
      const text = m.m.replace(/[\u0000-\u001f\u007f]/g, "").trim().slice(0, 160);
      const now = Date.now();
      if (!text || now - (a.lc || 0) < 700) return;
      a.lc = now; ws.serializeAttachment(a);
      this.send({ t: "c", id: a.id, n: a.n, m: text }, null);
    } else if (m.t === "e" && typeof m.e === "string") {
      this.send({ t: "e", id: a.id, n: a.n, e: m.e.slice(0, 80) }, ws);
    }
  }

  async webSocketClose(ws, code) {
    const a = ws.deserializeAttachment() || {};
    if (a.id && !this.others(ws).some(w => w.deserializeAttachment().id === a.id)) this.send({ t: "l", id: a.id }, ws);
    try { ws.close(code === 1005 || code === 1006 ? 1000 : code, "bye"); } catch (e) {}
  }

  async webSocketError(ws) { await this.webSocketClose(ws, 1011); }
}
