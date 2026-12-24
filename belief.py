"""Belief updating + dissonance (round 39).

Log-odds beliefs over opaque claims. Evidence weight comes from
learned source reliability (BIASR: disconfirmation may downgrade the
source instead of the belief), discounted by non-independence.
Identity load derives from lived links (self-schema support,
narrative scenes, behaviour commitments), never assigned. Dissonance
is conflict x importance; reduction routes compete on learned cost.
Own explanations outlive retracted evidence (perseverance residue).
Corrections move beliefs toward truth by default -- backfire is
emergent only, never coded. Self-affirmation buffers defence.
"""
import math, sqlite3, threading, time

def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))

class BeliefMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS beliefs(
              claim TEXT PRIMARY KEY, logodds REAL DEFAULT 0,
              importance REAL DEFAULT 0.5, identity REAL DEFAULT 0,
              commits INTEGER DEFAULT 0, gain_pro REAL DEFAULT 1,
              gain_con REAL DEFAULT 1, ts REAL);
            CREATE TABLE IF NOT EXISTS belief_evidence(
              id INTEGER PRIMARY KEY AUTOINCREMENT, claim TEXT, source TEXT,
              sign REAL, strength REAL, cluster TEXT,
              retracted INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS belief_sources(
              name TEXT PRIMARY KEY, hits REAL DEFAULT 0, misses REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS belief_explanations(
              claim TEXT, episode INTEGER, weight REAL,
              PRIMARY KEY(claim,episode));
            CREATE TABLE IF NOT EXISTS route_cost(
              route TEXT PRIMARY KEY, cost REAL DEFAULT 0, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dissonance_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, claim TEXT, amount REAL,
              route TEXT, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def register(self, claim, self_support=0, theme_scenes=0, commits=0,
                 importance=0.5):
        identity = math.log1p(self_support) + math.log1p(theme_scenes)
        with self.lock, self._db() as db:
            db.execute("INSERT INTO beliefs(claim,importance,identity,commits,ts)"
                       " VALUES(?,?,?,?,?) ON CONFLICT(claim) DO UPDATE SET "
                       "identity=excluded.identity,commits=excluded.commits,"
                       "importance=excluded.importance",
                       (claim, importance, identity, commits, time.time()))
        return self.state(claim)

    def _reliability(self, db, source):
        r = db.execute("SELECT hits,misses FROM belief_sources WHERE name=?",
                       (source,)).fetchone()
        if not r:
            return 0.2  # unknown source: small weight until scored
        return 0.2 + abs(math.log((r["hits"] + 1) / (r["misses"] + 1)))

    def score_source(self, source, was_right):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO belief_sources VALUES(?,?,?) ON CONFLICT"
                       "(name) DO UPDATE SET hits=hits+?,misses=misses+?",
                       (source, 1 if was_right else 0,
                        0 if was_right else 1, 1 if was_right else 0,
                        0 if was_right else 1))
            return round(self._reliability(db, source), 3)

    def observe(self, claim, source, sign, strength=1.0, cluster="solo",
                affirmation=0.0, stakes=0.0):
        with self.lock, self._db() as db:
            b = db.execute("SELECT * FROM beliefs WHERE claim=?",
                           (claim,)).fetchone()
            if not b:
                db.execute("INSERT INTO beliefs(claim,ts) VALUES(?,?)",
                           (claim, time.time()))
                b = db.execute("SELECT * FROM beliefs WHERE claim=?",
                               (claim,)).fetchone()
            b = dict(b)
            rel = self._reliability(db, source)
            seen = db.execute("SELECT COUNT(*) FROM belief_evidence WHERE "
                              "claim=? AND cluster=? AND retracted=0",
                              (claim, cluster)).fetchone()[0]
            w = rel * strength / (1 + seen)
            prior = b["logodds"]
            direction = sign * (1 if prior >= 0 else -1)
            threat = max(0.0, b["identity"] + math.log1p(b["commits"])
                         - affirmation)
            gain = b["gain_pro"] if direction > 0 else \
                b["gain_con"] * (1 + stakes) / (1 + stakes + threat)
            delta = sign * w * gain
            db.execute("UPDATE beliefs SET logodds=?,ts=? WHERE claim=?",
                       (prior + delta, time.time(), claim))
            db.execute("INSERT INTO belief_evidence(claim,source,sign,strength,"
                       "cluster,ts) VALUES(?,?,?,?,?,?)",
                       (claim, source, sign, strength, cluster, time.time()))
            conflict = max(0.0, -direction) * abs(prior) * w
            diss = conflict * (1 + b["identity"]
                               + math.log1p(b["commits"]))
            route = self._resolve(db, claim, b, diss, source,
                                  affirmation) if diss > 0.05 else None
        return {"claim": claim, "p": round(_sig(prior + delta), 4),
                "delta": round(delta, 4), "dissonance": round(diss, 4),
                "route": route}

    def _expl_mass(self, db, claim):
        return db.execute("SELECT COALESCE(SUM(weight),0) FROM "
                          "belief_explanations WHERE claim=?",
                          (claim,)).fetchone()[0]

    def _resolve(self, db, claim, b, diss, source, affirmation):
        routes = {
            "revise_belief": b["identity"] + math.log1p(b["commits"]),
            "revise_behaviour": 1.0 / (1 + b["commits"]) + b["identity"] * 0.5,
            "add_consonant": 1.0 / (1 + self._expl_mass(db, claim)),
            "trivialize": 1.0 / (1 + b["importance"] + affirmation),
            "derogate_source": 1.0 / (1 + self._reliability(db, source)),
            "avoid": 0.5,
        }
        learned = {r["route"]: r["cost"] for r in
                   db.execute("SELECT * FROM route_cost")}
        choice = min(routes, key=lambda r: routes[r] + learned.get(r, 0))
        if choice == "trivialize":
            db.execute("UPDATE beliefs SET importance=importance*0.8 "
                       "WHERE claim=?", (claim,))
        elif choice == "derogate_source":
            db.execute("INSERT INTO belief_sources VALUES(?,0,1) ON CONFLICT"
                       "(name) DO UPDATE SET misses=misses+1", (source,))
        elif choice == "add_consonant":
            db.execute("UPDATE beliefs SET logodds=logodds+? WHERE claim=?",
                       ((1 if b["logodds"] >= 0 else -1) * diss * 0.05, claim))
        db.execute("INSERT INTO dissonance_log(claim,amount,route,ts) "
                   "VALUES(?,?,?,?)", (claim, diss, choice, time.time()))
        return choice

    def explain(self, claim, episode, weight):
        """Own explanation: independent support surviving retraction."""
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO belief_explanations "
                       "VALUES(?,?,?)", (claim, episode, weight))
            db.execute("INSERT INTO beliefs(claim,ts) VALUES(?,?) "
                       "ON CONFLICT(claim) DO NOTHING", (claim, time.time()))
            db.execute("UPDATE beliefs SET logodds=logodds+? WHERE claim=?",
                       (weight, claim))
        return self.state(claim)

    def retract(self, claim, source):
        with self.lock, self._db() as db:
            rows = db.execute("SELECT sign,strength,cluster FROM "
                              "belief_evidence WHERE claim=? AND source=? "
                              "AND retracted=0", (claim, source)).fetchall()
            rel = self._reliability(db, source)
            undo = sum(r["sign"] * rel * r["strength"] for r in rows)
            db.execute("UPDATE belief_evidence SET retracted=1 WHERE claim=? "
                       "AND source=?", (claim, source))
            db.execute("UPDATE beliefs SET logodds=logodds-? WHERE claim=?",
                       (undo, claim))
        return self.state(claim)

    def learn(self, claim, source, was_right, route=None, relief=0.0):
        with self.lock, self._db() as db:
            b = db.execute("SELECT * FROM beliefs WHERE claim=?",
                           (claim,)).fetchone()
            if not b:
                return {"ok": False}
            err = (1 if was_right else -1) - math.tanh(b["logodds"])
            col = "gain_pro" if err > 0 else "gain_con"
            db.execute(f"UPDATE beliefs SET {col}=MAX(0.05,{col}+?) "
                       "WHERE claim=?", (0.05 * err, claim))
            if route:
                db.execute("INSERT INTO route_cost VALUES(?,?,1) ON CONFLICT"
                           "(route) DO UPDATE SET cost=cost+?,n=n+1",
                           (route, abs(err) - relief, abs(err) - relief))
        self.score_source(source, was_right)
        return {"ok": True, "error": round(err, 3)}

    def state(self, claim):
        with self._db() as db:
            b = db.execute("SELECT * FROM beliefs WHERE claim=?",
                           (claim,)).fetchone()
            if not b:
                return {"claim": claim, "p": 0.5, "known": False}
            return {"claim": claim, "p": round(_sig(b["logodds"]), 4),
                    "identity": round(b["identity"], 3),
                    "explanation_mass": round(self._expl_mass(db, claim), 3),
                    "gain_pro": round(b["gain_pro"], 3),
                    "gain_con": round(b["gain_con"], 3)}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM beliefs").fetchone()[0]
            diss = db.execute("SELECT COUNT(*) FROM dissonance_log").fetchone()[0]
            routes = {r["route"]: round(r["cost"], 3) for r in
                      db.execute("SELECT * FROM route_cost")}
        return {"beliefs": n, "dissonance_events": diss,
                "route_costs": routes}
