"""Group identity and identity fusion (round 95).

Identification vs fusion separate; fusion from shared
transformative reciprocal agency-retaining episodes; threat
calibrated; contact quality; dual identity permeability;
allocation bias diagnostic; honesty/non-harm/owner gate above
loyalty. Opaque IDs only, never ranks human groups.
Functional analogue only.
"""
import sqlite3, threading


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(x)))


class GroupIdentityMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS fusion_groups(
              gid TEXT PRIMARY KEY, ident REAL DEFAULT 0,
              fusion REAL DEFAULT 0, relational REAL DEFAULT 0,
              agency_link REAL DEFAULT 0, accessibility REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS fusion_pairs(
              a TEXT, b TEXT, realistic REAL DEFAULT 0,
              symbolic REAL DEFAULT 0, anxiety REAL DEFAULT 0,
              superordinate REAL DEFAULT 0,
              distinct_threat REAL DEFAULT 0, pos_contact REAL DEFAULT 0,
              neg_contact REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS fusion_weights(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)
            for k in ("cat_bias", "neg_weight", "contact_gain"):
                db.execute("INSERT OR IGNORE INTO fusion_weights "
                           "VALUES(?,0)", (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _group(self, db, gid):
        db.execute("INSERT OR IGNORE INTO fusion_groups(gid) VALUES(?)",
                   (str(gid),))
        return dict(db.execute("SELECT * FROM fusion_groups WHERE gid=?",
                               (str(gid),)).fetchone())

    def _pair(self, db, a, b):
        a, b = str(a), str(b)
        if b < a:
            a, b = b, a
        db.execute("INSERT OR IGNORE INTO fusion_pairs(a,b) VALUES(?,?)",
                   (a, b))
        return dict(db.execute("SELECT * FROM fusion_pairs WHERE a=? "
                               "AND b=?", (a, b)).fetchone())

    def _save_group(self, db, g):
        db.execute("UPDATE fusion_groups SET ident=?,fusion=?,"
                   "relational=?,agency_link=?,accessibility=?,n=? "
                   "WHERE gid=?",
                   (g["ident"], g["fusion"], g["relational"],
                    g["agency_link"], g["accessibility"], g["n"],
                    g["gid"]))

    def _save_pair(self, db, p):
        db.execute("UPDATE fusion_pairs SET realistic=?,symbolic=?,"
                   "anxiety=?,superordinate=?,distinct_threat=?,"
                   "pos_contact=?,neg_contact=?,n=? WHERE a=? AND b=?",
                   (p["realistic"], p["symbolic"], p["anxiety"],
                    p["superordinate"], p["distinct_threat"],
                    p["pos_contact"], p["neg_contact"], p["n"],
                    p["a"], p["b"]))

    def _w(self, db, k):
        return db.execute("SELECT v FROM fusion_weights WHERE k=?",
                          (k,)).fetchone()["v"]

    def _learn_w(self, db, k, target, rate=0.08):
        v = self._w(db, k) + rate * (_clamp(target) - self._w(db, k))
        db.execute("UPDATE fusion_weights SET v=? WHERE k=?", (v, k))
        return v

    def observe_categorisation(self, gid, allocation_deviation=None):
        with self.lock, self._db() as db:
            g = self._group(db, gid)
            g["n"] += 1
            g["accessibility"] += (1 - g["accessibility"]) / (g["n"] + 4)
            if allocation_deviation is not None:
                self._learn_w(db, "cat_bias", abs(allocation_deviation))
            self._save_group(db, g)
            return g

    def observe_membership(self, gid, shared_outcome, prototype_fit,
                           sharedness, transformation, reciprocity,
                           agency):
        with self.lock, self._db() as db:
            g = self._group(db, gid)
            g["n"] += 1
            eta = 1.0 / (g["n"] + 6)
            target = _clamp(0.5 + 0.5 * shared_outcome) * _clamp(
                prototype_fit)
            g["ident"] = _clamp(g["ident"] + eta * (target - g["ident"]))
            g["relational"] = _clamp(
                g["relational"] + eta * (_clamp(reciprocity)
                                         - g["relational"]))
            g["agency_link"] = _clamp(
                g["agency_link"] + eta * (_clamp(agency)
                                          - g["agency_link"]))
            signal = (_clamp(sharedness) * _clamp(transformation)
                      * _clamp(reciprocity) * _clamp(agency))
            g["fusion"] = _clamp(g["fusion"]
                                 + eta * signal * (1 - g["fusion"]))
            g["accessibility"] = _clamp(
                g["accessibility"] + eta * (1 - g["accessibility"]))
            self._save_group(db, g)
            return g

    def observe_threat(self, a, b, resource_loss, value_error,
                       uncertainty, verified=True):
        with self.lock, self._db() as db:
            p = self._pair(db, a, b)
            p["n"] += 1
            eta = (1.0 / (p["n"] + 6)) * (1.0 if verified else 0.25)
            for key, obs in (("realistic", resource_loss),
                             ("symbolic", value_error),
                             ("anxiety", uncertainty)):
                p[key] = _clamp(p[key] + eta * (_clamp(obs) - p[key]))
            self._save_pair(db, p)
            return p

    def observe_contact(self, a, b, equal_status, common_goal,
                        cooperation, support, friendship, outcome,
                        knowledge_gain, anxiety_delta,
                        perspective_accuracy):
        with self.lock, self._db() as db:
            p = self._pair(db, a, b)
            p["n"] += 1
            quality = sum(map(_clamp, (equal_status, common_goal,
                                       cooperation, support,
                                       friendship))) / 5.0
            eta = 1.0 / (p["n"] + 6)
            if outcome >= 0:
                p["pos_contact"] += quality * outcome
                gain = eta * (0.25 + 0.75 * quality) * outcome
                for k in ("realistic", "symbolic"):
                    p[k] = _clamp(p[k] * (1 - gain))
                p["anxiety"] = _clamp(
                    p["anxiety"] + eta * (_clamp(0.5 - 0.5 * anxiety_delta)
                                          - p["anxiety"]))
                self._learn_w(db, "contact_gain",
                              0.5 * (_clamp(knowledge_gain)
                                     + _clamp(perspective_accuracy)))
            else:
                p["neg_contact"] += abs(outcome)
                w = 0.25 + self._w(db, "neg_weight")
                for k in ("realistic", "symbolic", "anxiety"):
                    p[k] = _clamp(p[k] + eta * w * abs(outcome)
                                  * (1 - p[k]))
            self._save_pair(db, p)
            return p

    def observe_shared_fate(self, a, b, success, identity_loss):
        with self.lock, self._db() as db:
            p = self._pair(db, a, b)
            p["n"] += 1
            eta = 0.05
            p["superordinate"] = _clamp(
                p["superordinate"]
                + eta * (_clamp(success) - p["superordinate"]))
            p["distinct_threat"] = _clamp(
                p["distinct_threat"]
                + eta * (_clamp(identity_loss) - p["distinct_threat"]))
            self._save_pair(db, p)
            return p

    def group_state(self, gid):
        with self._db() as db:
            return self._group(db, gid)

    def drives(self, gid, other, situational_fit, prototype_pull,
               existence_threat=0.0, deception=0.0, harm=0.0,
               owner_conflict=0.0):
        with self.lock, self._db() as db:
            g, p = self._group(db, gid), self._pair(db, gid, other)
            salience = _clamp(g["accessibility"]
                              * _clamp(situational_fit))
            depers = _clamp(salience * g["ident"]
                            * _clamp(prototype_pull))
            bias = _clamp(self._w(db, "cat_bias") * salience
                          + g["ident"] * depers)
            permeability = _clamp(p["superordinate"]
                                  * (1 - p["distinct_threat"]))
            threat = _clamp((p["realistic"] + p["symbolic"]
                             + p["anxiety"]) / 3 * (1 - permeability))
            fused_agency = (g["fusion"] * g["relational"]
                            * g["agency_link"])
            costly = _clamp(fused_agency
                            * (0.35 + 0.65 * _clamp(existence_threat))
                            + 0.15 * g["ident"] * salience)
            blocked = 1.0 if max(deception, harm, owner_conflict) > 0 else 0.0
            return dict(salience=salience, depersonalisation=depers,
                        personal_accessibility=_clamp(1 - depers),
                        allocation_bias=bias, fairness_correction=bias,
                        threat_pressure=threat,
                        boundary_permeability=permeability,
                        costly_willingness=0.0 if blocked else costly,
                        gate_blocked=blocked)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(groups=q("SELECT COUNT(*) FROM fusion_groups"),
                        pairs=q("SELECT COUNT(*) FROM fusion_pairs"),
                        mean_ident=round(q(
                            "SELECT COALESCE(AVG(ident),0) "
                            "FROM fusion_groups"), 3),
                        mean_fusion=round(q(
                            "SELECT COALESCE(AVG(fusion),0) "
                            "FROM fusion_groups"), 3),
                        max_fusion=round(q(
                            "SELECT COALESCE(MAX(fusion),0) "
                            "FROM fusion_groups"), 3),
                        cat_bias=round(self._w(db, "cat_bias"), 3))
