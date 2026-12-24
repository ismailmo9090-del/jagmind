"""Memory systems (round 25).

Episodic vs semantic vs procedural vs priming (Tulving/Squire):
parallel systems that dissociate. Semantic knowledge abstracts
slowly across episodes (CLS), recurrent relations survive, context
drops, provenance retained. Priming facilitates without
recollection and must never masquerade as knowledge.
"""
import json, math, sqlite3, threading, time

class MemorySystems:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS semantic_edges(
              a TEXT, b TEXT, support INTEGER DEFAULT 0,
              counter INTEGER DEFAULT 0, provenance TEXT DEFAULT '[]',
              PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS priming(
              token TEXT PRIMARY KEY, strength REAL DEFAULT 0, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def consolidate(self, store):
        """Replay episodes; recurrent adjacent relations become
        semantic claims with provenance. One episode = provisional."""
        claims = 0
        for e in store.recent_episodes(200):
            words = json.loads(e["words"]) if isinstance(e["words"], str) else e["words"]
            for a, b in zip(words, words[1:]):
                with self.lock, self._db() as db:
                    r = db.execute("SELECT provenance FROM semantic_edges "
                                   "WHERE a=? AND b=?", (a, b)).fetchone()
                    prov = json.loads(r[0]) if r else []
                    if e["id"] in prov:
                        continue
                    prov = (prov + [e["id"]])[-8:]
                    db.execute("INSERT INTO semantic_edges(a,b,support,provenance) "
                               "VALUES(?,?,1,?) ON CONFLICT(a,b) DO UPDATE SET "
                               "support=support+1, provenance=?",
                               (a, b, json.dumps(prov), json.dumps(prov)))
                    claims += 1
        return {"relations_updated": claims}

    def semantic_claim(self, a, b):
        with self._db() as db:
            r = db.execute("SELECT * FROM semantic_edges WHERE a=? AND b=?",
                           (a, b)).fetchone()
        if not r:
            return {"claim": None, "confidence": 0}
        conf = r["support"] / (r["support"] + r["counter"] + 2)
        return {"claim": f"{a} -> {b}", "support": r["support"],
                "counter": r["counter"], "confidence": round(conf, 3),
                "provenance_episodes": json.loads(r["provenance"]),
                "established": r["support"] >= 3}

    def prime(self, token):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO priming VALUES(?,1,?) ON CONFLICT(token) "
                       "DO UPDATE SET strength=MIN(1.5,strength+0.6), ts=?",
                       (token, time.time(), time.time()))

    def facilitation(self, token, now=None):
        with self._db() as db:
            r = db.execute("SELECT strength,ts FROM priming WHERE token=?",
                           (token,)).fetchone()
        if not r:
            return {"token": token, "facilitation": 0, "remembered": False}
        age_h = ((now or time.time()) - r["ts"]) / 3600
        fac = r["strength"] * math.exp(-age_h / 6)
        return {"token": token, "facilitation": round(fac, 3),
                "remembered": False,
                "note": "fluency only; not recollection, not knowledge"}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM semantic_edges WHERE support>=3").fetchone()[0]
            p = db.execute("SELECT COUNT(*) FROM priming").fetchone()[0]
        return {"established_semantic_claims": n, "primed_tokens": p}
