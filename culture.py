"""Culture + norms (round 37).

A norm is not mere frequency (Bicchieri): empirical expectations
(people here do X) and normative expectations (people here think X
ought to be done and may sanction deviation) are learned separately
and can diverge -- compliance without endorsement. Transmission is
biased: prestige (freely conferred deference to competence) is not
dominance (coerced deference); only prestige/internalisation moves
private endorsement. Tightness is measured from observed sanction
probability x severity x consensus, never assigned as a label.
Gossip carries reputation at a discount set by reporter reliability,
itself learned from direct observation. No seeded norms or groups.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def _key(tokens):
    return " ".join(sorted({str(t).lower() for t in tokens}))

class CultureMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS norm_beliefs(
              action_key TEXT, context_key TEXT, emp_a REAL DEFAULT 1,
              emp_b REAL DEFAULT 1, norm_a REAL DEFAULT 1, norm_b REAL DEFAULT 1,
              sanction_mean REAL DEFAULT 0, sanction_n INTEGER DEFAULT 0,
              approval_mean REAL DEFAULT 0, endorsement REAL DEFAULT 0.5,
              n INTEGER DEFAULT 0, PRIMARY KEY(action_key,context_key));
            CREATE TABLE IF NOT EXISTS model_status(
              person TEXT PRIMARY KEY, prestige REAL DEFAULT 0,
              dominance REAL DEFAULT 0, rel_a REAL DEFAULT 2,
              rel_b REAL DEFAULT 2);
            CREATE TABLE IF NOT EXISTS norm_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actor TEXT,
              action_key TEXT, context_key TEXT, reaction REAL,
              sanction REAL, reporter TEXT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _belief(self, db, action, context, create=True):
        ak, ck = _key(action), _key(context)
        r = db.execute("SELECT * FROM norm_beliefs WHERE action_key=? "
                       "AND context_key=?", (ak, ck)).fetchone()
        if r is None and create:
            db.execute("INSERT INTO norm_beliefs(action_key,context_key) "
                       "VALUES(?,?)", (ak, ck))
            r = db.execute("SELECT * FROM norm_beliefs WHERE action_key=? "
                           "AND context_key=?", (ak, ck)).fetchone()
        return dict(r) if r else None

    def _status(self, db, person):
        r = db.execute("SELECT * FROM model_status WHERE person=?",
                       (person,)).fetchone()
        if r is None:
            db.execute("INSERT INTO model_status(person) VALUES(?)", (person,))
            r = db.execute("SELECT * FROM model_status WHERE person=?",
                           (person,)).fetchone()
        return dict(r)

    def reliability(self, person):
        with self._db() as db:
            s = self._status(db, person)
        return round(s["rel_a"] / (s["rel_a"] + s["rel_b"]), 3)

    def observe_act(self, actor, action, context, pedagogical=False):
        """Frequency only; a single intentional/pedagogical act raises
        only a weak norm hypothesis (promiscuous normativity, damped)."""
        with self.lock, self._db() as db:
            b = self._belief(db, action, context)
            db.execute("UPDATE norm_beliefs SET emp_a=emp_a+1, n=n+1, "
                       "norm_a=norm_a+? WHERE action_key=? AND context_key=?",
                       (0.3 if pedagogical else 0.0,
                        b["action_key"], b["context_key"]))
            db.execute("INSERT INTO norm_events(ts,actor,action_key,"
                       "context_key,reaction,sanction,reporter) "
                       "VALUES(?,?,?,?,0,0,?)",
                       (time.time(), actor, b["action_key"],
                        b["context_key"], actor))
        return self.belief(action, context)

    def observe_deviation(self, actor, action, context, sanctioned=False,
                          sanction=0.0):
        """Unsanctioned deviation loosens the norm; sanctioned deviation
        confirms it."""
        with self.lock, self._db() as db:
            b = self._belief(db, action, context)
            if sanctioned:
                db.execute("UPDATE norm_beliefs SET norm_a=norm_a+1, "
                           "sanction_mean=(sanction_mean*sanction_n+?)/"
                           "(sanction_n+1), sanction_n=sanction_n+1 "
                           "WHERE action_key=? AND context_key=?",
                           (sanction, b["action_key"], b["context_key"]))
            else:
                db.execute("UPDATE norm_beliefs SET norm_b=norm_b+1, "
                           "emp_b=emp_b+0.5 WHERE action_key=? AND context_key=?",
                           (b["action_key"], b["context_key"]))
        return self.belief(action, context)

    def observe_reaction(self, actor, action, context, reactor, reaction,
                         sanction=0.0, coerced=False, closeness=0.5):
        """Approval/sanction teaches the normative expectation, weighted
        by reactor reliability, prestige and closeness. Endorsement
        internalises only under low coercion from valued models."""
        with self.lock, self._db() as db:
            b = self._belief(db, action, context)
            st = self._status(db, reactor)
            rel = st["rel_a"] / (st["rel_a"] + st["rel_b"])
            w = min(2.0, rel * (1 + st["prestige"]) * (0.5 + closeness))
            if reaction >= 0:
                db.execute("UPDATE norm_beliefs SET norm_a=norm_a+? "
                           "WHERE action_key=? AND context_key=?",
                           (w * reaction, b["action_key"], b["context_key"]))
            else:
                db.execute("UPDATE norm_beliefs SET norm_b=norm_b+? "
                           "WHERE action_key=? AND context_key=?",
                           (w * -reaction, b["action_key"], b["context_key"]))
            if sanction > 0:
                db.execute("UPDATE norm_beliefs SET sanction_mean="
                           "(sanction_mean*sanction_n+?)/(sanction_n+1), "
                           "sanction_n=sanction_n+1 WHERE action_key=? "
                           "AND context_key=?",
                           (sanction, b["action_key"], b["context_key"]))
            db.execute("UPDATE norm_beliefs SET approval_mean="
                       "approval_mean*0.85+?*0.15 WHERE action_key=? "
                       "AND context_key=?",
                       (reaction, b["action_key"], b["context_key"]))
            if not coerced and reaction > 0 and (st["prestige"] > 0.2
                                                 or closeness > 0.6):
                db.execute("UPDATE norm_beliefs SET endorsement="
                           "endorsement+ (1-endorsement)*0.08*? "
                           "WHERE action_key=? AND context_key=?",
                           (w, b["action_key"], b["context_key"]))
            db.execute("INSERT INTO norm_events(ts,actor,action_key,"
                       "context_key,reaction,sanction,reporter) "
                       "VALUES(?,?,?,?,?,?,?)",
                       (time.time(), actor, b["action_key"], b["context_key"],
                        reaction, sanction, reactor))
        return self.belief(action, context)

    def observe_deference(self, from_person, to_person, kind="attention",
                          coerced=False):
        """Freely conferred deference builds prestige; threat-yielding
        builds dominance. They are never merged."""
        with self.lock, self._db() as db:
            self._status(db, to_person)
            if coerced:
                db.execute("UPDATE model_status SET dominance="
                           "MIN(1,dominance+0.15) WHERE person=?", (to_person,))
            else:
                gain = 0.15 if kind in ("copying", "seeking") else 0.08
                db.execute("UPDATE model_status SET prestige="
                           "MIN(1,prestige+?) WHERE person=?",
                           (gain, to_person))
            r = dict(db.execute("SELECT * FROM model_status WHERE person=?",
                                (to_person,)).fetchone())
        return {"person": to_person, "prestige": round(r["prestige"], 3),
                "dominance": round(r["dominance"], 3)}

    def hear_gossip(self, reporter, actor, action, context, evaluation):
        """Third-party evaluation, discounted by learned reliability."""
        rel = self.reliability(reporter)
        with self.lock, self._db() as db:
            b = self._belief(db, action, context)
            delta = rel * 0.5
            col = "norm_a" if evaluation >= 0 else "norm_b"
            db.execute(f"UPDATE norm_beliefs SET {col}={col}+? "
                       "WHERE action_key=? AND context_key=?",
                       (delta * abs(evaluation), b["action_key"],
                        b["context_key"]))
        return {"reporter_reliability": rel, "weight_applied": round(delta, 3),
                "belief": self.belief(action, context)}

    def verify_reporter(self, reporter, was_accurate):
        with self.lock, self._db() as db:
            self._status(db, reporter)
            db.execute("UPDATE model_status SET rel_a=rel_a+?, rel_b=rel_b+? "
                       "WHERE person=?",
                       (1 if was_accurate else 0, 0 if was_accurate else 1,
                        reporter))
        return self.reliability(reporter)

    def belief(self, action, context):
        with self._db() as db:
            b = self._belief(db, action, context, create=False)
        if not b:
            return {"empirical": 0.5, "normative": 0.5, "endorsement": 0.5,
                    "expected_sanction": 0.0, "approval": 0.0, "n": 0}
        return {"empirical": round(b["emp_a"] / (b["emp_a"] + b["emp_b"]), 3),
                "normative": round(b["norm_a"] / (b["norm_a"] + b["norm_b"]), 3),
                "endorsement": round(b["endorsement"], 3),
                "expected_sanction": round(b["sanction_mean"], 3),
                "sanction_events": b["sanction_n"],
                "approval": round(b["approval_mean"], 3), "n": b["n"]}

    def tightness(self, context):
        """Measured sanction ecology of a context, not a label."""
        ck = _key(context)
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM norm_beliefs WHERE context_key=?", (ck,))]
        if not rows:
            return 0.0
        probs, severities, consensuses = [], [], []
        for b in rows:
            probs.append(b["sanction_n"] / max(1, b["n"] + b["sanction_n"]))
            severities.append(_clip(b["sanction_mean"]))
            norm = b["norm_a"] / (b["norm_a"] + b["norm_b"])
            consensuses.append(abs(norm - 0.5) * 2)
        return round(_clip(sum(probs) / len(probs)
                           * (0.3 + sum(severities) / len(severities))
                           * (0.3 + sum(consensuses) / len(consensuses))
                           * 2), 3)

    def score(self, action, context, personal_utility=0.0, visibility=1.0):
        """Public compliance and private endorsement stay separate:
        visibility scales approval/sanction, never endorsement."""
        b = self.belief(action, context)
        emp = _clip(b["empirical"], 0.02, 0.98)
        conformity = self.tightness(context) * (2 * emp - 1)
        public = (personal_utility + 0.4 * math.log(emp / (1 - emp))
                  + visibility * b["approval"]
                  - visibility * (1 - b["normative"]) * b["expected_sanction"]
                  + conformity + (b["endorsement"] - 0.5))
        private = personal_utility + (b["endorsement"] - 0.5)
        return {"public_score": round(public, 3),
                "private_score": round(private, 3),
                "pluralistic_ignorance": bool(
                    b["empirical"] > 0.7 and b["endorsement"] < 0.55),
                "belief": b, "tightness": self.tightness(context)}

    def stats(self):
        with self._db() as db:
            norms = db.execute("SELECT COUNT(*) FROM norm_beliefs").fetchone()[0]
            people = [dict(r) for r in db.execute(
                "SELECT person,prestige,dominance FROM model_status "
                "ORDER BY prestige DESC LIMIT 5")]
        return {"norms_learned": norms,
                "models": [{"person": p["person"],
                            "prestige": round(p["prestige"], 3),
                            "dominance": round(p["dominance"], 3)}
                           for p in people]}
