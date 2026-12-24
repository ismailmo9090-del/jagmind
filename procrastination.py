"""Procrastination & temporal motivation. Functional analogue only;
"residue" is a reported negative-affect numeric load, never felt emotion.

Temporal Motivation Theory: Motivation = (Expectancy x Value) /
(1 + Impulsiveness x Delay) — hyperbolic, so drive stays flat then
surges near the deadline. Delay is emotion regulation: avoidance removes
negative affect instantly and is reinforced; relief goes to the present
self, cost to the future self. Task aversiveness is multidimensional
(boredom/frustration/resentment etc. as opaque caller dimensions).
Perfectionistic concerns and strivings have opposite signs and cancel
when averaged, so they are separate learned features. Self-forgiveness
reduces future delay by removing the secondary guilt layer — recorded
here as measured residue reduction, not asserted. Pacing shape (work
distribution exponent) is learned; U-shaped pacing is not procrastination.
Structured displacement is accounting only, with a critical-slack guard:
avoidance bonus is suppressed when the top task cannot afford delay.
All weights zero-start, learned from lived start/defer choices; cold
start drive = expectancy x value, honestly flat in delay.
"""
import json, math, sqlite3, threading, time

def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))

class ProcrastinationMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS proc_task(tid TEXT PRIMARY KEY,
              expectancy REAL, value REAL, deadline REAL, est_work REAL,
              created REAL, intended_start REAL, first_start REAL,
              finished REAL, progress REAL DEFAULT 0,
              deferrals INT DEFAULT 0, residue REAL DEFAULT 0,
              relief_ema REAL DEFAULT 0, aversive TEXT,
              threat REAL DEFAULT 0, standard REAL DEFAULT 0,
              plan REAL DEFAULT 0, deliberate INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS proc_episode(id INTEGER PRIMARY KEY
              AUTOINCREMENT, tid TEXT, ts REAL, kind TEXT, x REAL, y REAL,
              relief REAL, neg REAL, outcome REAL, alt_value REAL);
            CREATE TABLE IF NOT EXISTS proc_weight(k TEXT PRIMARY KEY,
              w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS proc_meta(k TEXT PRIMARY KEY,
              v REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _w(self, db, k):
        r = db.execute("SELECT w FROM proc_weight WHERE k=?", (k,)).fetchone()
        return r[0] if r else 0.0

    def _learn_w(self, db, k, grad):
        r = db.execute("SELECT w,n FROM proc_weight WHERE k=?", (k,)).fetchone()
        w, n = (r[0], r[1]) if r else (0.0, 0)
        lr = 1.0 / (10 + n)
        db.execute("INSERT INTO proc_weight VALUES(?,?,?) "
                   "ON CONFLICT(k) DO UPDATE SET w=?,n=?",
                   (k, w + lr * grad, n + 1, w + lr * grad, n + 1))

    def _meta(self, db, k, default=0.0):
        r = db.execute("SELECT v FROM proc_meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def _set_meta(self, db, k, v):
        db.execute("INSERT INTO proc_meta VALUES(?,?) ON CONFLICT(k) "
                   "DO UPDATE SET v=?", (k, v, v))

    def _task(self, db, tid):
        r = db.execute("SELECT * FROM proc_task WHERE tid=?",
                       (str(tid),)).fetchone()
        if r is None:
            raise KeyError(f"unregistered task {tid!r}")
        d = dict(r)
        d["aversive"] = json.loads(d["aversive"] or "{}")
        return d

    def register(self, tid, expectancy, value, deadline, est_work,
                 aversive=None, threat=0.0, standard=0.0, plan=0.0,
                 deliberate=0, intended_start=None, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            db.execute("INSERT INTO proc_task(tid,expectancy,value,deadline,"
                       "est_work,created,intended_start,aversive,threat,"
                       "standard,plan,deliberate) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) "
                       "ON CONFLICT(tid) DO UPDATE SET expectancy=excluded.expectancy,"
                       "value=excluded.value,deadline=excluded.deadline,"
                       "est_work=excluded.est_work,aversive=excluded.aversive,"
                       "threat=excluded.threat,standard=excluded.standard,"
                       "plan=excluded.plan,deliberate=excluded.deliberate,"
                       "intended_start=excluded.intended_start",
                       (str(tid), expectancy, value, deadline, est_work, now,
                        intended_start, json.dumps(aversive or {}),
                        threat, standard, plan, int(deliberate)))
        return self.drive(tid, now=now)

    def _drive_parts(self, db, t, now, mood_neg, relief_if_deferred):
        days_left = max(0.0, (t["deadline"] - now) / 86400.0)
        gamma = max(0.0, self._w(db, "gamma"))
        gamma_eff = gamma * (1 + self._w(db, "w_mood") * mood_neg)
        calib = self._meta(db, "calib", 1.0)
        temporal = calib * t["expectancy"] * t["value"] \
            / (1 + gamma_eff * days_left)
        relief = t["relief_ema"] if relief_if_deferred is None \
            else relief_if_deferred
        parts = {"temporal": temporal, "days_left": days_left,
                 "gamma": gamma}
        total = temporal
        for dim, v in t["aversive"].items():
            c = -self._w(db, "av:" + str(dim)) * v
            parts["av:" + str(dim)] = c
            total += c
        for name, feat in (("residue", -t["residue"]),
                           ("relief", -relief),
                           ("threat", t["threat"]),
                           ("standard", t["standard"]),
                           ("plan", t["plan"])):
            c = self._w(db, "w_" + name) * feat
            parts[name] = c
            total += c
        parts["drive"] = total
        parts["_relief"] = relief
        parts["_temporal"] = temporal
        parts["_gamma_eff"] = gamma_eff
        return parts

    def drive(self, tid, now=None, mood_neg=0.0, relief_if_deferred=None):
        now = time.time() if now is None else now
        with self._db() as db:
            t = self._task(db, tid)
            parts = self._drive_parts(db, t, now, mood_neg,
                                      relief_if_deferred)
        return {k: round(v, 4) for k, v in parts.items()
                if not k.startswith("_")}

    def observe_choice(self, tid, started, now=None, relief=0.0,
                       neg_after=0.0, alt_tid=None, alt_value=0.0,
                       mood_neg=0.0):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            t = self._task(db, tid)
            parts = self._drive_parts(db, t, now, mood_neg, relief)
            target = 1.0 if started else -1.0
            err = target - parts["drive"]
            days_left = parts["days_left"]
            gamma = max(0.0, self._w(db, "gamma"))
            d_temporal_dgamma = -parts["_temporal"] * days_left \
                / (1 + parts["_gamma_eff"] * days_left) \
                if days_left > 0 else 0.0
            self._learn_w(db, "gamma", err * _clip(d_temporal_dgamma))
            # keep gamma >= 0
            if self._w(db, "gamma") < 0:
                db.execute("UPDATE proc_weight SET w=0 WHERE k='gamma'")
            for dim, v in t["aversive"].items():
                self._learn_w(db, "av:" + str(dim), err * _clip(-v))
            self._learn_w(db, "w_residue", err * _clip(-t["residue"]))
            self._learn_w(db, "w_relief", err * _clip(-relief))
            self._learn_w(db, "w_threat", err * _clip(t["threat"]))
            self._learn_w(db, "w_standard", err * _clip(t["standard"]))
            self._learn_w(db, "w_plan", err * _clip(t["plan"]))
            if mood_neg:
                self._learn_w(db, "w_mood",
                              err * _clip(-parts["_temporal"] * mood_neg))
            if started:
                if t["first_start"] is None:
                    db.execute("UPDATE proc_task SET first_start=? "
                               "WHERE tid=?", (now, str(tid)))
                    if t["intended_start"] is not None:
                        gap = max(0.0, (now - t["intended_start"]) / 86400.0)
                        gap_ema = self._meta(db, "gap_ema", 0.0)
                        n = self._meta(db, "gap_n", 0.0)
                        self._set_meta(db, "gap_ema",
                                       gap_ema + (gap - gap_ema) / (n + 1))
                        self._set_meta(db, "gap_n", n + 1)
            else:
                relief_ema = t["relief_ema"] + 0.3 * (relief
                                                      - t["relief_ema"])
                db.execute("UPDATE proc_task SET deferrals=deferrals+1,"
                           "residue=?,relief_ema=? WHERE tid=?",
                           (neg_after, relief_ema, str(tid)))
                if alt_value:
                    disp = self._meta(db, "displacement_yield", 0.0)
                    self._set_meta(db, "displacement_yield",
                                   disp + alt_value)
                    # displacement yield teaches avoidance bonus
                    self._learn_w(db, "w_avoid", _clip(alt_value))
            db.execute("INSERT INTO proc_episode(tid,ts,kind,relief,neg,"
                       "alt_value) VALUES(?,?,?,?,?,?)",
                       (str(tid), now, "start" if started else "defer",
                        relief, neg_after, alt_value))
            return self._drive_parts(db, self._task(db, tid), now,
                                     mood_neg, relief)

    def progress(self, tid, frac, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            t = self._task(db, tid)
            window = max(1e-9, t["deadline"] - t["created"])
            x = min(1.0, max(0.0, (now - t["created"]) / window))
            db.execute("UPDATE proc_task SET progress=? WHERE tid=?",
                       (frac, str(tid)))
            db.execute("INSERT INTO proc_episode(tid,ts,kind,x,y) "
                       "VALUES(?,?,?,?,?)", (str(tid), now, "progress",
                                             x, frac))
            return {"x": round(x, 4), "y": frac}

    def pacing(self, tid=None, now=None):
        with self._db() as db:
            if tid is not None:
                rows = db.execute("SELECT x,y FROM proc_episode WHERE "
                                  "tid=? AND kind='progress'",
                                  (str(tid),)).fetchall()
                if len(rows) < 2:
                    rows = db.execute("SELECT x,y FROM proc_episode WHERE "
                                      "kind='progress'").fetchall()
            else:
                rows = db.execute("SELECT x,y FROM proc_episode WHERE "
                                  "kind='progress'").fetchall()
        pts = [(r[0], r[1]) for r in rows if 0 < r[0] < 1 and 0 < r[1] < 1]
        if len(pts) < 2:
            return None
        # log-regression y = x^p  =>  log y = p log x (through origin)
        num = sum(math.log(x) * math.log(y) for x, y in pts)
        den = sum(math.log(x) ** 2 for x, y in pts)
        p = num / den if den else 1.0
        return {"p": round(p, 4), "n": len(pts),
                "predicted_at_half": round(0.5 ** p, 4)}

    def finish(self, tid, outcome, cost=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            t = self._task(db, tid)
            late = now > t["deadline"]
            if t["expectancy"] > 1e-9:
                ratio = outcome / t["expectancy"]
                calib = self._meta(db, "calib", 1.0)
                n = self._meta(db, "calib_n", 0.0)
                self._set_meta(db, "calib",
                               calib + (ratio - calib) / (n + 1))
                self._set_meta(db, "calib_n", n + 1)
            if t["est_work"] > 0 and t["first_start"] is not None:
                actual_days = max(0.0, (now - t["first_start"]) / 86400.0)
                factor = actual_days / t["est_work"] if actual_days else 1.0
                wf = self._meta(db, "work_factor", 1.0)
                n = self._meta(db, "wf_n", 0.0)
                self._set_meta(db, "work_factor",
                               wf + (factor - wf) / (n + 1))
                self._set_meta(db, "wf_n", n + 1)
            residue = min(1.0, t["residue"] + cost) if late else 0.0
            db.execute("UPDATE proc_task SET finished=?,progress=1,"
                       "residue=? WHERE tid=?", (now, residue, str(tid)))
            db.execute("INSERT INTO proc_episode(tid,ts,kind,outcome) "
                       "VALUES(?,?,?,?)", (str(tid), now, "finish", outcome))
            return {"late": late, "residue": residue,
                    "calib": round(self._meta(db, "calib", 1.0), 4),
                    "work_factor": round(self._meta(db, "work_factor", 1.0), 4)}

    def forgive(self, tid, neg_before, neg_after):
        with self.lock, self._db() as db:
            db.execute("UPDATE proc_task SET residue=? WHERE tid=?",
                       (neg_after, str(tid)))
            if neg_before > 1e-9:
                eff = 1 - neg_after / neg_before
                cur = self._meta(db, "forgive_eff", 0.0)
                n = self._meta(db, "forgive_n", 0.0)
                self._set_meta(db, "forgive_eff",
                               cur + (eff - cur) / (n + 1))
                self._set_meta(db, "forgive_n", n + 1)
            return self.drive(tid)

    def spiral(self, tid):
        with self._db() as db:
            t = self._task(db, tid)
            w = self._w(db, "w_residue")
            rows = db.execute("SELECT neg FROM proc_episode WHERE tid=? "
                              "AND kind='defer' ORDER BY id",
                              (str(tid),)).fetchall()
            trend = (rows[-1][0] - rows[0][0]) if len(rows) >= 2 else 0.0
            return {"index": round(t["deferrals"] * t["residue"] * w, 4),
                    "deferrals": t["deferrals"],
                    "residue": round(t["residue"], 4),
                    "w_residue": round(w, 4),
                    "residue_trend": round(trend, 4)}

    def rank(self, tids, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            scored = []
            for tid in tids:
                t = self._task(db, tid)
                d = self._drive_parts(db, t, now, 0.0, None)["drive"]
                days_left = max(0.0, (t["deadline"] - now) / 86400.0)
                slack = days_left - t["est_work"] \
                    * self._meta(db, "work_factor", 1.0)
                scored.append({"tid": str(tid), "drive": round(d, 4),
                               "slack_days": round(slack, 3),
                               "critical": slack < 0})
            scored.sort(key=lambda s: -s["drive"])
            if scored and not scored[0]["critical"]:
                w_avoid = self._w(db, "w_avoid")
                for s in scored[1:]:
                    s["drive"] = round(s["drive"] + w_avoid, 4)
                    s["displacement_bonus"] = round(w_avoid, 4)
                scored.sort(key=lambda s: -s["drive"])
            return scored

    def recommend_start(self, tid):
        with self._db() as db:
            t = self._task(db, tid)
            wf = self._meta(db, "work_factor", 1.0)
            gap = self._meta(db, "gap_ema", 0.0)
            start = t["deadline"] - (t["est_work"] * wf + gap) * 86400.0
            return {"recommended_start": start,
                    "work_factor": round(wf, 4),
                    "gap_buffer_days": round(gap, 4)}

    def classify_delay(self, tid):
        with self._db() as db:
            t = self._task(db, tid)
        if t["deliberate"] and t["finished"] is not None \
                and t["finished"] <= t["deadline"] and t["residue"] < 0.3:
            return "purposeful"
        if t["deferrals"] and (t["residue"] >= 0.3
                               or (t["finished"] is not None
                                   and t["finished"] > t["deadline"])):
            return "passive"
        return "unclassified"

    def stats(self):
        with self._db() as db:
            weights = {r["k"]: round(r["w"], 4) for r in
                       db.execute("SELECT * FROM proc_weight")}
            tasks = db.execute("SELECT COUNT(*) FROM proc_task").fetchone()[0]
            eps = db.execute("SELECT COUNT(*) FROM proc_episode").fetchone()[0]
            max_spiral = 0.0
            for r in db.execute("SELECT tid FROM proc_task"):
                max_spiral = max(max_spiral, self.spiral(r[0])["index"])
            return {"tasks": tasks, "episodes": eps,
                    "gamma": round(max(0.0, self._w(db, "gamma")), 4),
                    "weights": weights,
                    "gap_ema_days": round(self._meta(db, "gap_ema", 0.0), 4),
                    "work_factor": round(self._meta(db, "work_factor", 1.0), 4),
                    "calib": round(self._meta(db, "calib", 1.0), 4),
                    "pacing": self.pacing(),
                    "max_spiral": round(max_spiral, 4),
                    "displacement_yield": round(
                        self._meta(db, "displacement_yield", 0.0), 4),
                    "forgive_efficacy": round(
                        self._meta(db, "forgive_eff", 0.0), 4)}
