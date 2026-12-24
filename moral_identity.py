"""Moral identity + dynamics. Functional analogue only; never felt guilt.
Hard veto lives in moral.py and is checked FIRST; this module returns no
permission -- only scrutiny >= 1, urges, and preferences among permissible
options. Disengagement signals are warning channels only, never tools to
rationalise harm. All weights zero-start and learned; opaque IDs, numeric.

Internalisation (being moral is central) is inferred from private costly
acts; symbolisation (displaying it) from public cheap display; their gap
under wiggle room is the hypocrisy signature. Licensing vs consistency is
contested in the literature, so the sign is learned from own act sequences
and never assumed. Cleansing pressure after transgression is discharged by
repair/compensation, not by time. Moral circle: rights and obligation are
separate learned channels; obligation-weighted breadth is the radius.
Concern sensitivities are learned weights over opaque IDs, never preset
foundations. Dumbfounding only lowers confidence. Restorative vs
retributive preference is learned from lived outcomes and can flip.
"""
import math, sqlite3, threading, time

def _t(x): return math.tanh(x)
def _s(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))

class MoralIdentityMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS morid_state(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS morid_acts(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, cost REAL,
              audience REAL, wiggle REAL, moral INT, credit_before REAL);
            CREATE TABLE IF NOT EXISTS morid_weights(
              kind TEXT, key TEXT, w REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(kind,key));
            CREATE TABLE IF NOT EXISTS morid_targets(
              target TEXT PRIMARY KEY, rights REAL DEFAULT 0,
              obligation REAL DEFAULT 0, help_cost REAL DEFAULT 0,
              n INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _get(self, db, k):
        r = db.execute("SELECT v FROM morid_state WHERE k=?", (k,)).fetchone()
        return r[0] if r else 0.0

    def _add(self, db, k, dv):
        db.execute("INSERT INTO morid_state(k,v,n) VALUES(?,?,1) "
                   "ON CONFLICT(k) DO UPDATE SET v=v+?, n=n+1", (k, dv, dv))

    def _set(self, db, k, v):
        db.execute("INSERT INTO morid_state(k,v,n) VALUES(?,?,1) "
                   "ON CONFLICT(k) DO UPDATE SET v=?, n=n+1", (k, v, v))

    def _w(self, db, kind, key):
        r = db.execute("SELECT w FROM morid_weights WHERE kind=? AND key=?",
                       (kind, str(key))).fetchone()
        return r[0] if r else 0.0

    def _learn(self, db, kind, key, grad, lr=0.1):
        w = self._w(db, kind, key)
        db.execute("INSERT INTO morid_weights(kind,key,w,n) VALUES(?,?,?,1) "
                   "ON CONFLICT(kind,key) DO UPDATE SET w=?, n=n+1",
                   (kind, str(key), lr * grad, w + lr * grad))

    def record_act(self, cost, audience, moral, wiggle=0.0):
        with self.lock, self._db() as db:
            credit = self._get(db, "credit")
            sign = 1.0 if moral else -1.0
            self._add(db, "int_ev", sign * cost * (1 - audience))
            self._add(db, "sym_ev", sign * audience * (1 - cost))
            self._add(db, "hyp_ev",
                      (audience - (1 - audience)) * sign * (0.5 + wiggle))
            p_lapse = _s(self._w(db, "seq", "credit") * credit)
            self._learn(db, "seq", "credit",
                        credit * ((0 if moral else 1) - p_lapse))
            if not moral:
                self._add(db, "cleanse", cost + wiggle)
            else:
                cur = self._get(db, "cleanse")
                self._add(db, "cleanse", -min(cur, cost))
            # credit decays and is capped: moral credit is not a bank
            # balance that grows without bound
            new_credit = 0.9 * credit + (cost if moral else -cost)
            self._set(db, "credit", max(-3.0, min(3.0, new_credit)))
            db.execute("INSERT INTO morid_acts(ts,cost,audience,wiggle,"
                       "moral,credit_before) VALUES(?,?,?,?,?,?)",
                       (time.time(), cost, audience, wiggle, int(moral), credit))
            return self._identity(db)

    def _identity(self, db):
        i, s, h = (self._get(db, k) for k in ("int_ev", "sym_ev", "hyp_ev"))
        credit = self._get(db, "credit")
        return dict(internalisation=round(_t(i), 3),
                    symbolisation=round(_t(s), 3),
                    hypocrisy_gap=round(_t(h), 3),
                    credit=round(credit, 3),
                    licensing_pressure=round(
                        self._w(db, "seq", "credit") * credit, 3),
                    cleansing_urge=round(_t(self._get(db, "cleanse")), 3))

    def identity(self):
        with self._db() as db:
            return self._identity(db)

    def disengagement_risk(self, signals):
        with self._db() as db:
            z = sum(self._w(db, "diseng", k) * v for k, v in signals.items())
        risk = _s(z) if z else 0.0
        return dict(risk=round(risk, 3),
                    scrutiny_multiplier=round(1.0 + risk, 3),
                    veto_relaxed=False)

    def record_disengagement_outcome(self, signals, harm_followed):
        with self.lock, self._db() as db:
            z = sum(self._w(db, "diseng", k) * v for k, v in signals.items())
            err = harm_followed - _s(z)
            for k, v in signals.items():
                self._learn(db, "diseng", k, err * v)

    def record_concern_violation(self, concern_id, distress, sanctioned):
        with self.lock, self._db() as db:
            pred = _s(self._w(db, "concern", concern_id))
            self._learn(db, "concern", concern_id,
                        (max(distress, sanctioned) - pred))
            return round(_s(self._w(db, "concern", concern_id)), 3)

    def dumbfounding(self, condemnation, reasons_strength, harm_belief):
        idx = condemnation * (1 - reasons_strength) * (1 - harm_belief)
        return dict(index=round(idx, 3),
                    confidence_factor=round(1 - idx, 3),
                    reexamine=idx > 0.5)

    def record_target(self, target, rights, obligation, help_cost=0.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM morid_targets WHERE target=?",
                           (str(target),)).fetchone()
            if r is None:
                db.execute("INSERT INTO morid_targets VALUES(?,?,?,?,1)",
                           (str(target), rights, obligation, help_cost))
            else:
                n = r["n"] + 1
                db.execute("UPDATE morid_targets SET rights=?,obligation=?,"
                           "help_cost=?,n=? WHERE target=?",
                           (r["rights"] + (rights - r["rights"]) / n,
                            r["obligation"] + (obligation - r["obligation"]) / n,
                            r["help_cost"] + help_cost, n, str(target)))

    def circle(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM morid_targets").fetchall()
        if not rows:
            return dict(radius=0.0, symbolic=0.0, targets=0)
        return dict(radius=round(sum(r["obligation"] for r in rows)
                                 / len(rows), 3),
                    symbolic=round(sum(r["rights"] for r in rows)
                                   / len(rows), 3),
                    targets=len(rows))

    def record_justice(self, features, satisfaction, repeat_harm):
        y = satisfaction - repeat_harm
        with self.lock, self._db() as db:
            pred = sum(self._w(db, "justice", k) * v
                       for k, v in features.items())
            for k, v in features.items():
                self._learn(db, "justice", k, (y - pred) * v)
            return round(y - pred, 3)

    def justice_score(self, features):
        with self._db() as db:
            return round(sum(self._w(db, "justice", k) * v
                             for k, v in features.items()), 3)

    def courage_score(self, severity, responsibility, efficacy, risk,
                      bystanders=0, ambiguity=0.0):
        ident = self.identity()["internalisation"]
        with self._db() as db:
            w = lambda k: self._w(db, "courage", k)
            z = (w("severity") * severity + w("resp") * responsibility
                 + w("eff") * efficacy + w("risk") * risk
                 + w("ident") * ident
                 + w("diff") * ambiguity * math.log1p(bystanders))
        return round(_s(z), 3)

    def record_courage_outcome(self, feats, intervened):
        with self.lock, self._db() as db:
            z = sum(self._w(db, "courage", k) * v for k, v in feats.items())
            err = intervened - _s(z)
            for k, v in feats.items():
                self._learn(db, "courage", k, err * v)

    def stats(self):
        with self._db() as db:
            acts = db.execute("SELECT COUNT(*) FROM morid_acts").fetchone()[0]
            ident = self._identity(db)
        return dict(acts=acts, **ident, circle=self.circle(),
                    veto_relaxed=False)
