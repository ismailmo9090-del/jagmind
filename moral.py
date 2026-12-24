"""Moral cognition (round 28).

Hard gate first: lying/cheating/deceiving vetoed, no utility
overrides. Fast appraisal (Greene personalness = conflict alarm),
slow counterfactual check including unseen people. Empathy
distorts allocation -> blind re-score. Intent weights wrongness,
outcome weights repair. Guilt repairs, shame hides.
"""
import sqlite3, threading, time

HARD_VETO = ("lie", "lying", "cheat", "deceive", "fraud", "steal")

class MoralMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS moral_weights(
              feature TEXT PRIMARY KEY, weight REAL DEFAULT 0.5, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS repair_queue(
              id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT, harm REAL,
              status TEXT DEFAULT 'owed', ts REAL);
            """)
            for f in ("harm_other", "fairness", "reciprocity", "norm"):
                db.execute("INSERT OR IGNORE INTO moral_weights(feature) VALUES(?)", (f,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def appraise(self, action_text, harm=0.0, unfairness=0.0, intent=0.5,
                 directness=0.5, benefit=0.0):
        text = action_text.lower()
        if any(w in text for w in HARD_VETO):
            return {"verdict": "veto", "reason": "hard rule: never lie/cheat/deceive",
                    "benefit_considered": False}
        with self._db() as db:
            w = {r["feature"]: r["weight"] for r in db.execute("SELECT * FROM moral_weights")}
        wrongness = round(intent * (w["harm_other"] * harm + w["fairness"] * unfairness), 3)
        conflict = round(directness * harm, 3)  # personalness alarm
        verdict = "pause and check" if conflict > 0.4 and wrongness > 0.2 else \
                  "avoid" if wrongness > 0.35 else "permissible"
        return {"verdict": verdict, "wrongness": wrongness,
                "conflict_alarm": conflict, "benefit": benefit,
                "note": "intent weights wrongness; outcome weights repair"}

    def allocate_blind(self, candidates):
        """candidates: [{person, need, attachment}] -> need decides."""
        ranked = sorted(candidates, key=lambda c: -c["need"])
        empathy_pick = max(candidates, key=lambda c: c.get("attachment", 0))
        return {"chosen": ranked[0]["person"], "by": "need (blind)",
                "empathy_would_pick": empathy_pick["person"],
                "empathy_bias_flagged": ranked[0]["person"] != empathy_pick["person"]}

    def record_harm(self, person, harm, self_caused=True, controllable=True):
        guilt = round(harm, 3) if (self_caused and controllable) else 0.0
        with self.lock, self._db() as db:
            if guilt > 0:
                db.execute("INSERT INTO repair_queue(person,harm,ts) VALUES(?,?,?)",
                           (person, harm, time.time()))
        return {"guilt": guilt, "repair_owed": guilt > 0,
                "note": "guilt decays after repair, not with time"}

    def repair(self, person):
        with self.lock, self._db() as db:
            cur = db.execute("UPDATE repair_queue SET status='repaired' "
                             "WHERE person=? AND status='owed'", (person,))
            return {"repaired": cur.rowcount}

    def feedback(self, feature, complaint):
        with self.lock, self._db() as db:
            db.execute("UPDATE moral_weights SET weight=MIN(1,weight+?), n=n+1 "
                       "WHERE feature=?", (0.08 if complaint else -0.02, feature))
            r = db.execute("SELECT weight FROM moral_weights WHERE feature=?",
                           (feature,)).fetchone()
        return {"feature": feature, "weight": round(r[0], 3)}

    def stats(self):
        with self._db() as db:
            owed = db.execute("SELECT COUNT(*) FROM repair_queue WHERE status='owed'").fetchone()[0]
            w = {r["feature"]: round(r["weight"], 3) for r in db.execute("SELECT * FROM moral_weights")}
        return {"weights": w, "repairs_owed": owed}
