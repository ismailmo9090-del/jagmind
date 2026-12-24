"""Gratitude, awe, elevation, admiration, inspiration (round 75).

Functional analogue only; no felt states claimed; neutral about
all religions, opaque context refs. Gratitude appraisal value/
cost/intent/responsiveness, pre-outcome revised by efficacy;
indebtedness separate channel opposite response to expectation
of return; expression booster distinct from private score;
benefactor responsiveness barometer posterior; direct vs
upstream prosocial. Awe geometric vastness x accommodation,
small-self, threat variant, accommodation debt persistent.
Elevation vs admiration dissociable, attainability gates
emulation. Inspiration transmission obligation. Savouring
regulates decay. Weights learned from lived outcomes.
"""
import json, math, sqlite3, threading, time


def _c(x):
    return max(0.0, min(1.0, float(x)))


class GratitudeMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS grat_params(
              k TEXT PRIMARY KEY, v REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS grat_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
              actor TEXT, context_ref TEXT, features TEXT, scores TEXT,
              savour REAL DEFAULT 0, residual REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS grat_benefactors(
              actor TEXT PRIMARY KEY, resp_mean REAL, resp_n INT,
              grat_total REAL DEFAULT 0, debt_total REAL DEFAULT 0,
              last_ts REAL);
            CREATE TABLE IF NOT EXISTS grat_outcomes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INT,
              kind TEXT, realised REAL, predicted REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS grat_open(
              id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INT,
              debt REAL, resolved REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db, k):
        r = db.execute("SELECT v FROM grat_params WHERE k=?",
                       (k,)).fetchone()
        return r["v"] if r else 1.0

    def _wmean(self, db, feats):
        tw = sum(self._w(db, k) for k in feats) or 1.0
        return _c(sum(self._w(db, k) * v for k, v in feats.items()) / tw)

    def _event(self, db, kind, actor, ctx, feats, scores):
        cur = db.execute(
            "INSERT INTO grat_events(ts,kind,actor,context_ref,features,"
            "scores,residual) VALUES(?,?,?,?,?,?,?)",
            (time.time(), kind,
             str(actor) if actor is not None else None, ctx,
             json.dumps(feats), json.dumps(scores),
             scores.get("main", 0.0)))
        return cur.lastrowid

    def observe_benefit(self, actor, value, cost, intent, responsiveness,
                        expectation_of_return=0.0, autonomy_threat=0.0,
                        efficacy=None, context_ref=None):
        with self.lock, self._db() as db:
            feats = dict(value=_c(value), cost=_c(cost), intent=_c(intent),
                         responsiveness=_c(responsiveness))
            base = self._wmean(db, feats)
            eff = 1.0 if efficacy is None else 0.5 + 0.5 * _c(efficacy)
            gratitude = _c(base * eff
                           * (1 - 0.5 * _c(expectation_of_return)))
            indebtedness = _c(((feats["value"] + feats["cost"]) / 2)
                              * (0.7 * _c(expectation_of_return)
                                 + 0.3 * _c(autonomy_threat)))
            up = self._w(db, "upstream_ratio")
            scores = dict(main=gratitude, gratitude=gratitude,
                          indebtedness=indebtedness,
                          proximity_urge=gratitude,
                          repay_urge=indebtedness,
                          direct_prosocial=gratitude,
                          upstream_prosocial=gratitude * up / (1 + up),
                          booster=0.0)
            eid = self._event(db, "benefit", actor, context_ref, feats,
                              scores)
            if actor:
                r = db.execute("SELECT * FROM grat_benefactors "
                               "WHERE actor=?", (str(actor),)).fetchone()
                if r:
                    m = r["resp_mean"] + (responsiveness
                                          - r["resp_mean"]) / (r["resp_n"] + 1)
                    db.execute(
                        "UPDATE grat_benefactors SET resp_mean=?,"
                        "resp_n=resp_n+1,grat_total=grat_total+?,"
                        "debt_total=debt_total+?,last_ts=? WHERE actor=?",
                        (m, gratitude, indebtedness, time.time(),
                         str(actor)))
                else:
                    db.execute("INSERT INTO grat_benefactors VALUES"
                               "(?,?,?,?,?,?)",
                               (str(actor), responsiveness, 1, gratitude,
                                indebtedness, time.time()))
            return dict(event_id=eid, **scores)

    def express_gratitude(self, event_id, other_focus):
        with self.lock, self._db() as db:
            ev = db.execute("SELECT * FROM grat_events WHERE id=?",
                            (event_id,)).fetchone()
            g = json.loads(ev["scores"])["gratitude"]
            booster = _c(g * _c(other_focus))
            eid = self._event(db, "expression", ev["actor"],
                              ev["context_ref"],
                              {"other_focus": _c(other_focus)},
                              {"main": booster, "booster": booster})
            return dict(event_id=eid, booster=booster)

    def observe_vastness(self, stimulus, vastness, accommodation_need,
                         threat=0.0, control=0.5, context_ref=None):
        with self.lock, self._db() as db:
            feats = dict(vastness=_c(vastness),
                         accommodation=_c(accommodation_need))
            awe = math.sqrt(feats["vastness"] * feats["accommodation"])
            scores = dict(main=awe, awe=awe, small_self=awe,
                          powerlessness=_c(awe * _c(threat)
                                           * (1 - _c(control))),
                          prosocial_urge=_c(awe * (1 - _c(threat))),
                          accommodation_debt=awe)
            eid = self._event(db, "vastness", stimulus, context_ref,
                              feats, scores)
            db.execute("INSERT INTO grat_open(event_id,debt) VALUES(?,?)",
                       (eid, awe))
            return dict(event_id=eid, **scores)

    def resolve_accommodation(self, event_id, revision_gain):
        with self.lock, self._db() as db:
            r = db.execute("SELECT debt,resolved FROM grat_open "
                           "WHERE event_id=?", (event_id,)).fetchone()
            if not r:
                return dict(remaining=0.0)
            resolved = min(r["debt"],
                           r["resolved"] + _c(revision_gain) * r["debt"])
            db.execute("UPDATE grat_open SET resolved=? WHERE event_id=?",
                       (resolved, event_id))
            return dict(remaining=r["debt"] - resolved)

    def witness_excellence(self, actor, moral_excellence, competence,
                           directed_at_self=0.0, attainability=0.5,
                           context_ref=None):
        with self.lock, self._db() as db:
            feats = dict(moral=_c(moral_excellence),
                         competence=_c(competence))
            elevation = _c(feats["moral"] * (1 - _c(directed_at_self)))
            admiration = _c(feats["competence"])
            scores = dict(main=max(elevation, admiration),
                          elevation=elevation, admiration=admiration,
                          prosocial_urge=elevation,
                          affiliation_urge=admiration,
                          emulation_urge=_c(admiration
                                            * _c(attainability)),
                          abstract_growth=_c(admiration
                                             * (1 - _c(attainability))))
            eid = self._event(db, "witness", actor, context_ref, feats,
                              scores)
            return dict(event_id=eid, **scores)

    def evoke_inspiration(self, obj, evocation, transcendence,
                          approach_readiness=0.5, context_ref=None):
        with self.lock, self._db() as db:
            feats = dict(evocation=_c(evocation),
                         transcendence=_c(transcendence))
            by = math.sqrt(feats["evocation"] * feats["transcendence"])
            to = _c(by * _c(approach_readiness))
            scores = dict(main=to, inspired_by=by, inspired_to=to,
                          transmission_urge=to)
            eid = self._event(db, "inspiration", obj, context_ref, feats,
                              scores)
            return dict(event_id=eid, **scores)

    def savour(self, event_id, attention, sharing=0.0, dampening=0.0):
        s = max(-0.8, min(2.0, _c(attention) + _c(sharing)
                          - _c(dampening)))
        with self.lock, self._db() as db:
            db.execute("UPDATE grat_events SET savour=? WHERE id=?",
                       (s, event_id))
        return dict(savour=s)

    def tick(self, dt):
        with self.lock, self._db() as db:
            rate = self._w(db, "decay_rate") / 100.0
            rows = db.execute("SELECT id,residual,savour FROM grat_events "
                              "WHERE residual>0").fetchall()
            for r in rows:
                f = math.exp(-dt * rate / (1 + r["savour"]))
                db.execute("UPDATE grat_events SET residual=? WHERE id=?",
                           (r["residual"] * f, r["id"]))

    def residual(self, event_id):
        with self._db() as db:
            return db.execute("SELECT residual FROM grat_events WHERE id=?",
                              (event_id,)).fetchone()["residual"]

    def record_outcome(self, event_id, kind, realised):
        with self.lock, self._db() as db:
            ev = db.execute("SELECT * FROM grat_events WHERE id=?",
                            (event_id,)).fetchone()
            predicted = json.loads(ev["scores"]).get("main", 0.0)
            db.execute("INSERT INTO grat_outcomes(event_id,kind,realised,"
                       "predicted,ts) VALUES(?,?,?,?,?)",
                       (event_id, kind, _c(realised), predicted,
                        time.time()))
            err = _c(realised) - predicted
            for k, f in json.loads(ev["features"]).items():
                row = db.execute("SELECT v,n FROM grat_params WHERE k=?",
                                 (k,)).fetchone()
                v, n = (row["v"], row["n"]) if row else (1.0, 0)
                v = max(0.01, v + err * f / (10.0 + n))
                db.execute("INSERT OR REPLACE INTO grat_params "
                           "VALUES(?,?,?)", (k, v, n + 1))
            return dict(prediction_error=err)

    def pending_bids(self):
        with self._db() as db:
            debt = db.execute("SELECT COALESCE(SUM(debt-resolved),0) "
                              "FROM grat_open").fetchone()[0]
            live = db.execute("SELECT COALESCE(SUM(residual),0) "
                              "FROM grat_events").fetchone()[0]
            return dict(accommodation_debt=debt, live_residual=live)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(events=q("SELECT COUNT(*) FROM grat_events"),
                        benefactors=q(
                            "SELECT COUNT(*) FROM grat_benefactors"),
                        outcomes=q("SELECT COUNT(*) FROM grat_outcomes"),
                        open_accommodation=round(
                            self.pending_bids()["accommodation_debt"], 3),
                        weights={r["k"]: round(r["v"], 4) for r in
                                 db.execute("SELECT k,v FROM grat_params")},
                        felt_gratitude=False)
