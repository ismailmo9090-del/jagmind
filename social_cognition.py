"""Social cognition deeper: person perception / impression formation.

Continuum: pooled base-rate + context impression (coarse pole, never
group identity) vs individuating person model, weighted by motivation,
load, inconsistency; learned adjustment. Warmth (intent) / competence
(capacity) per individual from lived behaviour only; updating weight
from lived sign-frequency diagnosticity (rare sign weighs more, so
negativity-for-warmth / positivity-for-competence emerge, not preset).
Thin slices = low precision, wide interval. Spontaneous trait tags
stored unmonitored unless goal+resources monitor them. Presentation
signals discounted by per-audience learned credibility; a gap is
variance, not proof of lying. Mind perception: agency/experience for
agents/objects, anthropomorphism pull (cues, effectance, sociality)
calibrated against verified capability — over-attributing experience
to software invites misplaced trust/blame. Dehumanisation detector
raises scrutiny only; never downgrades a person. Opaque IDs, numeric,
zero-start. Functional analogue only; no group quadrant content ever.
"""
import math, sqlite3, threading, time

def _clip(x, a=-1.0, b=1.0):
    return max(a, min(b, float(x)))

def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))

class SocialCognitionMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS soccog_persons(
              person_id TEXT PRIMARY KEY, warmth REAL DEFAULT 0,
              w_prec REAL DEFAULT 0, comp REAL DEFAULT 0,
              c_prec REAL DEFAULT 0, first_w REAL, first_c REAL,
              n INT DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS soccog_ctx(
              person_id TEXT, ctx TEXT, warmth REAL DEFAULT 0,
              comp REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(person_id,ctx));
            CREATE TABLE IF NOT EXISTS soccog_counts(
              dim TEXT, sign INT, n INT DEFAULT 0,
              PRIMARY KEY(dim,sign));
            CREATE TABLE IF NOT EXISTS soccog_params(
              key TEXT PRIMARY KEY, value REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS soccog_entities(
              entity_id TEXT PRIMARY KEY, agency REAL DEFAULT 0,
              a_prec REAL DEFAULT 0, experience REAL DEFAULT 0,
              e_prec REAL DEFAULT 0, last_raw_a REAL DEFAULT 0,
              last_raw_e REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS soccog_cred(
              person_id TEXT, audience_id TEXT, cred REAL DEFAULT 0.5,
              presented_w REAL, presented_c REAL, n INT DEFAULT 0,
              PRIMARY KEY(person_id,audience_id));
            CREATE TABLE IF NOT EXISTS soccog_tags(
              person_id TEXT, dim_id TEXT, strength REAL DEFAULT 0,
              monitored REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(person_id,dim_id));
            CREATE TABLE IF NOT EXISTS soccog_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT,
              person_id TEXT, amount REAL, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _param(self, db, k, default=0.0):
        r = db.execute("SELECT value FROM soccog_params WHERE key=?",
                       (k,)).fetchone()
        return r["value"] if r else default

    def _set_param(self, db, k, v):
        db.execute("INSERT INTO soccog_params(key,value,n) VALUES(?,?,1) "
                   "ON CONFLICT(key) DO UPDATE SET value=?,n=n+1", (k, v, v))

    def _diag(self, db, dim, sign):
        rows = {r["sign"]: r["n"] for r in db.execute(
            "SELECT sign,n FROM soccog_counts WHERE dim=?", (dim,))}
        total = sum(rows.values())
        freq = (rows.get(sign, 0) + 1) / (total + 2)
        d = -math.log(freq)
        return 0.25 + 0.75 * d / (d + 1)

    def _indiv(self, db, motivation, load, inconsistency):
        return _clip(0.15 + 0.7 * motivation * (1 - load)
                     + 0.2 * inconsistency * (1 - load)
                     + self._param(db, "indiv_adj"), 0.0, 1.0)

    def observe(self, person_id, ctx, warmth_sig=None, comp_sig=None,
                motivation=0.5, load=0.0, exposure=1.0, goal=0.0,
                dim_id=None):
        p, ctx = str(person_id), str(ctx)
        load, exposure = _clip(load, 0, 1), _clip(exposure, 0, 1)
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO soccog_persons(person_id) "
                       "VALUES(?)", (p,))
            db.execute("INSERT OR IGNORE INTO soccog_ctx(person_id,ctx) "
                       "VALUES(?,?)", (p, ctx))
            r = dict(db.execute("SELECT * FROM soccog_persons WHERE "
                                "person_id=?", (p,)).fetchone())
            c = dict(db.execute("SELECT * FROM soccog_ctx WHERE "
                                "person_id=? AND ctx=?", (p, ctx)).fetchone())
            sigs = [("warmth", "w_prec", "first_w", warmth_sig),
                    ("comp", "c_prec", "first_c", comp_sig)]
            incons = max([abs(s - r[d]) / 2 for d, _, _, s in sigs
                          if s is not None] or [0.0])
            w = self._indiv(db, motivation, load, incons)
            for dim, prec_k, first_k, sig in sigs:
                if sig is None:
                    continue
                sig = _clip(sig)
                diag = self._diag(db, dim, 1 if sig >= 0 else -1)
                k = min(0.85, 0.45 * diag * (0.35 + 0.65 * w) * exposure
                        / (1 + 0.15 * r[prec_k]))
                r[dim] += k * (sig - r[dim])
                r[prec_k] += exposure * (0.35 + 0.65 * w) * (1 - 0.5 * load)
                if r[first_k] is None:
                    r[first_k] = sig
                kc = min(0.85, 0.45 * diag * (1.05 - 0.65 * w) * exposure)
                c[dim] += kc * (sig - c[dim])
                db.execute("INSERT INTO soccog_counts VALUES(?,?,1) "
                           "ON CONFLICT(dim,sign) DO UPDATE SET n=n+1",
                           (dim, 1 if sig >= 0 else -1))
            db.execute("UPDATE soccog_persons SET warmth=?,w_prec=?,comp=?,"
                       "c_prec=?,first_w=?,first_c=?,n=n+1,last_ts=? "
                       "WHERE person_id=?",
                       (r["warmth"], r["w_prec"], r["comp"], r["c_prec"],
                        r["first_w"], r["first_c"], time.time(), p))
            db.execute("UPDATE soccog_ctx SET warmth=?,comp=?,n=n+1 "
                       "WHERE person_id=? AND ctx=?",
                       (c["warmth"], c["comp"], p, ctx))
            if dim_id is not None:
                mon = goal * (1 - load)
                val = warmth_sig if warmth_sig is not None else comp_sig
                old = db.execute("SELECT * FROM soccog_tags WHERE "
                                 "person_id=? AND dim_id=?",
                                 (p, str(dim_id))).fetchone()
                s = (old["strength"] + 0.4 * (_clip(val or 0)
                     - old["strength"])) if old else _clip(val or 0)
                db.execute("INSERT INTO soccog_tags VALUES(?,?,?,?,1) "
                           "ON CONFLICT(person_id,dim_id) DO UPDATE SET "
                           "strength=?,monitored=MAX(monitored,?),n=n+1",
                           (p, str(dim_id), s, mon, s, mon))
            conf = (r["w_prec"] + r["c_prec"]) \
                / (r["w_prec"] + r["c_prec"] + 2)
            return dict(warmth=round(r["warmth"], 4), comp=round(r["comp"], 4),
                        individuation=round(w, 4), confidence=round(conf, 4),
                        ctx_warmth=round(c["warmth"], 4),
                        ctx_comp=round(c["comp"], 4))

    def predict(self, person_id, motivation=0.5, load=0.0):
        with self._db() as db:
            r = db.execute("SELECT * FROM soccog_persons WHERE person_id=?",
                           (str(person_id),)).fetchone()
            pool = db.execute("SELECT COALESCE(AVG(warmth),0) w,"
                              "COALESCE(AVG(comp),0) c FROM "
                              "soccog_persons").fetchone()
            if not r:
                return dict(warmth=round(pool["w"], 4),
                            comp=round(pool["c"], 4), individuation=0.0,
                            confidence=0.0, interval=1.0, evaluation=0.0,
                            revision=0.0)
            w = self._indiv(db, motivation, load, 0.0) * r["n"] / (r["n"] + 2)
            warmth = w * r["warmth"] + (1 - w) * pool["w"]
            comp = w * r["comp"] + (1 - w) * pool["c"]
            ww = self._param(db, "eval_warmth_w", 0.5)
            conf = (r["w_prec"] + r["c_prec"]) \
                / (r["w_prec"] + r["c_prec"] + 2)
            rev = max(abs(r["warmth"] - (r["first_w"] or 0)),
                      abs(r["comp"] - (r["first_c"] or 0)))
            return dict(warmth=round(warmth, 4), comp=round(comp, 4),
                        individuation=round(w, 4), confidence=round(conf, 4),
                        interval=round(1 - conf, 4),
                        evaluation=round(ww * warmth + (1 - ww) * comp, 4),
                        revision=round(rev, 4))

    def resolve_outcome(self, person_id, actual_w, actual_c, outcome=None,
                        motivation=0.5, load=0.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM soccog_persons WHERE person_id=?",
                           (str(person_id),)).fetchone()
            pool = db.execute("SELECT COALESCE(AVG(warmth),0) w,"
                              "COALESCE(AVG(comp),0) c FROM "
                              "soccog_persons").fetchone()
            indiv_err = abs(actual_w - r["warmth"]) + abs(actual_c - r["comp"])
            pool_err = abs(actual_w - pool["w"]) + abs(actual_c - pool["c"])
            adj = _clip(self._param(db, "indiv_adj")
                        + 0.05 * (pool_err - indiv_err)
                        * (motivation - load), -0.4, 0.4)
            self._set_param(db, "indiv_adj", adj)
            if outcome is not None:
                ww = self._param(db, "eval_warmth_w", 0.5)
                ev = ww * r["warmth"] + (1 - ww) * r["comp"]
                ww = _clip(ww + 0.05 * (_clip(outcome) - ev)
                           * (r["warmth"] - r["comp"]), 0.05, 0.95)
                self._set_param(db, "eval_warmth_w", ww)
            return dict(indiv_adj=round(adj, 4))

    def attribute_entity(self, entity_id, agency_evidence,
                         experience_evidence, cue=0.0, effectance=0.0,
                         sociality=0.0):
        e = str(entity_id)
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO soccog_entities(entity_id) "
                       "VALUES(?)", (e,))
            r = dict(db.execute("SELECT * FROM soccog_entities WHERE "
                                "entity_id=?", (e,)).fetchone())
            for mean_k, prec_k, ev in (("agency", "a_prec", agency_evidence),
                                       ("experience", "e_prec",
                                        experience_evidence)):
                k = 0.4 / (1 + 0.15 * r[prec_k])
                r[mean_k] += k * (_clip(ev, 0, 1) - r[mean_k])
                r[prec_k] += 1
            pull = _sig(-1 + cue + effectance + sociality
                        - self._param(db, "anthro_corr"))
            attr_a = r["agency"] + (1 - r["agency"]) * pull * 0.5
            attr_e = r["experience"] + (1 - r["experience"]) * pull
            db.execute("UPDATE soccog_entities SET agency=?,a_prec=?,"
                       "experience=?,e_prec=?,last_raw_a=?,last_raw_e=?,"
                       "n=n+1 WHERE entity_id=?",
                       (r["agency"], r["a_prec"], r["experience"], r["e_prec"],
                        attr_a, attr_e, e))
            return dict(agency=round(r["agency"], 4),
                        experience=round(r["experience"], 4),
                        attributed_agency=round(attr_a, 4),
                        attributed_experience=round(attr_e, 4),
                        anthro_pull=round(pull, 4))

    def resolve_entity(self, entity_id, verified_agency, verified_experience):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM soccog_entities WHERE entity_id=?",
                           (str(entity_id),)).fetchone()
            err = (r["last_raw_a"] - verified_agency) \
                + (r["last_raw_e"] - verified_experience)
            corr = _clip(self._param(db, "anthro_corr") + 0.25 * err,
                         -2.0, 3.0)
            self._set_param(db, "anthro_corr", corr)
            db.execute("UPDATE soccog_entities SET agency=agency+"
                       "0.5*(?-agency),experience=experience+"
                       "0.5*(?-experience) WHERE entity_id=?",
                       (verified_agency, verified_experience, str(entity_id)))
            return dict(anthro_correction=round(corr, 4),
                        over_attribution=round(err, 4))

    def observe_presentation(self, person_id, audience_id, presented_w,
                             presented_c, stakes=0.5, goal_relevance=0.5,
                             verifiability=0.5):
        p, a = str(person_id), str(audience_id)
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO soccog_persons(person_id) "
                       "VALUES(?)", (p,))
            db.execute("INSERT OR IGNORE INTO soccog_cred(person_id,"
                       "audience_id) VALUES(?,?)", (p, a))
            r = db.execute("SELECT * FROM soccog_persons WHERE person_id=?",
                           (p,)).fetchone()
            cred = db.execute("SELECT cred FROM soccog_cred WHERE "
                              "person_id=? AND audience_id=?",
                              (p, a)).fetchone()["cred"]
            gap = (abs(presented_w - r["warmth"])
                   + abs(presented_c - r["comp"])) / 2
            motivation = stakes * goal_relevance * gap
            k = 0.3 * cred * _clip(verifiability, 0, 1)
            db.execute("UPDATE soccog_persons SET warmth=warmth+?*"
                       "(?-warmth),comp=comp+?*(?-comp) WHERE person_id=?",
                       (k, _clip(presented_w), k, _clip(presented_c), p))
            db.execute("UPDATE soccog_cred SET presented_w=?,presented_c=?,"
                       "n=n+1 WHERE person_id=? AND audience_id=?",
                       (presented_w, presented_c, p, a))
            return dict(motivation=round(motivation, 4),
                        credibility=round(cred, 4), gap=round(gap, 4))

    def resolve_presentation(self, person_id, audience_id, behaviour_w,
                             behaviour_c):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM soccog_cred WHERE person_id=? "
                           "AND audience_id=?",
                           (str(person_id), str(audience_id))).fetchone()
            match = 1 - (abs(r["presented_w"] - behaviour_w)
                         + abs(r["presented_c"] - behaviour_c)) / 4
            cred = _clip(r["cred"] + 0.35 * (match - r["cred"]), 0, 1)
            db.execute("UPDATE soccog_cred SET cred=? WHERE person_id=? "
                       "AND audience_id=?",
                       (cred, str(person_id), str(audience_id)))
            return dict(credibility=round(cred, 4))

    def dehumanisation_risk(self, person_id, attributed_agency,
                            attributed_experience, personhood_evidence=1.0):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM soccog_persons WHERE person_id=?",
                           (str(person_id),)).fetchone()
            base_a = ((r["comp"] if r else 0) + 1) / 2
            base_e = ((r["warmth"] if r else 0) + 1) / 2
            risk = _clip(personhood_evidence, 0, 1) * (
                max(0.0, base_a - attributed_agency)
                + max(0.0, base_e - attributed_experience)) / 2
            db.execute("INSERT INTO soccog_log(kind,person_id,amount,ts) "
                       "VALUES('dehumanisation_risk',?,?,?)",
                       (str(person_id), risk, time.time()))
            return dict(risk=round(risk, 4), scrutiny=round(1 + 2 * risk, 4))

    def recall_tags(self, person_id):
        with self._db() as db:
            return [dict(r) for r in db.execute(
                "SELECT dim_id,strength,monitored FROM soccog_tags "
                "WHERE person_id=? AND monitored>0.5", (str(person_id),))]

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(
                persons=q("SELECT COUNT(*) FROM soccog_persons"),
                entities=q("SELECT COUNT(*) FROM soccog_entities"),
                tags=q("SELECT COUNT(*) FROM soccog_tags"),
                monitored_tags=q("SELECT COUNT(*) FROM soccog_tags "
                                 "WHERE monitored>0.5"),
                mean_warmth=round(q("SELECT COALESCE(AVG(warmth),0) "
                                    "FROM soccog_persons"), 3),
                mean_comp=round(q("SELECT COALESCE(AVG(comp),0) "
                                  "FROM soccog_persons"), 3),
                indiv_adj=round(self._param(db, "indiv_adj"), 3),
                eval_warmth_weight=round(
                    self._param(db, "eval_warmth_w", 0.5), 3),
                anthro_correction=round(self._param(db, "anthro_corr"), 3),
                mean_credibility=round(q(
                    "SELECT COALESCE(AVG(cred),0) FROM soccog_cred"), 3),
                dehumanisation_alerts=q(
                    "SELECT COUNT(*) FROM soccog_log WHERE "
                    "kind='dehumanisation_risk' AND amount>0.2"))
