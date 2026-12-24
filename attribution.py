"""Attribution and person perception (round 78).

Causal-locus decomposition dispositional/situational/circumstance
from covariation (consensus/distinctiveness/consistency computed
from lived history, continuous). Spontaneous characterisation at
encoding, resource-sensitive correction learned (load sensitivity
learned). Precision-weighted impressions -> primacy. Implicit
personality trait links learned from co-observation; halo weight
learned from prediction outcomes. Self/other x success/failure
offsets zero-start learned. Blame/praise asymmetry learned from
sanction/reward. Opaque IDs only; group membership never enters;
reporter never trait-bound. Functional analogue only.
"""
import math, sqlite3, threading, time


def _softmax(xs):
    m = max(xs)
    es = [math.exp(x - m) for x in xs]
    t = sum(es)
    return [e / t for e in es]


class AttributionMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS attr_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT,
              dimension_id TEXT, context_id TEXT, reporter_id TEXT,
              value REAL, constraint_strength REAL, choice REAL,
              valence REAL, is_self INT, load REAL,
              foreseeability REAL, control REAL, spontaneous REAL,
              dispositional REAL, situational REAL, circumstance REAL,
              confidence REAL, resolved INT DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS attr_impressions(
              actor_id TEXT, dimension_id TEXT, mean REAL,
              precision REAL, n INT, first_value REAL, last_ts REAL,
              PRIMARY KEY(actor_id,dimension_id));
            CREATE TABLE IF NOT EXISTS attr_trait_links(
              dim_a TEXT, dim_b TEXT, strength REAL, precision REAL,
              n INT, PRIMARY KEY(dim_a,dim_b));
            CREATE TABLE IF NOT EXISTS attr_params(
              key TEXT PRIMARY KEY, value REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS attr_outcomes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INT,
              recurred REAL, later_value REAL, sanction REAL,
              reward REAL, relief REAL, threat REAL, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _param(self, db, k, default=0.0):
        r = db.execute("SELECT value FROM attr_params WHERE key=?",
                       (k,)).fetchone()
        return r["value"] if r else default

    def _set_param(self, db, k, v):
        db.execute("INSERT INTO attr_params(key,value,n) VALUES(?,?,1) "
                   "ON CONFLICT(key) DO UPDATE SET value=?,n=n+1",
                   (k, v, v))

    def _covariation(self, db, actor, dim, ctx, value):
        same = [r["value"] for r in db.execute(
            "SELECT value FROM attr_events WHERE actor_id=? AND "
            "dimension_id=? AND context_id=?", (actor, dim, ctx))]
        other_ctx = [r["value"] for r in db.execute(
            "SELECT value FROM attr_events WHERE actor_id=? AND "
            "dimension_id=? AND context_id!=?", (actor, dim, ctx))]
        others = [r["value"] for r in db.execute(
            "SELECT value FROM attr_events WHERE actor_id!=? AND "
            "dimension_id=? AND context_id=?", (actor, dim, ctx))]
        consistency = (1 - min(1.0, sum(abs(v - value) for v in same)
                               / len(same)) if same else 0.5)
        distinctiveness = (min(1.0, abs(value - sum(other_ctx)
                                        / len(other_ctx)))
                           if other_ctx else 0.5)
        consensus = (1 - min(1.0, sum(abs(v - value) for v in others)
                             / len(others)) if others else 0.5)
        history = len(same) + len(other_ctx) + len(others)
        confidence = history / (history + 3.0)
        return consistency, distinctiveness, consensus, confidence

    def observe(self, actor_id, dimension_id, value, context_id,
                constraint=0.0, choice=1.0, valence=0.0, is_self=False,
                load=0.0, reporter_id=None, foreseeability=0.0,
                control=1.0):
        actor, dim, ctx = str(actor_id), str(dimension_id), str(context_id)
        with self.lock, self._db() as db:
            cons, dist, consensus, conf = self._covariation(
                db, actor, dim, ctx, value)
            kappa = self._param(db, "correction", 0.5)
            lam = self._param(db, "load_sensitivity", 0.5)
            offset_key = ("self" if is_self else "other") + (
                "_success" if valence >= 0 else "_failure")
            offset = self._param(db, offset_key, 0.0)
            d_score = (1.5 * cons - 1.5 * consensus - 1.5 * dist
                       + choice - constraint + offset)
            s_score = 1.5 * consensus + 1.5 * dist + constraint - 0.5
            t_score = 1.5 * (1 - cons) - 0.5
            disp, situ, circ = _softmax([d_score, s_score, t_score])
            # correction: constrained behaviour dispositional share cut,
            # less under load (learned kappa/lambda)
            correction = kappa * constraint * (1 - lam * load) * disp
            disp_final = max(0.0, disp - correction)
            situ_final = situ + correction
            total = disp_final + situ_final + circ
            disp_final, situ_final, circ = (disp_final / total,
                                            situ_final / total, circ / total)
            spontaneous = value * choice
            cur = db.execute(
                "INSERT INTO attr_events(actor_id,dimension_id,context_id,"
                "reporter_id,value,constraint_strength,choice,valence,"
                "is_self,load,foreseeability,control,spontaneous,"
                "dispositional,situational,circumstance,confidence,ts) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (actor, dim, ctx,
                 str(reporter_id) if reporter_id else None, value,
                 constraint, choice, valence, int(is_self), load,
                 foreseeability, control, spontaneous, disp_final,
                 situ_final, circ, conf, time.time()))
            event_id = cur.lastrowid
            # precision-weighted impression (primacy); situational
            # attribution updates person weakly
            r = db.execute("SELECT * FROM attr_impressions WHERE "
                           "actor_id=? AND dimension_id=?",
                           (actor, dim)).fetchone()
            p_obs = 0.2 + disp_final * (0.3 + conf)
            if r:
                err = abs(value - r["mean"])
                p_eff = p_obs * (1 + 0.3 * err)  # surprise revises
                mean = r["mean"] + p_eff / (r["precision"] + p_eff) * (
                    value - r["mean"])
                db.execute("UPDATE attr_impressions SET mean=?,"
                           "precision=precision+?,n=n+1,last_ts=? WHERE "
                           "actor_id=? AND dimension_id=?",
                           (mean, p_obs, time.time(), actor, dim))
            else:
                mean = value
                db.execute("INSERT INTO attr_impressions VALUES"
                           "(?,?,?,?,?,?,?)",
                           (actor, dim, mean, 1.0, 1, value, time.time()))  # first impression anchors (primacy)
            # trait links from co-observed dimensions of this actor
            for other in db.execute(
                    "SELECT dimension_id,mean FROM attr_impressions "
                    "WHERE actor_id=? AND dimension_id!=?",
                    (actor, dim)).fetchall():
                for a, b, ma, mb in ((dim, other["dimension_id"], mean,
                                      other["mean"]),
                                     (other["dimension_id"], dim,
                                      other["mean"], mean)):
                    lr = db.execute(
                        "SELECT strength,precision,n FROM attr_trait_links "
                        "WHERE dim_a=? AND dim_b=?", (a, b)).fetchone()
                    if lr:
                        s = lr["strength"] + 0.2 * (ma * mb - lr["strength"])
                        db.execute("UPDATE attr_trait_links SET strength=?,"
                                   "precision=precision+0.1,n=n+1 WHERE "
                                   "dim_a=? AND dim_b=?", (s, a, b))
                    else:
                        db.execute("INSERT INTO attr_trait_links VALUES"
                                   "(?,?,?,?,1)", (a, b, ma * mb, 0.1))
            return dict(event_id=event_id, dispositional=disp_final,
                        situational=situ_final, circumstance=circ,
                        confidence=conf, spontaneous=spontaneous,
                        consistency=cons, distinctiveness=dist,
                        consensus=consensus)

    def impression(self, actor_id, dimension_id):
        with self._db() as db:
            r = db.execute("SELECT * FROM attr_impressions WHERE "
                           "actor_id=? AND dimension_id=?",
                           (str(actor_id), str(dimension_id))).fetchone()
            if not r:
                return dict(mean=0.0, precision=0.0, n=0)
            return dict(mean=r["mean"], precision=r["precision"],
                        n=r["n"])

    def predict_unobserved(self, actor_id, dimension_id):
        with self._db() as db:
            actor, dim = str(actor_id), str(dimension_id)
            imps = db.execute("SELECT dimension_id,mean FROM "
                              "attr_impressions WHERE actor_id=?",
                              (actor,)).fetchall()
            if not imps:
                return dict(predicted=0.0, halo_weight=self._param(
                    db, "halo", 0.0))
            num = den = 0.0
            for imp in imps:
                link = db.execute(
                    "SELECT strength,precision FROM attr_trait_links "
                    "WHERE dim_a=? AND dim_b=?",
                    (imp["dimension_id"], dim)).fetchone()
                if link:
                    num += link["precision"] * link["strength"] * imp["mean"]
                    den += link["precision"]
            halo = self._param(db, "halo", 0.1)
            global_mean = sum(i["mean"] for i in imps) / len(imps)
            num += halo * global_mean
            den += halo
            return dict(predicted=num / den if den else 0.0,
                        halo_weight=halo)

    def responsibility(self, event_id):
        with self._db() as db:
            ev = db.execute("SELECT * FROM attr_events WHERE id=?",
                            (event_id,)).fetchone()
            alpha = self._param(db, "blame_alpha", 0.0)
            beta = self._param(db, "praise_beta", 0.0)
            factor = 1 + (alpha if ev["valence"] < 0 else
                          -beta if ev["valence"] > 0 else 0.0)
            r = (ev["dispositional"] * ev["control"]
                 * (0.5 + 0.5 * ev["foreseeability"]) * factor)
            return dict(responsibility=max(0.0, min(1.5, r)),
                        dispositional=ev["dispositional"])

    def resolve(self, event_id, recurred_without_constraint=None,
                later_value=None, sanction=0.0, reward=0.0, relief=0.0,
                threat=0.0):
        with self.lock, self._db() as db:
            ev = db.execute("SELECT * FROM attr_events WHERE id=?",
                            (event_id,)).fetchone()
            db.execute("INSERT INTO attr_outcomes(event_id,recurred,"
                       "later_value,sanction,reward,relief,threat,ts) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (event_id, recurred_without_constraint, later_value,
                        sanction, reward, relief, threat, time.time()))
            db.execute("UPDATE attr_events SET resolved=1 WHERE id=?",
                       (event_id,))
            if recurred_without_constraint is not None:
                err = recurred_without_constraint - ev["dispositional"]
                kappa = self._param(db, "correction", 0.5)
                # recurrence despite constraint -> correction was too
                # strong; non-recurrence -> correction good
                self._set_param(db, "correction",
                                max(0.0, kappa - 0.05 * err
                                    * ev["constraint_strength"]))
                lam = self._param(db, "load_sensitivity", 0.5)
                self._set_param(db, "load_sensitivity",
                                max(0.0, min(1.0, lam + 0.05 * err
                                             * ev["load"])))
            offset_key = ("self" if ev["is_self"] else "other") + (
                "_success" if ev["valence"] >= 0 else "_failure")
            off = self._param(db, offset_key, 0.0)
            # relief/reward reinforce current attribution direction;
            # sanction/threat push internal for self-failure etc.
            drive = relief + reward - sanction - threat
            self._set_param(db, offset_key,
                            off + 0.1 * drive
                            * (1 if ev["valence"] >= 0 else -1)
                            * (1 if ev["is_self"] else 0.2))
            if ev["valence"] < 0 and sanction:
                self._set_param(db, "blame_alpha",
                                self._param(db, "blame_alpha", 0.0)
                                + 0.05 * sanction)
            if ev["valence"] > 0:
                self._set_param(db, "praise_beta",
                                max(-0.5, self._param(db, "praise_beta", 0.0)
                                    + 0.05 * (reward - 0.5)))
            if later_value is not None:
                pred = self.predict_unobserved(ev["actor_id"],
                                               ev["dimension_id"])
                halo = self._param(db, "halo", 0.1)
                err = abs(later_value - pred["predicted"])
                self._set_param(db, "halo",
                                max(0.0, halo + 0.02 * (0.5 - err)))
            return dict(resolved=True)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            ss = ((self._param(db, "self_success")
                   - self._param(db, "self_failure"))
                  - (self._param(db, "other_success")
                     - self._param(db, "other_failure")))
            return dict(events=q("SELECT COUNT(*) FROM attr_events"),
                        resolved=q("SELECT COUNT(*) FROM attr_events "
                                   "WHERE resolved=1"),
                        actors=q("SELECT COUNT(DISTINCT actor_id) "
                                 "FROM attr_events"),
                        impressions=q("SELECT COUNT(*) FROM "
                                      "attr_impressions"),
                        trait_links=q("SELECT COUNT(*) FROM "
                                      "attr_trait_links"),
                        mean_dispositional=round(q(
                            "SELECT COALESCE(AVG(dispositional),0) "
                            "FROM attr_events"), 3),
                        mean_situational=round(q(
                            "SELECT COALESCE(AVG(situational),0) "
                            "FROM attr_events"), 3),
                        correction_strength=round(
                            self._param(db, "correction", 0.5), 3),
                        load_sensitivity=round(
                            self._param(db, "load_sensitivity", 0.5), 3),
                        halo_weight=round(self._param(db, "halo", 0.1), 3),
                        self_serving_index=round(ss, 3),
                        blame_praise_asymmetry=round(
                            self._param(db, "blame_alpha")
                            - self._param(db, "praise_beta"), 3))
