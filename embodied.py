"""Embodied cognition, gesture, affordances (round 94).

Action-scaled demand/capability ratios, critical boundary and
optimum learned, tool incorporation alpha with aftereffect,
schema vs report estimates, gesture load/mismatch learned,
posture bias sign learned, affordance competition margin.
Numeric telemetry only; no felt-body claims. Dormant without data.
"""
import json, math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


class EmbodiedMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS emb_params(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS emb_schema(
              effector TEXT, tool TEXT, morph TEXT, report TEXT,
              alpha REAL DEFAULT 0, residual REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(effector,tool));
            CREATE TABLE IF NOT EXISTS emb_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              effector TEXT, outcome REAL, cost REAL, pred REAL,
              load REAL);
            """)
            for k in ("w_bias", "w_logr", "cost_a", "cost_b", "cost_c",
                      "gesture_load", "mismatch_gain", "posture_bias"):
                db.execute("INSERT OR IGNORE INTO emb_params(k) VALUES(?)",
                           (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, k):
        return db.execute("SELECT v FROM emb_params WHERE k=?",
                          (k,)).fetchone()["v"]

    def _learn(self, db, k, delta):
        n = db.execute("SELECT n FROM emb_params WHERE k=?",
                       (k,)).fetchone()["n"]
        v = self._p(db, k) + delta / (1.0 + n / 20.0)
        db.execute("UPDATE emb_params SET v=?,n=n+1 WHERE k=?",
                   (max(-5.0, min(5.0, v)), k))

    def _schema(self, db, effector, tool, body):
        db.execute("INSERT OR IGNORE INTO emb_schema(effector,tool,"
                   "morph,report) VALUES(?,?,?,?)",
                   (str(effector), str(tool), json.dumps(body),
                    json.dumps(body)))
        return db.execute("SELECT * FROM emb_schema WHERE effector=? "
                          "AND tool=?",
                          (str(effector), str(tool))).fetchone()

    def affordance(self, effector, tool, body, demand, tool_len=0.0,
                   posture=0.0):
        with self._db() as db:
            s = self._schema(db, effector, tool, body)
            cap = body[0] + s["alpha"] * tool_len + s["residual"]
            r = demand / max(cap, 1e-9)
            logr = math.log(max(r, 1e-9))
            p = _sig(self._p(db, "w_bias") + self._p(db, "w_logr") * logr)
            cost = (self._p(db, "cost_a") * logr * logr
                    + self._p(db, "cost_b") * logr + self._p(db, "cost_c"))
            return dict(p_success=p, ratio=r, cost_hat=cost,
                        effective_reach=cap, alpha=s["alpha"],
                        eval_bias=self._p(db, "posture_bias") * posture,
                        felt_body=False)

    def observe(self, effector, tool, body, demand, outcome, cost,
                tool_len=0.0, action_norm=1.0, gesture=0.0, mismatch=0.0,
                posture=0.0, load=None, eval_delta=None, learn_gain=None,
                report=None, coupling=1.0):
        pred = self.affordance(effector, tool, body, demand, tool_len,
                               posture)
        with self.lock, self._db() as db:
            s = self._schema(db, effector, tool, body)
            logr = math.log(max(pred["ratio"], 1e-9))
            err = outcome - pred["p_success"]
            self._learn(db, "w_bias", err)
            self._learn(db, "w_logr", err * logr)
            cerr = cost - pred["cost_hat"]
            self._learn(db, "cost_a", cerr * logr * logr * 0.5)
            self._learn(db, "cost_b", cerr * logr * 0.5)
            self._learn(db, "cost_c", cerr * 0.5)
            # schema recalibration gated by active exploration
            gate = action_norm / (action_norm + 0.1)
            morph = json.loads(s["morph"])
            eta = gate / (1.0 + s["n"] / 10.0)
            morph = [morph[i] + eta * (body[i] - morph[i])
                     for i in range(len(body))]
            rep = json.loads(s["report"])
            if report is not None:
                rep = [rep[i] + 0.3 * (report[i] - rep[i])
                       for i in range(len(body))]
            alpha, residual = s["alpha"], s["residual"]
            if tool_len > 0:
                cap = body[0] + alpha * tool_len
                grad = (err * self._p(db, "w_logr")
                        * (-tool_len / max(cap, 1e-9)) * coupling)
                alpha = min(1.0, max(0.0, alpha + 0.5 * grad))
                residual = alpha * tool_len * 0.5
            else:
                residual *= 0.7 if outcome < 0.5 else 0.95
            db.execute("UPDATE emb_schema SET morph=?,report=?,alpha=?,"
                       "residual=?,n=n+1 WHERE effector=? AND tool=?",
                       (json.dumps(morph), json.dumps(rep), alpha,
                        residual, str(effector), str(tool)))
            if load is not None:
                self._learn(db, "gesture_load",
                            (load - (1.0 + self._p(db, "gesture_load")
                                     * gesture)) * gesture)
            if learn_gain is not None:
                self._learn(db, "mismatch_gain",
                            (learn_gain - self._p(db, "mismatch_gain")
                             * mismatch) * mismatch)
            if eval_delta is not None:
                self._learn(db, "posture_bias",
                            (eval_delta - self._p(db, "posture_bias")
                             * posture) * posture)
            db.execute("INSERT INTO emb_episodes(ts,effector,outcome,"
                       "cost,pred,load) VALUES(?,?,?,?,?,?)",
                       (time.time(), str(effector), outcome, cost,
                        pred["p_success"], load))
            return dict(pred=pred, error=err, alpha=alpha,
                        residual=residual,
                        schema_gap=math.sqrt(sum(
                            (morph[i] - rep[i]) ** 2
                            for i in range(len(body)))))

    def load_hat(self, gesture):
        with self._db() as db:
            return 1.0 + self._p(db, "gesture_load") * gesture

    def compete(self, candidates):
        scored = []
        for c in candidates:
            a = self.affordance(c["effector"], c.get("tool", "none"),
                                c["body"], c["demand"],
                                c.get("tool_len", 0.0),
                                c.get("posture", 0.0))
            logit = math.log(max(a["p_success"], 1e-9)
                             / max(1 - a["p_success"], 1e-9))
            score = (logit + c.get("value", 0.0) - a["cost_hat"]
                     + a["eval_bias"])
            scored.append((c.get("id"), score, a))
        scored.sort(key=lambda x: -x[1])
        margin = (scored[0][1] - scored[1][1]
                  if len(scored) > 1 else scored[0][1])
        return dict(winner=scored[0][0], margin=margin, scored=scored)

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM emb_episodes"
                           ).fetchone()[0]
            params = {r["k"]: round(r["v"], 3) for r in db.execute(
                "SELECT k,v FROM emb_params")}
            alpha = db.execute("SELECT COALESCE(MAX(alpha),0) "
                               "FROM emb_schema").fetchone()[0]
            return dict(episodes=n, params=params,
                        max_alpha=round(alpha, 3), felt_body=False)
