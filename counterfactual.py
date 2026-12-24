"""Counterfactual thinking: activation vs generation, mutability,
up/down direction by opportunity, semifactual robustness, causal
updating, preparative antecedent intentions. Functional analogue;
opaque IDs + numerics; all magnitudes learned from lived episodes.

Upward counterfactuals (better alternative) serve a preparative function
and convert into antecedent-level intentions; downward ones serve an
affective function (relief via contrast). Opportunity is the master
moderator of direction. Activation (discrepancy/near-miss driven) is a
separate stage from generation (which antecedent gets mutated, by
mutability: exceptionality vs own lived norm, controllability, recency,
focality — weights learned from feedback). Plausibility (comparative
similarity to actual) and vividness dissociate. Evaluative focus yields
affective contrast; experiential focus yields assimilation (sign flip).
Semifactuals ("even if") certify outcome robustness and dampen blame.
Nearest-world import fidelity is learned through verification, not given.
Outputs are numeric signals, never claimed felt emotion.
"""
import json, math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class CounterfactualMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS cf_node(node TEXT PRIMARY KEY,
              n INT DEFAULT 0, sv REAL DEFAULT 0, sv2 REAL DEFAULT 0,
              so REAL DEFAULT 0, svo REAL DEFAULT 0, sc REAL DEFAULT 0,
              adj REAL DEFAULT 1.0);
            CREATE TABLE IF NOT EXISTS cf_edge(src TEXT, dst TEXT,
              n INT DEFAULT 0, ss REAL DEFAULT 0, ss2 REAL DEFAULT 0,
              sd REAL DEFAULT 0, ssd REAL DEFAULT 0, PRIMARY KEY(src,dst));
            CREATE TABLE IF NOT EXISTS cf_episode(ep TEXT PRIMARY KEY,
              nodes TEXT, outcome REAL, goal REAL, ts REAL, harm REAL);
            CREATE TABLE IF NOT EXISTS cf_candidate(cid INTEGER PRIMARY
              KEY AUTOINCREMENT, ep TEXT, node TEXT, alt REAL, delta REAL,
              mut REAL, plaus REAL, vivid REAL, robust REAL, direction TEXT,
              feat TEXT, leak REAL);
            CREATE TABLE IF NOT EXISTS cf_intent(node TEXT, alt REAL,
              strength REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(node,alt));
            CREATE TABLE IF NOT EXISTS cf_w(feat TEXT PRIMARY KEY,
              delta REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cf_state(id INT PRIMARY KEY
              CHECK(id=1), events INT DEFAULT 0, mindset REAL DEFAULT 0,
              fidelity REAL DEFAULT 0, n_out INT DEFAULT 0,
              so REAL DEFAULT 0, so2 REAL DEFAULT 0);
            INSERT OR IGNORE INTO cf_state(id) VALUES(1);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def observe(self, ep, nodes, outcome, goal, links=(), ts=0.0, harm=0.0):
        """nodes: [(id, value01, control01, salience01)] in temporal order."""
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO cf_episode VALUES(?,?,?,?,?,?)",
                       (ep, json.dumps(nodes), outcome, goal, ts, harm))
            val = {n[0]: n[1] for n in nodes}
            for nid, v, c, s in nodes:
                db.execute("""INSERT INTO cf_node(node,n,sv,sv2,so,svo,sc)
                  VALUES(?,1,?,?,?,?,?) ON CONFLICT(node) DO UPDATE SET
                  n=n+1, sv=sv+excluded.sv, sv2=sv2+excluded.sv2,
                  so=so+excluded.so, svo=svo+excluded.svo, sc=sc+excluded.sc""",
                  (nid, v, v * v, outcome, v * outcome, c))
            for a, b in links:
                if a in val and b in val:
                    db.execute("""INSERT INTO cf_edge VALUES(?,?,1,?,?,?,?)
                      ON CONFLICT(src,dst) DO UPDATE SET n=n+1,
                      ss=ss+excluded.ss, ss2=ss2+excluded.ss2,
                      sd=sd+excluded.sd, ssd=ssd+excluded.ssd""",
                      (a, b, val[a], val[a] ** 2, val[b], val[a] * val[b]))
            db.execute("""UPDATE cf_state SET events=events+1,
              n_out=n_out+1, so=so+?, so2=so2+? WHERE id=1""",
              (outcome, outcome * outcome))

    def _scale(self, db):
        st = db.execute("SELECT * FROM cf_state WHERE id=1").fetchone()
        if st["n_out"] < 2: return 1.0
        m = st["so"] / st["n_out"]
        return math.sqrt(max(1e-9, st["so2"] / st["n_out"] - m * m)) or 1.0

    def _w_node(self, db, nid):
        r = db.execute("SELECT * FROM cf_node WHERE node=?", (nid,)).fetchone()
        if not r or r["n"] < 2: return 0.0, r
        mv, mo = r["sv"] / r["n"], r["so"] / r["n"]
        var = r["sv2"] / r["n"] - mv * mv
        cov = r["svo"] / r["n"] - mv * mo
        return (cov / (var + 1e-6) if var > 1e-9 else 0.0) * r["adj"], r

    def activate(self, ep):
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM cf_episode WHERE ep=?", (ep,)).fetchone()
            gap, sc = e["goal"] - e["outcome"], self._scale(db)
            st = db.execute("SELECT mindset FROM cf_state WHERE id=1").fetchone()
            act = 0.0
            if gap > 0:
                act = 0.4 + 0.6 * math.exp(-gap / sc)
            return {"activation": round(_clip(act + 0.2 * st["mindset"]), 4),
                    "gap": round(gap, 4)}

    def _mutability(self, db, nid, v, sal, idx, n_nodes):
        w, r = self._w_node(db, nid)
        if r and r["n"] >= 2:
            mv = r["sv"] / r["n"]
            sd = math.sqrt(max(1e-9, r["sv2"] / r["n"] - mv * mv))
            exc = math.tanh(abs(v - mv) / (sd + 0.05))
            ctrl = r["sc"] / r["n"]
        else:
            exc, ctrl, mv = 0.0, 0.0, v
        feat = {"exceptionality": exc, "control": ctrl,
                "recency": idx / max(1, n_nodes - 1), "focal": sal}
        deltas = {row["feat"]: row["delta"] for row in
                  db.execute("SELECT * FROM cf_w")}
        num = sum((1.0 + deltas.get(k, 0.0)) * x for k, x in feat.items())
        den = sum(1.0 + deltas.get(k, 0.0) for k in feat)
        return num / den, feat, mv, w

    def generate(self, ep, opportunity=0.5, distress=0.0, focus=0.0):
        """focus: 0 evaluative (contrast) .. 1 experiential (assimilation)."""
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM cf_episode WHERE ep=?", (ep,)).fetchone()
            nodes, out, goal = json.loads(e["nodes"]), e["outcome"], e["goal"]
            sc, eps = self._scale(db), 0.1 * self._scale(db)
            fid = db.execute("SELECT fidelity FROM cf_state WHERE id=1"
                             ).fetchone()["fidelity"]
            cands = []
            for idx, (nid, v, c, sal) in enumerate(nodes):
                alt = 1.0 - v
                mut, feat, mv, w = self._mutability(db, nid, v, sal,
                                                    idx, len(nodes))
                delta = w * (alt - v)
                for ed in db.execute("SELECT * FROM cf_edge WHERE src=?", (nid,)):
                    if ed["n"] >= 2:
                        ms, md = ed["ss"] / ed["n"], ed["sd"] / ed["n"]
                        var = ed["ss2"] / ed["n"] - ms * ms
                        ew = ((ed["ssd"] / ed["n"] - ms * md) / (var + 1e-6)
                              if var > 1e-9 else 0.0)
                        wd, _ = self._w_node(db, ed["dst"])
                        delta += wd * ew * (alt - v)
                alt_out = out + delta
                plaus = _clip(math.exp(-((alt - mv) ** 2) / 0.5)
                              * (1 - 0.5 * abs(alt - v)))
                vivid = _clip(sal * (1 - 1.0 / max(1, len(nodes))))
                robust = abs(alt - v) * math.exp(-abs(delta) / (eps + 1e-9))
                improve = abs(out - goal) - abs(alt_out - goal)
                direction = "up" if improve > eps else \
                            "down" if improve < -eps else "semi"
                contrast = _clip((out - alt_out) / sc, -1, 1)
                affect = (1 - focus) * contrast + focus * (-contrast) * vivid
                cur = db.execute("""INSERT INTO cf_candidate(ep,node,alt,
                  delta,mut,plaus,vivid,robust,direction,feat,leak)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                  (ep, nid, alt, delta, mut, plaus, vivid, robust,
                   direction, json.dumps(feat), 1 - fid))
                cands.append({"cid": cur.lastrowid, "node": nid, "alt": alt,
                    "delta": round(delta, 4), "mutability": round(mut, 4),
                    "plausibility": round(plaus, 4),
                    "vividness": round(vivid, 4),
                    "robustness": round(robust, 4), "direction": direction,
                    "improvement": round(improve, 4),
                    "causal": round(abs(delta) * plaus, 4),
                    "affect_signal": round(affect, 4),
                    "leakage": round(1 - fid, 4),
                    "control": round(feat["control"], 4),
                    "structure": "additive" if v < 0.5 else "subtractive"})
            score = lambda x: abs(x["improvement"]) * x["mutability"] * x["plausibility"]
            ups = [x for x in cands if x["direction"] == "up"]
            downs = [x for x in cands if x["direction"] == "down"]
            best_up = max(ups, key=score, default=None)
            best_down = max(downs, key=score, default=None)
            up_s = score(best_up) * opportunity if best_up else 0.0
            down_s = score(best_down) * ((1 - opportunity) * distress
                     + (0.5 if out >= goal else 0.0)) if best_down else 0.0
            chosen = "up" if up_s >= down_s else "down"
            if chosen == "up" and best_up:
                db.execute("""INSERT INTO cf_intent VALUES(?,?,?,1)
                  ON CONFLICT(node,alt) DO UPDATE SET
                  strength=MAX(strength,excluded.strength), n=n+1""",
                  (best_up["node"], best_up["alt"], round(up_s, 4)))
            db.execute("UPDATE cf_state SET mindset=0.8*mindset+0.2 WHERE id=1")
            semi = [x for x in cands if x["direction"] == "semi"]
            return {"candidates": sorted(cands, key=lambda x:
                        -x["mutability"] * x["plausibility"]),
                    "chosen_direction": chosen, "best_up": best_up,
                    "best_down": best_down,
                    "relief_signal": round(score(best_down), 4) if best_down else 0.0,
                    "satisfaction_signal": round(score(best_down), 4)
                        if best_down and out >= goal else 0.0,
                    "guilt_signal": round(score(best_up) * best_up["control"]
                        * e["harm"], 4) if best_up else 0.0,
                    "semifactual_robustness": round(
                        max([x["robustness"] for x in semi], default=0.0), 4)}

    def feedback(self, cid, utility):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM cf_candidate WHERE cid=?",
                           (cid,)).fetchone()
            for k, x in json.loads(r["feat"]).items():
                db.execute("""INSERT INTO cf_w VALUES(?,?)
                  ON CONFLICT(feat) DO UPDATE SET delta=delta+excluded.delta""",
                  (k, 0.15 * _clip(utility, -1, 1) * (x - 0.5)))
            db.execute("""UPDATE cf_intent SET strength=
              MAX(0,MIN(1,strength+0.1*?)) WHERE node=?""",
              (utility, r["node"]))

    def verify(self, cid, lived_outcome, changed_ids):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM cf_candidate WHERE cid=?",
                           (cid,)).fetchone()
            e = db.execute("SELECT outcome FROM cf_episode WHERE ep=?",
                           (r["ep"],)).fetchone()
            err = abs(lived_outcome - (e["outcome"] + r["delta"]))
            match = 1 - min(1.0, err / (abs(r["delta"]) + 1e-9)) \
                    if abs(r["delta"]) > 1e-9 else 1.0
            db.execute("UPDATE cf_node SET adj=adj+(?-adj)*0.2 WHERE node=?",
                       (match, r["node"]))
            allowed = {r["node"]} | {row["dst"] for row in db.execute(
                "SELECT dst FROM cf_edge WHERE src=?", (r["node"],))}
            score = 1 - len(set(changed_ids) - allowed) / max(1, len(changed_ids))
            db.execute("UPDATE cf_state SET fidelity=0.85*fidelity+0.15*? "
                       "WHERE id=1", (score,))
            fid = db.execute("SELECT fidelity FROM cf_state WHERE id=1"
                             ).fetchone()["fidelity"]
            return {"match": round(match, 4), "fidelity": round(fid, 4),
                    "leakage": round(1 - fid, 4)}

    def blame_term(self, cid, knowledge=0.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM cf_candidate WHERE cid=?",
                           (cid,)).fetchone()
            ctrl = json.loads(r["feat"])["control"]
            return round(abs(r["delta"]) * r["plaus"] * r["mut"] * ctrl
                         * (0.5 + knowledge) * (1 - r["robust"]), 4)

    def due_intents(self, context_node_ids):
        with self.lock, self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM cf_intent WHERE strength>0 ORDER BY strength DESC")
                if r["node"] in set(context_node_ids)]
            for r in rows:
                db.execute("""UPDATE cf_intent SET strength=strength*0.99,
                  n=n+1 WHERE node=? AND alt=?""", (r["node"], r["alt"]))
            return rows

    def stats(self):
        with self.lock, self._db() as db:
            st = dict(db.execute("SELECT * FROM cf_state WHERE id=1").fetchone())
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"episodes": q("SELECT COUNT(*) FROM cf_episode"),
                    "nodes": q("SELECT COUNT(*) FROM cf_node"),
                    "candidates": q("SELECT COUNT(*) FROM cf_candidate"),
                    "semifactuals": q("""SELECT COUNT(*) FROM cf_candidate
                                         WHERE direction='semi'"""),
                    "intents": q("SELECT COUNT(*) FROM cf_intent"),
                    "mindset": round(st["mindset"], 4),
                    "import_fidelity": round(st["fidelity"], 4),
                    "weights": {r["feat"]: round(r["delta"], 4) for r in
                                db.execute("SELECT * FROM cf_w")}}
