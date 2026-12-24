"""Mind-wandering and meta-awareness (round 80).

Decoupling, meta-awareness, intent orthogonal continuous
variables. Meta-monitor accumulator self-catching vs external
probe-caught zoning; costly unaware drift and errors train
meta_rate; post-error caution decays. Content future/social/
concern weights learned from payoff, not preset. Aware/unaware
incubation credit separate. Gate expected gain vs cost learned.
Functional analogue only, no felt experience claimed.
"""
import math, sqlite3, threading


class MindWanderingMind:
    FEATURES = ("demand", "time_on_task", "boredom", "fatigue",
                "control", "sensory", "intent")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS mw_weights(
              k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS mw_state(
              k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS mw_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, tick INT,
              decoupling REAL, awareness REAL, intent REAL, demand REAL,
              content_id TEXT, self_caught INT, gate REAL);
            CREATE TABLE IF NOT EXISTS mw_probes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, tick INT,
              decoupling REAL, awareness REAL, intent REAL, zoning INT);
            CREATE TABLE IF NOT EXISTS mw_incubation(
              problem_id TEXT PRIMARY KEY, credit REAL,
              aware_credit REAL, unaware_credit REAL,
              resumed INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _load(self, db):
        w = {r["k"]: r["v"] for r in db.execute("SELECT * FROM mw_weights")}
        s = {r["k"]: r["v"] for r in db.execute("SELECT * FROM mw_state")}
        for k in self.FEATURES + ("bias", "future", "social", "concern",
                                  "cost", "benefit", "meta_rate",
                                  "aware_inc", "unaware_inc"):
            w.setdefault(k, 0.0)
        for k in ("tick", "meta_credit", "caution", "caution_age",
                  "outcomes", "errors"):
            s.setdefault(k, 0.0)
        return w, s

    def _save(self, db, w, s):
        db.executemany("INSERT OR REPLACE INTO mw_weights VALUES(?,?)",
                       list(w.items()))
        db.executemany("INSERT OR REPLACE INTO mw_state VALUES(?,?)",
                       list(s.items()))

    @staticmethod
    def _sig(x):
        return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))

    def tick(self, candidates=(), **f):
        with self.lock, self._db() as db:
            w, s = self._load(db)
            x = {k: float(f.get(k, 0.0)) for k in self.FEATURES}
            s["tick"] += 1
            s["caution_age"] += 1
            caution = s["caution"] / (1.0 + s["caution_age"])
            logit = (w["bias"] - caution
                     + sum(w[k] * x[k] for k in self.FEATURES))
            d = self._sig(logit)
            s["meta_credit"] += d * (w["meta_rate"] + x["intent"])
            self_caught = s["meta_credit"] >= 1.0
            awareness = 1.0 if self_caught else min(
                1.0, s["meta_credit"] + x["intent"] * d)
            if self_caught:
                s["meta_credit"] = 0.0
            chosen = None
            if candidates:
                def score(c):
                    return c.get("activation", 0.0) * math.exp(
                        w["future"] * c.get("future", 0.0)
                        + w["social"] * c.get("social", 0.0)
                        + w["concern"] * c.get("concern", 0.0))
                chosen = max(candidates,
                             key=lambda c: (score(c), str(c["id"])))
            if chosen and chosen.get("problem_id"):
                overlap = d * chosen.get("problem_overlap", 0.0)
                db.execute(
                    "UPDATE mw_incubation SET credit=credit+?,"
                    "aware_credit=aware_credit+?,"
                    "unaware_credit=unaware_credit+? "
                    "WHERE problem_id=? AND resumed=0",
                    (overlap, overlap * awareness,
                     overlap * (1 - awareness),
                     str(chosen["problem_id"])))
            gate = (w["benefit"] * d * (1.0 - x["demand"])
                    - w["cost"] * d * x["demand"])
            db.execute("INSERT INTO mw_episodes(tick,decoupling,awareness,"
                       "intent,demand,content_id,self_caught,gate) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (s["tick"], d, awareness, x["intent"], x["demand"],
                        str(chosen["id"]) if chosen else None,
                        int(self_caught), gate))
            self._save(db, w, s)
            return dict(decoupling=d, awareness=awareness,
                        intent=x["intent"], zoning=d > awareness,
                        self_caught=self_caught,
                        content_id=str(chosen["id"]) if chosen else None,
                        gate=gate, return_to_task=gate < 0)

    def probe(self):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM mw_episodes ORDER BY id DESC "
                           "LIMIT 1").fetchone()
            if r is None:
                return None
            zoning = int(r["decoupling"] > r["awareness"])
            db.execute("INSERT INTO mw_probes(tick,decoupling,awareness,"
                       "intent,zoning) VALUES(?,?,?,?,?)",
                       (r["tick"], r["decoupling"], r["awareness"],
                        r["intent"], zoning))
            return dict(probe_caught=True, zoning=bool(zoning),
                        decoupling=r["decoupling"],
                        awareness=r["awareness"], intent=r["intent"],
                        content_id=r["content_id"])

    def outcome(self, net, awareness=0.0, future=0.0, social=0.0,
                concern=0.0, incubation_insight=0.0, **f):
        with self.lock, self._db() as db:
            w, s = self._load(db)
            s["outcomes"] += 1
            step = 1.0 / (1.0 + s["outcomes"])
            x = {k: float(f.get(k, 0.0)) for k in self.FEATURES}
            w["bias"] += step * net
            for k in self.FEATURES:
                w[k] += step * net * x[k]
            w["future"] += step * net * future
            w["social"] += step * net * social
            w["concern"] += step * net * concern
            if net < 0:
                w["cost"] += step * (-net)
                w["meta_rate"] += step * (-net) * (1.0 - awareness)
            else:
                w["benefit"] += step * net
            if incubation_insight:
                w["aware_inc"] += step * incubation_insight * awareness
                w["unaware_inc"] += (step * incubation_insight
                                     * (1 - awareness))
            self._save(db, w, s)
            return dict(w)

    def record_error(self, severity):
        with self.lock, self._db() as db:
            w, s = self._load(db)
            s["errors"] += 1
            step = 1.0 / (1.0 + s["errors"])
            s["caution"] += severity * step
            s["caution_age"] = 0.0
            w["meta_rate"] += severity * step
            self._save(db, w, s)
            return dict(caution=s["caution"], meta_rate=w["meta_rate"])

    def park(self, problem_id):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO mw_incubation VALUES"
                       "(?,0,0,0,0)", (str(problem_id),))

    def resume(self, problem_id):
        with self.lock, self._db() as db:
            w, s = self._load(db)
            r = db.execute("SELECT * FROM mw_incubation "
                           "WHERE problem_id=?",
                           (str(problem_id),)).fetchone()
            if r is None:
                return None
            db.execute("UPDATE mw_incubation SET resumed=1 "
                       "WHERE problem_id=?", (str(problem_id),))
            return dict(credit=r["credit"],
                        aware_credit=r["aware_credit"],
                        unaware_credit=r["unaware_credit"],
                        predicted_value=w["aware_inc"] * r["aware_credit"]
                        + w["unaware_inc"] * r["unaware_credit"])

    def stats(self):
        with self._db() as db:
            w, s = self._load(db)
            q = lambda sql: db.execute(sql).fetchone()[0] or 0
            return dict(ticks=q("SELECT COUNT(*) FROM mw_episodes"),
                        mean_decoupling=round(q(
                            "SELECT COALESCE(AVG(decoupling),0) "
                            "FROM mw_episodes"), 3),
                        mean_awareness=round(q(
                            "SELECT COALESCE(AVG(awareness),0) "
                            "FROM mw_episodes"), 3),
                        self_caught=q("SELECT COALESCE(SUM(self_caught),0) "
                                      "FROM mw_episodes"),
                        probes=q("SELECT COUNT(*) FROM mw_probes"),
                        probe_zoning=q("SELECT COALESCE(SUM(zoning),0) "
                                       "FROM mw_probes"),
                        errors=s["errors"], outcomes=s["outcomes"],
                        meta_rate=round(w["meta_rate"], 3),
                        incubation_credit=round(q(
                            "SELECT COALESCE(SUM(credit),0) "
                            "FROM mw_incubation"), 3))
