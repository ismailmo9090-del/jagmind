"""Executive control (round 40).

Control is allocated by expected value (Shenhav EVC): where payoff
minus effort/opportunity cost is maximal. Conflict is coactivation
of incompatible bids (Botvinick), forecast from learned sequential
structure -- Gratton adaptation must earn its way in. Proactive
maintenance scales with forecast conflict (goal neglect emerges
after easy stretches); reactive control answers residual conflict.
No willpower tank: ego depletion failed replication; apparent
depletion is opportunity cost, and raising stakes rebounds control
immediately. Post-error state splits orienting (surprise, any sign)
from adaptive caution (costly negative surprise only). Switching
has residual cost preparation cannot remove, plus backward
inhibition of the abandoned task (ABA worse than CBA).
"""
import math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class ExecutiveControl:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS exec_task(
              task TEXT PRIMARY KEY, n INTEGER DEFAULT 0,
              sum_c REAL DEFAULT 0, sum_pay REAL DEFAULT 0,
              sumsq_pay REAL DEFAULT 0, sum_lat REAL DEFAULT 0,
              sxx_pre REAL DEFAULT 0, sxy_pre REAL DEFAULT 0,
              sxx_post REAL DEFAULT 0, sxy_post REAL DEFAULT 0,
              sxx_cost REAL DEFAULT 0, sxy_cost REAL DEFAULT 0,
              inhibition REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS exec_state(
              id INTEGER PRIMARY KEY CHECK(id=1), prev_task TEXT,
              prev_conflict REAL DEFAULT 0, orient REAL DEFAULT 0,
              caution REAL DEFAULT 0, seq_sxx REAL DEFAULT 0,
              seq_sxy REAL DEFAULT 0, n_events INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS exec_switch(
              a TEXT, b TEXT, n INTEGER DEFAULT 0, sum_resid REAL DEFAULT 0,
              sum_prep_term REAL DEFAULT 0, PRIMARY KEY(a,b));
            INSERT OR IGNORE INTO exec_state(id) VALUES(1);
            INSERT OR IGNORE INTO exec_task(task) VALUES('*');
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def conflict(bids):
        """bids: [{activation, alignment(-1..1), habit}]"""
        total = sum(max(0.0, b["activation"]) for b in bids) or 1.0
        p = [max(0.0, b["activation"]) / total for b in bids]
        c = 0.0
        for i in range(len(bids)):
            for j in range(i + 1, len(bids)):
                c += 2 * p[i] * p[j] * max(
                    0.0, -bids[i]["alignment"] * bids[j]["alignment"])
        h = sum(p[i] * bids[i].get("habit", 0.0)
                * max(0.0, -bids[i]["alignment"]) for i in range(len(bids)))
        return round(_clip(1 - (1 - _clip(c)) * (1 - _clip(h))), 4)

    def _task(self, db, task):
        r = db.execute("SELECT * FROM exec_task WHERE task=?",
                       (task,)).fetchone()
        if r is None:
            db.execute("INSERT INTO exec_task(task) VALUES(?)", (task,))
            r = db.execute("SELECT * FROM exec_task WHERE task=?",
                           (task,)).fetchone()
        return dict(r)

    def _beta(self, db, task, kind):
        t, g = self._task(db, task), self._task(db, "*")
        def slope(row):
            sxx, sxy = row[f"sxx_{kind}"], row[f"sxy_{kind}"]
            return sxy / sxx if sxx > 1e-9 else 0.0
        w = t["n"] / (t["n"] + math.sqrt(max(1, g["n"]))) if t["n"] else 0.0
        return w * slope(t) + (1 - w) * slope(g)

    def forecast_conflict(self, task):
        with self.lock, self._db() as db:
            t, g = self._task(db, task), self._task(db, "*")
            s = dict(db.execute("SELECT * FROM exec_state WHERE id=1").fetchone())
        mean_t = t["sum_c"] / t["n"] if t["n"] else None
        mean_g = g["sum_c"] / g["n"] if g["n"] else 0.3
        mean = mean_t if mean_t is not None else mean_g
        seq = s["seq_sxy"] / s["seq_sxx"] if s["seq_sxx"] > 1e-9 else 0.0
        return round(_clip(mean + seq * (s["prev_conflict"] - mean)), 4)

    def allocate(self, task, bids, stakes=1.0, opportunity=0.1):
        c = self.conflict(bids)
        q = self.forecast_conflict(task)
        with self.lock, self._db() as db:
            b_pre = max(0.0, self._beta(db, task, "pre"))
            b_post = max(0.0, self._beta(db, task, "post"))
            k = max(0.05, self._beta(db, task, "cost"))
            s = dict(db.execute("SELECT * FROM exec_state WHERE id=1").fetchone())
            t = self._task(db, task)
        denom = 2 * (k + opportunity)
        # cold start: small exploratory control so slopes can be learned
        u_pre = _clip(stakes * (b_pre if b_pre > 0 else 0.2) * q / denom)
        u_post = _clip(stakes * (b_post if b_post > 0 else 0.2)
                       * max(0.0, c - q) / denom)
        adjusted = []
        for b in bids:
            adj = b["activation"] * math.exp(
                (u_pre + u_post) * b["alignment"]
                - u_post * b.get("habit", 0.0) * max(0.0, -b["alignment"]))
            adjusted.append(round(adj, 4))
        sd_margin = 0.1
        theta = (s["orient"] + s["caution"]) * sd_margin
        return {"conflict": c, "forecast": q, "u_pre": round(u_pre, 4),
                "u_post": round(u_post, 4), "adjusted": adjusted,
                "wm_refresh": round(u_pre, 4), "threshold": round(theta, 4),
                "beta_pre": round(b_pre, 3), "beta_post": round(b_post, 3),
                "cost_k": round(k, 3)}

    def observe(self, task, conflict, u_pre, u_post, payoff, cost=0.1,
                latency=1.0, stakes=1.0, prep=0.0):
        with self.lock, self._db() as db:
            s = dict(db.execute("SELECT * FROM exec_state WHERE id=1").fetchone())
            for name in (task, "*"):
                t = self._task(db, name)
                prior_mean = t["sum_pay"] / t["n"] if t["n"] else payoff
                y = payoff - prior_mean
                x_pre, x_post = u_pre * conflict, u_post * conflict
                u = u_pre + u_post
                db.execute(
                    "UPDATE exec_task SET n=n+1,sum_c=sum_c+?,sum_pay=sum_pay+?,"
                    "sumsq_pay=sumsq_pay+?,sum_lat=sum_lat+?,"
                    "sxx_pre=sxx_pre+?,sxy_pre=sxy_pre+?,sxx_post=sxx_post+?,"
                    "sxy_post=sxy_post+?,sxx_cost=sxx_cost+?,sxy_cost=sxy_cost+? "
                    "WHERE task=?",
                    (conflict, payoff, payoff * payoff, latency,
                     x_pre * x_pre, x_pre * y, x_post * x_post, x_post * y,
                     u * u, u * u * cost, name))
            # sequential structure: does conflict predict next conflict?
            if s["n_events"] > 0:
                dc = s["prev_conflict"]
                db.execute("UPDATE exec_state SET seq_sxx=seq_sxx+?,"
                           "seq_sxy=seq_sxy+? WHERE id=1",
                           ((dc - 0.3) ** 2, (dc - 0.3) * (conflict - 0.3)))
            # error monitoring: orienting any sign, caution costly-negative
            t = self._task(db, task)
            mean = t["sum_pay"] / t["n"] if t["n"] else payoff
            var = max(0.01, t["sumsq_pay"] / max(1, t["n"]) - mean * mean)
            surprise = payoff - mean
            z = abs(surprise) / math.sqrt(var)
            orient = z / (1 + z)
            caution = s["caution"] * 0.7
            if surprise < 0:
                caution = _clip(caution + orient * stakes * 0.5)
            # switching: inhibition trace on abandoned task
            prev = s["prev_task"]
            if prev and prev != task:
                db.execute("UPDATE exec_task SET inhibition=inhibition+? "
                           "WHERE task=?", ((u_pre + u_post) * 0.5, prev))
                resid = latency - (t["sum_lat"] / t["n"] if t["n"] else latency)
                db.execute("INSERT INTO exec_switch VALUES(?,?,1,?,?) "
                           "ON CONFLICT(a,b) DO UPDATE SET n=n+1,"
                           "sum_resid=sum_resid+?,sum_prep_term=sum_prep_term+?",
                           (prev, task, resid, 1.0 / (1 + prep),
                            resid, 1.0 / (1 + prep)))
            db.execute("UPDATE exec_state SET prev_task=?,prev_conflict=?,"
                       "orient=?,caution=?,n_events=n_events+1 WHERE id=1",
                       (task, conflict, orient, caution))
        return {"orient": round(orient, 3), "caution": round(caution, 3),
                "surprise": round(surprise, 3)}

    def switch_latency(self, a, b, prep=0.0):
        """Residual cost preparation cannot remove + backward inhibition."""
        with self.lock, self._db() as db:
            tb = self._task(db, b)
            base = tb["sum_lat"] / tb["n"] if tb["n"] else 1.0
            sw = db.execute("SELECT * FROM exec_switch WHERE a=? AND b=?",
                            (a, b)).fetchone()
            resid = sw["sum_resid"] / sw["n"] if sw and sw["n"] else 0.25
        return round(base + max(0.05, resid) / (1 + prep * 0.3)
                     + tb["inhibition"] * 0.3, 4)

    def choose(self, options):
        """Demand avoidance emerges: argmax net EVC per option."""
        scored = []
        for o in options:
            alloc = self.allocate(o["task"], o["bids"],
                                  stakes=o.get("stakes", 1.0),
                                  opportunity=o.get("opportunity", 0.1))
            u = alloc["u_pre"] + alloc["u_post"]
            net = (o.get("stakes", 1.0) * max(alloc["beta_pre"], 0.2)
                   * alloc["forecast"] * u
                   - (alloc["cost_k"] + o.get("opportunity", 0.1)) * u * u)
            scored.append({"task": o["task"], "net_evc": round(net, 4),
                           "u": round(u, 4)})
        return max(scored, key=lambda x: x["net_evc"]) if scored else None

    def stats(self):
        with self._db() as db:
            s = dict(db.execute("SELECT * FROM exec_state WHERE id=1").fetchone())
            tasks = db.execute("SELECT COUNT(*) FROM exec_task").fetchone()[0]
        return {"events": s["n_events"], "tasks": tasks - 1,
                "orient": round(s["orient"], 3),
                "caution": round(s["caution"], 3),
                "prev_task": s["prev_task"]}
