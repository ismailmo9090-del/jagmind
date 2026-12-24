"""Attention restoration dynamics (ART): environment-centred recovery.

Functional analogue: directed-attention deficit D restorable in waking
life at a rate learned per environment (opaque ID + numeric features:
being-away, extent scope x coherence, compatibility as affordance x
inclination fit, fascination as capture continuum), vs homeostatic
debt H that only sleep clears -- waking recovery has a floor set by H.
Perceived restorativeness, vigor and reflection room are separate
learned heads from actual rebound, so they can dissociate (hard
fascination can feel restorative while restoring little). All weights
and env biases zero-init, learned from lived outcomes only. ART's
directed-attention resource is contested and nature effects are small
and heterogeneous; this encodes the functional form (capture continuum,
fit, dose, floor) with effect sizes learned from the mind's own rebound
history, and claims no phenomenal restoration.
"""
import json, math, sqlite3, threading, time

PHI = ("const", "away_eff", "extent_coh", "extent_incoh", "compat", "cap_c",
       "cap_c2", "salience", "overlap", "rumination", "wander", "closure",
       "control", "relaxation", "mastery", "familiarity")
HEADS = ("actual", "perceived", "vigor", "reflection")

def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))

def _clip(x, a=0.0, b=1.0):
    return max(a, min(b, x))

class RestorationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS restore_envs(
              env_id TEXT PRIMARY KEY, bias REAL DEFAULT 0,
              n INT DEFAULT 0, exposures INT DEFAULT 0,
              familiarity REAL DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS restore_weights(
              head TEXT, k TEXT, v REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(head,k));
            CREATE TABLE IF NOT EXISTS restore_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, env_id TEXT,
              minutes REAL, phi TEXT, pre_d REAL, floor_d REAL,
              pred_frac REAL, perceived REAL, vigor REAL,
              reflection REAL, outcome_frac REAL);
            CREATE TABLE IF NOT EXISTS restore_state(
              k TEXT PRIMARY KEY, v REAL);""")
            for h in HEADS:
                for k in PHI:
                    db.execute("INSERT OR IGNORE INTO restore_weights"
                               "(head,k) VALUES(?,?)", (h, k))
            for k in ("d_deficit", "h_debt"):
                db.execute("INSERT OR IGNORE INTO restore_state"
                           " VALUES(?,0)", (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _w(self, db, head):
        r = {x["k"]: x["v"] for x in db.execute(
            "SELECT k,v FROM restore_weights WHERE head=?", (head,))}
        return [r.get(k, 0.0) for k in PHI]

    def _st(self, db, k):
        return db.execute("SELECT v FROM restore_state WHERE k=?",
                          (k,)).fetchone()[0]

    def _set(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO restore_state VALUES(?,?)", (k, v))

    def _env(self, db, env_id):
        db.execute("INSERT OR IGNORE INTO restore_envs(env_id) VALUES(?)",
                   (str(env_id),))
        return db.execute("SELECT * FROM restore_envs WHERE env_id=?",
                          (str(env_id),)).fetchone()

    def _phi(self, db, env_id, f, ctx, now):
        rum = _clip(ctx.get("rumination", 0)); clo = _clip(ctx.get("closure", 0))
        away = _clip(f.get("away", 0)) * (1 - rum) * (0.5 + 0.5 * clo)
        aff, inc = f.get("afford", []), ctx.get("inclination", [])
        compat = 0.0
        if aff and inc:
            dot = sum(a * b for a, b in zip(aff, inc))
            na = math.sqrt(sum(a * a for a in aff))
            ni = math.sqrt(sum(b * b for b in inc))
            compat = _clip(dot / (na * ni)) if na and ni else 0.0
        if "familiarity" in ctx:
            fam = _clip(ctx["familiarity"])
        else:
            e = self._env(db, env_id); fam = e["familiarity"]
            if e["last_ts"]:
                fam *= math.exp(-max(0.0, now - e["last_ts"]) / 86400 / 14)
        cap = _clip(f.get("capture", 0)); scope = _clip(f.get("scope", 0))
        coh = _clip(f.get("coherence", 0))
        return [1.0, away, scope * coh, scope * (1 - coh), compat, cap - 0.5,
                (cap - 0.5) ** 2, _clip(f.get("salience", 0)),
                _clip(f.get("overlap", 0)), rum, _clip(ctx.get("wander", 0)),
                clo, _clip(f.get("control", 0)), _clip(f.get("relaxation", 0)),
                _clip(f.get("mastery", 0)), fam]

    def demand(self, inhibition, conflict, minutes, intrinsic=0.0):
        with self.lock, self._db() as db:
            d, h = self._st(db, "d_deficit"), self._st(db, "h_debt")
            rate = _clip(inhibition) * (0.5 + _clip(conflict)) \
                * (1 - 0.7 * _clip(intrinsic)) * (1 + d)
            d = 1 - (1 - d) * math.exp(-rate * minutes / 60)
            h = 1 - (1 - h) * math.exp(-minutes / 960)
            self._set(db, "d_deficit", d); self._set(db, "h_debt", h)
            return {"d_deficit": round(d, 4), "h_debt": round(h, 4),
                    "floor_d": round(0.85 * h, 4)}

    def predict(self, env_id, features, minutes, ctx=None, now=None):
        ctx = ctx or {}
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            phi = self._phi(db, env_id, features, ctx, now)
            e = self._env(db, env_id)
            z = sum(a * b for a, b in zip(self._w(db, "actual"), phi)) \
                + e["bias"]
            rate = math.exp(max(-6, min(6, z - 2)))
            frac = 1 - math.exp(-rate * minutes / 10)
            d, h = self._st(db, "d_deficit"), self._st(db, "h_debt")
            floor = 0.85 * h; recoverable = max(0.0, d - floor)
            heads = {hd: _sig(sum(a * b for a, b in
                                  zip(self._w(db, hd), phi)))
                     for hd in HEADS[1:]}
            return {"env_id": str(env_id), "pred_frac": round(frac, 4),
                    "rate": round(rate, 4),
                    "recovered": round(recoverable * frac, 4),
                    "residual_d": round(d - recoverable * frac, 4),
                    "floor_d": round(floor, 4), "h_debt": round(h, 4),
                    "perceived": round(heads["perceived"], 4),
                    "vigor": round(heads["vigor"], 4),
                    "reflection": round(heads["reflection"], 4),
                    "_phi": phi, "_frac": frac,
                    "_residual": d - recoverable * frac}

    def expose(self, env_id, features, minutes, ctx=None, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            p = self.predict(env_id, features, minutes, ctx, now)
            d = self._st(db, "d_deficit")
            self._set(db, "d_deficit", p["_residual"])
            e = self._env(db, env_id)
            fam = 1 - (1 - e["familiarity"]) * math.exp(-minutes / 30)
            db.execute("UPDATE restore_envs SET exposures=exposures+1,"
                       "familiarity=?,last_ts=? WHERE env_id=?",
                       (fam, now, str(env_id)))
            cur = db.execute(
                "INSERT INTO restore_episodes(ts,env_id,minutes,phi,pre_d,"
                "floor_d,pred_frac,perceived,vigor,reflection) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (now, str(env_id), minutes, json.dumps(p["_phi"]), d,
                 p["floor_d"], p["_frac"], p["perceived"], p["vigor"],
                 p["reflection"]))
            for k in ("_phi", "_frac", "_residual"):
                p.pop(k, None)
            p["episode_id"] = cur.lastrowid
            return p

    def outcome(self, episode_id, recovered_frac, perceived=None,
                vigor=None, reflection=None):
        with self.lock, self._db() as db:
            ep = db.execute("SELECT * FROM restore_episodes WHERE id=?",
                            (episode_id,)).fetchone()
            if ep is None:
                return None
            phi = json.loads(ep["phi"]); t = max(1.0, ep["minutes"])
            lr = 0.9 / (0.5 + sum(x * x for x in phi))
            y = _clip(recovered_frac, 0.01, 0.95)
            z_tgt = math.log(-10 / t * math.log(1 - y)) + 2
            w = self._w(db, "actual"); e = self._env(db, ep["env_id"])
            err = z_tgt - (sum(a * b for a, b in zip(w, phi)) + e["bias"])
            for k, x, wi in zip(PHI, phi, w):
                db.execute("UPDATE restore_weights SET v=?,n=n+1 "
                           "WHERE head='actual' AND k=?", (wi + lr * err * x, k))
            db.execute("UPDATE restore_envs SET bias=bias+?,n=n+1 "
                       "WHERE env_id=?", (lr * 0.02 * err, ep["env_id"]))
            for head, yv in (("perceived", perceived), ("vigor", vigor),
                             ("reflection", reflection)):
                if yv is None:
                    continue
                wh = self._w(db, head)
                pr = _sig(sum(a * b for a, b in zip(wh, phi)))
                g = lr * 4 * (_clip(yv) - pr) * pr * (1 - pr)
                for k, x, wi in zip(PHI, phi, wh):
                    db.execute("UPDATE restore_weights SET v=?,n=n+1 "
                               "WHERE head=? AND k=?", (wi + g * x, head, k))
            db.execute("UPDATE restore_episodes SET outcome_frac=? "
                       "WHERE id=?", (recovered_frac, episode_id))
            return {"episode_id": episode_id, "err": round(err, 4)}

    def sleep(self, minutes, quality=1.0):
        with self.lock, self._db() as db:
            h = self._st(db, "h_debt") \
                * math.exp(-_clip(quality) * minutes / 180)
            d = self._st(db, "d_deficit"); floor = 0.85 * h
            d = floor + (d - floor) \
                * math.exp(-_clip(quality) * minutes / 120) if d > floor else d
            self._set(db, "h_debt", h); self._set(db, "d_deficit", d)
            return {"d_deficit": round(d, 4), "h_debt": round(h, 4),
                    "floor_d": round(floor, 4)}

    def choose(self, candidates, minutes, ctx=None, current=None,
               switch_cost=0.02):
        ctx = ctx or {}; best = None
        with self._db() as db:
            total = sum(r[0] for r in db.execute(
                "SELECT n FROM restore_envs")) + 1
            counts = {r["env_id"]: r["n"] for r in
                      db.execute("SELECT env_id,n FROM restore_envs")}
        for env_id, feats in candidates:
            p = self.predict(env_id, feats, minutes, ctx)
            n = counts.get(str(env_id), 0)
            score = p["recovered"] + 0.1 * math.sqrt(
                math.log(total + 1) / (1 + n)) \
                - (switch_cost if current and str(env_id) != str(current)
                   else 0)
            if best is None or score > best[0]:
                best = (score, p)
        p = best[1]
        for k in ("_phi", "_frac", "_residual"):
            p.pop(k, None)
        p["score"] = round(best[0], 4)
        return p

    def stats(self):
        with self._db() as db:
            d, h = self._st(db, "d_deficit"), self._st(db, "h_debt")
            ep = db.execute(
                "SELECT COUNT(*),COALESCE(AVG(outcome_frac),0),"
                "COALESCE(AVG(perceived-outcome_frac),0) "
                "FROM restore_episodes WHERE outcome_frac IS NOT NULL"
            ).fetchone()
            envs = {r["env_id"]: {"bias": round(r["bias"], 3), "n": r["n"],
                                  "exposures": r["exposures"],
                                  "familiarity": round(r["familiarity"], 3)}
                    for r in db.execute("SELECT * FROM restore_envs")}
            w = {k: round(v, 3) for k, v in zip(PHI, self._w(db, "actual"))}
            return {"d_deficit": round(d, 3), "h_debt": round(h, 3),
                    "floor_d": round(0.85 * h, 3), "envs": envs,
                    "episodes_scored": ep[0],
                    "mean_recovered_frac": round(ep[1], 3),
                    "perceived_minus_actual": round(ep[2], 3),
                    "actual_weights": w}
