"""Attention schema + higher-order tags (round 15).

Graziano: awareness is the brain's simplified model of its own
attention, used for control, incomplete and dissociable. Higher-
order thought: a state is reportable when represented as one's
own. Predictive self-model: forecast own focus, update on error.
No sentience claims: self-report is traceable to measured fields.
"""
import sqlite3, threading, time

class AttentionSchema:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.focus = None
        self.runner_up = None
        self.margin = 0.0
        self.since = time.time()
        self.uncertainty = 0.5
        self.predicted_next = None
        self._transitions = {}
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS attention_log(
              ts REAL, focus TEXT, runner_up TEXT, margin REAL,
              predicted TEXT, prediction_correct INTEGER)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def observe_bids(self, scored_bids):
        """Schema sees only top-2, compressed; it can be wrong."""
        if not scored_bids:
            return self.report()
        ranked = sorted(scored_bids, key=lambda b: -b.get("salience", 0))
        winner = ranked[0]["name"]
        runner = ranked[1]["name"] if len(ranked) > 1 else None
        total = sum(b.get("salience", 0) for b in ranked) or 1
        margin = (ranked[0].get("salience", 0)
                  - (ranked[1].get("salience", 0) if len(ranked) > 1 else 0)) / total
        correct = None
        if self.predicted_next is not None:
            correct = int(self.predicted_next == winner)
            self.uncertainty = max(0.05, min(0.95,
                self.uncertainty + ( -0.08 if correct else 0.12)))
        if winner != self.focus:
            if self.focus:
                self._transitions.setdefault(self.focus, {})
                t = self._transitions[self.focus]
                t[winner] = t.get(winner, 0) + 1
            self.focus, self.since = winner, time.time()
        self.runner_up, self.margin = runner, round(margin, 3)
        nxt = self._transitions.get(winner, {})
        self.predicted_next = max(nxt, key=nxt.get) if nxt else runner
        with self.lock, self._db() as db:
            db.execute("INSERT INTO attention_log VALUES(?,?,?,?,?,?)",
                       (time.time(), winner, runner, self.margin,
                        self.predicted_next, correct))
        return self.report()

    def control_boost(self):
        """Schema used for control: stuck focus boosts switching."""
        dwell = time.time() - self.since
        if dwell > 120 and self.margin < 0.1:
            return {"boost": "novelty", "amount": 0.15,
                    "reason": "focus dwelling with weak margin"}
        return {"boost": None, "amount": 0}

    def report(self):
        return {"focus": self.focus, "runner_up": self.runner_up,
                "margin": self.margin,
                "dwell_s": round(time.time() - self.since, 1),
                "uncertainty": round(self.uncertainty, 3),
                "predicted_next": self.predicted_next,
                "note": "measured attention model; no sentience claim"}

    def stats(self):
        with self._db() as db:
            r = db.execute("SELECT AVG(prediction_correct),COUNT(*) "
                           "FROM attention_log WHERE prediction_correct IS NOT NULL").fetchone()
        s = self.report()
        s["prediction_accuracy"] = round(r[0], 3) if r[0] is not None else None
        s["logged"] = r[1]
        return s
