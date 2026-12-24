"""Forgiveness + trust repair (round 43).

Forgiveness != reconciliation != trust; decisional forgiveness
(renouncing revenge behaviour) != emotional forgiveness (resentment
replaced), hollow forgiveness is representable. Trust is
multidimensional (ability/benevolence/integrity coordinates,
domain-specific); violation type determines repair evidence.
Betrayal asymmetry is learned: diagnosticity from rarity of that
sign of surprise in the lived log, costly good acts diagnose more,
apology words barely move trust. Apology-component weights are
learned per person from measured outcomes, cold start predicts
nothing. Rumination rehearsal rekindles; novel perspective/empathy
metabolises. Forgiving and returning without amends is a doormat
signal, not healing. Denial is never a repair strategy here.
"""
import json, math, sqlite3, statistics, threading

FEATURES = ["responsibility", "remorse", "explanation", "repentance",
            "repair_offer", "request", "empathy_shown", "costly_action"]

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))

class TrustMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS trust_dims(
              person TEXT, domain TEXT, dim TEXT, logodds REAL DEFAULT 0,
              evidence REAL DEFAULT 0, PRIMARY KEY(person,domain,dim));
            CREATE TABLE IF NOT EXISTS trust_interactions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT, domain TEXT,
              ts REAL, expected REAL, observed REAL, err REAL, stakes REAL,
              vuln REAL, cost REAL, dims TEXT);
            CREATE TABLE IF NOT EXISTS ruptures(
              id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT, domain TEXT,
              ts REAL, dims TEXT, harm REAL, intent REAL, resentment REAL,
              rumination REAL, revenge REAL DEFAULT 0,
              decisional REAL DEFAULT 0, emotional REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS repairs(
              id INTEGER PRIMARY KEY AUTOINCREMENT, rupture INTEGER,
              person TEXT, ts REAL, features TEXT, costly REAL,
              outcome REAL);
            CREATE TABLE IF NOT EXISTS repair_model(
              scope TEXT PRIMARY KEY, a TEXT, b TEXT, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def trust(self, person, domain, dims=None):
        with self._db() as db:
            rows = {r["dim"]: r["logodds"] for r in db.execute(
                "SELECT * FROM trust_dims WHERE person=? AND domain=?",
                (person, domain))}
        if not dims:
            dims = {d: 1.0 for d in rows} or {"integrity": 1.0}
        tot = sum(dims.values()) or 1.0
        return round(_sig(sum(w * rows.get(d, 0.0)
                              for d, w in dims.items()) / tot), 4)

    def _diagnosticity(self, db, err, cost):
        n = db.execute("SELECT COUNT(*) FROM trust_interactions").fetchone()[0]
        k = db.execute("SELECT COUNT(*) FROM trust_interactions WHERE "
                       "(err>=0)=?", (1 if err >= 0 else 0,)).fetchone()[0]
        rarity = -math.log((k + 1) / (n + 2)) / math.log(n + 3)
        return (1.0 + rarity) * (1.0 + cost if err > 0 else 1.0)

    def observe(self, person, domain, dims, observed, stakes=1.0, vuln=1.0,
                cost=0.0, expected=None, ts=0.0):
        before = self.trust(person, domain, dims)
        exp = before if expected is None else expected
        err = observed - exp
        with self.lock, self._db() as db:
            delta = stakes * vuln * err * self._diagnosticity(
                db, err, _clip(cost))
            for d, w in dims.items():
                db.execute("INSERT INTO trust_dims VALUES(?,?,?,?,?) "
                           "ON CONFLICT(person,domain,dim) DO UPDATE SET "
                           "logodds=logodds+excluded.logodds,"
                           "evidence=evidence+excluded.evidence",
                           (person, domain, d, w * delta, abs(w * delta)))
            db.execute("INSERT INTO trust_interactions(person,domain,ts,"
                       "expected,observed,err,stakes,vuln,cost,dims) "
                       "VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (person, domain, ts, exp, observed, err, stakes,
                        vuln, cost, json.dumps(dims)))
        return {"before": before, "after": self.trust(person, domain, dims),
                "err": round(err, 3)}

    def rupture(self, person, domain, dims, harm, intent, surprise, ts=0.0):
        resent = _clip(harm) * math.sqrt(_clip(intent) * _clip(surprise))
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO ruptures(person,domain,ts,dims,harm,intent,"
                "resentment,rumination,revenge) VALUES(?,?,?,?,?,?,?,?,?)",
                (person, domain, ts, json.dumps(dims), harm, intent,
                 resent, resent, resent))
            return cur.lastrowid

    def _rupture(self, db, rid):
        return dict(db.execute("SELECT * FROM ruptures WHERE id=?",
                               (rid,)).fetchone())

    def _save(self, db, r):
        db.execute("UPDATE ruptures SET resentment=?,rumination=?,revenge=?,"
                   "decisional=?,emotional=? WHERE id=?",
                   (r["resentment"], r["rumination"], r["revenge"],
                    r["decisional"], r["emotional"], r["id"]))

    def _tau(self, db, person):
        ts = [r[0] for r in db.execute(
            "SELECT ts FROM trust_interactions WHERE person=? ORDER BY ts",
            (person,))]
        gaps = [b - a for a, b in zip(ts, ts[1:]) if b > a]
        return statistics.median(gaps) if gaps else 1.0

    def revisit(self, rid, dt=0.0, rehearsal=0.0, novel_perspective=0.0,
                empathy=0.0, positive_affect=0.0):
        with self.lock, self._db() as db:
            r = self._rupture(db, rid)
            r["rumination"] *= math.exp(-dt / self._tau(db, r["person"]))
            r["rumination"] += (_clip(rehearsal) * r["resentment"]
                                * (1 - _clip(novel_perspective)))
            r["rumination"] *= math.exp(-_clip(empathy)
                                        * _clip(novel_perspective))
            r["revenge"] = _clip(r["rumination"])
            pa = _clip(positive_affect)
            r["emotional"] = pa / (pa + r["resentment"]) \
                if pa + r["resentment"] > 0 else 0.0
            self._save(db, r)
        return {k: round(v, 3) if isinstance(v, float) else v
                for k, v in r.items() if k not in ("dims",)}

    def decide_forgive(self, rid, commitment):
        with self.lock, self._db() as db:
            r = self._rupture(db, rid)
            r["decisional"] = _clip(commitment)
            self._save(db, r)
        return {"decisional": r["decisional"],
                "revenge_behaviour": round(r["revenge"]
                                           * (1 - r["decisional"]), 3),
                "resentment": round(r["resentment"], 3),
                "emotional": round(r["emotional"], 3)}

    def _model(self, db, scope):
        row = db.execute("SELECT * FROM repair_model WHERE scope=?",
                         (scope,)).fetchone()
        if row:
            return json.loads(row["a"]), json.loads(row["b"]), row["n"]
        n = len(FEATURES)
        return [[0.0] * n for _ in range(n)], [0.0] * n, 0

    def learned_weights(self, person):
        n = len(FEATURES)
        A = [[0.0] * n for _ in range(n)]; b = [0.0] * n
        with self._db() as db:
            for scope in ("__pooled__", person):
                a, bb, _ = self._model(db, scope)
                for i in range(n):
                    b[i] += bb[i]
                    for j in range(n):
                        A[i][j] += a[i][j]
        for i in range(n):
            A[i][i] += 1.0
        M = [row[:] + [b[i]] for i, row in enumerate(A)]
        for c in range(n):
            p = max(range(c, n), key=lambda r: abs(M[r][c]))
            M[c], M[p] = M[p], M[c]
            for r in range(n):
                if r != c and M[c][c]:
                    f = M[r][c] / M[c][c]
                    for k in range(c, n + 1):
                        M[r][k] -= f * M[c][k]
        return {FEATURES[i]: round(M[i][n] / M[i][i] if M[i][i] else 0.0, 3)
                for i in range(n)}

    def repair_attempt(self, rid, features, costly=0.0, ts=0.0):
        with self.lock, self._db() as db:
            r = self._rupture(db, rid)
        w = self.learned_weights(r["person"])
        x = [_clip(features.get(f, 0.0)) for f in FEATURES]
        predicted = sum(w[f] * x[i] for i, f in enumerate(FEATURES))
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO repairs(rupture,person,ts,features,"
                             "costly) VALUES(?,?,?,?,?)",
                             (rid, r["person"], ts, json.dumps(x), costly))
            rep_id = cur.lastrowid
            if predicted > 0:
                r["resentment"] *= math.exp(-predicted)
                self._save(db, r)
        if costly > 0:
            self.observe(r["person"], r["domain"], json.loads(r["dims"]),
                         1.0, cost=_clip(costly), ts=ts)
        return {"repair_id": rep_id, "predicted_relief": round(predicted, 3)}

    def repair_outcome(self, repair_id, kept, relief, reengaged):
        with self.lock, self._db() as db:
            row = dict(db.execute("SELECT * FROM repairs WHERE id=?",
                                  (repair_id,)).fetchone())
            x = json.loads(row["features"])
            y = (_clip(kept) + _clip(relief) + _clip(reengaged)) / 3
            for scope in ("__pooled__", row["person"]):
                A, b, n = self._model(db, scope)
                for i in range(len(x)):
                    b[i] += x[i] * y
                    for j in range(len(x)):
                        A[i][j] += x[i] * x[j]
                db.execute("INSERT INTO repair_model VALUES(?,?,?,?) "
                           "ON CONFLICT(scope) DO UPDATE SET a=excluded.a,"
                           "b=excluded.b,n=excluded.n",
                           (scope, json.dumps(A), json.dumps(b), n + 1))
            db.execute("UPDATE repairs SET outcome=? WHERE id=?",
                       (y, repair_id))
            r = self._rupture(db, row["rupture"])
            r["resentment"] *= math.exp(-y)
            r["rumination"] *= math.exp(-y)
            self._save(db, r)
        return {"outcome": round(y, 3)}

    def safety_evidence(self, rid):
        with self._db() as db:
            r = self._rupture(db, rid)
            mass = sum(row[0] * row[1] for row in db.execute(
                "SELECT cost,stakes FROM trust_interactions WHERE person=? "
                "AND domain=? AND ts>? AND err>0 AND cost>0",
                (r["person"], r["domain"], r["ts"])))
        return round(mass / (mass + r["harm"]), 3) if mass + r["harm"] > 0 else 0.0

    def reconciliation(self, rid):
        with self._db() as db:
            r = self._rupture(db, rid)
        t = self.trust(r["person"], r["domain"], json.loads(r["dims"]))
        s = self.safety_evidence(rid)
        return {"trust": t, "safety": s,
                "readiness": round(math.sqrt(t * s), 3),
                "decisional": r["decisional"],
                "emotional": round(r["emotional"], 3),
                "resentment": round(r["resentment"], 3)}

    def doormat_signal(self, rid, resumed_vulnerability):
        with self._db() as db:
            r = self._rupture(db, rid)
        return round(r["decisional"] * _clip(resumed_vulnerability)
                     * (1 - self.safety_evidence(rid)), 3)

    def revenge_act(self, rid, expected_relief, actual_relief):
        with self.lock, self._db() as db:
            r = self._rupture(db, rid)
            r["rumination"] += r["resentment"] * (1 - _clip(actual_relief))
            r["revenge"] = _clip(r["rumination"])
            self._save(db, r)
        return {"forecast_error": round(_clip(expected_relief)
                                        - _clip(actual_relief), 3),
                "rumination": round(r["rumination"], 3)}

    def self_forgiveness(self, soothing, responsibility, amends_costly, kept):
        genuine = (_clip(responsibility) * _clip(amends_costly)
                   * _clip(kept)) ** (1 / 3)
        return {"genuine": round(genuine, 3),
                "pseudo": round(max(0.0, _clip(soothing) - genuine), 3)}

    def stats(self):
        with self._db() as db:
            people = db.execute("SELECT COUNT(DISTINCT person) FROM "
                                "trust_dims").fetchone()[0]
            ruptures = db.execute("SELECT COUNT(*) FROM ruptures").fetchone()[0]
        return {"people_modelled": people, "ruptures": ruptures}
