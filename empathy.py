"""Empathy + compassion (round 46).

Empathy is not one faculty: affective resonance, cognitive
inference, self-other clarity and regulation dissociate. Clarity +
regulation route resonance into empathic concern (help despite
easy escape, Batson); their absence yields personal distress
(escape if easy, help if escape harder). Compassion does not
fatigue -- unresolved empathic distress does; effective helping
relieves load. Bystander diffusion interacts with ambiguity.
Identifiable-victim and moral-licensing effects are contested, so
their weights start at zero and learn sign/magnitude from lived
helping episodes. Efficacy is learned per person from observed
relief. Hot-cold bias learned from perception errors.
"""
import json, math, sqlite3, threading, time

FEATURES = ["bias", "concern", "distress_escape", "cost", "diffusion",
            "identifiable", "scope", "bond", "credit", "credit_visible",
            "efficacy"]

def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))

def _sig(x):
    return 1 / (1 + math.exp(-_clip(x, -30, 30)))

class EmpathyMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS emp_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, person TEXT,
              x TEXT, helped INTEGER, other_delta REAL, self_delta REAL,
              distress REAL, concern REAL, cost REAL);
            CREATE TABLE IF NOT EXISTS emp_params(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS emp_efficacy(
              person TEXT PRIMARY KEY, relief_per_cost REAL, n INTEGER);
            CREATE TABLE IF NOT EXISTS emp_state(
              id INTEGER PRIMARY KEY CHECK(id=1), load REAL DEFAULT 0,
              credit REAL DEFAULT 0, last_ts REAL DEFAULT 0);
            INSERT OR IGNORE INTO emp_state(id) VALUES(1);
            """)
            self.w = {k: 0.0 for k in FEATURES}
            self.hotcold = 0.0
            self.recovery = 0.0
            for r in db.execute("SELECT k,v FROM emp_params"):
                if r[0] in self.w:
                    self.w[r[0]] = r[1]
                elif r[0] == "hotcold":
                    self.hotcold = r[1]
                elif r[0] == "recovery":
                    self.recovery = r[1]

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _save(self, db):
        rows = [(k, self.w[k]) for k in FEATURES]
        rows += [("hotcold", self.hotcold), ("recovery", self.recovery)]
        db.executemany("INSERT OR REPLACE INTO emp_params VALUES(?,?)", rows)

    def efficacy(self, person):
        with self._db() as db:
            r = db.execute("SELECT relief_per_cost FROM emp_efficacy "
                           "WHERE person=?", (person,)).fetchone()
        return r[0] if r else 0.0

    def components(self, o, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            st = dict(db.execute("SELECT * FROM emp_state WHERE id=1").fetchone())
        dt = max(0.0, now - st["last_ts"]) if st["last_ts"] else 0.0
        decay = math.exp(-self.recovery * dt)
        load, credit = st["load"] * decay, st["credit"] * decay
        mismatch = abs(o.get("self_arousal", 0.5) - o["other_arousal"])
        perceived = _clip(o["other_valence"]
                          * (1 - self.hotcold * mismatch))
        suffering = (max(0.0, -perceived) * o["other_arousal"]
                     * o.get("tom_confidence", 0.8))
        clarity = _clip(o.get("clarity", 0.7), 0, 1)
        regulation = _clip(o.get("regulation", 0.7), 0, 1)
        concern = suffering * clarity * (0.5 + 0.5 * regulation)
        distress = suffering * (1 - clarity * regulation) \
            + math.tanh(load) * suffering * 0.5
        episodes = o.get("episodes", 0)
        identifiable = episodes / (5 + episodes) if episodes else 0.0
        x = {"bias": 1.0, "concern": concern,
             "distress_escape": distress * (1 - o.get("escape_ease", 0.5)),
             "cost": -o.get("cost", 0.0),
             "diffusion": -o.get("ambiguity", 0.5)
                          * math.log1p(o.get("bystanders", 0)),
             "identifiable": identifiable,
             "scope": 1 - math.exp(-math.log1p(max(1, o.get("victims", 1))) / 2),
             "bond": o.get("bond", 0.0) * concern,
             "credit": math.log1p(max(0.0, credit)),
             "credit_visible": math.log1p(max(0.0, credit)) * o.get("visible", 0.0),
             "efficacy": self.efficacy(o["person"]) * concern}
        return {"resonance": round(suffering, 3),
                "concern": round(concern, 3),
                "distress": round(distress, 3),
                "load": round(load, 3), "credit": round(credit, 3),
                "perceived_valence": round(perceived, 3), "x": x}

    def decide(self, o, now=None):
        c = self.components(o, now)
        utility = sum(self.w[k] * c["x"][k] for k in FEATURES)
        engage = c["concern"] * (1 + self.efficacy(o["person"])) \
            - c["distress"]
        return {**c, "utility_help": round(utility, 3),
                "p_help": round(_sig(utility), 3),
                "help": utility > 0, "engage_value": round(engage, 3)}

    def record(self, o, helped, other_delta=0.0, self_delta=0.0, now=None,
               observed_valence=None):
        now = time.time() if now is None else now
        c = self.components(o, now)
        relief = max(0.0, other_delta) if helped else 0.0
        load = max(0.0, min(3.0, c["load"] + c["distress"]
                            - relief * c["concern"]))
        credit = c["credit"] + (o.get("cost", 0.0) if helped else 0.0)
        with self.lock, self._db() as db:
            db.execute("INSERT INTO emp_episodes(ts,person,x,helped,"
                       "other_delta,self_delta,distress,concern,cost) "
                       "VALUES(?,?,?,?,?,?,?,?,?)",
                       (now, o["person"], json.dumps(c["x"]),
                        1 if helped else 0, other_delta, self_delta,
                        c["distress"], c["concern"], o.get("cost", 0.0)))
            db.execute("UPDATE emp_state SET load=?,credit=?,last_ts=? "
                       "WHERE id=1", (load, credit, now))
            if helped:
                rpc = other_delta / (1 + o.get("cost", 0.0))
                r = db.execute("SELECT relief_per_cost,n FROM emp_efficacy "
                               "WHERE person=?", (o["person"],)).fetchone()
                if r:
                    rpc = (r[0] * r[1] + rpc) / (r[1] + 1); n = r[1] + 1
                else:
                    n = 1
                db.execute("INSERT OR REPLACE INTO emp_efficacy VALUES(?,?,?)",
                           (o["person"], rpc, n))
            if observed_valence is not None:
                err = abs(observed_valence) - abs(c["perceived_valence"])
                mismatch = abs(o.get("self_arousal", 0.5) - o["other_arousal"])
                self.hotcold = _clip(self.hotcold - 0.05 * err * mismatch)
            self._save(db)
        return {"load": round(load, 3), "credit": round(credit, 3)}

    def learn(self, epochs=150):
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT x,helped,distress,self_delta,ts FROM emp_episodes "
                "ORDER BY ts,id")]
        if not rows:
            return self.w
        for epoch in range(epochs):
            lr = 15.0 / (len(rows) * (1 + epoch * 0.15))
            for k in FEATURES:  # L2: separable histories must not diverge
                self.w[k] *= (1 - 0.003)
            for r in rows:
                x = json.loads(r["x"]); y = r["helped"]
                p = _sig(sum(self.w[k] * x[k] for k in FEATURES))
                for k in FEATURES:
                    self.w[k] += lr * (y - p) * x[k]
        num = den = 0.0
        for a, b in zip(rows, rows[1:]):
            dt = b["ts"] - a["ts"]
            if dt > 0 and a["distress"] > 0:
                num += max(0.0, -a["self_delta"]) / dt
                den += a["distress"]
        if den:
            self.recovery = num / den
        with self.lock, self._db() as db:
            self._save(db)
        return {k: round(v, 3) for k, v in self.w.items()}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM emp_episodes").fetchone()[0]
            st = dict(db.execute("SELECT * FROM emp_state WHERE id=1").fetchone())
        return {"episodes": n, "load": round(st["load"], 3),
                "weights": {k: round(v, 3) for k, v in self.w.items()
                            if abs(v) > 0.01}}
