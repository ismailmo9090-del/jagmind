"""Anger, hostility, aggression (round 53).

Anger is an appraisal pattern (goal blockage x other-agency x
norm violation x certainty), not negative valence. Anger (felt
state), approach urge and aggression (behaviour) are separate
learned heads; inhibition/cost/relationship gate action only and
are structurally excluded from the anger head, so suppression can
stop behaviour without deleting feeling. Hostility is a slower
actor-specific log-odds prior learned from confirmed/refuted
intent, filling in agency mainly under ambiguity. There is no
catharsis variable: venting-like replay maintains anger through
rehearsal + arousal, reappraisal revises attribution with new
evidence, arousal reduction lowers activation without revising
blame. Residual arousal transfers when its source is not salient.
Moral anger for other victims scales with closeness and shared
condemnation. All head weights start at zero, learned online
(AdaGrad) from lived outcomes; feature normalisation is learned
(Welford). Functional analogue only.
"""
import itertools, json, math, sqlite3, threading, time

FEATURES = [
    "blockage", "agency", "norm_violation", "certainty", "control",
    "victim_self", "victim_closeness", "shared_condemnation",
    "arousal", "residual_arousal", "residual_salience", "replay",
    "stress_load", "inhibition", "expected_cost", "relationship_value",
    "hostile_prior",
]
MASKS = {
    "anger": set(FEATURES) - {"inhibition", "expected_cost",
                              "relationship_value"},
    "approach": set(FEATURES) - {"inhibition", "relationship_value"},
    "aggression": set(FEATURES),
}
HEADS = tuple(MASKS)
DIM = len(FEATURES) + 2  # bias + features + predicted anger


def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, x))))


def _logit(p):
    p = min(1 - 1e-9, max(1e-9, p))
    return math.log(p / (1 - p))


class AngerMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS anger_weights(
              head TEXT, idx INT, w REAL, grad_sq REAL,
              PRIMARY KEY(head,idx));
            CREATE TABLE IF NOT EXISTS anger_stats(
              idx INT PRIMARY KEY, n INT, mean REAL, m2 REAL);
            CREATE TABLE IF NOT EXISTS anger_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actor TEXT,
              feats TEXT, anger REAL, approach REAL, aggression REAL);
            CREATE TABLE IF NOT EXISTS anger_hostility(
              actor TEXT PRIMARY KEY, logodds REAL, evidence REAL);
            CREATE TABLE IF NOT EXISTS anger_meta(
              k TEXT PRIMARY KEY, v REAL, n INT);
            """)
            for head, idx in itertools.product(HEADS, range(DIM)):
                db.execute("INSERT OR IGNORE INTO anger_weights "
                           "VALUES(?,?,0,0)", (head, idx))
            for idx in range(len(FEATURES)):
                db.execute("INSERT OR IGNORE INTO anger_stats "
                           "VALUES(?,0,0,0)", (idx,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def hostility(self, actor):
        with self._db() as db:
            row = db.execute("SELECT logodds,evidence FROM anger_hostility "
                             "WHERE actor=?", (actor,)).fetchone()
        lo, ev = (row[0], row[1]) if row else (0.0, 0.0)
        return {"logodds": lo, "evidence": ev,
                "prior": _sig(lo / math.sqrt(1 + ev))}

    def confirm_intent(self, actor, signed_evidence):
        """Later evidence: + hostile intent, - benign; magnitude=certainty."""
        with self.lock:
            h = self.hostility(actor)
            lo = h["logodds"] + signed_evidence
            ev = h["evidence"] + abs(signed_evidence)
            with self._db() as db:
                db.execute(
                    "INSERT INTO anger_hostility VALUES(?,?,?) "
                    "ON CONFLICT(actor) DO UPDATE SET logodds=?,evidence=?",
                    (actor, lo, ev, lo, ev))

    def _prepare(self, actor, feats):
        f = {k: float(feats.get(k, 0.0)) for k in FEATURES}
        h = self.hostility(actor)
        f["hostile_prior"] = h["prior"]
        bias = ((1 - f["certainty"]) * h["logodds"]
                / math.sqrt(1 + h["evidence"]))
        f["agency"] = _sig(_logit(f["agency"]) + bias)
        f["arousal"] += f["residual_arousal"] * (1 - f["residual_salience"])
        return f

    def _predict(self, actor, feats):
        prepared = self._prepare(actor, feats)
        with self._db() as db:
            stats = db.execute("SELECT n,mean,m2 FROM anger_stats "
                               "ORDER BY idx").fetchall()
            weights = {h: [r[0] for r in db.execute(
                "SELECT w FROM anger_weights WHERE head=? ORDER BY idx",
                (h,))] for h in HEADS}
        z = []
        for i, name in enumerate(FEATURES):
            n, mean, m2 = stats[i]
            sd = math.sqrt(m2 / n) if n > 1 and m2 > 0 else 0.0
            z.append((prepared[name] - mean) / sd if sd else 0.0)
        result = {}
        for head in HEADS:
            x = [1.0] + [z[i] if FEATURES[i] in MASKS[head] else 0.0
                         for i in range(len(FEATURES))]
            x.append(result.get("anger", 0.0) if head != "anger" else 0.0)
            result[head] = _sig(sum(w * v for w, v in zip(weights[head], x)))
            result[head + "_x"] = x
        result["prepared"] = prepared
        return result

    def observe(self, actor, feats, outcomes, ts=None):
        """Lived episode: measured anger/approach/aggression in [0,1]."""
        ts = ts or time.time()
        raw = {k: float(feats.get(k, 0.0)) for k in FEATURES}
        with self.lock:
            prepared = self._prepare(actor, raw)
            with self._db() as db:
                for i, name in enumerate(FEATURES):
                    n, mean, m2 = db.execute(
                        "SELECT n,mean,m2 FROM anger_stats WHERE idx=?",
                        (i,)).fetchone()
                    n += 1
                    delta = prepared[name] - mean
                    mean += delta / n
                    m2 += delta * (prepared[name] - mean)
                    db.execute("UPDATE anger_stats SET n=?,mean=?,m2=? "
                               "WHERE idx=?", (n, mean, m2, i))
            pred = self._predict(actor, raw)
            with self._db() as db:
                for head in HEADS:
                    if head not in outcomes:
                        continue
                    err = pred[head] - float(outcomes[head])
                    rows = db.execute(
                        "SELECT idx,w,grad_sq FROM anger_weights "
                        "WHERE head=? ORDER BY idx", (head,)).fetchall()
                    for idx, w, g2 in rows:
                        grad = err * pred[head + "_x"][idx]
                        g2 += grad * grad
                        step = 0.10 * grad / (math.sqrt(g2) + 1e-8)
                        db.execute(
                            "UPDATE anger_weights SET w=?,grad_sq=? "
                            "WHERE head=? AND idx=?",
                            (w - step, g2, head, idx))
                cur = db.execute(
                    "INSERT INTO anger_episodes"
                    "(ts,actor,feats,anger,approach,aggression) "
                    "VALUES(?,?,?,?,?,?)",
                    (ts, actor, json.dumps(raw), pred["anger"],
                     pred["approach"], pred["aggression"]))
                eid = cur.lastrowid
            return eid, {h: pred[h] for h in HEADS}

    def appraise(self, actor, feats, ts=None, store=True):
        ts = ts or time.time()
        pred = self._predict(actor, feats)
        out = {h: pred[h] for h in HEADS}
        if store:
            raw = {k: float(feats.get(k, 0.0)) for k in FEATURES}
            with self.lock, self._db() as db:
                cur = db.execute(
                    "INSERT INTO anger_episodes"
                    "(ts,actor,feats,anger,approach,aggression) "
                    "VALUES(?,?,?,?,?,?)",
                    (ts, actor, json.dumps(raw), out["anger"],
                     out["approach"], out["aggression"]))
                out["episode_id"] = cur.lastrowid
        return out

    def observe_decay(self, dt, arousal_before, arousal_after):
        if dt <= 0 or arousal_before <= 0 or arousal_after <= 0:
            return
        rate = math.log(arousal_before / arousal_after) / dt
        with self.lock, self._db() as db:
            row = db.execute("SELECT v,n FROM anger_meta "
                             "WHERE k='decay_rate'").fetchone()
            v, n = (row[0], row[1]) if row else (0.0, 0)
            v = (v * n + rate) / (n + 1)
            db.execute("INSERT INTO anger_meta VALUES('decay_rate',?,?) "
                       "ON CONFLICT(k) DO UPDATE SET v=?,n=?",
                       (v, n + 1, v, n + 1))

    def tick(self, episode_id, dt=0.0, replay=0.0, arousal_delta=0.0,
             agency_evidence=0.0, norm_evidence=0.0):
        """Regulation as measured change, not named strategies.

        replay = rehearsal/venting amount; arousal_delta = bodily
        change; agency/norm evidence = reappraisal input.
        """
        with self.lock:
            with self._db() as db:
                row = db.execute("SELECT actor,feats FROM anger_episodes "
                                 "WHERE id=?", (episode_id,)).fetchone()
                drow = db.execute("SELECT v FROM anger_meta "
                                  "WHERE k='decay_rate'").fetchone()
            actor, f = row[0], json.loads(row[1])
            decay = drow[0] if drow else 0.0
            f["arousal"] = (f.get("arousal", 0.0) * math.exp(-decay * dt)
                            + arousal_delta)
            f["replay"] = f.get("replay", 0.0) + replay
            f["agency"] = _sig(_logit(f.get("agency", 0.0)) + agency_evidence)
            f["norm_violation"] = _sig(
                _logit(f.get("norm_violation", 0.0)) + norm_evidence)
            evidence = abs(agency_evidence) + abs(norm_evidence)
            f["certainty"] = (1 - (1 - f.get("certainty", 0.0))
                              * math.exp(-evidence))
            pred = self._predict(actor, f)
            if replay:
                self.confirm_intent(
                    actor, replay * (pred["prepared"]["agency"] - 0.5))
            with self._db() as db:
                db.execute("UPDATE anger_episodes SET feats=?,anger=?,"
                           "approach=?,aggression=? WHERE id=?",
                           (json.dumps(f), pred["anger"], pred["approach"],
                            pred["aggression"], episode_id))
            return {h: pred[h] for h in HEADS}

    def stats(self):
        with self._db() as db:
            eps = db.execute("SELECT COUNT(*),COALESCE(AVG(anger),0),"
                             "COALESCE(AVG(aggression),0) "
                             "FROM anger_episodes").fetchone()
            hosts = db.execute("SELECT actor,logodds FROM anger_hostility "
                               "ORDER BY ABS(logodds) DESC LIMIT 5").fetchall()
        return {"episodes": eps[0], "mean_anger": round(eps[1], 3),
                "mean_aggression": round(eps[2], 3),
                "hostility": {r[0]: round(r[1], 2) for r in hosts}}
