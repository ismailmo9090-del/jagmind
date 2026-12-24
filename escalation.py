"""Escalation of commitment and sunk cost (round 82).

Forward value computed (sunk absent); bias pull learned weights
zero-start from lived continue/abandon episodes, regret-shrunk.
Features sunk/justify/complete/ambiguity/endow/spread/oppcost/
fresh/exitrule/promote separable. Completion goal substitution,
ambiguity shield, tunnel-vision alt salience decay, endowment
without failure, choice-supportive spreading vs immutable record,
pre-committed exit threshold, fresh reviewer zeroes justify.
Functional analogue only.
"""
import math, sqlite3, threading, time


class EscalationMind:
    FEATURES = ("sunk", "justify", "complete", "ambiguity", "endow",
                "spread", "oppcost", "fresh", "exitrule", "promote")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS esc_courses(
              key TEXT PRIMARY KEY, sunk REAL DEFAULT 0,
              invested_n INT DEFAULT 0, responsibility REAL,
              publicity REAL, completion REAL DEFAULT 0,
              ambiguity REAL DEFAULT 0, negativity REAL DEFAULT 0,
              ownership REAL DEFAULT 0, owned_since REAL,
              future_value REAL, future_cost REAL, alt_value REAL,
              exit_threshold REAL, alt_salience REAL DEFAULT 1,
              status TEXT DEFAULT 'open', opened REAL);
            CREATE TABLE IF NOT EXISTS esc_choices(
              id INTEGER PRIMARY KEY AUTOINCREMENT, chosen TEXT,
              rejected TEXT, chosen_val REAL, rejected_val REAL,
              responsibility REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS esc_params(
              name TEXT PRIMARY KEY, weight REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS esc_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, course TEXT,
              forward REAL, pull REAL, continued INT, realized REAL,
              ts REAL);
            """)
            for f in self.FEATURES:
                db.execute("INSERT OR IGNORE INTO esc_params VALUES(?,0,0)",
                           (f,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _course(self, db, key):
        return db.execute("SELECT * FROM esc_courses WHERE key=?",
                          (str(key),)).fetchone()

    def _w(self, db, name):
        return db.execute("SELECT weight FROM esc_params WHERE name=?",
                          (name,)).fetchone()["weight"]

    def open_course(self, key, future_value, future_cost, alt_value,
                    responsibility=0.0, publicity=0.0, ownership=0.0,
                    exit_threshold=None, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO esc_courses(key,sunk,"
                       "invested_n,responsibility,publicity,completion,"
                       "ambiguity,negativity,ownership,owned_since,"
                       "future_value,future_cost,alt_value,exit_threshold,"
                       "alt_salience,status,opened) VALUES"
                       "(?,0,0,?,?,0,0,0,?,?,?,?,?,?,1,'open',?)",
                       (str(key), responsibility, publicity, ownership,
                        now, future_value, future_cost, alt_value,
                        exit_threshold, now))

    def invest(self, key, amount, feedback, clarity, completion=None):
        with self.lock, self._db() as db:
            db.execute("UPDATE esc_courses SET sunk=sunk+?,"
                       "invested_n=invested_n+1,negativity=?,ambiguity=?,"
                       "completion=COALESCE(?,completion),"
                       "alt_salience=alt_salience/(1+?) WHERE key=?",
                       (amount, max(0.0, -feedback), 1 - clarity,
                        completion, amount, str(key)))

    def revise(self, key, future_value=None, future_cost=None,
               alt_value=None):
        with self.lock, self._db() as db:
            c = self._course(db, key)
            db.execute("UPDATE esc_courses SET future_value=?,"
                       "future_cost=?,alt_value=? WHERE key=?",
                       (future_value if future_value is not None
                        else c["future_value"],
                        future_cost if future_cost is not None
                        else c["future_cost"],
                        alt_value if alt_value is not None
                        else c["alt_value"], str(key)))

    def record_choice(self, chosen, rejected, chosen_val, rejected_val,
                      responsibility=1.0, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO esc_choices(chosen,rejected,"
                       "chosen_val,rejected_val,responsibility,ts) "
                       "VALUES(?,?,?,?,?,?)",
                       (str(chosen), str(rejected), chosen_val,
                        rejected_val, responsibility,
                        time.time() if ts is None else ts))

    def _recalled_gap(self, db, chosen, now=None):
        r = db.execute("SELECT * FROM esc_choices WHERE chosen=? "
                       "ORDER BY ts DESC", (str(chosen),)).fetchone()
        if not r:
            return None
        true_gap = r["chosen_val"] - r["rejected_val"]
        closeness = 1 / (1 + abs(true_gap))
        now = time.time() if now is None else now
        age = math.log1p(max(0.0, now - r["ts"]))
        spread = self._w(db, "spread") * closeness * r["responsibility"] * age
        return dict(true_gap=true_gap, recalled_gap=true_gap + spread,
                    spread=spread)

    def recalled_gap(self, chosen, now=None):
        with self._db() as db:
            return self._recalled_gap(db, chosen, now)

    @staticmethod
    def _forward(c):
        return c["future_value"] - c["future_cost"] - c["alt_value"]

    def _features(self, db, c, oppcost_salience, fresh_reviewer,
                  promotion, now):
        sunk_n = c["sunk"] / (1 + c["sunk"])
        tenure = math.log1p(max(0.0, now - (c["owned_since"] or now)))
        exit_hit = 1.0 if (c["exit_threshold"] is not None
                           and self._forward(c)
                           < c["exit_threshold"]) else 0.0
        return dict(
            sunk=sunk_n,
            justify=c["responsibility"] * c["publicity"]
            * c["negativity"] * (0.0 if fresh_reviewer else 1.0),
            complete=c["completion"] ** 2,
            ambiguity=c["ambiguity"] * c["negativity"],
            endow=c["ownership"] * tenure / (1 + tenure),
            spread=0.0,
            oppcost=oppcost_salience * c["alt_salience"],
            fresh=1.0 if fresh_reviewer else 0.0,
            exitrule=exit_hit, promote=promotion)

    def pressure(self, key, oppcost_salience=0.0, fresh_reviewer=False,
                 promotion=0.0, anticipated_regret=0.0, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            c = self._course(db, key)
            x = self._features(db, c, oppcost_salience, fresh_reviewer,
                               promotion, now)
            r = db.execute("SELECT * FROM esc_choices WHERE chosen=? "
                           "ORDER BY ts DESC", (str(key),)).fetchone()
            if r:
                closeness = 1 / (1 + abs(r["chosen_val"]
                                         - r["rejected_val"]))
                age = math.log1p(max(0.0, now - r["ts"]))
                x["spread"] = closeness * r["responsibility"] * age
            pull = sum(self._w(db, f) * x[f] for f in self.FEATURES)
            forward = self._forward(c)
            return dict(forward=forward, bias_pull=pull,
                        pressure=forward + pull - anticipated_regret,
                        escalating=forward < 0 < forward + pull,
                        features=x)

    def resolve(self, key, continued, realized, oppcost_salience=0.0,
                fresh_reviewer=False, promotion=0.0, now=None):
        now = time.time() if now is None else now
        p = self.pressure(key, oppcost_salience, fresh_reviewer,
                          promotion, now=now)
        with self.lock, self._db() as db:
            x = p["features"]
            z = p["forward"] + p["bias_pull"]
            prob = 1 / (1 + math.exp(-max(-30, min(30, z))))
            n = db.execute("SELECT COUNT(*) FROM esc_episodes"
                           ).fetchone()[0]
            lr = 1.0 / (1 + n)
            for f in self.FEATURES:
                grad = (continued - prob) * x[f]
                if continued and realized < 0 and x[f] > 0:
                    grad -= 0.9 * abs(realized) * x[f] / (1 + abs(realized))
                db.execute("UPDATE esc_params SET weight=weight+?,n=n+1 "
                           "WHERE name=?", (lr * grad, f))
            db.execute("INSERT INTO esc_episodes(course,forward,pull,"
                       "continued,realized,ts) VALUES(?,?,?,?,?,?)",
                       (str(key), p["forward"], p["bias_pull"],
                        int(continued), realized, now))
            if not continued:
                db.execute("UPDATE esc_courses SET status='abandoned' "
                           "WHERE key=?", (str(key),))
            return p

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(courses=q("SELECT COUNT(*) FROM esc_courses"),
                        open=q("SELECT COUNT(*) FROM esc_courses "
                               "WHERE status='open'"),
                        abandoned=q("SELECT COUNT(*) FROM esc_courses "
                                    "WHERE status='abandoned'"),
                        episodes=q("SELECT COUNT(*) FROM esc_episodes"),
                        escalation_episodes=q(
                            "SELECT COUNT(*) FROM esc_episodes WHERE "
                            "continued=1 AND forward<0 AND pull>-forward"),
                        weights={r["name"]: round(r["weight"], 4)
                                 for r in db.execute(
                                     "SELECT name,weight FROM esc_params")})
