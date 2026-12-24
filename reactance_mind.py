"""Psychological reactance & freedom threat (Round 137).

Descriptive self-model only. Freedom requires expectancy built from
lived exercise; never-perceived freedom cannot be threatened.
Magnitude from importance/proportion/implication/controllingness,
dampened by support/rationale/legitimacy -- all weights zero-start
learned, sign-constrained. Anger and counterarguing intertwined
heads. Boomerang signed movement distinct from non-compliance.
Forbidden-fruit valuation upgrade persists. Restoration routes
learned value, arousal decays. Choice overload separate channel,
never feeds reactance. Hard gate: owner authority forces action bias
and boomerang to exactly 0 and excludes episode from learning -- the
model can never learn to resist owner/honesty gates. No persuasive
message crafting API.
"""
import math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))

class ReactanceMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS rct_freedom(freedom TEXT PRIMARY KEY,
              expectancy REAL DEFAULT 0, importance REAL DEFAULT 0,
              valuation REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rct_source(source TEXT PRIMARY KEY,
              ctrl_ema REAL DEFAULT 0, support_ema REAL DEFAULT 0,
              leg_a REAL DEFAULT 1, leg_b REAL DEFAULT 1,
              proneness_ctx REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rct_episode(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, freedom TEXT, source TEXT, feats TEXT, reactance_pred REAL,
              boomerang_pred REAL, owner_locked INT, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rct_route(route TEXT PRIMARY KEY,
              value REAL DEFAULT 0, relief_ema REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rct_weights(k TEXT PRIMARY KEY, w REAL DEFAULT 0,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rct_state(id INT PRIMARY KEY CHECK(id=1),
              proneness REAL DEFAULT 0, arousal REAL DEFAULT 0, events INT DEFAULT 0);
            INSERT OR IGNORE INTO rct_state(id) VALUES(1);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _freedom(self, c, freedom):
        c.execute("INSERT OR IGNORE INTO rct_freedom(freedom) VALUES(?)", (freedom,))
        return dict(c.execute("SELECT * FROM rct_freedom WHERE freedom=?", (freedom,)).fetchone())
    def _source(self, c, source):
        c.execute("INSERT OR IGNORE INTO rct_source(source) VALUES(?)", (source,))
        return dict(c.execute("SELECT * FROM rct_source WHERE source=?", (source,)).fetchone())
    def _w(self, c, k):
        r = c.execute("SELECT w FROM rct_weights WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _train(self, c, head, feats, y):
        w = {r["k"].split(":", 1)[1]: r["w"] for r in c.execute(
            "SELECT k,w FROM rct_weights WHERE k LIKE ?", (head + ":%",))}
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        err = y - pred
        for name, x in feats.items():
            if x == 0: continue
            k = f"{head}:{name}"
            r = c.execute("SELECT w,n FROM rct_weights WHERE k=?", (k,)).fetchone()
            cur, n = (r["w"], r["n"]) if r else (0.0, 0)
            cur = max(0.0, cur + (2.0 / (10 + n)) * err * x)
            c.execute("""INSERT INTO rct_weights(k,w,n) VALUES(?,?,1)
              ON CONFLICT(k) DO UPDATE SET w=excluded.w,n=n+1""", (k, cur))
        return pred
    def _predict(self, c, head, feats):
        w = {r["k"].split(":", 1)[1]: r["w"] for r in c.execute(
            "SELECT k,w FROM rct_weights WHERE k LIKE ?", (head + ":%",))}
        return sum(w.get(k, 0.0) * v for k, v in feats.items())
    def exercise(self, freedom, valued=0.5, identity=0.5):
        with self.lock, self._db() as c:
            f = self._freedom(c, freedom)
            expectancy = f["expectancy"] + 0.2 * (1 - f["expectancy"])
            importance = f["importance"] + 0.2 * (valued - f["importance"])
            c.execute("""UPDATE rct_freedom SET expectancy=?,importance=?,n=n+1
              WHERE freedom=?""", (expectancy, importance, freedom))
            return {"expectancy": expectancy, "importance": importance}
    def appraise(self, freedom, source, threat, proportion=0.3, implication=0.0,
                 controlling=0.5, support=0.0, rationale=0.0, legitimacy=None,
                 self_relevance=1.0, need_frust=0.0, informational_value=0.0,
                 owner_authority=False):
        with self.lock, self._db() as c:
            f = self._freedom(c, freedom)
            src = self._source(c, source)
            leg = legitimacy if legitimacy is not None else \
                src["leg_a"] / (src["leg_a"] + src["leg_b"])
            ctrl = 0.7 * controlling + 0.3 * src["ctrl_ema"]
            base = f["expectancy"] * (0.3 + f["importance"]) * threat * self_relevance
            feats = {"base": base, "proportion": base * proportion,
                     "implication": base * implication, "controlling": base * ctrl,
                     "need_frust": base * need_frust,
                     "support_neg": -base * support, "rationale_neg": -base * rationale,
                     "legitimacy_neg": -base * leg}
            # negative-signed features need weights >=0 to dampen: store feats
            # as signed, train targets accordingly (weights projected >=0)
            anger = max(0.0, self._predict(c, "anger", feats))
            counter = max(0.0, self._predict(c, "counter", feats))
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            proneness_mult = 1 + state["proneness"] + src["proneness_ctx"]
            intertwined = math.tanh((anger + counter + anger * counter) * proneness_mult)
            reactance = intertwined if base > 0 else 0.0
            boomerang = -math.tanh(2 * reactance - informational_value)
            if owner_authority:
                boomerang = 0.0
            arousal = min(3.0, state["arousal"] + reactance)
            c.execute("UPDATE rct_state SET arousal=?,events=events+1 WHERE id=1", (arousal,))
            import json
            cur = c.execute("""INSERT INTO rct_episode(ts,freedom,source,feats,
              reactance_pred,boomerang_pred,owner_locked) VALUES(?,?,?,?,?,?,?)""",
              (time.time(), freedom, source, json.dumps(feats), reactance, boomerang,
               1 if owner_authority else 0))
            return {"episode_id": cur.lastrowid, "reactance": reactance,
                    "anger": anger, "counterarguing": counter,
                    "boomerang_pred": boomerang,
                    "action_bias": 0.0 if owner_authority else boomerang,
                    "arousal": arousal, "expectancy": f["expectancy"],
                    "owner_locked": owner_authority}
    def resolve(self, episode_id, anger_obs, counter_obs, movement, value_delta=0.0,
                justified=None):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM rct_episode WHERE id=?", (episode_id,)).fetchone()
            if not ep: return {"error": "unknown episode"}
            if ep["owner_locked"]:
                c.execute("UPDATE rct_episode SET resolved=1 WHERE id=?", (episode_id,))
                return {"resolved": episode_id, "learning_excluded": True}
            import json
            feats = json.loads(ep["feats"])
            self._train(c, "anger", feats, anger_obs)
            self._train(c, "counter", feats, counter_obs)
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            residual = (anger_obs + counter_obs) / 2 - ep["reactance_pred"]
            proneness = _clip(state["proneness"] + 0.05 * residual, -0.5, 2.0)
            c.execute("UPDATE rct_state SET proneness=? WHERE id=1", (proneness,))
            src = self._source(c, ep["source"])
            proneness_ctx = _clip(src["proneness_ctx"] + 0.05 * residual, -0.5, 2.0)
            leg_a, leg_b = src["leg_a"], src["leg_b"]
            if justified is not None:
                if justified: leg_a += 1
                else: leg_b += 1
            c.execute("""UPDATE rct_source SET proneness_ctx=?,leg_a=?,leg_b=?,n=n+1
              WHERE source=?""", (proneness_ctx, leg_a, leg_b, ep["source"]))
            if value_delta:
                f = self._freedom(c, ep["freedom"])
                c.execute("UPDATE rct_freedom SET valuation=valuation+? WHERE freedom=?",
                          (value_delta, ep["freedom"]))
            c.execute("UPDATE rct_episode SET resolved=1 WHERE id=?", (episode_id,))
            return {"resolved": episode_id, "proneness": proneness}
    def valuation(self, freedom):
        with self.lock, self._db() as c:
            return self._freedom(c, freedom)["valuation"]
    def restoration(self, candidates):
        with self.lock, self._db() as c:
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            scored = []
            for cand in candidates:
                r = c.execute("SELECT * FROM rct_route WHERE route=?",
                              (cand["route"],)).fetchone()
                value = r["value"] if r else 0.0
                score = cand.get("availability", 1.0) * (
                    cand.get("directness", 0.5) * state["arousal"] + value) \
                    - 0.5 * cand.get("cost", 0.0)
                scored.append({"route": cand["route"], "score": score})
            scored.sort(key=lambda d: -d["score"])
            return scored
    def resolve_route(self, route, relief, restored):
        with self.lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO rct_route(route) VALUES(?)", (route,))
            r = dict(c.execute("SELECT * FROM rct_route WHERE route=?", (route,)).fetchone())
            value = r["value"] + 0.3 * (relief - r["value"])
            c.execute("UPDATE rct_route SET value=?,relief_ema=?,n=n+1 WHERE route=?",
                      (value, relief, route))
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            arousal = max(0.0, state["arousal"] * (1 - restored))
            c.execute("UPDATE rct_state SET arousal=? WHERE id=1", (arousal,))
            return {"route_value": value, "arousal": arousal}
    def tick(self, dt):
        with self.lock, self._db() as c:
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            arousal = state["arousal"] * math.exp(-0.1 * dt)
            c.execute("UPDATE rct_state SET arousal=? WHERE id=1", (arousal,))
            return {"arousal": arousal}
    def choice(self, n_options, complexity=0.5, uncertainty=0.5, difficulty=0.5):
        with self.lock, self._db() as c:
            w_free = self._w(c, "choice:freedom") or 1.0
            w_over = self._w(c, "choice:overload")
            freedom_value = w_free * math.log1p(n_options)
            deferral = w_over * complexity * uncertainty * difficulty * math.log1p(n_options)
            return {"freedom_value": freedom_value, "deferral_cost": deferral,
                    "note": "overload separate from reactance"}
    def train_choice(self, n_options, complexity, uncertainty, difficulty, deferral_obs):
        with self.lock, self._db() as c:
            feats = {"overload": complexity * uncertainty * difficulty * math.log1p(n_options)}
            self._train(c, "choice", feats, deferral_obs)
            return {"trained": True}
    def stats(self):
        with self.lock, self._db() as c:
            state = dict(c.execute("SELECT * FROM rct_state WHERE id=1").fetchone())
            return {"episodes": c.execute("SELECT COUNT(*) n FROM rct_episode").fetchone()["n"],
                    "proneness": state["proneness"], "arousal": state["arousal"],
                    "weights": {r["k"]: round(r["w"], 3)
                                for r in c.execute("SELECT * FROM rct_weights")},
                    "felt": False}
