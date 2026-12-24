"""Goal adjustment capacity (round 93).

Disengage/reengage/tenacity Beta posteriors learned; action
crisis devaluation, invigoration then withdrawal, void vs
reengagement dissociation, premature-quit guard, sunk pull
excluded from normative gate. Functional analogue only.
"""
import math, sqlite3, threading, time


def _c(x):
    return max(0.0, min(1.0, float(x)))


class GoalAdjustmentMind:
    CAPS = ("disengage", "reengage", "tenacity")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS gadj_goals(
              key TEXT PRIMARY KEY, value REAL, identity REAL,
              constraint_load REAL, commitment REAL, effort REAL,
              desirability REAL, a_alpha REAL DEFAULT 1,
              a_beta REAL DEFAULT 1, fail_streak INT DEFAULT 0,
              crisis REAL DEFAULT 0, rumination REAL DEFAULT 0,
              distress REAL DEFAULT 0, purpose REAL DEFAULT 0,
              esteem_hit REAL DEFAULT 0, last_cost REAL DEFAULT 0,
              sunk_pull REAL DEFAULT 0, status TEXT DEFAULT 'engaged',
              alt_key TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS gadj_alts(
              goal TEXT, alt TEXT, value REAL, continuity REAL,
              a_alpha REAL, a_beta REAL, PRIMARY KEY(goal,alt));
            CREATE TABLE IF NOT EXISTS gadj_caps(
              name TEXT PRIMARY KEY, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS gadj_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, goal TEXT,
              kind TEXT, detail REAL, ts REAL);
            """)
            for n in self.CAPS:
                db.execute("INSERT OR IGNORE INTO gadj_caps(name) VALUES(?)",
                           (n,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _caps(self, db):
        return {r["name"]: r["alpha"] / (r["alpha"] + r["beta"])
                for r in db.execute("SELECT * FROM gadj_caps")}

    def open_goal(self, key, value=1.0, identity=0.0, constraint=0.0,
                  commitment=0.8):
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO gadj_goals(key,value,"
                       "identity,constraint_load,commitment,effort,"
                       "desirability,purpose,ts) VALUES(?,?,?,?,?,?,?,?,?)",
                       (str(key), value, _c(identity), _c(constraint),
                        _c(commitment), _c(commitment), 1.0,
                        _c(commitment), time.time()))
        return self.snapshot(key)

    def add_alternative(self, goal, alt, value, continuity=0.0,
                        attainability=0.5):
        a = _c(attainability)
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO gadj_alts VALUES"
                       "(?,?,?,?,?,?)",
                       (str(goal), str(alt), value, _c(continuity),
                        1 + 3 * a, 1 + 3 * (1 - a)))

    def _best_alt(self, db, goal):
        best = None
        for r in db.execute("SELECT * FROM gadj_alts WHERE goal=?",
                            (str(goal),)):
            a = r["a_alpha"] / (r["a_alpha"] + r["a_beta"])
            score = r["value"] * a * (0.6 + 0.4 * r["continuity"])
            if best is None or score > best[1]:
                best = (r["alt"], score)
        return best

    def snapshot(self, key):
        with self._db() as db:
            r = db.execute("SELECT * FROM gadj_goals WHERE key=?",
                           (str(key),)).fetchone()
            if r is None:
                return None
            caps = self._caps(db)
            alt = self._best_alt(db, str(key))
        A = r["a_alpha"] / (r["a_alpha"] + r["a_beta"])
        persist = (A * r["value"] * r["desirability"] - r["last_cost"]
                   - 0.4 * r["distress"])
        void = 0.0 if alt else 0.3 * r["purpose"] * (0.5
                                                     + r["constraint_load"])
        release = ((alt[1] if alt else 0.0)
                   + 0.5 * r["distress"] * caps["disengage"] - void)
        if r["status"] != "engaged":
            rec = r["status"]
        elif A >= 0.40:
            rec = "persist"
        elif A < 0.20 and release >= persist:
            rec = "release"
        elif r["crisis"] >= 0.15:
            rec = "crisis"
        else:
            rec = "persist"
        return dict(key=r["key"], status=r["status"],
                    attainability=round(A, 4),
                    commitment=round(r["commitment"], 4),
                    effort=round(r["effort"], 4),
                    desirability=round(r["desirability"], 4),
                    crisis=round(r["crisis"], 4),
                    rumination=round(r["rumination"], 4),
                    distress=round(r["distress"], 4),
                    purpose=round(r["purpose"], 4),
                    esteem_hit=round(r["esteem_hit"], 4),
                    persist_value=round(persist, 4),
                    release_value=round(release, 4),
                    best_alt=alt[0] if alt else None,
                    recommendation=rec,
                    capacities={k: round(v, 4) for k, v in caps.items()})

    def attempt(self, key, progress=0.0, cost=0.1, distress=0.0,
                global_blame=0.0, external=0.0, rumination=0.0,
                sunk_pull=0.0):
        with self.lock, self._db() as db:
            r = dict(db.execute("SELECT * FROM gadj_goals WHERE key=?",
                                (str(key),)).fetchone())
            caps, p = self._caps(db), _c(progress)
            r["a_alpha"] += 2 * p
            r["a_beta"] += 2 * (1 - p)
            A = r["a_alpha"] / (r["a_alpha"] + r["a_beta"])
            r["fail_streak"] = r["fail_streak"] + 1 if p < 0.1 else 0
            r["rumination"] = (0.85 * r["rumination"] + _c(rumination)
                               + 0.5 * _c(global_blame))
            protect = _c(external)
            r["distress"] = (0.8 * r["distress"]
                             + _c(distress) * (0.5 + r["identity"])
                             * (1 - 0.5 * protect))
            r["esteem_hit"] += (r["identity"] * _c(global_blame)
                                * (1 - protect) * _c(distress))
            k = (0.30 * (1 - p) * caps["disengage"] * (1 - A)
                 * (1 - 0.7 * r["identity"]) * (1 + r["constraint_load"])
                 / (1 + 2 * r["rumination"]))
            r["desirability"] *= math.exp(-k)
            r["commitment"] *= math.exp(-0.5 * k)
            r["crisis"] = r["commitment"] * (1 - A) * r["desirability"]
            invig = (1 + 0.6 * caps["tenacity"]
                     * math.exp(-0.7 * max(0, r["fail_streak"] - 1))
                     if r["fail_streak"] >= 1 else 1.0)
            withdraw = math.exp(
                -max(0, r["fail_streak"] - 2) * 0.35 * caps["disengage"]
                * (1 - 0.5 * r["identity"]) / (1 + r["rumination"]))
            r["effort"] = _c(r["commitment"] * invig * withdraw)
            r["purpose"] = r["commitment"] * r["desirability"]
            db.execute("UPDATE gadj_goals SET a_alpha=?,a_beta=?,"
                       "fail_streak=?,rumination=?,distress=?,"
                       "esteem_hit=?,desirability=?,commitment=?,crisis=?,"
                       "effort=?,purpose=?,last_cost=?,sunk_pull=? "
                       "WHERE key=?",
                       (r["a_alpha"], r["a_beta"], r["fail_streak"],
                        r["rumination"], r["distress"], r["esteem_hit"],
                        r["desirability"], r["commitment"], r["crisis"],
                        r["effort"], r["purpose"], cost, sunk_pull,
                        str(key)))
        return self.snapshot(key)

    def release(self, key):
        with self.lock, self._db() as db:
            caps = self._caps(db)
            db.execute("UPDATE gadj_goals SET status='released',effort=0,"
                       "distress=distress*(1-0.5*?),purpose=purpose*0.25 "
                       "WHERE key=?", (caps["disengage"], str(key)))
            db.execute("INSERT INTO gadj_events(goal,kind,detail,ts) "
                       "VALUES(?,?,?,?)",
                       (str(key), "release", caps["disengage"],
                        time.time()))
        return self.snapshot(key)

    def reengage(self, key):
        with self.lock, self._db() as db:
            alt, caps = self._best_alt(db, str(key)), self._caps(db)
            if alt is None:
                return self.snapshot(key)
            db.execute("UPDATE gadj_goals SET status='reengaged',"
                       "alt_key=?,purpose=MAX(purpose,?) WHERE key=?",
                       (alt[0], alt[1] * (0.5 + 0.5 * caps["reengage"]),
                        str(key)))
            db.execute("INSERT INTO gadj_events(goal,kind,detail,ts) "
                       "VALUES(?,?,?,?)",
                       (str(key), "reengage", alt[1], time.time()))
        return self.snapshot(key)

    def tick(self, key, dt=1.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM gadj_goals WHERE key=?",
                           (str(key),)).fetchone()
            caps = self._caps(db)
            fast = 1.0 if r["status"] == "reengaged" else 0.2
            db.execute("UPDATE gadj_goals SET commitment=commitment*?,"
                       "rumination=rumination*?,distress=distress*? "
                       "WHERE key=?",
                       (math.exp(-dt * (0.3 + caps["disengage"])
                                 / (1 + r["rumination"] + r["identity"])),
                        math.exp(-dt * fast),
                        math.exp(-dt * (0.2 + 0.5 * fast)), str(key)))
        return self.snapshot(key)

    def resolve(self, key, mode, distress_delta=0.0, purpose_delta=0.0,
                progress_made=0.0):
        gains = {"released": ("disengage", max(0.0, -distress_delta),
                              max(0.0, distress_delta)),
                 "reengaged": ("reengage", max(0.0, purpose_delta),
                               max(0.0, -purpose_delta)),
                 "persisted": ("tenacity", max(0.0, progress_made),
                               max(0.0, -progress_made)
                               + max(0.0, distress_delta))}
        name, good, bad = gains[mode]
        with self.lock, self._db() as db:
            db.execute("UPDATE gadj_caps SET alpha=alpha+?,beta=beta+? "
                       "WHERE name=?", (2 * good, 2 * bad, name))
            db.execute("INSERT INTO gadj_events(goal,kind,detail,ts) "
                       "VALUES(?,?,?,?)",
                       (str(key), "resolve:" + mode, good - bad,
                        time.time()))
        return self.snapshot(key)

    def stats(self):
        with self._db() as db:
            caps = self._caps(db)
            by = {r["status"]: r["c"] for r in db.execute(
                "SELECT status,COUNT(*) c FROM gadj_goals GROUP BY status")}
            agg = db.execute("SELECT AVG(crisis) ac,AVG(rumination) ar,"
                             "COUNT(*) n FROM gadj_goals").fetchone()
            return dict(capacities={k: round(v, 4)
                                    for k, v in caps.items()},
                        goals=agg["n"], by_status=by,
                        mean_crisis=round(agg["ac"] or 0, 4),
                        mean_rumination=round(agg["ar"] or 0, 4),
                        void=by.get("released", 0))
