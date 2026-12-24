"""Aesthetics (round 29).

Beauty is learned appraisal: processing fluency (Reber), mere
exposure with satiation, novelty optimum inverted-U, pleasure from
prediction-error resolution (Van de Cruys), peak shift, awe =
vastness + accommodation (Keltner). Separate channels: pleasure,
interest, awe. Optimum learned from revealed preference.
"""
import math, sqlite3, threading, time

class Aesthetics:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS taste(
              id INTEGER PRIMARY KEY CHECK(id=1), mu_novelty REAL DEFAULT 0.5,
              mu_complexity REAL DEFAULT 0.5, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS exposures(
              concept TEXT PRIMARY KEY, count INTEGER DEFAULT 0);
            INSERT OR IGNORE INTO taste(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def expose(self, concept):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO exposures VALUES(?,1) ON CONFLICT(concept) "
                       "DO UPDATE SET count=count+1", (concept,))
            n = db.execute("SELECT count FROM exposures WHERE concept=?",
                           (concept,)).fetchone()[0]
        # mere exposure inverted U: rises, peaks ~8, satiates
        liking = round(math.sin(min(1.0, n / 16.0) * math.pi), 3)
        return {"concept": concept, "exposures": n, "exposure_liking": liking}

    def appraise(self, fluency, novelty, complexity, resolution=0.0,
                 vastness=0.0, reserve=0.8):
        with self._db() as db:
            t = db.execute("SELECT mu_novelty,mu_complexity FROM taste WHERE id=1").fetchone()
        dist = math.sqrt((novelty - t[0]) ** 2 + (complexity - t[1]) ** 2)
        kernel = math.exp(-dist * dist / 0.18)
        pleasure = round(0.7 * fluency + 0.3 * kernel, 3)
        interest = round(novelty * (0.3 + 0.7 * resolution) * kernel + 0.2 * resolution, 3)
        awe = round(vastness * resolution, 3) if reserve > 0.35 else 0.0
        dread = round(vastness * resolution, 3) if reserve <= 0.35 else 0.0
        return {"pleasure": pleasure, "interest": round(min(1, interest), 3),
                "awe": awe, "dread": dread, "learned_optimum": [round(t[0], 2), round(t[1], 2)]}

    def learn_preference(self, novelty, complexity, reward):
        """Optimum moves toward what the mind actually dwells on."""
        with self.lock, self._db() as db:
            t = db.execute("SELECT mu_novelty,mu_complexity,n FROM taste WHERE id=1").fetchone()
            lr = 0.1 * reward
            db.execute("UPDATE taste SET mu_novelty=mu_novelty+?, "
                       "mu_complexity=mu_complexity+?, n=n+1 WHERE id=1",
                       (lr * (novelty - t[0]), lr * (complexity - t[1])))
            t2 = db.execute("SELECT mu_novelty,mu_complexity FROM taste WHERE id=1").fetchone()
        return {"optimum_now": [round(t2[0], 3), round(t2[1], 3)]}

    def stats(self):
        with self._db() as db:
            t = db.execute("SELECT * FROM taste WHERE id=1").fetchone()
        return {"learned_optimum_novelty": round(t["mu_novelty"], 3),
                "learned_optimum_complexity": round(t["mu_complexity"], 3),
                "preference_samples": t["n"]}
