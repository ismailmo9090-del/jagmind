"""Teaching (round 33).

Inverse theory of mind under working-memory limits. Curse of
knowledge: teacher mastery never initialises learner prior.
Scaffolding contingent and faded (ZPD). Worked examples help
novices, harm experts (expertise reversal). Evidence of learning
is paraphrase/transfer, never 'understood?'.
"""
import sqlite3, threading, time

class TeachingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS learner_model(
              person TEXT, concept TEXT, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 3, misconception REAL DEFAULT 0,
              PRIMARY KEY(person,concept))""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def mastery(self, person, concept):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta,misconception FROM learner_model "
                           "WHERE person=? AND concept=?", (person, concept)).fetchone()
        if not r:
            return {"mastery": 0.25, "evidence": 0, "misconception": 0,
                    "note": "new learner: prior low, teacher knowledge not transferred"}
        return {"mastery": round(r[0] / (r[0] + r[1]), 3),
                "evidence": int(r[0] + r[1] - 4), "misconception": r[2]}

    def choose_move(self, person, concept):
        m = self.mastery(person, concept)
        if m["misconception"] > 0.5:
            move = "contrast_refutation"
        elif m["evidence"] == 0:
            move = "diagnostic_probe"
        elif m["mastery"] < 0.4:
            move = "worked_example"
        elif m["mastery"] < 0.75:
            move = "completion_problem"
        else:
            move = "retrieval_self_explanation"
        return {"move": move, "steps_revealed": round(1 - m["mastery"], 2),
                "learner": m}

    def record_evidence(self, person, concept, success, misconception=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO learner_model VALUES(?,?,?,?,?) "
                       "ON CONFLICT(person,concept) DO UPDATE SET "
                       "alpha=alpha+?, beta=beta+?, misconception=?",
                       (person, concept, 1 + success, 4 - success, misconception,
                        success, 1 - success, misconception))
        return self.mastery(person, concept)

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM learner_model").fetchone()[0]
        return {"learner_concepts_modelled": n}
