"""Unfinished-task dynamics: Zeigarnik / Ovsiankina (Round 185).

Honest starting point from the literature: the classic Zeigarnik recall
advantage does not replicate as a main effect (2025 meta-analysis ratio
~0.99); spontaneous resumption, intrusion/interference during other
work, and discharge by substitute or specific plan are the live
phenomena, all moderated by ego involvement, engagement, similarity,
and context, with signs that can flip. So this module asserts nothing:
five zero-start sign-free heads (recall, resume, intrusion,
interference, log_latency) learn from this mind's own interrupted vs
completed episodes, and can learn that unfinished tasks are recalled
worse. There is no structural "tension" variable; any pull summary is
the learned predictions themselves. Discharge events (completion,
substitute, plan, closure, release) enter as numeric covariates whose
effect is learned, never preset. Owner directive overrides the resume
bid exactly and owner-directive probes never train. Intention
deactivation stays in prospective.py, incubation parking in
cognition.py, plan enactment in mcii_mind.py, shielding multiplier in
goals.py (this module only measures accessibility/intrusion).
felt=False, tension_claimed=False.
"""
import json
import math
import sqlite3
import threading
import time

HEADS_LOGIT = ("recall", "resume", "intrusion")
HEADS_REG = ("interference", "log_latency")
HEADS = HEADS_LOGIT + HEADS_REG
# status: 0 running, 1 interrupted, 2 completed, 3 released


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class UnfinishedMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS zg_task(
                  task_id INTEGER PRIMARY KEY, t_open REAL, value REAL,
                  expectancy REAL, engagement REAL, ego REAL, achieve REAL,
                  fatigue REAL, extrinsic REAL, status INTEGER DEFAULT 0,
                  progress_stop REAL DEFAULT 0, boundary REAL DEFAULT 0,
                  prep_lag REAL DEFAULT 0, t_stop REAL,
                  plan_mass REAL DEFAULT 0, substitute_mass REAL DEFAULT 0,
                  closure_signal REAL DEFAULT 0,
                  owner_directive REAL DEFAULT 0,
                  owner_lock INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS zg_event(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER,
                  t REAL, kind INTEGER, a REAL, b REAL, c REAL);
                CREATE TABLE IF NOT EXISTS zg_probe(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER,
                  t REAL, feats TEXT, recall REAL, resumed REAL,
                  intrusion REAL, interference REAL, log_latency REAL,
                  owner_directive REAL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS zg_w(
                  head TEXT, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS zg_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- task lifecycle ----------
    def open_task(self, task_id, t=0.0, value=0.0, expectancy=0.0,
                  engagement=0.0, ego=0.0, achieve=0.0, fatigue=0.0,
                  extrinsic=0.0, owner_directive=0.0, owner_lock=0):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO zg_task(task_id,t_open,value,"
                      "expectancy,engagement,ego,achieve,fatigue,extrinsic,"
                      "owner_directive,owner_lock) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (int(task_id), float(t), float(value), float(expectancy),
                       float(engagement), float(ego), float(achieve),
                       float(fatigue), float(extrinsic),
                       float(owner_directive), int(owner_lock)))
        return {"task_id": int(task_id), "status": 0}

    def _event(self, c, task_id, t, kind, a=0.0, b=0.0, cc=0.0):
        c.execute("INSERT INTO zg_event(task_id,t,kind,a,b,c) VALUES (?,?,?,?,?,?)",
                  (int(task_id), float(t), int(kind), float(a), float(b), float(cc)))

    def interrupt(self, task_id, progress, t=0.0, boundary=0.0, prep_lag=0.0):
        with self._lock, self._db() as c:
            c.execute("UPDATE zg_task SET status=1, progress_stop=?, t_stop=?, "
                      "boundary=?, prep_lag=? WHERE task_id=?",
                      (float(progress), float(t), float(boundary),
                       float(prep_lag), int(task_id)))
            self._event(c, task_id, t, 1, progress, boundary, prep_lag)
        return {"task_id": int(task_id), "status": 1}

    def complete(self, task_id, t=0.0, closure_signal=0.0):
        with self._lock, self._db() as c:
            c.execute("UPDATE zg_task SET status=2, progress_stop=1, t_stop=?, "
                      "closure_signal=? WHERE task_id=?",
                      (float(t), float(closure_signal), int(task_id)))
            self._event(c, task_id, t, 2, closure_signal)
        return {"task_id": int(task_id), "status": 2}

    def release(self, task_id, t=0.0):
        """Close the episode only; the disengagement decision itself
        belongs to goal_adjustment.py. Owner-locked tasks refuse."""
        with self._lock, self._db() as c:
            row = c.execute("SELECT owner_lock FROM zg_task WHERE task_id=?",
                            (int(task_id),)).fetchone()
            if row is not None and row["owner_lock"]:
                return {"task_id": int(task_id), "refused": True,
                        "owner_gate": True}
            c.execute("UPDATE zg_task SET status=3, t_stop=? WHERE task_id=?",
                      (float(t), int(task_id)))
            self._event(c, task_id, t, 6)
        return {"task_id": int(task_id), "status": 3, "refused": False}

    def record_substitute(self, task_id, similarity, difficulty,
                          completion_fraction, t=0.0):
        mass = float(similarity) * float(difficulty) * float(completion_fraction)
        with self._lock, self._db() as c:
            c.execute("UPDATE zg_task SET substitute_mass=? WHERE task_id=?",
                      (mass, int(task_id)))
            self._event(c, task_id, t, 3, similarity, difficulty,
                        completion_fraction)
        return {"substitute_mass": mass}

    def record_plan(self, task_id, specificity, credibility, t=0.0):
        mass = float(specificity) * float(credibility)
        with self._lock, self._db() as c:
            c.execute("UPDATE zg_task SET plan_mass=? WHERE task_id=?",
                      (mass, int(task_id)))
            self._event(c, task_id, t, 4, specificity, credibility)
        return {"plan_mass": mass}

    def record_closure(self, task_id, signal, t=0.0):
        with self._lock, self._db() as c:
            c.execute("UPDATE zg_task SET closure_signal=? WHERE task_id=?",
                      (float(signal), int(task_id)))
            self._event(c, task_id, t, 5, signal)
        return {"closure_signal": float(signal)}

    # ---------- structural features ----------
    def features(self, task_id, t=None, _c=None, **ctx):
        own = _c is None
        c = self._db() if own else _c
        try:
            g = c.execute("SELECT * FROM zg_task WHERE task_id=?",
                          (int(task_id),)).fetchone()
            if g is None:
                raise KeyError(f"unknown task {task_id}")
        finally:
            if own:
                c.close()

        def pick(name, default):
            return float(ctx[name]) if name in ctx else float(default)

        status = int(ctx.get("status", g["status"]))
        open_op = 1.0 if status in (0, 1) else 0.0
        if "remaining" in ctx:
            remaining = float(ctx["remaining"])
        elif status >= 2:
            remaining = 0.0
        else:
            remaining = 1.0 - float(g["progress_stop"] or 0.0)
        engagement = pick("engagement", g["engagement"] or 0.0)
        ego = pick("ego", g["ego"] or 0.0)
        achieve = _clip(pick("achieve", g["achieve"] or 0.0), -1.0, 1.0)
        if "log_delay" in ctx:
            log_delay = float(ctx["log_delay"])
        elif t is not None and g["t_stop"] is not None:
            log_delay = math.log1p(max(0.0, float(t) - g["t_stop"]))
        else:
            log_delay = 0.0
        focal = pick("focal_commit", 0.0)
        alt_sim = pick("alt_similarity", 0.0)
        facil = pick("facilitation", 0.0)
        feats = {
            "bias": 1.0, "open": open_op,
            "remaining": remaining, "remaining_sq": remaining * remaining,
            "engagement": engagement,
            "open_x_engagement": open_op * engagement,
            "ego": ego, "open_x_ego": open_op * ego,
            "achieve": achieve,
            "open_x_achieve_x_ego": open_op * achieve * ego,
            "plan_mass": pick("plan_mass", g["plan_mass"] or 0.0),
            "substitute_mass": pick("substitute_mass",
                                    g["substitute_mass"] or 0.0),
            "alt_attract": pick("alt_attract", 0.0),
            "alt_similarity": alt_sim,
            "focal_commit": focal, "facilitation": facil,
            "focal_x_alt_sim": focal * alt_sim,
            "focal_x_facil": focal * facil,
            "interp_load": pick("interp_load", 0.0),
            "fatigue": pick("fatigue", g["fatigue"] or 0.0),
            "boundary": pick("boundary", g["boundary"] or 0.0),
            "cue_return": pick("cue_return", 0.0),
            "extrinsic": pick("extrinsic", g["extrinsic"] or 0.0),
            "value": pick("value", g["value"] or 0.0),
            "expectancy": pick("expectancy", g["expectancy"] or 0.0),
            "log_delay": log_delay,
            "closure_signal": pick("closure_signal",
                                   g["closure_signal"] or 0.0),
        }
        return {k: _clip(v, -2.0, 2.0) for k, v in feats.items()}

    # ---------- learned heads ----------
    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in
                c.execute("SELECT feat, w FROM zg_w WHERE head=?", (head,))}

    def _head_n(self, c, head):
        r = c.execute("SELECT v FROM zg_meta WHERE k=?", (f"n:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, feats):
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _predict_feats(self, c, feats):
        out = {}
        for head in HEADS:
            s = self._score(self._weights(c, head), feats)
            out[head] = (1.0 / (1.0 + math.exp(-_clip(s, -30, 30)))
                         if head in HEADS_LOGIT else s)
        return out

    def _train(self, c, head, feats, target):
        w = self._weights(c, head)
        s = self._score(w, feats)
        if head in HEADS_LOGIT:
            err = target - 1.0 / (1.0 + math.exp(-_clip(s, -30, 30)))
        else:
            err = target - s
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + 0.9 * err * v / denom, -6.0, 6.0)
            c.execute("INSERT INTO zg_w(head,feat,w,n) VALUES (?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w, n=n+1",
                      (head, k, nw))
        c.execute("INSERT INTO zg_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{head}",))

    def predict(self, task_id, t=None, **ctx):
        with self._lock, self._db() as c:
            feats = self.features(task_id, t=t, _c=c, **ctx)
            p = self._predict_feats(c, feats)
            g = c.execute("SELECT owner_directive FROM zg_task WHERE task_id=?",
                          (int(task_id),)).fetchone()
            ev = {h: self._head_n(c, h) for h in HEADS}
        directive = float(g["owner_directive"] or 0.0) if g else 0.0
        final_bid = _clip(directive, 0.0, 1.0) if directive != 0.0 else p["resume"]
        return {"p_recall": p["recall"], "p_resume": p["resume"],
                "p_intrusion": p["intrusion"],
                "interference_pred": p["interference"],
                "log_latency_pred": p["log_latency"],
                "evidence_n": ev, "final_resume_bid": final_bid,
                "owner_gate": directive != 0.0,
                "felt": False, "tension_claimed": False}

    def observe_probe(self, task_id, t=0.0, recall=None, resumed=None,
                      intrusion=None, interference=None, latency=None,
                      owner_directive=0.0, **ctx):
        with self._lock, self._db() as c:
            feats = self.features(task_id, t=t, _c=c, **ctx)
            pre = self._predict_feats(c, feats)
            log_lat = (math.log1p(max(0.0, float(latency)))
                       if latency is not None else None)
            c.execute("INSERT INTO zg_probe(task_id,t,feats,recall,resumed,"
                      "intrusion,interference,log_latency,owner_directive) "
                      "VALUES (?,?,?,?,?,?,?,?,?)",
                      (int(task_id), float(t), json.dumps(feats), recall,
                       resumed, intrusion, interference, log_lat,
                       float(owner_directive)))
            if owner_directive:
                c.execute("INSERT INTO zg_meta(k,v) VALUES('owner_gated',1) "
                          "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"trained": False, "owner_gate": True, "pre": pre}
            for head, val in (("recall", recall), ("resume", resumed),
                              ("intrusion", intrusion),
                              ("interference", interference),
                              ("log_latency", log_lat)):
                if val is not None:
                    self._train(c, head, feats, float(val))
        return {"trained": True, "owner_gate": False, "pre": pre}

    def resume_choice(self, task_ids, t=None, **ctx):
        """Measurement of the mind's own predicted resumption per task.
        Not a recommendation for steering anyone."""
        rows = [(int(tid), self.predict(tid, t=t, **ctx)["p_resume"])
                for tid in task_ids]
        return sorted(rows, key=lambda r: -r[1])

    def stats(self):
        with self._lock, self._db() as c:
            by_status = {int(r["status"]): r["n"] for r in c.execute(
                "SELECT status, COUNT(*) n FROM zg_task GROUP BY status")}
            probes = c.execute("SELECT feats, recall, resumed, intrusion, "
                               "interference FROM zg_probe").fetchall()
            heads = {}
            for head in HEADS:
                w = self._weights(c, head)
                heads[head] = {
                    "n": self._head_n(c, head),
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                    "top": [(k, round(v, 4)) for k, v in
                            sorted(w.items(), key=lambda kv: -abs(kv[1]))[:3]],
                }
            gated = c.execute("SELECT v FROM zg_meta WHERE k='owner_gated'").fetchone()
        # descriptive observed means only, labelled as such
        desc = {}
        for label, want_open in (("open", 1.0), ("closed", 0.0)):
            rows = [r for r in probes
                    if json.loads(r["feats"]).get("open") == want_open]
            desc[label] = {}
            for col in ("recall", "resumed", "intrusion", "interference"):
                vals = [r[col] for r in rows if r[col] is not None]
                desc[label][col] = (round(sum(vals) / len(vals), 4)
                                    if vals else None)
        return {"tasks_by_status": by_status, "probes": len(probes),
                "descriptive_observed_means": desc, "heads": heads,
                "owner_gated_probes": int(gated["v"]) if gated else 0,
                "felt": False, "tension_claimed": False,
                "sentience_claimed": False}
