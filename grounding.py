"""Grounding (round 13).

Symbols defined by symbols stay ungrounded (Harnad). A concept is
a simulator (Barsalou): partial reactivation of perception, action,
affect and social situation. Understanding is ability to act
(Glenberg/Gibson affordances). JagMind's body is its real interface
-- senses, sources, people, drives, core affect, actions, outcomes
-- so words ground in consequences for this mind, graded, never in
seed definitions.
"""
import math, sqlite3, threading, time

CHANNELS = ("context", "source", "person", "affect", "action", "outcome")
NON_LINGUISTIC = ("source", "person", "affect", "action", "outcome")

class Grounding:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS concept_features(
              word TEXT, channel TEXT, feature TEXT, weight REAL DEFAULT 0,
              count INTEGER DEFAULT 0, PRIMARY KEY(word,channel,feature))""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def experience(self, words, source="", person="", valence=0.0,
                   action="", outcome=""):
        """One lived episode grounds its words in what surrounded them."""
        affect_bin = "positive" if valence > 0.25 else "negative" if valence < -0.25 else "neutral"
        with self.lock, self._db() as db:
            for w in words[:12]:
                feats = [("context", x) for x in words if x != w][:6]
                if source: feats.append(("source", source))
                if person: feats.append(("person", person))
                feats.append(("affect", affect_bin))
                if action: feats.append(("action", action))
                if outcome: feats.append(("outcome", outcome))
                for ch, f in feats:
                    db.execute("INSERT INTO concept_features VALUES(?,?,?,1,1) "
                               "ON CONFLICT(word,channel,feature) DO UPDATE SET "
                               "weight=weight*0.98+1, count=count+1", (w, ch, f))

    def profile(self, word):
        with self._db() as db:
            rows = db.execute("SELECT channel,feature,weight,count FROM "
                              "concept_features WHERE word=? ORDER BY weight DESC",
                              (word,)).fetchall()
        prof = {}
        total = sum(r["weight"] for r in rows) or 1
        nonling = sum(r["weight"] for r in rows if r["channel"] in NON_LINGUISTIC)
        for r in rows:
            prof.setdefault(r["channel"], []).append(
                {"feature": r["feature"], "weight": round(r["weight"], 2)})
        return {"word": word, "channels": prof,
                "groundedness": round(nonling / total, 3) if rows else 0.0,
                "lived_mass": round(total, 1)}

    def similarity(self, a, b):
        def vec(w):
            with self._db() as db:
                rows = db.execute("SELECT channel,feature,weight FROM "
                                  "concept_features WHERE word=?", (w,)).fetchall()
            # action/outcome/affect channels count more than text context
            boost = {"action": 2.0, "outcome": 2.0, "affect": 1.5,
                     "person": 1.2, "source": 1.0, "context": 0.5}
            return {(r["channel"], r["feature"]): r["weight"] * boost[r["channel"]]
                    for r in rows}
        va, vb = vec(a), vec(b)
        if not va or not vb:
            return 0.0
        dot = sum(va[k] * vb.get(k, 0) for k in va)
        na = math.sqrt(sum(v*v for v in va.values()))
        nb = math.sqrt(sum(v*v for v in vb.values()))
        return round(dot / (na * nb), 3) if na and nb else 0.0

    def affordance(self, word, action):
        """P(good outcome | word, action) from lived history."""
        with self._db() as db:
            rows = db.execute("SELECT feature,weight FROM concept_features "
                              "WHERE word=? AND channel='outcome'", (word,)).fetchall()
            act = db.execute("SELECT weight FROM concept_features WHERE word=? "
                             "AND channel='action' AND feature=?",
                             (word, action)).fetchone()
        total = sum(r["weight"] for r in rows) or 1
        good = sum(r["weight"] for r in rows if r["feature"] in ("success", "good"))
        return {"word": word, "action": action,
                "action_familiarity": round(act[0], 2) if act else 0,
                "p_good_outcome": round(good / total, 3)}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(DISTINCT word) FROM concept_features").fetchone()[0]
        return {"grounded_words": n}
