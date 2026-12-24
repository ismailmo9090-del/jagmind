"""Regret + counterfactual appraisal (round 51).

Regret != disappointment: regret needs a forgone alternative and
personal agency; disappointment is expectation gap attributed to
the world (Zeelenberg). Undoing is selective: exceptional events,
closeness of near-miss, controllable antecedents (Medvec). Action
vs inaction decay and forgone romanticisation drift are LEARNED
from revisit logs, never hard-coded crossover. Anticipated regret
steers choice both ways, inaction regret included. Regulation
routes compete on learned pain reduction; without opportunity or
new information, revisits are rumination.
"""
import json, math, sqlite3, threading, time

def _phi(z):
    return math.exp(-z * z / 2) / math.sqrt(2 * math.pi)

def _Phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))

class RegretMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS regret_decisions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ctx TEXT,
              chosen TEXT, acted INTEGER, agency REAL, expectation REAL,
              forgone_est REAL, features TEXT, forgone_features TEXT,
              controllable TEXT, reversible INTEGER, anticipated REAL,
              actual REAL, forgone_actual REAL, revealed_ts REAL,
              initial_pain REAL, revisits INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS regret_revisits(
              id INTEGER PRIMARY KEY AUTOINCREMENT, decision_id INTEGER,
              ts REAL, pain REAL, route TEXT, new_info INTEGER);
            CREATE TABLE IF NOT EXISTS regret_intentions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ctx TEXT, feature TEXT,
              target REAL, decision_id INTEGER, used INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS regret_route_stats(
              route TEXT PRIMARY KEY, n INTEGER DEFAULT 0,
              reduction REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def log_choice(self, ctx, chosen, acted, agency, expectation,
                   forgone_est, features, forgone_features, controllable,
                   reversible=False, anticipated=0.0, ts=None):
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO regret_decisions(ts,ctx,chosen,acted,agency,"
                "expectation,forgone_est,features,forgone_features,"
                "controllable,reversible,anticipated) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts or time.time(), ctx, chosen, int(acted), agency,
                 expectation, forgone_est, json.dumps(features),
                 json.dumps(forgone_features),
                 json.dumps(list(controllable)), int(reversible),
                 anticipated))
            return cur.lastrowid

    def record_outcome(self, did, actual, forgone_actual=None, ts=None):
        with self.lock, self._db() as db:
            db.execute("UPDATE regret_decisions SET actual=?,forgone_actual=?,"
                       "revealed_ts=? WHERE id=?",
                       (actual, forgone_actual,
                        (ts or time.time()) if forgone_actual is not None
                        else None, did))
        pain = self.appraise(did, now=ts)["regret"]
        with self.lock, self._db() as db:
            db.execute("UPDATE regret_decisions SET initial_pain=? WHERE id=?",
                       (pain, did))
        return pain

    def _row(self, did):
        with self._db() as db:
            r = db.execute("SELECT * FROM regret_decisions WHERE id=?",
                           (did,)).fetchone()
        return dict(r) if r else None

    def _exceptionality(self, ctx, chosen):
        with self._db() as db:
            rows = db.execute("SELECT chosen,COUNT(*) c FROM regret_decisions "
                              "WHERE ctx=? GROUP BY chosen", (ctx,)).fetchall()
        n = sum(r["c"] for r in rows); k = max(1, len(rows))
        freq = ((next((r["c"] for r in rows if r["chosen"] == chosen), 0) + 1)
                / (n + k))
        return 1 - freq

    def _feature_ranges(self):
        with self._db() as db:
            rows = db.execute("SELECT features FROM regret_decisions").fetchall()
        vals = {}
        for r in rows:
            for f, v in json.loads(r["features"] or "{}").items():
                vals.setdefault(f, []).append(float(v))
        return {f: max(v) - min(v) for f, v in vals.items()}

    def _closeness(self, row):
        a = json.loads(row["features"]); b = json.loads(row["forgone_features"])
        rng = self._feature_ranges()
        dists = [abs(a[f] - b[f]) / rng[f] for f in a
                 if f in b and rng.get(f, 0) > 0]
        return 1 / (1 + sum(dists) / len(dists)) if dists else 1.0

    def _drift(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM regret_decisions WHERE "
                              "forgone_actual IS NOT NULL").fetchall()
        num = den = 0.0
        for r in rows:
            x = math.log1p(max(0.0, r["revealed_ts"] - r["ts"]) / 86400)
            num += x * (r["forgone_actual"] - r["forgone_est"]); den += x * x
        return num / den if den else 0.0

    def _decay(self, acted):
        with self._db() as db:
            rows = db.execute(
                "SELECT d.ts,d.initial_pain,v.ts vt,v.pain FROM "
                "regret_revisits v JOIN regret_decisions d "
                "ON d.id=v.decision_id WHERE d.acted=? "
                "AND d.forgone_actual IS NOT NULL AND d.initial_pain>0",
                (acted,)).fetchall()
        num = den = 0.0
        for r in rows:
            age = max(0.0, (r["vt"] - r["ts"]) / 86400)
            if r["pain"] > 0:
                num += age * -math.log(r["pain"] / r["initial_pain"])
                den += age * age
        return num / den if den else 0.0

    def _feedback_rate(self, ctx):
        with self._db() as db:
            n, rev = db.execute(
                "SELECT COUNT(*),SUM(forgone_actual IS NOT NULL) FROM "
                "regret_decisions WHERE ctx=? AND actual IS NOT NULL",
                (ctx,)).fetchone()
        return ((rev or 0) + 1) / ((n or 0) + 2)

    def _calibration(self):
        with self._db() as db:
            rows = db.execute("SELECT anticipated,initial_pain FROM "
                              "regret_decisions WHERE anticipated>0 "
                              "AND initial_pain IS NOT NULL").fetchall()
        den = sum(r["anticipated"] ** 2 for r in rows)
        return (sum(r["anticipated"] * r["initial_pain"] for r in rows) / den
                if den else 1.0)

    def appraise(self, did, now=None):
        row = self._row(did)
        if not row or row["actual"] is None:
            return {"ok": False}
        now = now or time.time()
        age_d = max(0.0, (now - row["ts"]) / 86400)
        forgone = row["forgone_actual"]
        if forgone is None:
            forgone = row["forgone_est"] + self._drift() * math.log1p(age_d)
        gap_cf = forgone - row["actual"]
        gap_exp = row["expectation"] - row["actual"]
        exc = self._exceptionality(row["ctx"], row["chosen"])
        close = self._closeness(row)
        decay = math.exp(-self._decay(row["acted"]) * age_d)
        regret = max(0.0, gap_cf) * row["agency"] * exc * close * decay
        return {"ok": True, "regret": round(regret, 4),
                "disappointment": round(max(0.0, gap_exp)
                                        * (1 - row["agency"]), 4),
                "relief": round(max(0.0, -gap_cf) * row["agency"] * close, 4),
                "elation": round(max(0.0, -gap_exp)
                                 * (1 - row["agency"]), 4),
                "exceptionality": round(exc, 3),
                "closeness": round(close, 3),
                "forgone_now": round(forgone, 3),
                "age_days": round(age_d, 2),
                "undo": self.undo_candidates(row)}

    def undo_candidates(self, row):
        a = json.loads(row["features"]); b = json.loads(row["forgone_features"])
        rng, out = self._feature_ranges(), []
        for f in json.loads(row["controllable"]):
            if f in a and f in b and a[f] != b[f]:
                ease = 1 / (1 + abs(a[f] - b[f]) / rng[f]) \
                    if rng.get(f, 0) > 0 else 0.5
                out.append({"feature": f, "from": a[f], "to": b[f],
                            "ease": round(ease, 3)})
        return sorted(out, key=lambda u: -u["ease"])

    def anticipated(self, ctx, options, agency):
        fb, cal, out = self._feedback_rate(ctx), self._calibration(), {}
        for o in options:
            forgone = max((x["mean"] for x in options if x["id"] != o["id"]),
                          default=o["mean"])
            sd = math.sqrt(max(o["var"], 1e-9))
            d = (forgone - o["mean"]) / sd
            exp_gap = (forgone - o["mean"]) * _Phi(d) + sd * _phi(d)
            out[o["id"]] = round(exp_gap * agency * fb * cal, 4)
        return out

    def regulate(self, did):
        row, app = self._row(did), self.appraise(did)
        routes = ["reappraise_downward", "lower_goal", "dream_revisit"]
        if row["reversible"]:
            routes.append("reverse")
        if app["undo"]:
            routes.append("repair_next")
        with self._db() as db:
            stats = {r["route"]: dict(r) for r in
                     db.execute("SELECT * FROM regret_route_stats")}
        total = sum(s["n"] for s in stats.values()) + 1
        def score(r):
            s = stats.get(r, {"n": 0, "reduction": 0.0})
            mean = s["reduction"] / s["n"] if s["n"] else 0.0
            return mean + math.sqrt(math.log(total + 1) / (s["n"] + 1))
        route = max(routes, key=score)
        intention = None
        if route == "repair_next":
            u = app["undo"][0]
            with self.lock, self._db() as db:
                db.execute("INSERT INTO regret_intentions(ctx,feature,target,"
                           "decision_id) VALUES(?,?,?,?)",
                           (row["ctx"], u["feature"], u["to"], did))
            intention = u
        return {"route": route, "pain": app["regret"],
                "intention": intention, "effort_boost": app["regret"]}

    def revisit(self, did, pain, route=None, new_info=False, ts=None):
        row = self._row(did)
        with self.lock, self._db() as db:
            db.execute("INSERT INTO regret_revisits(decision_id,ts,pain,route,"
                       "new_info) VALUES(?,?,?,?,?)",
                       (did, ts or time.time(), pain, route, int(new_info)))
            db.execute("UPDATE regret_decisions SET revisits=revisits+1 "
                       "WHERE id=?", (did,))
            if route and row["initial_pain"]:
                db.execute("INSERT INTO regret_route_stats VALUES(?,1,?) "
                           "ON CONFLICT(route) DO UPDATE SET n=n+1,"
                           "reduction=reduction+excluded.reduction",
                           (route, row["initial_pain"] - pain))
            n, fresh, ints = db.execute(
                "SELECT (SELECT COUNT(*) FROM regret_revisits "
                "WHERE decision_id=?),"
                "(SELECT COALESCE(SUM(new_info),0) FROM regret_revisits "
                "WHERE decision_id=?),"
                "(SELECT COUNT(*) FROM regret_intentions "
                "WHERE decision_id=?)", (did, did, did)).fetchone()
        return {"rumination": round(pain * max(0, n - fresh) / (1 + ints), 4)}

    def opportunity(self, ctx):
        with self._db() as db:
            rows = db.execute("SELECT * FROM regret_intentions WHERE ctx=? "
                              "AND used=0", (ctx,)).fetchall()
        return [dict(r) for r in rows]

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM regret_decisions").fetchone()[0]
            ints = db.execute("SELECT COUNT(*) FROM regret_intentions").fetchone()[0]
        return {"decisions_logged": n, "intentions": ints,
                "drift": round(self._drift(), 3)}
