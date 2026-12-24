"""Expertise (round 26).

Deliberate practice: weakness-targeted, just beyond ability, rapid
feedback (Ericsson) -- quality not hours. Experts recognise larger
configurations (Chase & Simon chunking), compile declarative into
procedural (Anderson), decide recognition-primed (Klein) when the
environment is valid and feedback was rapid (Kahneman & Klein).
"""
import sqlite3, threading, time

class Expertise:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS practice(
              region TEXT PRIMARY KEY, alpha REAL DEFAULT 2, beta REAL DEFAULT 2,
              difficulty REAL DEFAULT 0.5, attempts INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS patterns(
              cue TEXT PRIMARY KEY, action TEXT, successes INTEGER DEFAULT 0,
              failures INTEGER DEFAULT 0, expectancy TEXT DEFAULT '');
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def predicted_success(self, region):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta,difficulty FROM practice WHERE region=?",
                           (region,)).fetchone()
        if not r:
            return 0.5
        skill = r[0] / (r[0] + r[1])
        return round(max(0.05, min(0.95, 0.9 - (r[2] - skill))), 3)

    def practice_task(self, region):
        """Choose difficulty for ~70% predicted success: the edge."""
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO practice(region) VALUES(?)", (region,))
            r = db.execute("SELECT alpha,beta FROM practice WHERE region=?",
                           (region,)).fetchone()
            skill = r[0] / (r[0] + r[1])
            difficulty = max(0.1, min(0.95, skill + 0.2))
            db.execute("UPDATE practice SET difficulty=? WHERE region=?",
                       (difficulty, region))
        return {"region": region, "difficulty": round(difficulty, 3),
                "predicted_success": self.predicted_success(region),
                "note": "edge of competence, rapid feedback required"}

    def record_attempt(self, region, success):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO practice(region) VALUES(?)", (region,))
            db.execute("UPDATE practice SET alpha=alpha+?, beta=beta+?, "
                       "attempts=attempts+1 WHERE region=?",
                       (1 if success else 0, 0 if success else 1, region))
        return {"region": region, "predicted_success": self.predicted_success(region)}

    def learn_pattern(self, cue, action, success, expectancy=""):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO patterns VALUES(?,?,?,?,?) "
                       "ON CONFLICT(cue) DO UPDATE SET action=excluded.action, "
                       "successes=successes+?, failures=failures+?, "
                       "expectancy=excluded.expectancy",
                       (cue, action, 1 if success else 0, 0 if success else 1,
                        expectancy, 1 if success else 0, 0 if success else 1))

    def recognition_primed(self, cue, expectancy_violated=False):
        """First workable action from recognition; violation -> diagnose."""
        with self._db() as db:
            r = db.execute("SELECT * FROM patterns WHERE cue=?", (cue,)).fetchone()
        if not r:
            return {"mode": "diagnose", "reason": "no recognised pattern"}
        total = r["successes"] + r["failures"]
        validity = r["successes"] / total if total else 0
        if expectancy_violated:
            return {"mode": "diagnose", "reason": "expectancy violated; recognition may be wrong",
                    "pattern_action": r["action"]}
        if total >= 5 and validity >= 0.7:
            return {"mode": "act", "action": r["action"],
                    "validity": round(validity, 3), "samples": total,
                    "expectancy": r["expectancy"]}
        return {"mode": "simulate_first", "action": r["action"],
                "validity": round(validity, 3), "samples": total,
                "reason": "not enough valid feedback to trust intuition"}

    def stats(self):
        with self._db() as db:
            rows = db.execute("SELECT region,attempts FROM practice").fetchall()
            p = db.execute("SELECT COUNT(*) FROM patterns").fetchone()[0]
        return {"practice_regions": {r[0]: r[1] for r in rows}, "patterns": p}
