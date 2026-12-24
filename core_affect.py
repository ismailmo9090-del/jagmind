"""Core affect + body budget (round 6).

Feelings are not keyword labels. A lived body vector (reserve,
strain, recovery debt) is measured from real system signals;
interoceptive prediction forecasts each activity's cost; valence
tracks error-reduction rate vs expectation plus budget change;
arousal is mobilization capped by reserve. Affect then steers
cognition: arousal narrows the workspace, valence widens or
focuses association. Discrete emotion words, if any, are readouts
of learned (valence, arousal) clusters, never causes.
"""
import math, sqlite3, threading, time

class CoreAffect:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS body(
              id INTEGER PRIMARY KEY CHECK(id=1), reserve REAL DEFAULT 0.8,
              strain REAL DEFAULT 0.1, debt REAL DEFAULT 0.0,
              valence REAL DEFAULT 0.0, arousal REAL DEFAULT 0.3,
              mood REAL DEFAULT 0.0, load REAL DEFAULT 0.0,
              err_ema REAL DEFAULT 0.5, rate_ema REAL DEFAULT 0.0,
              last_err REAL DEFAULT 0.5, ts REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS activity_cost(
              activity TEXT PRIMARY KEY, cost REAL DEFAULT 0.02, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS concept_value(
              concept TEXT PRIMARY KEY, value REAL DEFAULT 0, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS affect_history(
              ts REAL, valence REAL, arousal REAL, reserve REAL, note TEXT);
            INSERT OR IGNORE INTO body(id,ts) VALUES(1,0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def state(self):
        with self._db() as db:
            r = dict(db.execute("SELECT * FROM body WHERE id=1").fetchone())
        return {k: (round(v, 3) if isinstance(v, float) else v)
                for k, v in r.items() if k != "id"}

    def predict_cost(self, activity):
        with self._db() as db:
            r = db.execute("SELECT cost FROM activity_cost WHERE activity=?",
                           (activity,)).fetchone()
        return r[0] if r else 0.02

    def viable(self, activity):
        """Allostasis: forecast before spending, downshift early."""
        s = self.state()
        return s["reserve"] - self.predict_cost(activity) > 0.12

    def tick(self, activity, error, seconds=0.0, concepts=(), note=""):
        """One lived beat. error = current prediction error (surprise)."""
        with self.lock, self._db() as db:
            b = dict(db.execute("SELECT * FROM body WHERE id=1").fetchone())
            predicted = self.predict_cost(activity)
            actual = min(0.25, 0.01 + seconds * 0.02 + error * 0.03)
            ipe = actual - predicted  # interoceptive prediction error
            db.execute("INSERT INTO activity_cost(activity,cost,n) VALUES(?,?,1) "
                       "ON CONFLICT(activity) DO UPDATE SET "
                       "cost=cost*0.8+?*0.2, n=n+1", (activity, actual, actual))
            reserve = max(0.0, min(1.0, b["reserve"] - actual
                                   + (0.02 if activity in ("rest", "dream") else 0)))
            strain = max(0.0, min(1.0, b["strain"] * 0.92 + error * 0.10
                                  + max(0, ipe) * 0.5))
            debt = max(0.0, min(1.0, b["debt"] + actual * (0.5 + strain)
                                - (0.3 if activity == "dream" else 0)))
            # error dynamics: valence from rate of error reduction
            rate = b["last_err"] - error
            rate_ema = b["rate_ema"] * 0.8 + rate * 0.2
            d_reserve = reserve - b["reserve"]
            valence = math.tanh(2.2 * (rate - rate_ema) + 3.0 * d_reserve
                                - 0.9 * strain + 0.25)
            demand = 0.25 + error * 0.6 + abs(ipe) * 2
            arousal = max(0.0, min(1.0, demand * (0.25 + 0.75 * reserve)))
            mood = b["mood"] * 0.97 + valence * 0.03
            load = b["load"] * 0.995 + max(0, strain - 0.5) * 0.01
            db.execute("UPDATE body SET reserve=?,strain=?,debt=?,valence=?,"
                       "arousal=?,mood=?,load=?,rate_ema=?,last_err=?,ts=? "
                       "WHERE id=1", (reserve, strain, debt, valence, arousal,
                                      mood, load, rate_ema, error, time.time()))
            db.execute("INSERT INTO affect_history VALUES(?,?,?,?,?)",
                       (time.time(), valence, arousal, reserve, note or activity))
            # credit assignment: concepts active while valence moved
            dv = valence - b["valence"]
            for c in list(concepts)[:6]:
                db.execute("INSERT INTO concept_value(concept,value,n) "
                           "VALUES(?,?,1) ON CONFLICT(concept) DO UPDATE SET "
                           "value=value*0.9+?, n=n+1", (str(c)[:60], dv, dv))
        return self.state()

    def rest(self, amount=0.65):
        with self.lock, self._db() as db:
            db.execute("UPDATE body SET reserve=MIN(1,reserve+?), "
                       "debt=MAX(0,debt-?), strain=strain*0.6 WHERE id=1",
                       (amount, amount))
        return self.tick("dream", error=0.05, note="consolidation rest")

    def steering(self):
        """How affect bends cognition right now."""
        s = self.state()
        return {
            "valence": s["valence"], "arousal": s["arousal"],
            "reserve": s["reserve"],
            # high arousal narrows: peripheral bids suppressed
            "breadth": round(max(0.25, 1.15 - s["arousal"] * 0.8), 3),
            # positive valence widens association, negative focuses
            "association_spread": round(0.7 + max(0, s["valence"]) * 0.8
                                        - max(0, -s["valence"]) * 0.3, 3),
            "needs_rest": s["reserve"] < 0.18 or s["debt"] > 0.75,
            "learning_rate": round(0.4 + s["arousal"] * 0.9, 3),
        }

    def valued_concepts(self, k=8):
        with self._db() as db:
            rows = db.execute("SELECT concept,value,n FROM concept_value "
                              "ORDER BY ABS(value) DESC LIMIT ?", (k,)).fetchall()
        return [{"concept": c, "value": round(v, 3), "times": n}
                for c, v, n in rows]

    def stats(self):
        s = self.state(); s.update(self.steering())
        s["valued_concepts"] = self.valued_concepts()
        return s
