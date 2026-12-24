"""Ritual, sacred values, meaning-making (round 71).

Functional analogue only, neutral about all religions: opaque
numeric IDs, no labels/rankings/endorsements, sacredness is a
learned number on any value-ID. Ritual form measured from the
sequence (rigidity=transition entropy, repetition, redundancy,
opacity), relief/control gain learned per ritual from outcomes,
never assumed. Sacred values non-compensatory: material-gain
term sign reverses with sacredness (backfire), symbolic
concession sensitive, outrage + cleansing urge outputs. Meaning
vector coherence/purpose/significance separate EMAs, discrepancy
hits coherence first, fluid compensation reaffirmation restores
significance/coherence not purpose. Costly-signal observer trust:
cost x (1-compensation) x (1-coercion) x fidelity x consistency.
"""
import json, math, sqlite3, threading, time
from collections import Counter


def _sigmoid(x):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


class RitualMeaningMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS rit_rituals(
              id TEXT PRIMARY KEY, seq TEXT, n INT DEFAULT 0,
              relief_ema REAL DEFAULT 0, control_ema REAL DEFAULT 0,
              cost_ema REAL DEFAULT 0, linked_value TEXT);
            CREATE TABLE IF NOT EXISTS rit_values(
              id TEXT PRIMARY KEY, evidence REAL DEFAULT 0,
              offers INT DEFAULT 0, outrage_ema REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rit_signals(
              observer_id TEXT, value_id TEXT, trust_logit REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(observer_id,value_id));
            CREATE TABLE IF NOT EXISTS rit_meaning(
              id INT PRIMARY KEY, coherence REAL DEFAULT 0,
              purpose REAL DEFAULT 0, significance REAL DEFAULT 0,
              discrepancy REAL DEFAULT 0);
            INSERT OR IGNORE INTO rit_meaning VALUES(1,0,0,0,0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def form(seq, instrumental_deltas=None):
        seq = list(seq)
        k = len(set(seq))
        if len(seq) < 2 or k < 2:
            rigidity = 1.0 if seq else 0.0
        else:
            trans = Counter(zip(seq, seq[1:]))
            total = sum(trans.values())
            h = -sum((c / total) * math.log(c / total)
                     for c in trans.values())
            rigidity = 1 - h / math.log(k)
        repetition = (1 - k / len(seq)) if seq else 0.0
        if instrumental_deltas:
            redundancy = (sum(1 for d in instrumental_deltas
                              if abs(d) < 1e-9)
                          / len(instrumental_deltas))
            mean_abs = sum(abs(d) for d in instrumental_deltas) / len(
                instrumental_deltas)
            opacity = 1 - min(1.0, mean_abs)
        else:
            redundancy, opacity = 0.0, 1.0
        return dict(rigidity=rigidity, repetition=repetition,
                    redundancy=redundancy, opacity=opacity,
                    form_score=rigidity * (0.5 + repetition)
                    * (0.5 + redundancy) * (0.5 + opacity))

    def _value(self, db, vid):
        db.execute("INSERT OR IGNORE INTO rit_values(id) VALUES(?)",
                   (str(vid),))
        return dict(db.execute("SELECT * FROM rit_values WHERE id=?",
                               (str(vid),)).fetchone())

    def sacredness(self, vid):
        with self._db() as db:
            return _sigmoid(self._value(db, vid)["evidence"])

    def value_evidence(self, vid, delta):
        with self.lock, self._db() as db:
            v = self._value(db, vid)
            db.execute("UPDATE rit_values SET evidence=? WHERE id=?",
                       (v["evidence"] + delta, str(vid)))

    def observe_enactment(self, ritual_id, seq, anxiety_before,
                          anxiety_after, control_before, control_after,
                          cost=0.0, linked_value=None,
                          instrumental_deltas=None):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM rit_rituals WHERE id=?",
                           (str(ritual_id),)).fetchone()
            if r is None:
                db.execute("INSERT INTO rit_rituals(id,seq,linked_value) "
                           "VALUES(?,?,?)",
                           (str(ritual_id), json.dumps(list(seq)),
                            str(linked_value) if linked_value else None))
                r = db.execute("SELECT * FROM rit_rituals WHERE id=?",
                               (str(ritual_id),)).fetchone()
            stored = json.loads(r["seq"])
            same = sum(1 for a, b in zip(seq, stored) if a == b)
            fidelity = same / max(len(seq), len(stored), 1)
            relief = anxiety_before - anxiety_after
            control_gain = control_after - control_before
            n = r["n"] + 1
            relief_ema = r["relief_ema"] + fidelity * (relief
                                                       - r["relief_ema"]) / n
            control_ema = (r["control_ema"]
                           + fidelity * (control_gain
                                         - r["control_ema"]) / n)
            cost_ema = r["cost_ema"] + (cost - r["cost_ema"]) / n
            db.execute("UPDATE rit_rituals SET n=?,relief_ema=?,"
                       "control_ema=?,cost_ema=? WHERE id=?",
                       (n, relief_ema, control_ema, cost_ema,
                        str(ritual_id)))
            if linked_value is not None and cost > 0:
                v = self._value(db, linked_value)
                db.execute("UPDATE rit_values SET evidence=? WHERE id=?",
                           (v["evidence"] + 0.3 * cost * fidelity,
                            str(linked_value)))
            f = self.form(seq, instrumental_deltas)
            return dict(fidelity=fidelity, relief_ema=relief_ema,
                        control_ema=control_ema, form=f,
                        deviation_distress=f["rigidity"]
                        * (1 - fidelity)
                        * (0.5 + (_sigmoid(self._value(
                            db, linked_value)["evidence"])
                            if linked_value else 0.0)))

    def ritual_urge(self, ritual_id, uncertainty):
        with self._db() as db:
            r = db.execute("SELECT * FROM rit_rituals WHERE id=?",
                           (str(ritual_id),)).fetchone()
            if not r:
                return 0.0
            f = self.form(json.loads(r["seq"]))
            return (uncertainty * max(r["relief_ema"], 0.0)
                    * (0.5 + f["form_score"]))

    def evaluate_offer(self, vid, material_gain, symbolic_concession=0.0,
                       other_sacredness=0.0):
        s = self.sacredness(vid)
        g = math.log1p(max(0.0, material_gain))
        accept = ((1 - s) * g - s * (1 + g)
                  + s * symbolic_concession + s * other_sacredness)
        outrage = s * g * (1 - symbolic_concession)
        with self.lock, self._db() as db:
            v = self._value(db, vid)
            db.execute("UPDATE rit_values SET offers=offers+1,"
                       "outrage_ema=? WHERE id=?",
                       (v["outrage_ema"] + 0.2 * (outrage
                                                  - v["outrage_ema"]),
                        str(vid)))
        return dict(accept=accept, outrage=outrage,
                    cleansing_urge=s * (0.5 + outrage), sacredness=s)

    def record_signal(self, observer, vid, cost, compensation=0.0,
                      coercion=0.0, fidelity=1.0, consistency=1.0):
        delta = (cost * (1 - compensation) * (1 - coercion) * fidelity
                 * consistency * (0.5 + self.sacredness(vid)))
        with self.lock, self._db() as db:
            db.execute("INSERT INTO rit_signals VALUES(?,?,?,1) "
                       "ON CONFLICT(observer_id,value_id) DO UPDATE SET "
                       "trust_logit=trust_logit+?,n=n+1",
                       (str(observer), str(vid), delta, delta))
            r = db.execute("SELECT trust_logit FROM rit_signals WHERE "
                           "observer_id=? AND value_id=?",
                           (str(observer), str(vid))).fetchone()
            return r["trust_logit"]

    def meaning_event(self, prediction_error=0.0, goal_progress=0.0,
                      impact_on_others=0.0, discrepancy=0.0):
        with self.lock, self._db() as db:
            m = dict(db.execute("SELECT * FROM rit_meaning WHERE id=1")
                     .fetchone())
            m["coherence"] += 0.2 * ((-prediction_error - discrepancy)
                                     - m["coherence"])
            m["purpose"] += 0.2 * (goal_progress - m["purpose"])
            m["significance"] += 0.2 * (impact_on_others
                                        - m["significance"])
            m["discrepancy"] += 0.2 * (discrepancy - m["discrepancy"])
            db.execute("UPDATE rit_meaning SET coherence=?,purpose=?,"
                       "significance=?,discrepancy=? WHERE id=1",
                       (m["coherence"], m["purpose"], m["significance"],
                        m["discrepancy"]))
            return m

    def reaffirm(self, vid):
        s = self.sacredness(vid)
        with self.lock, self._db() as db:
            m = dict(db.execute("SELECT * FROM rit_meaning WHERE id=1")
                     .fetchone())
            m["significance"] += 0.1 * s
            m["coherence"] += 0.05 * s
            db.execute("UPDATE rit_meaning SET coherence=?,significance=? "
                       "WHERE id=1", (m["coherence"], m["significance"]))
            return m

    def meaning(self):
        with self._db() as db:
            return dict(db.execute("SELECT coherence,purpose,significance,"
                                   "discrepancy FROM rit_meaning WHERE id=1")
                        .fetchone())

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            vals = [r[0] for r in db.execute(
                "SELECT evidence FROM rit_values")]
            sac = [_sigmoid(v) for v in vals]
            return dict(rituals=q("SELECT COUNT(*) FROM rit_rituals"),
                        values=len(vals),
                        mean_sacredness=round(sum(sac) / len(sac), 3)
                        if sac else 0.0,
                        max_sacredness=round(max(sac), 3) if sac else 0.0,
                        offers=q("SELECT COALESCE(SUM(offers),0) "
                                 "FROM rit_values"),
                        meaning={k: round(v, 3) for k, v in
                                 self.meaning().items()},
                        signals=q("SELECT COUNT(*) FROM rit_signals"),
                        neutral=True)
