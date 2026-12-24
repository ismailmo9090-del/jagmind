"""Social network diffusion / behavioural contagion (Round 119).

Simple contagion spreads by single contact; complex contagion needs
reinforcement from multiple distinct sources. Fraction of adopting
neighbours and distinct-source count are kept separate -- their
dissociation is the phenomenon. Thresholds are interval-censored from
lived exposures ([0,1] is ignorance, never a preset point). Homophily
vs influence reported naive and similarity-adjusted, with the
identifiability caveat stated. Flagged-false items: measurement only,
seeding blocked. Opaque IDs; no content inspected or generated.
"""
import sqlite3, threading, time, math
from collections import deque

def _clip(x, lo, hi): return max(lo, min(hi, x))
FEATS = ["bias", "frac", "sources_extra", "redundancy", "novelty", "cost", "sim_adopted"]

class DiffusionMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS diff_node(node TEXT PRIMARY KEY, lo REAL DEFAULT 0, hi REAL DEFAULT 1, n_exp INT DEFAULT 0, n_adopt INT DEFAULT 0, conflicts INT DEFAULT 0)")
            c.execute("CREATE TABLE IF NOT EXISTS diff_edge(a TEXT, b TEXT, w REAL, sim REAL, PRIMARY KEY(a,b))")
            c.execute("CREATE TABLE IF NOT EXISTS diff_w(feat TEXT PRIMARY KEY, w REAL DEFAULT 0, n INT DEFAULT 0)")
            c.execute("""CREATE TABLE IF NOT EXISTS diff_ep(id INTEGER PRIMARY KEY AUTOINCREMENT, node TEXT, item TEXT,
              frac REAL, sources REAL, redundancy REAL, novelty REAL, cost REAL, sim_adopted REAL,
              sim_all REAL, adopted INT, exogenous INT, ts REAL)""")
            c.execute("CREATE TABLE IF NOT EXISTS diff_adopt(item TEXT, node TEXT, parent TEXT, ts REAL, PRIMARY KEY(item,node))")
            c.execute("CREATE TABLE IF NOT EXISTS diff_item(item TEXT PRIMARY KEY, verified REAL DEFAULT 0, novelty_ema REAL DEFAULT 0, n INT DEFAULT 0)")
    def _db(self):
        c = sqlite3.connect(self.db_path); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _node(self, c, node):
        c.execute("INSERT OR IGNORE INTO diff_node(node) VALUES(?)", (node,))
        return dict(c.execute("SELECT * FROM diff_node WHERE node=?", (node,)).fetchone())
    def _neighbors(self, c, node):
        out = {}
        for r in c.execute("SELECT * FROM diff_edge WHERE a=? OR b=?", (node, node)):
            other = r["b"] if r["a"] == node else r["a"]
            out[other] = (r["w"], r["sim"])
        return out
    def _weights(self, c):
        w = {f: 0.0 for f in FEATS}
        for r in c.execute("SELECT * FROM diff_w"): w[r["feat"]] = r["w"]
        return w
    def set_edge(self, a, b, w=1.0, sim=0.0):
        if a == b: return
        x, y = (a, b) if a < b else (b, a)
        with self.lock, self._db() as c:
            self._node(c, a); self._node(c, b)
            c.execute("INSERT INTO diff_edge(a,b,w,sim) VALUES(?,?,?,?) ON CONFLICT(a,b) DO UPDATE SET w=excluded.w,sim=excluded.sim",
                      (x, y, w, sim))
    def set_item(self, item, verified=0.0, novelty=0.0):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM diff_item WHERE item=?", (item,)).fetchone()
            if r:
                ema = r["novelty_ema"] + 0.3 * (novelty - r["novelty_ema"]) if r["n"] else novelty
                c.execute("UPDATE diff_item SET verified=?,novelty_ema=?,n=n+1 WHERE item=?", (verified, ema, item))
            else:
                c.execute("INSERT INTO diff_item(item,verified,novelty_ema,n) VALUES(?,?,?,1)", (item, verified, novelty))
    def mark_adopted(self, node, item, parent=None, ts=None):
        with self.lock, self._db() as c:
            self._node(c, node)
            c.execute("INSERT OR IGNORE INTO diff_adopt(item,node,parent,ts) VALUES(?,?,?,?)",
                      (item, node, parent, time.time() if ts is None else ts))
    def _exposure(self, c, node, item, adopters=None):
        nb = self._neighbors(c, node)
        if adopters is None:
            adopters = {r["node"] for r in c.execute("SELECT node FROM diff_adopt WHERE item=?", (item,))}
        tot_w = sum(w for w, _ in nb.values())
        ad = {n: nb[n] for n in nb if n in adopters}
        frac = sum(w for w, _ in ad.values()) / tot_w if tot_w > 0 else 0.0
        sources = len(ad)
        pairs = [(x, y) for i, x in enumerate(ad) for y in list(ad)[i+1:]]
        tied = 0
        for x, y in pairs:
            a, b = (x, y) if x < y else (y, x)
            if c.execute("SELECT 1 FROM diff_edge WHERE a=? AND b=?", (a, b)).fetchone(): tied += 1
        redundancy = tied / len(pairs) if pairs else 0.0
        sim_ad = (sum(w*s for w, s in ad.values()) / sum(w for w, _ in ad.values())) if ad else 0.0
        sim_all = (sum(w*s for w, s in nb.values()) / tot_w) if tot_w > 0 else 0.0
        return frac, sources, redundancy, sim_ad, sim_all
    def observe(self, node, item, adopted, novelty=0.0, cost=0.0, parent=None, exogenous=0, ts=None, learn_head=True):
        with self.lock, self._db() as c:
            nd = self._node(c, node)
            frac, sources, redundancy, sim_ad, sim_all = self._exposure(c, node, item)
            c.execute("""INSERT INTO diff_ep(node,item,frac,sources,redundancy,novelty,cost,sim_adopted,sim_all,adopted,exogenous,ts)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
              (node, item, frac, sources, redundancy, novelty, cost, sim_ad, sim_all,
               1 if adopted else 0, exogenous, time.time() if ts is None else ts))
            lo, hi, conflicts = nd["lo"], nd["hi"], nd["conflicts"]
            if adopted: hi = min(hi, frac) if frac > 0 else hi
            else: lo = max(lo, frac)
            if lo > hi:
                conflicts += 1; lo, hi = min(lo, hi), max(lo, hi)
            c.execute("UPDATE diff_node SET lo=?,hi=?,conflicts=?,n_exp=n_exp+1,n_adopt=n_adopt+? WHERE node=?",
                      (lo, hi, conflicts, 1 if adopted else 0, node))
            if learn_head:
                w = self._weights(c)
                x = {"bias": 1.0, "frac": frac, "sources_extra": max(0, sources - 1),
                     "redundancy": redundancy, "novelty": novelty, "cost": cost, "sim_adopted": sim_ad}
                z = sum(w[f] * x[f] for f in FEATS)
                p = 1.0 / (1.0 + math.exp(-_clip(z, -30, 30)))
                err = (1.0 if adopted else 0.0) - p
                for f in FEATS:
                    if x[f] == 0 and f != "bias": continue
                    nw = _clip(w[f] + 0.5 * err * x[f], -6, 6)
                    c.execute("INSERT INTO diff_w(feat,w,n) VALUES(?,?,1) ON CONFLICT(feat) DO UPDATE SET w=excluded.w,n=n+1", (f, nw))
            if adopted:
                c.execute("INSERT OR IGNORE INTO diff_adopt(item,node,parent,ts) VALUES(?,?,?,?)",
                          (item, node, parent, time.time() if ts is None else ts))
            return {"node": node, "frac": frac, "sources": sources, "redundancy": redundancy,
                    "theta_lo": lo, "theta_hi": hi, "theta_width": hi - lo}
    def predict(self, node, item, novelty=0.0, cost=0.0):
        with self.lock, self._db() as c:
            nd = self._node(c, node)
            n_ep = c.execute("SELECT COUNT(*) n FROM diff_ep").fetchone()["n"]
            frac, sources, redundancy, sim_ad, sim_all = self._exposure(c, node, item)
            w = self._weights(c)
            p = None
            if n_ep > 0:
                x = {"bias": 1.0, "frac": frac, "sources_extra": max(0, sources - 1),
                     "redundancy": redundancy, "novelty": novelty, "cost": cost, "sim_adopted": sim_ad}
                z = sum(w[f] * x[f] for f in FEATS)
                p = 1.0 / (1.0 + math.exp(-_clip(z, -30, 30)))
            return {"p": p, "frac": frac, "sources": sources, "theta_lo": nd["lo"],
                    "theta_hi": nd["hi"], "theta_width": nd["hi"] - nd["lo"], "weights": w}
    def node_metrics(self, node):
        with self.lock, self._db() as c:
            nd = self._node(c, node); nb = self._neighbors(c, node)
            k = len(nb); tot = sum(w for w, _ in nb.values())
            names = list(nb)
            ties = 0; possible = k * (k - 1) / 2
            for i, x in enumerate(names):
                for y in names[i+1:]:
                    a, b = (x, y) if x < y else (y, x)
                    if c.execute("SELECT 1 FROM diff_edge WHERE a=? AND b=?", (a, b)).fetchone(): ties += 1
            clustering = ties / possible if possible else 0.0
            eff_size = k - 2 * ties / k if k else 0.0
            constraint = 0.0
            if tot > 0:
                p = {n: nb[n][0] / tot for n in names}
                for j in names:
                    indirect = 0.0
                    jnb = self._neighbors(c, j); jtot = sum(w for w, _ in jnb.values())
                    for q in names:
                        if q == j or jtot == 0: continue
                        indirect += p[q] * (jnb.get(q, (0, 0))[0] / jtot if q in jnb else 0.0)
                    constraint += (p[j] + indirect) ** 2
            max_share = max((w / tot for w, _ in nb.values()), default=0.0)
            return {"node": node, "degree": k, "clustering": clustering,
                    "effective_size": eff_size, "constraint": constraint,
                    "theta_lo": nd["lo"], "theta_hi": nd["hi"], "theta_width": nd["hi"] - nd["lo"],
                    "vulnerable": bool(k and nd["hi"] <= max_share + 1e-12),
                    "conflicts": nd["conflicts"]}
    def bridge_width(self, set_a, set_b):
        with self.lock, self._db() as c:
            A, B = set(set_a), set(set_b); ea, eb, cross = set(), set(), 0
            for r in c.execute("SELECT * FROM diff_edge"):
                if (r["a"] in A and r["b"] in B) or (r["a"] in B and r["b"] in A):
                    cross += 1
                    ea.add(r["a"] if r["a"] in A else r["b"]); eb.add(r["b"] if r["a"] in A else r["a"])
            return {"width": min(len(ea), len(eb)), "cross_edges": cross,
                    "endpoints_a": len(ea), "endpoints_b": len(eb)}
    def _theta_eff(self, c, node, sources, redundancy, novelty, cost, sim_ad, w):
        nd = self._node(c, node); mid = (nd["lo"] + nd["hi"]) / 2
        if w["frac"] > 0.05:
            adj = (w["sources_extra"] * max(0, sources - 1) + w["redundancy"] * redundancy
                   + w["novelty"] * novelty + w["cost"] * cost + w["sim_adopted"] * sim_ad) / w["frac"]
            return _clip(mid - adj, 0.0, 1.0)
        return mid
    def simulate(self, seeds, novelty=0.0, cost=0.0, steps=100):
        with self.lock, self._db() as c:
            w = self._weights(c)
            nodes = [r["node"] for r in c.execute("SELECT node FROM diff_node")]
            active = set(seeds); sizes = [len(active)]
            for _ in range(steps):
                new = set()
                for n in nodes:
                    if n in active: continue
                    frac, sources, redundancy, sim_ad, _ = self._exposure(c, n, None, adopters=active)
                    if frac <= 0: continue
                    if frac >= self._theta_eff(c, n, sources, redundancy, novelty, cost, sim_ad, w):
                        new.add(n)
                if not new: break
                active |= new; sizes.append(len(active))
            half = next((i for i, s in enumerate(sizes) if s >= len(nodes) / 2), None)
            return {"final": sorted(active), "size": len(active), "network": len(nodes),
                    "step_sizes": sizes, "steps_to_half": half}
    def seed_plan(self, item, budget, costs=None, novelty=0.0, cost=0.0, beam=8):
        with self.lock, self._db() as c:
            r = c.execute("SELECT verified FROM diff_item WHERE item=?", (item,)).fetchone()
            if r and r["verified"] < 0:
                return {"blocked": True, "reason": "flagged false: measurement only, never amplification"}
            nodes = [x["node"] for x in c.execute("SELECT node FROM diff_node")]
        costs = costs or {}
        def score(seeds):
            sim = self.simulate(seeds, novelty=novelty, cost=cost)
            return sim["size"] / max(1e-9, sum(costs.get(s, 1.0) for s in seeds)), sim["size"]
        frontier = [()]
        best = (0.0, 0, ())
        for _ in range(budget):
            cand = []
            for seeds in frontier:
                for n in nodes:
                    if n in seeds: continue
                    ns = tuple(sorted(seeds + (n,)))
                    sc, size = score(ns)
                    cand.append((sc, size, ns))
                    if (sc, size) > (best[0], best[1]): best = (sc, size, ns)
            if not cand: break
            cand.sort(reverse=True)
            seen, frontier = set(), []
            for sc, size, ns in cand:
                if ns in seen: continue
                seen.add(ns); frontier.append(ns)
                if len(frontier) >= beam: break
        return {"blocked": False, "seeds": list(best[2]), "cascade": best[1], "score": best[0]}
    def tipping_sweep(self, ordered_candidates, novelty=0.0, cost=0.0):
        curve = []
        with self.lock, self._db() as c:
            total = c.execute("SELECT COUNT(*) n FROM diff_node").fetchone()["n"]
        k = None
        for i in range(1, len(ordered_candidates) + 1):
            size = self.simulate(ordered_candidates[:i], novelty=novelty, cost=cost)["size"]
            curve.append(size)
            if k is None and size >= total / 2: k = i
        return {"critical_mass": k, "curve": curve, "network": total,
                "note": "measured for this system; no universal constant assumed"}
    def disentangle(self):
        with self.lock, self._db() as c:
            eps = [dict(r) for r in c.execute("SELECT * FROM diff_ep")]
            exo = sum(e["exogenous"] for e in eps)
            if not eps:
                return {"naive_diff": 0.0, "stratified_diff": 0.0, "exogenous_episodes": 0,
                        "identifiability": "no episodes"}
            def rate(rows): return sum(e["adopted"] for e in rows) / len(rows) if rows else 0.0
            exposed = [e for e in eps if e["frac"] > 0]; control = [e for e in eps if e["frac"] == 0]
            naive = rate(exposed) - rate(control)
            sims = sorted(e["sim_all"] for e in eps)
            cuts = [sims[len(sims)//3], sims[2*len(sims)//3]]
            def stratum(s): return 0 if s <= cuts[0] else (1 if s <= cuts[1] else 2)
            num = den = 0.0
            for s in range(3):
                rows = [e for e in eps if stratum(e["sim_all"]) == s]
                ex = [e for e in rows if e["frac"] > 0]; ct = [e for e in rows if e["frac"] == 0]
                if ex and ct:
                    num += len(rows) * (rate(ex) - rate(ct)); den += len(rows)
            return {"naive_diff": naive, "stratified_diff": num / den if den else 0.0,
                    "exogenous_episodes": exo,
                    "identifiability": "adjusted figure is associational unless exposure was exogenous"}
    def cascade_metrics(self, item):
        with self.lock, self._db() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM diff_adopt WHERE item=? ORDER BY ts", (item,))]
            it = c.execute("SELECT * FROM diff_item WHERE item=?", (item,)).fetchone()
            if not rows:
                return {"item": item, "size": 0, "verified": it["verified"] if it else 0.0}
            parent = {r["node"]: r["parent"] for r in rows}
            depth = {}
            def dep(n):
                if n in depth: return depth[n]
                p = parent.get(n)
                depth[n] = dep(p) + 1 if p in parent else 0
                return depth[n]
            depths = [dep(r["node"]) for r in rows]
            breadth = {}
            for d in depths: breadth[d] = breadth.get(d, 0) + 1
            adj = {r["node"]: set() for r in rows}
            for r in rows:
                if r["parent"] in adj:
                    adj[r["node"]].add(r["parent"]); adj[r["parent"]].add(r["node"])
            nodes = list(adj); dist_sum = pairs = 0
            for s in nodes:
                dist = {s: 0}; dq = deque([s])
                while dq:
                    u = dq.popleft()
                    for v in adj[u]:
                        if v not in dist: dist[v] = dist[u] + 1; dq.append(v)
                for t in nodes:
                    if t > s and t in dist: dist_sum += dist[t]; pairs += 1
            ts = [r["ts"] for r in rows]
            half_t = ts[len(ts)//2] - ts[0] if len(ts) > 1 else 0.0
            return {"item": item, "size": len(rows), "max_depth": max(depths),
                    "max_breadth": max(breadth.values()),
                    "structural_virality": dist_sum / pairs if pairs else 0.0,
                    "duration": max(ts) - min(ts), "time_to_half": half_t,
                    "novelty_ema": it["novelty_ema"] if it else 0.0,
                    "verified": it["verified"] if it else 0.0, "felt_experience": False}
    def stats(self):
        with self.lock, self._db() as c:
            nodes = [dict(r) for r in c.execute("SELECT * FROM diff_node")]
            widths = [n["hi"] - n["lo"] for n in nodes]
            return {"nodes": len(nodes),
                    "edges": c.execute("SELECT COUNT(*) n FROM diff_edge").fetchone()["n"],
                    "episodes": c.execute("SELECT COUNT(*) n FROM diff_ep").fetchone()["n"],
                    "items": c.execute("SELECT COUNT(*) n FROM diff_item").fetchone()["n"],
                    "mean_theta_width": sum(widths)/len(widths) if widths else 1.0,
                    "conflicts": sum(n["conflicts"] for n in nodes),
                    "weights": self._weights(c), "felt_experience": False}
