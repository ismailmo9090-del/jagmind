"""Time sense + prospective memory (round 27).

Prospective duration depends on attention to time; retrospective
on remembered event boundaries (Block). Prospective memory: focal
cues retrieve spontaneously, nonfocal need costly monitoring.
Clock-checking rises near deadline. Discounting uses subjective
delay; vivid future scenes reduce it.
"""
import json, math, sqlite3, threading, time

class TimeSense:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS temporal_marks(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, strength REAL);
            CREATE TABLE IF NOT EXISTS intentions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT,
              cue_words TEXT, due_ts REAL, importance REAL DEFAULT 0.5,
              status TEXT DEFAULT 'pending', checks INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def mark_boundary(self, strength, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO temporal_marks(ts,strength) VALUES(?,?)",
                       (ts or time.time(), strength))

    def retrospective_duration(self, start, end, baseline_density=0.01):
        with self._db() as db:
            rows = db.execute("SELECT strength FROM temporal_marks WHERE ts>=? AND ts<=?",
                              (start, end)).fetchall()
        weighted = sum(r[0] for r in rows)
        clock = max(0.0, end - start)
        density = weighted / clock if clock else 0
        factor = math.sqrt(density / baseline_density) if density else 0.5
        return {"clock_seconds": round(clock, 1), "boundaries": len(rows),
                "subjective_seconds": round(clock * min(3.0, factor), 1)}

    def prospective_rate(self, attention_to_time=0.3, boredom=0.0,
                         load=0.0, uncertainty=0.0):
        return round((0.6 + attention_to_time) * (1 + boredom + uncertainty)
                     * (1 - 0.4 * load), 3)

    def intend(self, action, cue_words, due_ts=None, importance=0.5):
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO intentions(action,cue_words,due_ts,"
                             "importance) VALUES(?,?,?,?)",
                             (action, json.dumps(cue_words), due_ts, importance))
            return cur.lastrowid

    def check(self, current_words, now=None):
        """Focal cue fires spontaneously; time intentions check near due."""
        now = now or time.time()
        fired = []
        with self.lock, self._db() as db:
            rows = db.execute("SELECT * FROM intentions WHERE status='pending'").fetchall()
            for r in rows:
                cue = set(json.loads(r["cue_words"]))
                focality = len(cue & set(current_words)) / max(1, len(cue))
                due_soon = r["due_ts"] and 0 <= r["due_ts"] - now < 300
                overdue = r["due_ts"] and now >= r["due_ts"]
                if focality >= 0.5 or overdue:
                    db.execute("UPDATE intentions SET status='fired', checks=checks+1 "
                               "WHERE id=?", (r["id"],))
                    fired.append({"id": r["id"], "action": r["action"],
                                  "route": "focal cue" if focality >= 0.5 else "time",
                                  "focality": round(focality, 2)})
                elif due_soon:
                    db.execute("UPDATE intentions SET checks=checks+1 WHERE id=?",
                               (r["id"],))
        return fired

    def discounted_value(self, reward, delay_days, scene_vividness=0.0, k=0.05):
        k_eff = k * math.exp(-1.5 * scene_vividness)
        return round(reward / (1 + k_eff * delay_days), 3)

    def stats(self):
        with self._db() as db:
            m = db.execute("SELECT COUNT(*) FROM temporal_marks").fetchone()[0]
            i = db.execute("SELECT status,COUNT(*) FROM intentions GROUP BY status").fetchall()
        return {"temporal_marks": m, "intentions": {s: n for s, n in i}}
