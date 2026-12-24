"""Bias self-measurement (round 12).

Dual process as default-intervention (Evans & Stanovich): fast
habit produces a default, slow workspace may override on conflict.
Biases (availability, anchoring, confirmation, base-rate neglect,
overconfidence) are not taught as names; the mind logs its own
decisions with provenance features, scores them against lived
outcomes, and learns its own residual distortions. Debiasing that
works is structural (consider-the-opposite, natural frequencies,
personalised feedback), not awareness (Morewedge; Gigerenzer).
"""
import math, sqlite3, threading, time

FEATURES = ("recency", "vividness", "anchor", "habit_strength",
            "affect", "one_sided_evidence", "base_rate_gap")

def _logit(p):
    p = min(0.99, max(0.01, p)); return math.log(p / (1 - p))
def _sigmoid(x):
    return 1 / (1 + math.exp(-x))

class BiasMonitor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS decisions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, cue TEXT,
              s1_conf REAL, features TEXT, outcome REAL, scored INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS bias_profile(
              feature TEXT PRIMARY KEY, coef REAL DEFAULT 0, n INTEGER DEFAULT 0);
            """)
            for f in FEATURES:
                db.execute("INSERT OR IGNORE INTO bias_profile(feature) VALUES(?)", (f,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def log_decision(self, cue, confidence, features):
        import json
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO decisions(ts,cue,s1_conf,features) "
                             "VALUES(?,?,?,?)", (time.time(), cue[:200],
                             confidence, json.dumps(features)))
            return cur.lastrowid

    def score(self, decision_id, outcome):
        """Outcome 0/1 (or graded). Learn residual distortion."""
        import json
        with self.lock, self._db() as db:
            r = db.execute("SELECT s1_conf,features FROM decisions WHERE id=?",
                           (decision_id,)).fetchone()
            if not r:
                return None
            feats = json.loads(r["features"])
            err = _logit(max(0.02, min(0.98, outcome))) - _logit(r["s1_conf"])
            for f in FEATURES:
                z = float(feats.get(f, 0.0))
                db.execute("UPDATE bias_profile SET coef=MAX(-2,MIN(2,coef*0.995+?)), n=n+1 "
                           "WHERE feature=?", (0.03 * err * z, f))
            db.execute("UPDATE decisions SET outcome=?,scored=1 WHERE id=?",
                       (outcome, decision_id))
        return {"error_logit": round(err, 3)}

    def correct(self, confidence, features):
        """Shrink fast confidence by learned distortion for this context."""
        with self._db() as db:
            coefs = {r["feature"]: r["coef"] for r in
                     db.execute("SELECT * FROM bias_profile")}
        adj = sum(coefs.get(f, 0) * float(features.get(f, 0)) for f in FEATURES)
        corrected = _sigmoid(_logit(confidence) + adj)
        risk = min(1.0, abs(adj))
        return {"raw_confidence": confidence,
                "corrected_confidence": round(corrected, 3),
                "bias_risk": round(risk, 3),
                "needs_slow_check": risk > 0.35}

    def profile(self):
        with self._db() as db:
            rows = db.execute("SELECT feature,coef,n FROM bias_profile").fetchall()
            scored = db.execute("SELECT COUNT(*) FROM decisions WHERE scored=1").fetchone()[0]
            brier = db.execute("SELECT AVG((s1_conf-outcome)*(s1_conf-outcome)) "
                               "FROM decisions WHERE scored=1").fetchone()[0]
        return {"decisions_scored": scored,
                "brier_raw": round(brier, 4) if brier is not None else None,
                "coefficients": {r["feature"]: round(r["coef"], 3) for r in rows}}
