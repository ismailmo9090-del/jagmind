"""Self-control, temptation, procrastination (round 67).

Value-based choice under motivational conflict: one valuation
process whose feature weights shift with state and representation
(hot/cool as representation, not two agents). NO depletion
variable, no willpower tank -- prior exertion enters only as a
context feature whose effect is learned. Earliest intervention
wins: cool-moment choice-set edits (precommit friction/stake/
removal, defaults) and revocable cue->action implementation
intentions distinct from habits. Procrastination is emotion
regulation: deferral carries a positive learned relief term;
aversiveness is a numeric vector with per-component learned
weights. Delayed benefit scaled by future-self continuity input,
weight learned. Failure vs goal-conflict balancing classified
retrospectively from regret/re-endorsement/alt-goal gain, never
at choice time; epsilon-cost deviations accumulate. All weights
zero-start, learned from outcome prediction error. Functional
analogue only.
"""
import json, sqlite3, threading, time


class SelfControlMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sc_weights(
              k TEXT PRIMARY KEY, w REAL, n INT);
            CREATE TABLE IF NOT EXISTS sc_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, chosen TEXT,
              features TEXT, predicted REAL, outcome REAL, regret REAL,
              mood_before REAL, mood_after REAL, kind TEXT);
            CREATE TABLE IF NOT EXISTS sc_commit(
              target TEXT PRIMARY KEY, friction REAL, stake REAL,
              removed INT, created REAL);
            CREATE TABLE IF NOT EXISTS sc_links(
              cue TEXT, action TEXT, strength REAL, n INT,
              PRIMARY KEY(cue,action));
            CREATE TABLE IF NOT EXISTS sc_default(
              id INT PRIMARY KEY CHECK(id=1), target TEXT, bonus REAL);
            CREATE TABLE IF NOT EXISTS sc_deviations(
              goal TEXT PRIMARY KEY, total_cost REAL, count INT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db, k):
        r = db.execute("SELECT w FROM sc_weights WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0

    def _features(self, opt, ctx):
        f = {}
        for a, v in opt.get("cool", {}).items():
            f[f"cool:{a}"] = v
        for a, v in opt.get("hot", {}).items():
            f[f"hot:{a}"] = v
        for ck, cv in ctx.items():
            for a, v in opt.get("hot", {}).items():
                f[f"ctx:{ck}:hot:{a}"] = cv * v
            for a, v in opt.get("cool", {}).items():
                f[f"ctx:{ck}:cool:{a}"] = cv * v
        for g, v in opt.get("goal_support", {}).items():
            f[f"goal:{g}"] = v
        for c, v in opt.get("aversive", {}).items():
            f[f"av:{c}"] = -abs(v)
        f["relief"] = opt.get("immediate_relief", 0.0)
        delay = max(0.0, opt.get("delay", 0.0))
        f["future"] = (opt.get("future_benefit", 0.0)
                       * opt.get("continuity", 0.0) / (1.0 + delay))
        f["expectancy_value"] = (opt.get("expectancy", 0.0)
                                 * opt.get("task_value", 0.0)
                                 / (1.0 + delay))
        return f

    def value(self, opt, ctx=None, cue_match=None):
        ctx = ctx or {}
        with self._db() as db:
            f = self._features(opt, ctx)
            v = sum(self._w(db, k) * x for k, x in f.items())
            c = db.execute("SELECT * FROM sc_commit WHERE target=?",
                           (opt["id"],)).fetchone()
            if c:
                if c["removed"]:
                    return None
                v -= c["friction"] + c["stake"]
            d = db.execute("SELECT * FROM sc_default WHERE id=1").fetchone()
            if d and d["target"] == opt["id"]:
                v += d["bonus"]
            if cue_match:
                r = db.execute("SELECT strength FROM sc_links "
                               "WHERE cue=? AND action=?",
                               (cue_match, opt["id"])).fetchone()
                if r:
                    v += r["strength"]
            return v

    def evaluate(self, options, ctx=None, cue_match=None):
        scored = [(o["id"], self.value(o, ctx, cue_match)) for o in options]
        scored = [(i, v) for i, v in scored if v is not None]
        scored.sort(key=lambda t: -t[1])
        conflict = (1.0 / (1.0 + abs(scored[0][1] - scored[1][1]))
                    if len(scored) > 1 else 0.0)
        return {"ranking": scored, "conflict": conflict,
                "choice": scored[0][0] if scored else None}

    def evaluate_task(self, task, ctx=None, cue_match=None):
        start = {"id": task["id"] + ":start",
                 "cool": task.get("cool", {}), "hot": task.get("hot", {}),
                 "aversive": task.get("aversive", {}),
                 "goal_support": task.get("goal_support", {}),
                 "expectancy": task.get("expectancy", 0.0),
                 "task_value": task.get("task_value", 0.0),
                 "future_benefit": task.get("future_benefit", 0.0),
                 "continuity": task.get("continuity", 0.0),
                 "delay": task.get("delay", 0.0)}
        defer = {"id": task["id"] + ":defer",
                 "immediate_relief": task.get("relief_if_deferred", 0.0),
                 "future_benefit": -abs(
                     task.get("future_cost_if_deferred", 0.0)),
                 "continuity": task.get("continuity", 0.0),
                 "delay": task.get("delay", 0.0)}
        r = self.evaluate([start, defer], ctx, cue_match)
        r["aversive_profile"] = task.get("aversive", {})
        return r

    def precommit(self, target, friction=0.0, stake=0.0, remove=False):
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO sc_commit VALUES(?,?,?,?,?)",
                       (target, friction, stake, int(remove), time.time()))

    def release(self, target):
        with self.lock, self._db() as db:
            db.execute("DELETE FROM sc_commit WHERE target=?", (target,))

    def set_default(self, target, bonus):
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO sc_default VALUES(1,?,?)",
                       (target, bonus))

    def link(self, cue, action):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO sc_links VALUES(?,?,0,0)",
                       (cue, action))

    def unlink(self, cue, action):
        with self.lock, self._db() as db:
            db.execute("DELETE FROM sc_links WHERE cue=? AND action=?",
                       (cue, action))

    def observe(self, opt, outcome, ctx=None, regret=0.0, mood_before=0.0,
                mood_after=0.0, kind="choice", cue=None, goal=None,
                deviation_cost=0.0):
        with self.lock, self._db() as db:
            f = self._features(opt, ctx or {})
            predicted = sum(self._w(db, k) * x for k, x in f.items())
            error = outcome - predicted
            for k, x in f.items():
                if x == 0:
                    continue
                r = db.execute("SELECT w,n FROM sc_weights WHERE k=?",
                               (k,)).fetchone()
                w, n = (r["w"], r["n"]) if r else (0.0, 0)
                lr = 1.0 / (10.0 + n)
                db.execute("INSERT OR REPLACE INTO sc_weights VALUES(?,?,?)",
                           (k, w + lr * error * x, n + 1))
            if cue:
                r = db.execute("SELECT strength,n FROM sc_links "
                               "WHERE cue=? AND action=?",
                               (cue, opt["id"])).fetchone()
                if r:
                    s, n = r["strength"], r["n"]
                    db.execute("UPDATE sc_links SET strength=?,n=? "
                               "WHERE cue=? AND action=?",
                               (s + (outcome - s) / (10.0 + n), n + 1,
                                cue, opt["id"]))
            if goal and deviation_cost:
                db.execute("INSERT INTO sc_deviations VALUES(?,?,1) "
                           "ON CONFLICT(goal) DO UPDATE SET "
                           "total_cost=total_cost+?,count=count+1",
                           (goal, deviation_cost, deviation_cost))
            db.execute("INSERT INTO sc_episodes(ts,chosen,features,"
                       "predicted,outcome,regret,mood_before,mood_after,"
                       "kind) VALUES(?,?,?,?,?,?,?,?,?)",
                       (time.time(), opt["id"], json.dumps(f), predicted,
                        outcome, regret, mood_before, mood_after, kind))
            return {"predicted": predicted, "error": error,
                    "mood_repair": mood_after - mood_before}

    def classify(self, regret, reendorsement, alt_goal_gain,
                 original_goal_loss):
        failure = (regret * reendorsement
                   * max(0.0, original_goal_loss - alt_goal_gain))
        balancing = alt_goal_gain * (1.0 - regret)
        return {"failure_score": failure, "balancing_score": balancing,
                "is_failure": failure > balancing}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"episodes": q("SELECT COUNT(*) FROM sc_episodes"),
                    "weights_learned": q("SELECT COUNT(*) FROM sc_weights"),
                    "mean_regret": round(q(
                        "SELECT COALESCE(AVG(regret),0) FROM sc_episodes"), 3),
                    "mean_mood_repair": round(q(
                        "SELECT COALESCE(AVG(mood_after-mood_before),0) "
                        "FROM sc_episodes"), 3),
                    "deferrals": q("SELECT COUNT(*) FROM sc_episodes "
                                   "WHERE chosen LIKE '%:defer'"),
                    "commitments": q("SELECT COUNT(*) FROM sc_commit"),
                    "links": q("SELECT COUNT(*) FROM sc_links"),
                    "deviation_cost": round(q(
                        "SELECT COALESCE(SUM(total_cost),0) "
                        "FROM sc_deviations"), 3)}
