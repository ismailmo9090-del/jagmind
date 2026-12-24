"""Goals + motivation (round 19).

Self-determination: autonomy/competence/relatedness, satisfaction
and frustration measured separately (frustration is not low
satisfaction). Goal shielding inhibits rivals (Shah et al.).
Implementation intentions delegate initiation to cues (Gollwitzer).
Effort accelerates near completion (goal gradient). Adaptive
abandonment: disengage + reengage (Wrosch). No preset goals:
content is born from lived events, commitment is learned.
"""
import json, sqlite3, threading, time

NEEDS = ("autonomy", "competence", "relatedness")

class GoalSystem:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS goals(
              id INTEGER PRIMARY KEY AUTOINCREMENT, parent_id INTEGER,
              words TEXT, origin TEXT, status TEXT DEFAULT 'active',
              commitment REAL DEFAULT 0.3, progress REAL DEFAULT 0,
              cost REAL DEFAULT 0, attempts INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS need_state(
              need TEXT PRIMARY KEY, satisfaction REAL DEFAULT 0,
              frustration REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS if_then(
              goal_id INTEGER, cue TEXT, action TEXT, strength REAL DEFAULT 0.5,
              hits INTEGER DEFAULT 0, PRIMARY KEY(goal_id,cue));
            """)
            for n in NEEDS:
                db.execute("INSERT OR IGNORE INTO need_state(need) VALUES(?)", (n,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def need_event(self, need, satisfied=0.0, frustrated=0.0):
        with self.lock, self._db() as db:
            db.execute("UPDATE need_state SET satisfaction=satisfaction*0.95+?, "
                       "frustration=frustration*0.95+? WHERE need=?",
                       (satisfied, frustrated, need))

    def needs(self):
        with self._db() as db:
            return {r["need"]: {"satisfaction": round(r["satisfaction"], 3),
                                "frustration": round(r["frustration"], 3)}
                    for r in db.execute("SELECT * FROM need_state")}

    def adopt(self, words, origin="lived", parent_id=None):
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO goals(parent_id,words,origin,ts) "
                             "VALUES(?,?,?,?)", (parent_id, json.dumps(words),
                                                 origin, time.time()))
            return cur.lastrowid

    def progress(self, goal_id, amount, cost=0.0):
        with self.lock, self._db() as db:
            db.execute("UPDATE goals SET progress=MIN(1,progress+?), "
                       "cost=cost+?, attempts=attempts+1, "
                       "commitment=MIN(1,commitment+0.05) WHERE id=?",
                       (amount, cost, goal_id))
            r = db.execute("SELECT progress FROM goals WHERE id=?",
                           (goal_id,)).fetchone()
            if r and r[0] >= 1:
                db.execute("UPDATE goals SET status='done' WHERE id=?", (goal_id,))
                self.need_event("competence", satisfied=0.4)
        return self.goal(goal_id)

    def goal(self, goal_id):
        with self._db() as db:
            r = db.execute("SELECT * FROM goals WHERE id=?", (goal_id,)).fetchone()
        return dict(r) if r else None

    def focal(self):
        with self._db() as db:
            r = db.execute("SELECT * FROM goals WHERE status='active' "
                           "ORDER BY commitment DESC, id LIMIT 1").fetchone()
        return dict(r) if r else None

    def shield_multiplier(self, bid_words):
        """Facilitative bids boosted, rivals inhibited, gradient near done."""
        f = self.focal()
        if not f:
            return 1.0
        goal_words = set(json.loads(f["words"]))
        overlap = len(goal_words & set(bid_words)) / max(1, len(goal_words))
        gradient = 1 + min(0.6, f["progress"] / (1 - f["progress"] + 0.2) * 0.2)
        if overlap > 0:
            return round((1 + f["commitment"] * overlap) * gradient, 3)
        return round(1 - 0.6 * f["commitment"] * 0.5, 3)

    def plan_if_then(self, goal_id, cue, action):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO if_then VALUES(?,?,?,?,0) "
                       "ON CONFLICT(goal_id,cue) DO UPDATE SET action=excluded.action",
                       (goal_id, cue, action, 0.5))

    def cue_fired(self, cue):
        with self.lock, self._db() as db:
            rows = db.execute("SELECT goal_id,action,strength FROM if_then "
                              "WHERE cue=?", (cue,)).fetchall()
            for r in rows:
                db.execute("UPDATE if_then SET hits=hits+1, "
                           "strength=MIN(1,strength+0.1) WHERE goal_id=? AND cue=?",
                           (r["goal_id"], cue))
        return [dict(r) for r in rows]

    def review_abandonment(self):
        """Zero progress + high cost -> park, then disengage."""
        out = []
        with self.lock, self._db() as db:
            rows = db.execute("SELECT * FROM goals WHERE status='active'").fetchall()
            for r in rows:
                if r["attempts"] >= 5 and r["progress"] < 0.05:
                    db.execute("UPDATE goals SET status='parked' WHERE id=?", (r["id"],))
                    out.append({"goal_id": r["id"], "action": "parked for incubation",
                                "words": json.loads(r["words"])})
        return out

    def stats(self):
        with self._db() as db:
            rows = db.execute("SELECT status,COUNT(*) FROM goals GROUP BY status").fetchall()
        f = self.focal()
        return {"goals": {s: n for s, n in rows}, "needs": self.needs(),
                "focal_goal": (json.loads(f["words"]) if f else None)}
