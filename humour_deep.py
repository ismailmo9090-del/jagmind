"""Humour production/appreciation beyond Round 24: per-audience learned
response, amusement/laughter dissociation, callback state, timing,
repair learning, de-escalation prediction, hard anti-disparagement gate.

Theories are partial, not rivals: incongruity-resolution (cognitive),
superiority (status), relief (tension), benign violation (appraisal
conjunction with boundary conditions — distance is not monotonic:
severity x distance interaction, weak commitment, alternative norm).
Styles are not preset labels: attempts carry self_cost/other_cost/
rel_gain/self_gain so quadrants emerge and payoff is learned. Audience
characteristics explain more variance than stimulus, so per-audience
weights are the core and the global set is a weak prior. Laughter is not
amusement (mostly social, speaker-punctuating): separate learned heads,
never train amusement on laughter. Callback value needs ripening and
fatigues with use; it is zero for someone who was not there. Timing is
contested, so a per-audience learned quadratic in pause, no fixed band.
Disparagement humour releases prejudice, so group-identity targets,
known harm risk, and punching down are a HARD GATE zeroing willingness
regardless of learned payoff — never a learned trade-off. Outputs are
predictions/willingness, never claimed felt amusement.
"""
import json, math, sqlite3, threading, time

def _c(v):
    return max(0.0, min(1.0, float(v)))

DIMS = ["viol", "resol", "benign", "viol_benign", "viol_resol", "economy",
        "pause", "pause2", "novelty", "self_cost", "other_cost", "rel_gain",
        "self_gain", "tension", "dist_sev", "social", "speaker_laugh",
        "affil_press", "callback", "distance", "weak_commit", "alt_norm",
        "ingroup"]

class HumourDeepMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS hum2_w(scope TEXT, head TEXT, dim TEXT,
              w REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(scope,head,dim));
            CREATE TABLE IF NOT EXISTS hum2_ep(id INTEGER PRIMARY KEY
              AUTOINCREMENT, audience TEXT, style TEXT, amuse REAL, laugh REAL,
              harm REAL, tension_delta REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS hum2_cb(audience TEXT, motif TEXT,
              strength REAL DEFAULT 0, uses INT DEFAULT 0, last_ts REAL,
              PRIMARY KEY(audience,motif));
            CREATE TABLE IF NOT EXISTS hum2_repair(audience TEXT,
              strategy TEXT, ok REAL DEFAULT 0, bad REAL DEFAULT 0,
              PRIMARY KEY(audience,strategy));
            CREATE TABLE IF NOT EXISTS hum2_meta(k TEXT PRIMARY KEY, v REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _x(self, f, cb=0.0):
        g = lambda k: _c(f.get(k, 0.0))
        p = float(f.get("pause", 0.0))
        return {"viol": g("viol"), "resol": g("resol"), "benign": g("benign"),
                "viol_benign": g("viol") * g("benign"),
                "viol_resol": g("viol") * g("resol"),
                "economy": 1.0 / (1.0 + max(0.0, float(f.get("setup_units", 0.0)))),
                "pause": min(p, 5.0) / 5.0, "pause2": (min(p, 5.0) / 5.0) ** 2,
                "novelty": g("novelty"), "self_cost": g("self_cost"),
                "other_cost": g("other_cost"), "rel_gain": g("rel_gain"),
                "self_gain": g("self_gain"), "tension": g("tension"),
                "dist_sev": g("distance") * g("viol"), "social": g("social"),
                "speaker_laugh": g("speaker_laugh"),
                "affil_press": g("affil_press"), "callback": _c(cb),
                "distance": g("distance"), "weak_commit": g("weak_commit"),
                "alt_norm": g("alt_norm"), "ingroup": g("ingroup")}

    def _pred(self, db, audience, head, x):
        s = 0.0
        for scope in ("*", "aud:" + str(audience)):
            for r in db.execute("SELECT dim,w FROM hum2_w WHERE scope=? "
                                "AND head=?", (scope, head)):
                s += r["w"] * x.get(r["dim"], 0.0)
        return s

    def _gate(self, f):
        if float(f.get("group_target", 0)) > 0: return 0.0
        if float(f.get("harm_risk", 0)) > 0: return 0.0
        if float(f.get("power_gap", 0)) < 0 \
                and float(f.get("other_cost", 0)) > 0:
            return 0.0
        return 1.0

    def callback_value(self, audience, motif, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            r = db.execute("SELECT * FROM hum2_cb WHERE audience=? AND motif=?",
                           (audience, motif)).fetchone()
        if not r or r["last_ts"] is None: return 0.0
        age = max(0.0, now - r["last_ts"])
        ripe = 1.0 - math.exp(-age)
        fatigue = math.exp(-0.35 * max(0, r["uses"] - 1))
        return round(_c(r["strength"]) * ripe * fatigue, 4)

    def predict(self, audience, feats, motif=None, now=None):
        cb = self.callback_value(audience, motif, now) if motif else 0.0
        x = self._x(feats, cb)
        with self._db() as db:
            am = self._pred(db, audience, "amuse", x)
            la = self._pred(db, audience, "laugh", x)
            de = self._pred(db, audience, "deesc", x)
        gate = self._gate(feats)
        return {"amusement_pred": round(am, 4), "laughter_pred": round(la, 4),
                "dissociation": round(la - am, 4),
                "deescalation_pred": round(de, 4),
                "callback_value": cb, "gate": gate,
                "willingness": round(gate * max(0.0, am), 4)}

    def choose(self, audience, candidates, now=None):
        scored = [(self.predict(audience, f, m, now)["willingness"], sid)
                  for sid, f, m in candidates]
        return max(scored)[1] if scored else None

    def record(self, audience, style, feats, amusement, laughter, harm=0.0,
               tension_before=0.0, tension_after=0.0, motif=None, now=None):
        now = time.time() if now is None else now
        cb = self.callback_value(audience, motif, now) if motif else 0.0
        x = self._x(feats, cb)
        ys = {"amuse": _c(amusement) - _c(harm), "laugh": _c(laughter),
              "deesc": _c(tension_before) - _c(tension_after)}
        with self.lock, self._db() as db:
            for head, y in ys.items():
                err = y - self._pred(db, audience, head, x)
                for scope in ("*", "aud:" + str(audience)):
                    for dim, xv in x.items():
                        if xv == 0: continue
                        db.execute("INSERT INTO hum2_w(scope,head,dim,w,n) "
                                   "VALUES(?,?,?,0,0) ON CONFLICT(scope,head,dim) "
                                   "DO NOTHING", (scope, head, dim))
                        n = db.execute("SELECT n FROM hum2_w WHERE scope=? "
                                       "AND head=? AND dim=?",
                                       (scope, head, dim)).fetchone()[0]
                        norm = 1.0 + sum(v * v for v in x.values())
                        lr = (0.15 if scope == "*" else 0.35) \
                            / ((1.0 + 0.02 * n) * norm)
                        db.execute("UPDATE hum2_w SET w=w*0.999+?,n=n+1 "
                                   "WHERE scope=? AND head=? AND dim=?",
                                   (lr * err * xv, scope, head, dim))
            db.execute("INSERT INTO hum2_ep(audience,style,amuse,laugh,harm,"
                       "tension_delta,ts) VALUES(?,?,?,?,?,?,?)",
                       (audience, style, _c(amusement), _c(laughter),
                        _c(harm), ys["deesc"], now))
            if motif:
                db.execute("INSERT INTO hum2_cb(audience,motif,strength,uses,"
                           "last_ts) VALUES(?,?,?,1,?) "
                           "ON CONFLICT(audience,motif) DO UPDATE SET "
                           "strength=strength+0.4*(?-strength),"
                           "uses=uses+1,last_ts=?",
                           (audience, motif, _c(amusement), now,
                            _c(amusement), now))
        return self.predict(audience, feats, motif, now)

    def record_repair(self, audience, strategy, recovered):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO hum2_repair(audience,strategy,ok,bad) "
                       "VALUES(?,?,?,?) ON CONFLICT(audience,strategy) "
                       "DO UPDATE SET ok=ok+?,bad=bad+?",
                       (audience, strategy,
                        1.0 if recovered else 0.0,
                        0.0 if recovered else 1.0,
                        1.0 if recovered else 0.0,
                        0.0 if recovered else 1.0))

    def repair_value(self, audience, strategy):
        with self._db() as db:
            r = db.execute("SELECT ok,bad FROM hum2_repair WHERE audience=? "
                           "AND strategy=?", (audience, strategy)).fetchone()
        return 0.0 if not r else round((r["ok"] - r["bad"])
                                       / (r["ok"] + r["bad"]), 4)

    def choose_repair(self, audience, strategies):
        return max(strategies,
                   key=lambda s: self.repair_value(audience, s)) \
            if strategies else None

    def stats(self):
        with self._db() as db:
            ep = db.execute("SELECT COUNT(*) c,COALESCE(AVG(amuse),0) a,"
                            "COALESCE(AVG(laugh),0) l,COALESCE(SUM(harm),0) h "
                            "FROM hum2_ep").fetchone()
            aud = db.execute("SELECT COUNT(DISTINCT audience) c "
                             "FROM hum2_ep").fetchone()[0]
            cb = db.execute("SELECT COUNT(*) c FROM hum2_cb").fetchone()[0]
        return {"episodes": ep["c"], "audiences": aud, "callbacks": cb,
                "mean_amusement": round(ep["a"], 3),
                "mean_laughter": round(ep["l"], 3),
                "total_harm": round(ep["h"], 3)}
