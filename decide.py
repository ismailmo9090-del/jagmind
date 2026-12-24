"""Decision under uncertainty (round 20).

Prospect theory: outcomes coded vs reference, losses loom larger
-- but lambda is measured from this mind's lived affect costs,
never copied. Somatic marker = fast learned affect prior whose
reliability is itself learned. Directed + random exploration.
Regret potentiates learning. Satisficing: stop at aspiration.
"""
import math, random, sqlite3, threading, time

class Decider:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.rng = random.Random()
        self.aspiration = 0.5
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS action_outcomes(
              action TEXT PRIMARY KEY, n INTEGER DEFAULT 0,
              mean REAL DEFAULT 0, var REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS affect_costs(
              kind TEXT PRIMARY KEY, total REAL DEFAULT 0, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def record_outcome(self, action, outcome, affect_delta=0.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM action_outcomes WHERE action=?",
                           (action,)).fetchone()
            if r is None:
                db.execute("INSERT INTO action_outcomes VALUES(?,1,?,0.5)",
                           (action, outcome))
            else:
                n = r["n"] + 1
                mean = r["mean"] + (outcome - r["mean"]) / n
                var = r["var"] * 0.9 + (outcome - mean) ** 2 * 0.1
                db.execute("UPDATE action_outcomes SET n=?,mean=?,var=? WHERE action=?",
                           (n, mean, var, action))
            kind = "gain" if outcome >= 0 else "loss"
            db.execute("INSERT INTO affect_costs VALUES(?,?,1) ON CONFLICT(kind) "
                       "DO UPDATE SET total=total+?, n=n+1",
                       (kind, abs(affect_delta), abs(affect_delta)))
        # aspiration adapts: easy success raises, failure lowers
        self.aspiration = max(0.1, min(0.95,
            self.aspiration + (0.03 if outcome > self.aspiration else -0.02)))

    def loss_aversion(self):
        """Lambda measured: affect cost per loss vs per gain, shrunk to 1."""
        with self._db() as db:
            rows = {r["kind"]: r for r in db.execute("SELECT * FROM affect_costs")}
        if "gain" not in rows or "loss" not in rows:
            return 1.0
        g = rows["gain"]["total"] / max(1, rows["gain"]["n"])
        l = rows["loss"]["total"] / max(1, rows["loss"]["n"])
        if g <= 0:
            return 1.0
        raw = l / g
        n = min(rows["gain"]["n"], rows["loss"]["n"])
        return round(1 + (raw - 1) * n / (n + 5), 3)  # shrink toward 1

    def value(self, outcome, reference=0.0):
        d = outcome - reference
        lam = self.loss_aversion()
        return (d ** 0.88) if d >= 0 else -lam * ((-d) ** 0.88)

    def choose(self, actions, reference=0.0, stakes=0.5):
        """Directed exploration bonus + satisficing gate."""
        scored = []
        with self._db() as db:
            stats = {r["action"]: dict(r) for r in
                     db.execute("SELECT * FROM action_outcomes")}
        for a in actions:
            s = stats.get(a, {"n": 0, "mean": 0.0, "var": 1.0})
            sigma = math.sqrt(s["var"]) / math.sqrt(s["n"] + 1)
            bonus = (1 - stakes) * 0.6 * sigma  # directed exploration
            score = self.value(s["mean"], reference) + bonus
            scored.append({"action": a, "score": round(score, 3),
                           "mean": round(s["mean"], 3), "uncertainty": round(sigma, 3),
                           "n": s["n"]})
            if score >= self.aspiration and s["n"] >= 3:
                return {"chosen": a, "satisficed": True, "scored": scored,
                        "aspiration": round(self.aspiration, 3),
                        "lambda_measured": self.loss_aversion()}
        best = max(scored, key=lambda x: x["score"])
        return {"chosen": best["action"], "satisficed": False,
                "scored": scored, "aspiration": round(self.aspiration, 3),
                "lambda_measured": self.loss_aversion()}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM action_outcomes").fetchone()[0]
        return {"actions_known": n, "lambda_measured": self.loss_aversion(),
                "aspiration": round(self.aspiration, 3)}
