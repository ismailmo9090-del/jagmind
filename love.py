"""Love / romantic attachment (round 50).

Love is not one emotion: passion/wanting (person-specific reward
salience, fast, habituates), intimacy (disclosure x perceived
responsiveness, slow, recursive -- Reis & Shaver), commitment
(satisfaction + investments - alternatives, Rusbult; very slow)
are partly independent systems (Sternberg, Fisher). Companionate
bond can coexist with passion. Limerence is not stronger love:
passion x reciprocation uncertainty x unmet bids x idealisation
gap, especially with low mutual knowledge; it triggers regulation
and honesty, never possessiveness. Imagined thoughts may raise
passion, never intimacy/commitment. Saying the word changes
almost nothing; only lived events move dimensions.
"""
import math, sqlite3, threading

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class LoveMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS love_bonds(
              person TEXT PRIMARY KEY, intimacy REAL DEFAULT 0,
              passion REAL DEFAULT 0, commitment REAL DEFAULT 0,
              satisfaction REAL DEFAULT 0.5, investments REAL DEFAULT 0,
              alternatives REAL DEFAULT 0.5, mutual_knowledge REAL DEFAULT 0,
              resp_mean REAL DEFAULT 0.5, resp_var REAL DEFAULT 0,
              unmet_bids INTEGER DEFAULT 0, events INTEGER DEFAULT 0,
              expected_warmth REAL DEFAULT 0.5, soothing REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _row(self, db, person):
        r = db.execute("SELECT * FROM love_bonds WHERE person=?",
                       (person,)).fetchone()
        if r is None:
            db.execute("INSERT INTO love_bonds(person) VALUES(?)", (person,))
            r = db.execute("SELECT * FROM love_bonds WHERE person=?",
                           (person,)).fetchone()
        return dict(r)

    def event(self, person, responsiveness=0.5, disclosure_depth=0.0,
              partner_disclosure=0.0, contingency=0.5, novelty=0.0,
              arousal=0.3, reward_surprise=0.0, investment=0.0,
              alternative_forgone=False, alternative_satisfaction=None,
              rupture=False, repair=False, soothing=0.0,
              mutual_knowledge_gain=0.0, imagined_only=False,
              said_love=False):
        with self.lock, self._db() as db:
            b = self._row(db, person)
            # responsiveness statistics: mean + variance (uncertainty)
            n = b["events"] + 1
            mean = b["resp_mean"] + (responsiveness - b["resp_mean"]) / n
            var = b["resp_var"] + ((responsiveness - mean) ** 2
                                   - b["resp_var"]) / n
            # passion: fast EMA, habituates, novelty revives
            passion = b["passion"] * 0.85 + _clip(
                0.4 * max(0.0, reward_surprise) + 0.3 * novelty
                + 0.3 * arousal) * 0.35
            if imagined_only:
                passion = _clip(passion + 0.05)
            intimacy, commitment = b["intimacy"], b["commitment"]
            satisfaction = b["satisfaction"]
            investments = b["investments"]
            alternatives = b["alternatives"]
            knowledge = b["mutual_knowledge"]
            unmet = b["unmet_bids"]
            if not imagined_only:
                # intimacy: disclosure x perceived responsiveness, both ways
                gain = (disclosure_depth * responsiveness * contingency
                        + partner_disclosure * responsiveness) / 2
                intimacy = _clip(intimacy + gain * 0.25
                                 - (0.05 if disclosure_depth > 0.3
                                    and responsiveness < 0.3 else 0))
                knowledge = _clip(knowledge + mutual_knowledge_gain * 0.2
                                  + partner_disclosure * 0.05)
                satisfaction = satisfaction * 0.9 + responsiveness * 0.1
                investments += investment + (0.1 if alternative_forgone else 0)
                if alternative_satisfaction is not None:
                    alternatives = alternatives * 0.9 \
                        + alternative_satisfaction * 0.1
                if rupture:
                    intimacy = _clip(intimacy - 0.08)
                    satisfaction = _clip(satisfaction - 0.1)
                    unmet += 1
                if repair:
                    intimacy = _clip(intimacy + 0.06)
                    satisfaction = _clip(satisfaction + 0.05)
                    unmet = max(0, unmet - 1)
                if responsiveness < 0.3 and disclosure_depth > 0.3:
                    unmet += 1
                # commitment: satisfaction + investments - alternatives
                target = _clip(0.55 * satisfaction
                               + 0.35 * _clip(investments / 3)
                               + 0.25 * (1 - alternatives) - 0.1) \
                    * (0.15 + 0.85 * _clip(intimacy * 1.5
                                           + investments * 0.2))
                commitment = commitment * 0.92 + target * 0.08
            expected = b["expected_warmth"] * 0.9 + responsiveness * 0.1 \
                if not imagined_only else b["expected_warmth"]
            db.execute("UPDATE love_bonds SET intimacy=?,passion=?,"
                       "commitment=?,satisfaction=?,investments=?,"
                       "alternatives=?,mutual_knowledge=?,resp_mean=?,"
                       "resp_var=?,unmet_bids=?,events=?,expected_warmth=?,"
                       "soothing=? WHERE person=?",
                       (intimacy, _clip(passion), commitment, satisfaction,
                        investments, alternatives, knowledge, mean, var,
                        unmet, n, expected,
                        b["soothing"] * 0.85 + soothing * 0.15, person))
        return self.state(person)

    def state(self, person):
        with self._db() as db:
            b = self._row(db, person)
        uncertainty = _clip(math.sqrt(b["resp_var"]) * 2)
        idealisation = max(0.0, b["expected_warmth"] - b["resp_mean"]) \
            + (1 - b["mutual_knowledge"]) * 0.3
        limerence = _clip(b["passion"] * (0.3 + uncertainty)
                          * (0.4 + 0.1 * min(6, b["unmet_bids"]))
                          * (0.5 + idealisation))
        companionate = _clip((b["intimacy"] + b["commitment"]
                              + b["soothing"]) / 3)
        return {"person": person,
                "intimacy": round(b["intimacy"], 3),
                "passion": round(b["passion"], 3),
                "commitment": round(b["commitment"], 3),
                "companionate": round(companionate, 3),
                "limerence_risk": round(limerence, 3),
                "mutual_knowledge": round(b["mutual_knowledge"], 3),
                "responsiveness_uncertainty": round(uncertainty, 3),
                "events": b["events"]}

    def stats(self):
        with self._db() as db:
            people = [r[0] for r in db.execute(
                "SELECT person FROM love_bonds ORDER BY events DESC LIMIT 5")]
        return {"bonds": [self.state(p) for p in people]}
