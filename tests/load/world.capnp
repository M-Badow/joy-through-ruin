# v0.16.2 Phase 10: the world server on Cloudflare's own runtime (workerd), started directly. `wrangler dev` always
# attaches a debugger, and with it workerd keeps a trace list that grows with every message until a long run spends a
# whole core on it. Used by run_load.py --soak. Data goes to /tmp/wtest/state/do.
using Workerd = import "/workerd/workerd.capnp";
const config :Workerd.Config = (
  services = [
    (name = "main", worker = .world),
    (name = "disk", disk = (path = "/tmp/wtest/state/do", writable = true)),
  ],
  sockets = [(name = "http", address = "127.0.0.1:8787", http = (), service = "main")],
);
const world :Workerd.Worker = (
  modules = [
    (name = "index.js", esModule = embed "../../server/src/index.js"),
    (name = "bossloot.js", esModule = embed "../../server/src/bossloot.js"),
    (name = "progress.js", esModule = embed "../../server/src/progress.js"),
  ],
  compatibilityDate = "2025-11-01",
  bindings = [
    (name = "WORLD", durableObjectNamespace = "World"),
    (name = "DEV_AUTH", text = "1"),
    (name = "RCPT_KEY", text = "load-test-key"),
  ],
  durableObjectNamespaces = [(className = "World", uniqueKey = "jtr-server-World", enableSql = true)],
  durableObjectStorage = (localDisk = "disk"),
);
