"""Inner speech + metacognition (round 17).

Thinking starts between people and moves inside (Vygotsky):
social speech -> private speech -> inner speech (Fernyhough's
dialogic model: proposer and critic voices). Metacognition
monitors own knowing: feeling-of-knowing, confidence calibration
per domain, knowing when to check vs trust. Calibration is learned
from scored predictions, never self-declared.
"""
import sqlite3, threading, time

class Metacognition:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS calibration(
              domain TEXT PRIMARY KEY, stated REAL DEFAULT 0,
              actual REAL DEFAULT 0, n INTEGER DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS inner_dialogue(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              proposer TEXT, critic TEXT, verdict TEXT)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def record_prediction(self, domain, stated_confidence, was_right):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO calibration VALUES(?,?,?,1) "
                       "ON CONFLICT(domain) DO UPDATE SET "
                       "stated=stated+excluded.stated, "
                       "actual=actual+excluded.actual, n=n+1",
                       (domain, stated_confidence, float(was_right)))

    def calibration(self, domain):
        with self._db() as db:
            r = db.execute("SELECT * FROM calibration WHERE domain=?",
                           (domain,)).fetchone()
        if not r or r["n"] == 0:
            return {"domain": domain, "n": 0, "gap": None,
                    "note": "no scored predictions yet; confidence uncalibrated"}
        stated, actual = r["stated"] / r["n"], r["actual"] / r["n"]
        return {"domain": domain, "n": r["n"],
                "stated_confidence": round(stated, 3),
                "actual_accuracy": round(actual, 3),
                "gap": round(stated - actual, 3)}

    def feeling_of_knowing(self, store, word):
        """Partial access signal: neighbour density before recall."""
        neigh = store.neighbours(word)
        node = store.node(word)
        if not node:
            return {"word": word, "fok": 0.0, "note": "unknown word"}
        fok = min(1.0, len(neigh) / 12.0 + min(0.4, node["visits"] / 50.0))
        return {"word": word, "fok": round(fok, 3),
                "neighbours": len(neigh), "visits": node["visits"]}

    def inner_dialogue(self, proposal, coherence, surprise, bias_risk=0.0):
        """Proposer speaks, critic answers from measured signals."""
        objections = []
        if coherence < 0.35:
            objections.append(f"coherence only {coherence}: chain may not hold")
        if surprise > 0.8:
            objections.append(f"surprise {surprise}: model did not expect this")
        if bias_risk > 0.35:
            objections.append(f"bias risk {bias_risk}: fast answer may be distorted")
        verdict = "check before acting" if objections else "proceed, monitored"
        critic = "; ".join(objections) if objections else "no measured objection"
        with self.lock, self._db() as db:
            db.execute("INSERT INTO inner_dialogue(ts,proposer,critic,verdict) "
                       "VALUES(?,?,?,?)", (time.time(), str(proposal)[:200],
                                           critic, verdict))
        return {"proposer": str(proposal)[:200], "critic": critic,
                "verdict": verdict}

    def stats(self):
        with self._db() as db:
            rows = db.execute("SELECT domain FROM calibration").fetchall()
            n = db.execute("SELECT COUNT(*) FROM inner_dialogue").fetchone()[0]
        return {"calibrated_domains": [self.calibration(r[0]) for r in rows],
                "inner_dialogues": n}
