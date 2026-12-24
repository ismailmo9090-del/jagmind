"""Perception as precision-weighted inference (round 21).

Only prediction error propagates, weighted by precision
(reliability). Hallucination = over-precise priors vs weak senses;
guard is calibrated precision + provenance. Binding infers common
cause. Active sensing chooses what to look at by expected
information gain, not rotation.
"""
import math, sqlite3, threading, time

class Perception:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS sense_precision(
              source TEXT PRIMARY KEY, alpha REAL DEFAULT 2, beta REAL DEFAULT 2,
              err_ema REAL DEFAULT 0.5, n INTEGER DEFAULT 0)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def precision(self, source):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta FROM sense_precision WHERE source=?",
                           (source,)).fetchone()
        if not r:
            return 0.5
        return round(r[0] / (r[0] + r[1]), 3)

    def observe_source(self, source, surprise, corroborated=None):
        """Reliable sources gain precision; lone deviants lose it."""
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO sense_precision(source) VALUES(?)",
                       (source,))
            if corroborated is True:
                db.execute("UPDATE sense_precision SET alpha=alpha+1,n=n+1 WHERE source=?",
                           (source,))
            elif corroborated is False:
                db.execute("UPDATE sense_precision SET beta=beta+1,n=n+1 WHERE source=?",
                           (source,))
            db.execute("UPDATE sense_precision SET err_ema=err_ema*0.85+?*0.15 "
                       "WHERE source=?", (surprise, source))
        pi = self.precision(source)
        return {"source": source, "precision": pi,
                "learning_weight": round(pi * min(1.0, surprise + 0.2), 3),
                "precision_weighted_error": round(math.sqrt(pi) * surprise, 3)}

    def bind(self, items):
        """items: [{source, words:set, ts}] -> p(common cause)."""
        if len(items) < 2:
            return {"p_common": 0.0, "bound": False}
        a, b = items[0], items[1]
        shared = len(a["words"] & b["words"])
        rare_shared = shared / max(1, min(len(a["words"]), len(b["words"])))
        temporal = 1.0 if abs(a["ts"] - b["ts"]) < 60 else 0.0
        same_source = 1.0 if a["source"] == b["source"] else 0.0
        logit = -0.5 + 2.5 * rare_shared + temporal - 1.5 * same_source
        p = 1 / (1 + math.exp(-logit))
        return {"p_common": round(p, 3), "bound": p > 0.6,
                "note": "duplicates from same source discounted" if same_source else ""}

    def guard(self, provenance, pi_sense, pi_prior):
        if provenance == "imagination" or pi_sense == 0:
            return {"label": "expectation, not observation",
                    "may_teach": False}
        if pi_prior > 0.85 and pi_sense < 0.3:
            return {"label": "prior-dominated; seek disconfirmation",
                    "may_teach": False}
        return {"label": "observation", "may_teach": True}

    def active_sense_choice(self, candidates):
        """candidates: [{source, expected_gain, cost, relevance}]"""
        scored = []
        for c in candidates:
            pi = self.precision(c["source"])
            g = (c.get("expected_gain", 0.5) * pi * (0.4 + c.get("relevance", 0.5))
                 - c.get("cost", 0.1))
            scored.append({**c, "precision": pi, "score": round(g, 3)})
        return sorted(scored, key=lambda x: -x["score"])

    def stats(self):
        with self._db() as db:
            rows = db.execute("SELECT source FROM sense_precision").fetchall()
        return {"sources": {r[0]: self.precision(r[0]) for r in rows}}
