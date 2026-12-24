"""Identity development (Round 124).

Exploration and commitment are continuous coordinates per opaque
domain; the classic statuses are soft region memberships of that
state space, never assigned labels, and a fresh mind is unformed,
not "diffuse". Exploration splits into breadth (alternatives sampled
with information gain), depth (re-examining the committed choice),
and ruminative load (revisits with no information and no movement --
measured, not preset). Commitment making (allocation share) and
identification (endorsement x fit) are separate, so imposed and
owned commitments differ. Reconsideration loosens shares and reopens
formation (MAMA cycles). Clarity, continuity, identity load and
capital are measured independently. Advisory bids only.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))

class IdentityDevelopmentMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS idev_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              domain TEXT, alt TEXT, kind TEXT, info_gain REAL, investment REAL,
              autonomy REAL, endorsement REAL, fit REAL, importance REAL,
              disruption REAL, persisted INT, ts REAL);
            CREATE TABLE IF NOT EXISTS idev_alt(domain TEXT, alt TEXT, info_mass REAL DEFAULT 0,
              visits INT DEFAULT 0, share REAL DEFAULT 0, autonomy_ema REAL DEFAULT 0,
              PRIMARY KEY(domain,alt));
            CREATE TABLE IF NOT EXISTS idev_domain(domain TEXT PRIMARY KEY, importance REAL DEFAULT 0.5,
              ident_ema REAL DEFAULT 0, fit_ema REAL DEFAULT 0, rum_load REAL DEFAULT 0,
              recon REAL DEFAULT 0, depth_mass REAL DEFAULT 0, n_ep INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS idev_prop(domain TEXT, prop TEXT, context TEXT,
              endorsement REAL, n INT DEFAULT 1, PRIMARY KEY(domain,prop,context));
            CREATE TABLE IF NOT EXISTS idev_snap(id INTEGER PRIMARY KEY AUTOINCREMENT,
              domain TEXT, vec_json TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS idev_res(resource TEXT, domain TEXT, amount REAL DEFAULT 0,
              relevance REAL DEFAULT 0.5, transfer_w REAL DEFAULT 0, PRIMARY KEY(resource,domain));
            CREATE TABLE IF NOT EXISTS idev_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, g REAL DEFAULT 0, n INT DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _domain(self, c, domain, importance=None):
        c.execute("INSERT OR IGNORE INTO idev_domain(domain) VALUES(?)", (domain,))
        if importance is not None:
            c.execute("UPDATE idev_domain SET importance=? WHERE domain=?", (importance, domain))
        return dict(c.execute("SELECT * FROM idev_domain WHERE domain=?", (domain,)).fetchone())
    def _alt(self, c, domain, alt):
        c.execute("INSERT OR IGNORE INTO idev_alt(domain,alt) VALUES(?,?)", (domain, alt))
        return dict(c.execute("SELECT * FROM idev_alt WHERE domain=? AND alt=?", (domain, alt)).fetchone())
    def _alts(self, c, domain):
        return [dict(r) for r in c.execute("SELECT * FROM idev_alt WHERE domain=?", (domain,))]
    def _w(self, c, k):
        r = c.execute("SELECT w FROM idev_w WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _learn(self, c, k, grad, lr=0.4):
        r = c.execute("SELECT w,g,n FROM idev_w WHERE k=?", (k,)).fetchone()
        w, g, n = (r["w"], r["g"], r["n"]) if r else (0.0, 0.0, 0)
        g += grad * grad
        w = _clip(w + lr * grad / (math.sqrt(g) + 1e-9), -4, 4)
        c.execute("INSERT INTO idev_w(k,w,g,n) VALUES(?,?,?,?) ON CONFLICT(k) DO UPDATE SET w=excluded.w,g=excluded.g,n=excluded.n",
                  (k, w, g, n + 1))
    def _ep(self, c, domain, alt, kind, **kw):
        c.execute("""INSERT INTO idev_ep(domain,alt,kind,info_gain,investment,autonomy,
          endorsement,fit,importance,disruption,persisted,ts) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
          (domain, alt, kind, kw.get("info_gain", 0), kw.get("investment", 0),
           kw.get("autonomy", 0), kw.get("endorsement", 0), kw.get("fit", 0),
           kw.get("importance", 0.5), kw.get("disruption"), kw.get("persisted"), time.time()))
        c.execute("UPDATE idev_domain SET n_ep=n_ep+1 WHERE domain=?", (domain,))

    def explore(self, domain, alt, info_gain=0.5, investment=1.0, importance=None):
        with self.lock, self._db() as c:
            dom = self._domain(c, domain, importance)
            a = self._alt(c, domain, alt)
            alts = self._alts(c, domain)
            leader = max(alts, key=lambda x: x["share"]) if alts else None
            is_committed = leader and leader["alt"] == alt and leader["share"] > 0.3
            if is_committed:
                c.execute("UPDATE idev_domain SET depth_mass=depth_mass+? WHERE domain=?",
                          (info_gain * investment, domain))
            c.execute("UPDATE idev_alt SET info_mass=info_mass+?, visits=visits+1 WHERE domain=? AND alt=?",
                      (info_gain * investment, domain, alt))
            if a["visits"] >= 1:
                rum = (1 - info_gain) * dom["importance"]
                c.execute("UPDATE idev_domain SET rum_load=rum_load+? WHERE domain=?", (rum, domain))
            self._ep(c, domain, alt, "explore", info_gain=info_gain, investment=investment,
                     importance=dom["importance"])
            return self._state(c, domain)
    def commit(self, domain, alt, investment=1.0, autonomy=0.5, endorsement=0.5,
               fit=0.5, importance=None):
        with self.lock, self._db() as c:
            dom = self._domain(c, domain, importance)
            self._alt(c, domain, alt)
            alpha = investment / (investment + 2.0)
            for a in self._alts(c, domain):
                if a["alt"] == alt:
                    new = a["share"] + alpha * (1 - a["share"])
                    c.execute("UPDATE idev_alt SET share=?, autonomy_ema=? WHERE domain=? AND alt=?",
                              (new, a["autonomy_ema"] + 0.3 * (autonomy - a["autonomy_ema"]), domain, alt))
                else:
                    c.execute("UPDATE idev_alt SET share=? WHERE domain=? AND alt=?",
                              (a["share"] * (1 - alpha), domain, a["alt"]))
            wgt = investment / (investment + 2.0)
            ident = dom["ident_ema"] + wgt * (endorsement * fit - dom["ident_ema"])
            fit_ema = dom["fit_ema"] + 0.3 * (fit - dom["fit_ema"])
            c.execute("UPDATE idev_domain SET ident_ema=?, fit_ema=? WHERE domain=?",
                      (ident, fit_ema, domain))
            self._ep(c, domain, alt, "commit", investment=investment, autonomy=autonomy,
                     endorsement=endorsement, fit=fit, importance=dom["importance"])
            return self._state(c, domain)
    def evaluate(self, domain, fit=0.5, counter_pressure=0.0, persisted=None, disruption=None):
        with self.lock, self._db() as c:
            dom = self._domain(c, domain)
            st = self._state(c, domain)
            if persisted is not None:
                feats = self._persist_feats(st)
                pred = _sig(sum(self._w(c, "persist_" + k) * v for k, v in feats.items()))
                for k, v in feats.items():
                    if v: self._learn(c, "persist_" + k, (persisted - pred) * v)
            recon = dom["recon"] + max(0.0, dom["fit_ema"] - fit) * dom["importance"]
            c.execute("UPDATE idev_domain SET recon=?, fit_ema=? WHERE domain=?",
                      (recon, dom["fit_ema"] + 0.3 * (fit - dom["fit_ema"]), domain))
            self._ep(c, domain, "", "evaluate", fit=fit, disruption=disruption,
                     persisted=persisted, importance=dom["importance"])
            return self._state(c, domain)
    def reconsider(self, domain, alt=None, attractiveness=0.5):
        with self.lock, self._db() as c:
            dom = self._domain(c, domain)
            alts = self._alts(c, domain)
            if alts:
                loosen = _clip(dom["recon"] * attractiveness, 0, 0.9)
                uniform = 1.0 / len(alts)
                for a in alts:
                    new = a["share"] * (1 - loosen) + uniform * loosen * sum(x["share"] for x in alts)
                    c.execute("UPDATE idev_alt SET share=? WHERE domain=? AND alt=?",
                              (new, domain, a["alt"]))
            c.execute("UPDATE idev_domain SET recon=recon*0.5 WHERE domain=?", (domain,))
            self._ep(c, domain, alt or "", "reconsider", importance=dom["importance"])
            return self._state(c, domain)
    def describe(self, domain, prop, context, endorsement):
        with self.lock, self._db() as c:
            self._domain(c, domain)
            r = c.execute("SELECT * FROM idev_prop WHERE domain=? AND prop=? AND context=?",
                          (domain, prop, context)).fetchone()
            if r:
                new = r["endorsement"] + (endorsement - r["endorsement"]) / (r["n"] + 1)
                c.execute("UPDATE idev_prop SET endorsement=?, n=n+1 WHERE domain=? AND prop=? AND context=?",
                          (new, domain, prop, context))
            else:
                c.execute("INSERT INTO idev_prop(domain,prop,context,endorsement) VALUES(?,?,?,?)",
                          (domain, prop, context, endorsement))
            return self._clarity(c, domain)
    def _clarity(self, c, domain):
        props = {}
        for r in c.execute("SELECT * FROM idev_prop WHERE domain=?", (domain,)):
            props.setdefault(r["prop"], []).append(r["endorsement"])
        if not props:
            return {"clarity": 0.0, "coverage": 0}
        vals = []
        for prop, ends in props.items():
            mean = sum(ends) / len(ends)
            var = sum((e - mean) ** 2 for e in ends) / len(ends)
            vals.append(1.0 - min(1.0, var * 4))
        return {"clarity": sum(vals) / len(vals), "coverage": len(props)}
    def add_resource(self, resource, domain, amount=1.0, relevance=0.5):
        with self.lock, self._db() as c:
            self._domain(c, domain)
            c.execute("""INSERT INTO idev_res(resource,domain,amount,relevance) VALUES(?,?,?,?)
              ON CONFLICT(resource,domain) DO UPDATE SET amount=amount+?, relevance=?""",
              (resource, domain, amount, relevance, amount, relevance))
            return {"capital": self._capital(c, domain)}
    def use_resource(self, resource, from_domain, to_domain, outcome):
        with self.lock, self._db() as c:
            self._domain(c, to_domain)
            r = c.execute("SELECT * FROM idev_res WHERE resource=? AND domain=?",
                          (resource, from_domain)).fetchone()
            if r:
                new_w = _clip(r["transfer_w"] + 0.3 * (outcome - r["transfer_w"]), -1, 1)
                c.execute("UPDATE idev_res SET transfer_w=? WHERE resource=? AND domain=?",
                          (new_w, resource, from_domain))
                c.execute("""INSERT INTO idev_res(resource,domain,amount,relevance,transfer_w)
                  VALUES(?,?,?,?,?) ON CONFLICT(resource,domain) DO UPDATE SET transfer_w=?""",
                  (resource, to_domain, r["amount"], r["relevance"], new_w, new_w))
            return {"capital": self._capital(c, to_domain),
                    "transition_support": self._capital(c, to_domain) / (1 + self._capital(c, to_domain))}
    def _capital(self, c, domain):
        return sum(r["amount"] * r["relevance"] * max(0.0, r["transfer_w"] + 0.5)
                   for r in c.execute("SELECT * FROM idev_res WHERE domain=?", (domain,)))
    def _persist_feats(self, st):
        return {"C": st["commitment"], "I": st["identification"], "Eb": st["breadth"],
                "Ed": st["depth"], "rum": st["rum_norm"], "autonomy": st["autonomy"],
                "capital": st["transition_support"]}
    def _state(self, c, domain):
        dom = self._domain(c, domain)
        alts = self._alts(c, domain)
        Eb = 1 - math.exp(-sum(math.sqrt(a["info_mass"]) for a in alts) / 3.0) if alts else 0.0
        Ed = 1 - math.exp(-dom["depth_mass"] / 3.0)
        C = max((a["share"] for a in alts), default=0.0)
        leader = max(alts, key=lambda x: x["share"]) if alts else None
        I = dom["ident_ema"]
        rum_norm = dom["rum_load"] / (1 + dom["rum_load"])
        conf = dom["n_ep"] / (dom["n_ep"] + 2.0)
        regions = {"achievement_region": Eb * C * conf, "moratorium_region": Eb * (1 - C) * conf,
                   "foreclosure_region": (1 - Eb) * C * conf, "diffusion_region": (1 - Eb) * (1 - C) * conf}
        unformed = 1.0 - sum(regions.values())
        load = _clip(dom["importance"] * (1 - C * I) * (rum_norm + dom["recon"]), 0, 1)
        capital = self._capital(c, domain)
        clarity = self._clarity(c, domain)
        return {"domain": domain, "breadth": Eb, "depth": Ed, "commitment": C,
                "identification": I, "autonomy": leader["autonomy_ema"] if leader else 0.0,
                "leader": leader["alt"] if leader and C > 0 else None,
                "rum_load": dom["rum_load"], "rum_norm": rum_norm, "recon": dom["recon"],
                "regions": regions, "unformed": unformed, "load": load,
                "clarity": clarity["clarity"], "clarity_coverage": clarity["coverage"],
                "capital": capital, "transition_support": capital / (1 + capital),
                "formation_bid": dom["importance"] * (1 - C) * (1 - rum_norm),
                "maintenance_bid": C * _clip(dom["recon"], 0, 1), "n_ep": dom["n_ep"],
                "felt": False}
    def state(self, domain):
        with self.lock, self._db() as c: return self._state(c, domain)
    def predict(self, domain, counter_pressure=0.0):
        with self.lock, self._db() as c:
            st = self._state(c, domain)
            feats = self._persist_feats(st)
            return {"persist_p": _sig(sum(self._w(c, "persist_" + k) * v for k, v in feats.items())
                                      - counter_pressure),
                    "weights": {k: round(self._w(c, "persist_" + k), 3) for k in feats}}
    def snapshot(self, domain):
        with self.lock, self._db() as c:
            st = self._state(c, domain)
            alts = sorted(self._alts(c, domain), key=lambda x: x["alt"])
            vec = [a["share"] for a in alts] + [st["breadth"], st["commitment"], st["identification"]]
            c.execute("INSERT INTO idev_snap(domain,vec_json,ts) VALUES(?,?,?)",
                      (domain, json.dumps(vec), time.time()))
            return vec
    def continuity(self, domain):
        with self.lock, self._db() as c:
            snaps = [json.loads(r["vec_json"]) for r in c.execute(
                "SELECT vec_json FROM idev_snap WHERE domain=? ORDER BY id", (domain,))]
            if len(snaps) < 2: return {"continuity": 1.0, "snapshots": len(snaps)}
            a, b = snaps[0], snaps[-1]
            n = max(len(a), len(b)); a += [0] * (n - len(a)); b += [0] * (n - len(b))
            dot = sum(x * y for x, y in zip(a, b))
            na = math.sqrt(sum(x * x for x in a)); nb = math.sqrt(sum(x * x for x in b))
            return {"continuity": dot / (na * nb) if na and nb else 0.0, "snapshots": len(snaps)}
    def global_state(self):
        with self.lock, self._db() as c:
            domains = [r["domain"] for r in c.execute("SELECT domain FROM idev_domain")]
            states = [self._state(c, d) for d in domains]
            if not states: return {"domains": 0, "dispersion": 0.0, "mean_load": 0.0}
            pts = [(s["breadth"], s["commitment"], s["identification"]) for s in states]
            mean = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
            dispersion = math.sqrt(sum(sum((p[i] - mean[i]) ** 2 for i in range(3))
                                       for p in pts) / len(pts))
            return {"domains": len(states), "dispersion": dispersion,
                    "mean_load": sum(s["load"] for s in states) / len(states),
                    "states": states}
    def tick(self, dt=1.0):
        with self.lock, self._db() as c:
            c.execute("UPDATE idev_domain SET rum_load=rum_load*?, recon=recon*?",
                      (math.exp(-0.05 * dt), math.exp(-0.03 * dt)))
    def stats(self):
        with self.lock, self._db() as c:
            g = self.global_state()
            return {"domains": g["domains"], "dispersion": g["dispersion"],
                    "mean_load": g["mean_load"],
                    "episodes": c.execute("SELECT COUNT(*) n FROM idev_ep").fetchone()["n"],
                    "felt": False}
