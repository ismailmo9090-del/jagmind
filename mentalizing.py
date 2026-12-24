"""Mentalizing modes, errors, and epistemic trust (functional analogue).

Mentalizing balances four polarities (automatic/controlled, self/other,
internal/external, cognitive/affective); stress switches controlled to
automatic. Errors come in two directions — hypermentalizing (attribution
beyond evidence, often confident) and hypomentalizing (under-reading) —
measured separately per person, never collapsed into one accuracy score.
Epistemic trust is gated by ostensive cues: default stance is vigilance;
ostension gates the learning rate for generalisable knowledge, never
truth. Joint attention scaffolds perspective levels (sharing -> what
they see -> how it appears). Recursion depth taxes confidence as learned
from own errors. Curse of knowledge correction is zero-start and earned.
Reputation: hearsay moves nothing until verified hearsay earns weight;
motivated-maintenance discount pressure is measured but never obeyed
(full update applied). Cohort audit is measure-only: predict() takes no
cohort argument, so group data cannot set a person's prior or enact
prejudice. Affective channel = attributed affect intensity; no
felt-emotion claim.
"""
import json, math, sqlite3, threading, time

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))

def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))

LR = 0.15

class MentalizingMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS mtl_w(scope TEXT, dim TEXT,
              w REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(scope,dim));
            CREATE TABLE IF NOT EXISTS mtl_person(person TEXT PRIMARY KEY,
              trust REAL DEFAULT 0, hyper REAL DEFAULT 0,
              hypo REAL DEFAULT 0, joint REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS mtl_ep(id INTEGER PRIMARY KEY
              AUTOINCREMENT, person TEXT, feats TEXT, pred REAL, raw REAL,
              anchor REAL, confidence REAL, actual REAL, pe REAL,
              resolved INT DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS mtl_level(person TEXT, level INT,
              succ INT DEFAULT 0, fail INT DEFAULT 0,
              PRIMARY KEY(person,level));
            CREATE TABLE IF NOT EXISTS mtl_rep(person TEXT, dim TEXT,
              mean REAL DEFAULT 0, prec REAL DEFAULT 0, n INT DEFAULT 0,
              last_ts REAL, PRIMARY KEY(person,dim));
            CREATE TABLE IF NOT EXISTS mtl_audit(cohort TEXT PRIMARY KEY,
              n INT DEFAULT 0, err REAL DEFAULT 0, conf REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS mtl_meta(k TEXT PRIMARY KEY, v REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _w(self, db, scope, dim):
        r = db.execute("SELECT w FROM mtl_w WHERE scope=? AND dim=?",
                       (scope, dim)).fetchone()
        return r[0] if r else 0.0

    def _learn(self, db, scope, dim, delta):
        db.execute("INSERT INTO mtl_w(scope,dim,w,n) VALUES(?,?,?,1) "
                   "ON CONFLICT(scope,dim) DO UPDATE SET w=w+?,n=n+1",
                   (scope, dim, delta, delta))

    def _person(self, db, person):
        db.execute("INSERT OR IGNORE INTO mtl_person(person) VALUES(?)",
                   (str(person),))
        return db.execute("SELECT * FROM mtl_person WHERE person=?",
                          (str(person),)).fetchone()

    def predict(self, person, ext=0.0, int_=0.0, aff=0.0, cog=0.0,
                evidence=0.0, arousal=0.0, load=0.0, self_focus=0.0,
                depth=1, privileged=0.0, plausibility=0.0):
        with self.lock, self._db() as db:
            p = self._person(db, person)
            scope = "self" if self_focus > 0.5 else "other"
            chans = {"ext": ext, "int": int_, "aff": aff, "cog": cog}
            contrib = {ch: self._w(db, scope, ch) * v
                       for ch, v in chans.items()}
            raw = math.tanh(sum(contrib.values()))
            anchor = math.tanh(self._w(db, scope, "int") * int_
                               + self._w(db, scope, "cog") * cog)
            c = math.tanh(self._w(db, "curse", "w")
                          * privileged * plausibility)
            pred = raw * (1 - c) + anchor * c
            mode_feats = {"arousal": arousal, "load": load,
                          "depth": depth / 5.0}
            tendency = _sig(sum(self._w(db, "mode", f) * v
                                for f, v in mode_feats.items()))
            correction = math.tanh(sum(self._w(db, "corr", f) * v
                                       for f, v in mode_feats.items()))
            recommended = max(0.0, min(1.0, tendency + correction))
            hyper_risk = p["hyper"] * max(0.0, abs(pred) - evidence)
            conf = _sig(self._w(db, "conf", "evidence") * evidence
                        + self._w(db, "conf", "joint") * p["joint"]
                        - p["hyper"] * 3 - hyper_risk * 4
                        - self._w(db, "conf", "depth") * depth / 5.0)
            denom = abs(contrib["cog"]) + abs(contrib["aff"]) + 1e-9
            balance = 1 - abs(contrib["cog"] - contrib["aff"]) / denom
            feats = dict(chans, evidence=evidence, arousal=arousal,
                         load=load, self_focus=self_focus, depth=depth,
                         privileged=privileged, plausibility=plausibility,
                         scope=scope)
            cur = db.execute(
                "INSERT INTO mtl_ep(person,feats,pred,raw,anchor,"
                "confidence,ts) VALUES(?,?,?,?,?,?,?)",
                (str(person), json.dumps(feats), pred, raw, anchor, conf,
                 time.time()))
            return {"episode_id": cur.lastrowid, "pred": round(pred, 4),
                    "raw": round(raw, 4), "anchor": round(anchor, 4),
                    "confidence": round(conf, 4),
                    "tendency": round(tendency, 4),
                    "correction_demand": round(correction, 4),
                    "recommended_controlled": round(recommended, 4),
                    "balance": round(balance, 4),
                    "hyper_risk": round(p["hyper"], 4),
                    "hypo_risk": round(p["hypo"], 4)}

    def resolve(self, episode_id, actual):
        with self.lock, self._db() as db:
            ep = db.execute("SELECT * FROM mtl_ep WHERE id=?",
                            (episode_id,)).fetchone()
            if ep is None or ep["resolved"]:
                return None
            f = json.loads(ep["feats"])
            pe = actual - ep["pred"]
            scope = f["scope"]
            for ch in ("ext", "int", "aff", "cog"):
                self._learn(db, scope, ch, LR * pe * f[ch])
            self._learn(db, "curse", "w",
                        LR * pe * (ep["anchor"] - ep["raw"])
                        * f["privileged"] * f["plausibility"])
            r = db.execute("SELECT v FROM mtl_meta WHERE k='baseline_pe'"
                           ).fetchone()
            baseline = r[0] if r else 0.0
            for feat, v in (("arousal", f["arousal"]), ("load", f["load"]),
                            ("depth", f["depth"] / 5.0)):
                self._learn(db, "corr", feat,
                            LR * (abs(pe) - baseline) * v)
                self._learn(db, "mode", feat,
                            LR * (abs(pe) - baseline) * v)
            self._learn(db, "conf", "evidence",
                        LR * ((1 - abs(pe)) - ep["confidence"]) * f["evidence"])
            self._learn(db, "conf", "depth",
                        LR * (abs(pe) - baseline) * f["depth"] / 5.0)
            new_base = baseline + 0.1 * (abs(pe) - baseline)
            db.execute("INSERT INTO mtl_meta VALUES('baseline_pe',?) "
                       "ON CONFLICT(k) DO UPDATE SET v=?",
                       (new_base, new_base))
            p = self._person(db, ep["person"])
            over = max(0.0, abs(ep["pred"]) - abs(actual))
            under = max(0.0, abs(actual) - abs(ep["pred"]))
            db.execute("UPDATE mtl_person SET hyper=?,hypo=?,n=n+1 "
                       "WHERE person=?",
                       (p["hyper"] + 0.2 * (over - p["hyper"]),
                        p["hypo"] + 0.2 * (under - p["hypo"]), ep["person"]))
            db.execute("UPDATE mtl_ep SET actual=?,pe=?,resolved=1 "
                       "WHERE id=?", (actual, pe, episode_id))
            return {"pe": round(pe, 4), "hyper": round(
                p["hyper"] + 0.2 * (over - p["hyper"]), 4)}

    def teach(self, person, ostensive, verified, generalised):
        with self.lock, self._db() as db:
            p = self._person(db, person)
            acceptance = _sig(self._w(db, "ost", "w") * ostensive
                              + p["trust"] * 2 - 0.5)
            self._learn(db, "ost", "w",
                        LR * (verified - acceptance) * ostensive)
            new_trust = p["trust"] + 0.2 * (verified - p["trust"])
            db.execute("UPDATE mtl_person SET trust=? WHERE person=?",
                       (new_trust, str(person)))
            return {"acceptance": round(acceptance, 4),
                    "vigilance": round(1 - acceptance, 4),
                    "semantic_route": round(
                        acceptance * verified * generalised, 4),
                    "trust": round(new_trust, 4)}

    def joint(self, person, level, gaze_follow, check_back, success):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO mtl_level VALUES(?,?,?,?) "
                       "ON CONFLICT(person,level) DO UPDATE SET "
                       "succ=succ+?,fail=fail+?",
                       (str(person), int(level), int(bool(success)),
                        int(not success), int(bool(success)),
                        int(not success)))
            p = self._person(db, person)
            if success:
                signal = 0.5 * (gaze_follow + check_back)
                db.execute("UPDATE mtl_person SET joint=? WHERE person=?",
                           (p["joint"] + 0.2 * (signal - p["joint"]),
                            str(person)))
            return self.perspective(person, level)

    def perspective(self, person, level):
        with self._db() as db:
            comps = []
            for lv in range(int(level) + 1):
                r = db.execute("SELECT succ,fail FROM mtl_level WHERE "
                               "person=? AND level=?",
                               (str(person), lv)).fetchone()
                if r and (r[0] + r[1]) > 0:
                    comps.append(r[0] / (r[0] + r[1]))
                else:
                    comps.append(0.0)
            eff = 1.0
            for c in comps:
                eff *= c
            return {"person": str(person), "level": int(level),
                    "competence": round(comps[-1], 4),
                    "effective": round(eff, 4),
                    "ladder": [round(c, 4) for c in comps]}

    def reputation_observe(self, person, dim, value, direct, closeness=0.0,
                           dt=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO mtl_rep(person,dim) "
                       "VALUES(?,?)", (str(person), str(dim)))
            r = db.execute("SELECT * FROM mtl_rep WHERE person=? AND dim=?",
                           (str(person), str(dim))).fetchone()
            prior_mean, prec = r["mean"], r["prec"]
            pe = value - prior_mean
            w_decay = self._w(db, "rep", "decay")
            prec_eff = prec * math.exp(-dt * max(0.0, w_decay))
            if dt > 0 and abs(pe) > 0.5:
                self._learn(db, "rep", "decay", LR * abs(pe) * min(dt, 5))
            if direct:
                s = 1.0
            else:
                s = math.tanh(self._w(db, "rep", "hearsay"))
                self._learn(db, "rep", "hearsay",
                            LR * (1 - abs(pe)) * 1.0)
            alpha = s / (prec_eff + s) if (prec_eff + s) > 0 else 0.0
            if closeness > 0.5 and pe < 0:
                # measure discount pressure, never obey it
                self._learn(db, "maintain", "discount",
                            LR * closeness * abs(pe))
            new_mean = prior_mean + alpha * pe
            db.execute("UPDATE mtl_rep SET mean=?,prec=?,n=n+1,last_ts=? "
                       "WHERE person=? AND dim=?",
                       (new_mean, prec_eff + s, time.time(),
                        str(person), str(dim)))
            return {"prior_mean": round(prior_mean, 4),
                    "pe": round(pe, 4), "alpha": round(alpha, 4),
                    "new_mean": round(new_mean, 4),
                    "source_weight": round(s, 4)}

    def audit_record(self, cohort, pred, actual, confidence):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO mtl_audit VALUES(?,1,?,?) "
                       "ON CONFLICT(cohort) DO UPDATE SET n=n+1,"
                       "err=err+?,conf=conf+?",
                       (str(cohort), abs(pred - actual), confidence,
                        abs(pred - actual), confidence))

    def audit_disparity(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM mtl_audit WHERE n>0").fetchall()
            if len(rows) < 2:
                return {"cohorts": len(rows), "error_disparity": 0.0,
                        "calibration_gap": 0.0}
            errs = [r["err"] / r["n"] for r in rows]
            cals = [abs(r["conf"] / r["n"] - (1 - r["err"] / r["n"]))
                    for r in rows]
            return {"cohorts": len(rows),
                    "error_disparity": round(max(errs) - min(errs), 4),
                    "calibration_gap": round(max(cals) - min(cals), 4)}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return {"episodes": q("SELECT COUNT(*) FROM mtl_ep"),
                    "resolved": q("SELECT COUNT(*) FROM mtl_ep "
                                  "WHERE resolved=1"),
                    "mean_abs_pe": round(q(
                        "SELECT AVG(ABS(pe)) FROM mtl_ep WHERE resolved=1"), 4),
                    "persons": q("SELECT COUNT(*) FROM mtl_person"),
                    "mean_hyper": round(q(
                        "SELECT AVG(hyper) FROM mtl_person"), 4),
                    "mean_hypo": round(q(
                        "SELECT AVG(hypo) FROM mtl_person"), 4),
                    "mean_trust": round(q(
                        "SELECT AVG(trust) FROM mtl_person"), 4),
                    "audit": self.audit_disparity(),
                    "weights": {f"{r['scope']}:{r['dim']}": round(r["w"], 3)
                                for r in db.execute(
                                    "SELECT * FROM mtl_w WHERE w!=0")}}
