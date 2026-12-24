"""Curiosity as priced information (round 14).

Information gap (Loewenstein): curiosity needs partial knowledge.
Inverted U: peaks at intermediate confidence (Kang; Kidd).
Prediction error is retrospective, uncertainty prospective --
raw surprise chases irreducible noise (noisy TV). Learnable target
is reducible uncertainty x learning progress (Oudeyer). Wanting
collapses on resolution (satiation); relief tracks actual update.
"""
import math, sqlite3, threading, time

class Curiosity:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS gaps(
              target TEXT PRIMARY KEY, n_obs INTEGER DEFAULT 0,
              entropy REAL DEFAULT 1, relevance REAL DEFAULT 0.5,
              risk REAL DEFAULT 0.1, wanting REAL DEFAULT 0,
              status TEXT DEFAULT 'open', ts REAL)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def register_gap(self, target, entropy=1.0, relevance=0.5, risk=0.1):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO gaps(target,entropy,relevance,risk,ts) "
                       "VALUES(?,?,?,?,?) ON CONFLICT(target) DO UPDATE SET "
                       "entropy=excluded.entropy, relevance=excluded.relevance",
                       (target, entropy, relevance, risk, time.time()))
        return self.value(target)

    def value(self, target):
        with self._db() as db:
            r = db.execute("SELECT * FROM gaps WHERE target=?", (target,)).fetchone()
        if not r:
            return 0.0
        epistemic = r["entropy"] / math.sqrt(r["n_obs"] + 1)
        # inverted U in entropy: too certain or too chaotic both low
        salience = 4 * r["entropy"] * (1 - r["entropy"]) if r["entropy"] <= 1 else 0.2
        v = epistemic * (0.3 + salience) * (0.4 + r["relevance"]) / (0.5 + r["risk"])
        return round(min(1.0, v), 3)

    def best_gap(self):
        with self._db() as db:
            rows = db.execute("SELECT target FROM gaps WHERE status='open'").fetchall()
        if not rows:
            return None
        scored = sorted(((self.value(r[0]), r[0]) for r in rows), reverse=True)
        return {"target": scored[0][1], "value": scored[0][0]}

    def resolve(self, target, actual_learning):
        """Wanting collapses; relief = actual update."""
        with self.lock, self._db() as db:
            db.execute("UPDATE gaps SET status='resolved', wanting=0, "
                       "n_obs=n_obs+1 WHERE target=?", (target,))
        return {"target": target, "relief": round(actual_learning, 3),
                "wanting_after": 0}

    def scan_graph(self, store, predictor):
        """Ignorance map from lived graph: known-but-barely-visited
        nodes linked to well-known ones (partial knowledge)."""
        added = 0
        for node in store.random_nodes(limit=80):
            if node["visits"] <= 2 and store.neighbours(node["name"]):
                nxt = predictor.predict_next(node["name"], 5)
                entropy = 0.5
                if nxt:
                    entropy = round(min(1.0, -sum(p * math.log2(p + 1e-9)
                                                  for _, p in nxt) / 2), 3)
                self.register_gap(node["name"], entropy=max(0.2, entropy),
                                  relevance=0.5)
                added += 1
        return added

    def stats(self):
        with self._db() as db:
            open_n = db.execute("SELECT COUNT(*) FROM gaps WHERE status='open'").fetchone()[0]
            res = db.execute("SELECT COUNT(*) FROM gaps WHERE status='resolved'").fetchone()[0]
        return {"open_gaps": open_n, "resolved_gaps": res, "best": self.best_gap()}
