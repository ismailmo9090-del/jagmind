"""Hope + future thinking (round 38).

Hope is multiplicative: pathways (routes to a goal) x agency
(sustained effort after setbacks) -- either zero, hope ~zero
(Snyder). Optimism bias is asymmetric updating: good news moves
expectancy more than bad news, magnitude learned from own forecast
ledger (Sharot). Planning fallacy and affective forecasting errors
are corrected by the outside view: own resolved forecasts in the
same context (reference class). Vivid goal-relevant episodic future
simulation lowers discounting. Mental contrasting gates commitment
by calibrated expectancy; fantasy alone saps it. Defensive pessimism
is a mode chosen from lived payoff, stated != believed expectancy.
"""
import math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class HopeMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS goal_routes(
              goal TEXT, route TEXT, attempts INTEGER DEFAULT 0,
              successes INTEGER DEFAULT 0, PRIMARY KEY(goal,route));
            CREATE TABLE IF NOT EXISTS goal_attempts(
              id INTEGER PRIMARY KEY AUTOINCREMENT, goal TEXT,
              setback INTEGER, persisted INTEGER);
            CREATE TABLE IF NOT EXISTS forecasts(
              id INTEGER PRIMARY KEY AUTOINCREMENT, goal TEXT, ctx TEXT,
              horizon REAL, p_inside REAL, dur_inside REAL, aff_inside REAL,
              aff_dur_inside REAL, vivid REAL DEFAULT 0, mode TEXT,
              stated_p REAL, obstacle INTEGER DEFAULT 0,
              resolved INTEGER DEFAULT 0, outcome REAL, dur_actual REAL,
              aff_actual REAL, aff_dur_actual REAL, distress REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS hope_state(
              ctx TEXT PRIMARY KEY, a_good REAL DEFAULT 0.15,
              a_bad REAL DEFAULT 0.15, k_discount REAL DEFAULT 0.02,
              beta_vivid REAL DEFAULT 0.8, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def add_route(self, goal, route, attempts=0, successes=0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO goal_routes VALUES(?,?,?,?) ON CONFLICT"
                       "(goal,route) DO UPDATE SET attempts=attempts+?,"
                       "successes=successes+?",
                       (goal, route, attempts, successes, attempts, successes))
        return self.pathways(goal)

    def record_attempt(self, goal, setback, persisted):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO goal_attempts(goal,setback,persisted) "
                       "VALUES(?,?,?)", (goal, 1 if setback else 0,
                                         1 if persisted else 0))
        return self.agency(goal)

    def pathways(self, goal):
        """Effective routes: viability-weighted, shared first steps
        count fractionally (redundancy-aware)."""
        with self._db() as db:
            rows = db.execute("SELECT route,attempts,successes FROM "
                              "goal_routes WHERE goal=?", (goal,)).fetchall()
        seen, eff = {}, 0.0
        for route, att, suc in rows:
            viability = (suc + 1) / (att + 2)
            first = route.split(">")[0].split(",")[0]
            eff += viability / (1 + seen.get(first, 0))
            seen[first] = seen.get(first, 0) + 1
        return round(eff, 3)

    def agency(self, goal):
        with self._db() as db:
            r = db.execute("SELECT COALESCE(SUM(persisted),0),COUNT(*) FROM "
                           "goal_attempts WHERE goal=? AND setback=1",
                           (goal,)).fetchone()
        return round(r[0] / r[1], 3) if r[1] else 0.0

    def hope(self, goal):
        p, a = self.pathways(goal), self.agency(goal)
        return {"goal": goal, "pathways": p, "agency": a,
                "hope": round(a * (1 - math.exp(-p)), 3)}

    def _state(self, db, ctx):
        r = db.execute("SELECT * FROM hope_state WHERE ctx=?", (ctx,)).fetchone()
        if r is None:
            db.execute("INSERT INTO hope_state(ctx) VALUES(?)", (ctx,))
            r = db.execute("SELECT * FROM hope_state WHERE ctx=?",
                           (ctx,)).fetchone()
        return dict(r)

    def forecast(self, goal, ctx, horizon, p, dur, aff=0.5, aff_dur=1.0,
                 vivid=0.0, mode="confident", obstacle=False):
        cal = self.calibrate(ctx, horizon, p, dur, aff, aff_dur)
        stated = cal["p"] * 0.7 if mode == "brace" else cal["p"]
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO forecasts(goal,ctx,horizon,p_inside,dur_inside,"
                "aff_inside,aff_dur_inside,vivid,mode,stated_p,obstacle) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (goal, ctx, horizon, p, dur, aff, aff_dur, vivid, mode,
                 stated, 1 if obstacle else 0))
            fid = cur.lastrowid
        return {"id": fid, "calibrated": cal, "stated_p": round(stated, 3),
                "mode": mode}

    def reference_class(self, ctx):
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM forecasts WHERE resolved=1 AND ctx=?", (ctx,))]
        if not rows:
            return None
        def med(vals):
            vals = sorted(vals); return vals[len(vals) // 2]
        return {"n": len(rows),
                "dur_ratio": med([r["dur_actual"] / max(0.01, r["dur_inside"])
                                  for r in rows]),
                "aff_ratio": med([r["aff_actual"] / max(0.01, r["aff_inside"])
                                  for r in rows]),
                "aff_dur_ratio": med([r["aff_dur_actual"]
                                      / max(0.01, r["aff_dur_inside"])
                                      for r in rows]),
                "base_rate": sum(r["outcome"] for r in rows) / len(rows),
                "mean_p": sum(r["p_inside"] for r in rows) / len(rows)}

    def calibrate(self, ctx, horizon, p, dur, aff, aff_dur):
        """Inside view shrunk toward outside view by ledger size."""
        rc = self.reference_class(ctx)
        if not rc:
            return {"p": round(p, 3), "dur": dur, "aff": aff,
                    "aff_dur": aff_dur, "reference_n": 0}
        w = rc["n"] / (rc["n"] + 3.0)
        p_cal = (1 - w) * p + w * p * (rc["base_rate"]
                                       / max(0.01, rc["mean_p"]))
        return {"p": round(_clip(p_cal), 3),
                "dur": round(dur * ((1 - w) + w * rc["dur_ratio"]), 3),
                "aff": round(aff * ((1 - w) + w * rc["aff_ratio"]), 3),
                "aff_dur": round(aff_dur * ((1 - w)
                                            + w * rc["aff_dur_ratio"]), 3),
                "reference_n": rc["n"], "weight_outside": round(w, 3)}

    def resolve(self, fid, outcome, dur_actual, aff_actual, aff_dur_actual,
                distress=0.0):
        with self.lock, self._db() as db:
            f = db.execute("SELECT * FROM forecasts WHERE id=?",
                           (fid,)).fetchone()
            if not f:
                return {"ok": False}
            db.execute("UPDATE forecasts SET resolved=1,outcome=?,"
                       "dur_actual=?,aff_actual=?,aff_dur_actual=?,distress=? "
                       "WHERE id=?", (outcome, dur_actual, aff_actual,
                                      aff_dur_actual, distress, fid))
            self._state(db, f["ctx"])
            err = outcome - f["p_inside"]
            col = "a_good" if err > 0 else "a_bad"
            db.execute(f"UPDATE hope_state SET {col}=MIN(0.9,{col}+?),n=n+1 "
                       "WHERE ctx=?", (0.25 * abs(err), f["ctx"]))
            # disposition sign only; magnitude is lived
            db.execute("UPDATE hope_state SET a_bad=MIN(a_bad,a_good) "
                       "WHERE ctx=?", (f["ctx"],))
            s = dict(db.execute("SELECT * FROM hope_state WHERE ctx=?",
                                (f["ctx"],)).fetchone())
        return {"ok": True, "a_good": round(s["a_good"], 3),
                "a_bad": round(s["a_bad"], 3)}

    def update_expectancy(self, ctx, p, evidence_p):
        with self.lock, self._db() as db:
            s = self._state(db, ctx)
        a = s["a_good"] if evidence_p > p else s["a_bad"]
        return round(p + a * (evidence_p - p), 4)

    def discounted_value(self, ctx, value, horizon_days, vivid=0.0,
                         goal_relevant=True):
        with self.lock, self._db() as db:
            s = self._state(db, ctx)
        k_eff = s["k_discount"] * math.exp(
            -s["beta_vivid"] * vivid * (1.0 if goal_relevant else 0.5))
        return round(value / (1 + k_eff * horizon_days), 3)

    def contrast(self, goal, ctx, p_inside, obstacle=False, horizon=30):
        """Mental contrasting vs fantasy-only indulging."""
        h = self.hope(goal)["hope"]
        p_cal = self.calibrate(ctx, horizon, p_inside, 1, 1, 1)["p"]
        if not obstacle:
            with self._db() as db:
                r = db.execute("SELECT AVG(outcome) FROM forecasts WHERE "
                               "ctx=? AND obstacle=0 AND resolved=1",
                               (ctx,)).fetchone()
            fantasy_yield = r[0] if r and r[0] is not None else 0.7
            return {"commitment": round(h * p_cal * fantasy_yield, 3),
                    "mode": "fantasy_only"}
        return {"commitment": round(h * p_cal * 1.3, 3),
                "mode": "mental_contrasting", "p_calibrated": p_cal}

    def choose_mode(self, ctx):
        with self._db() as db:
            rows = db.execute("SELECT mode,AVG(outcome-distress) FROM "
                              "forecasts WHERE ctx=? AND resolved=1 "
                              "GROUP BY mode", (ctx,)).fetchall()
        return max(rows, key=lambda r: r[1])[0] if rows else "confident"

    def stats(self):
        with self._db() as db:
            total = db.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0]
            resolved = db.execute("SELECT COUNT(*) FROM forecasts WHERE "
                                  "resolved=1").fetchone()[0]
            goals = [r[0] for r in db.execute(
                "SELECT DISTINCT goal FROM goal_routes")]
        return {"forecasts": total, "resolved": resolved,
                "hope_by_goal": [self.hope(g) for g in goals[:5]]}
