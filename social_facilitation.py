"""Social facilitation / audience effects: signed deltas vs solo baseline.

Presence of others is an interaction, not a main effect (Bond & Titus):
simple/mastered performance may improve, complex/novel may impair, and
speed/accuracy/effort dissociate. Zajonc: drive strengthens the dominant
response, so quality sign follows dominant-response correctness x
strength, mastery flipping the sign over learning. Evaluation potential
(Cottrell) and mere presence are independent channels with independently
learned weights; distraction-conflict/attentional narrowing (Baron,
Huguet) gets an interference head whose coefficients may go negative.
Audience vs coaction, mediated/virtual presence (co-presence, realism,
control moderators), and social loafing under pooled output
(identifiability/indispensability/evaluation, expectancy x
instrumentality x value) are separate learned channels -- facilitation
and loafing can co-occur in different heads. Every coefficient learned
from zero per (task, context, head); untrained or zero social load
predicts exactly 0.0. Deltas are associational unless the caller
randomised presence against a matched solo baseline.
felt_presence/felt_anxiety/felt_evaluation are always False.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("quality", "speed", "effort", "dominant", "interference")
REQUIRED = ("complexity", "mastery", "dominant_correct")
CHANNELS = (
    "presence", "audience_share", "coactor_share", "mediated_share",
    "experimenter_load", "evaluation_potential", "distraction",
    "unpredictability", "comparison_potential", "group_load",
    "identifiability", "indispensability", "expectancy",
    "instrumentality", "task_value", "co_presence", "realism", "control",
    "complexity", "mastery", "dominant_strength", "dominant_correct",
    "interference_load", "coordination_demand", "condition_demand",
    "time_pressure", "precision_pressure", "arousal_proxy",
    "coworker_expected",
)


def _features(x):
    p = x.get("presence", 0.0)
    g = x.get("group_load", 0.0)
    e = x.get("experimenter_load", 0.0)
    med = p * x.get("mediated_share", 0.0)
    return {
        "p": p,
        "p_audience": p * x.get("audience_share", 0.0),
        "p_coactor": p * x.get("coactor_share", 0.0),
        "p_mediated": med,
        "experimenter": e,
        "p_eval": p * x.get("evaluation_potential", 0.0),
        "exp_eval": e * x.get("evaluation_potential", 0.0),
        "p_distraction": p * x.get("distraction", 0.0),
        "p_unpredict": p * x.get("unpredictability", 0.0),
        "p_coactor_comp": p * x.get("coactor_share", 0.0)
        * x.get("comparison_potential", 0.0),
        "p_med_copres": med * x.get("co_presence", 0.0),
        "p_med_real": med * x.get("realism", 0.0),
        "p_control": p * x.get("control", 0.0),
        "p_dom": p * x["dominant_correct"]
        * x.get("dominant_strength", 0.0),
        "p_complexity": p * x["complexity"],
        "p_mastery": p * x["mastery"],
        "p_cplx_unmastered": p * x["complexity"] * (1 - x["mastery"]),
        "p_interf": p * x.get("interference_load", 0.0),
        "p_distr_interf": p * x.get("distraction", 0.0)
        * x.get("interference_load", 0.0),
        "p_coord": p * x.get("coordination_demand", 0.0),
        "p_condition": p * x.get("condition_demand", 0.0),
        "p_time_press": p * x.get("time_pressure", 0.0),
        "p_prec_press": p * x.get("precision_pressure", 0.0),
        "p_arousal": p * x.get("arousal_proxy", 0.0),
        "p_arousal2": p * x.get("arousal_proxy", 0.0) ** 2,
        "p_arousal_cplx": p * x.get("arousal_proxy", 0.0) * x["complexity"],
        "group": g,
        "group_unident": g * (1 - x.get("identifiability", 0.0)),
        "group_dispens": g * (1 - x.get("indispensability", 0.0)),
        "group_eval": g * x.get("evaluation_potential", 0.0),
        "group_comp": g * x.get("comparison_potential", 0.0),
        "group_eiv": g * x.get("expectancy", 0.0)
        * x.get("instrumentality", 0.0) * x.get("task_value", 0.0),
        "group_coworker": g * x.get("coworker_expected", 0.0),
    }


class SocialFacilitationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS socfac_base(
              task TEXT, ctx TEXT, n INTEGER DEFAULT 0, quality REAL,
              speed REAL, effort REAL, dominant REAL, interference REAL,
              PRIMARY KEY(task, ctx));
            CREATE TABLE IF NOT EXISTS socfac_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, ctx TEXT,
              audience TEXT, feats_json TEXT, d_quality REAL,
              d_speed REAL, d_effort REAL, d_dominant REAL,
              d_interference REAL, trained INTEGER, ts REAL);
            CREATE TABLE IF NOT EXISTS socfac_w(
              task TEXT, ctx TEXT, head TEXT, feat TEXT, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(task, ctx, head, feat));
            CREATE TABLE IF NOT EXISTS socfac_range(
              task TEXT, ctx TEXT, feat TEXT, lo REAL, hi REAL,
              PRIMARY KEY(task, ctx, feat));
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _validate(self, x):
        unknown = set(x) - set(CHANNELS)
        if unknown:
            raise ValueError(f"unknown channels: {sorted(unknown)}")
        for k in REQUIRED:
            if k not in x:
                raise ValueError(f"required channel missing: {k}")
        for k, v in x.items():
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"non-finite channel: {k}")

    def observe_solo(self, task, ctx, quality, speed, effort, dominant,
                     interference, ts=None):
        vals = dict(zip(HEADS, (quality, speed, effort, dominant,
                                interference)))
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM socfac_base WHERE task=? AND ctx=?",
                          (task, ctx)).fetchone()
            if r is None:
                c.execute("INSERT INTO socfac_base VALUES(?,?,1,?,?,?,?,?)",
                          (task, ctx, quality, speed, effort, dominant,
                           interference))
                return {"n": 1, **vals}
            n = r["n"] + 1
            new = {h: r[h] + (vals[h] - r[h]) / n for h in HEADS}
            c.execute("UPDATE socfac_base SET n=?, quality=?, speed=?, "
                      "effort=?, dominant=?, interference=? WHERE task=? "
                      "AND ctx=?", (n, new["quality"], new["speed"],
                                    new["effort"], new["dominant"],
                                    new["interference"], task, ctx))
            return {"n": n, **new}

    def _weights(self, c, task, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM socfac_w WHERE task=? AND ctx=? AND head=?",
            (task, ctx, head))}

    def _predict_conn(self, c, task, ctx, x):
        feats = _features(x)
        out = {}
        for head in HEADS:
            w = self._weights(c, task, ctx, head)
            out[head] = sum(w.get(f, 0.0) * v for f, v in feats.items())
        return out, feats

    def observe(self, task, ctx, audience, x, quality, speed, effort,
                dominant, interference, ts=None):
        self._validate(x)
        ts = time.time() if ts is None else ts
        vals = dict(zip(HEADS, (quality, speed, effort, dominant,
                                interference)))
        with self._lock, self._db() as c:
            base = c.execute("SELECT * FROM socfac_base WHERE task=? "
                             "AND ctx=?", (task, ctx)).fetchone()
            if base is None:
                c.execute("INSERT INTO socfac_ep(task,ctx,audience,"
                          "feats_json,trained,ts) VALUES(?,?,?,?,0,?)",
                          (task, ctx, audience, json.dumps(x), ts))
                return {"trained": False, "reason": "no_solo_baseline"}
            deltas = {h: vals[h] - base[h] for h in HEADS}
            pred, feats = self._predict_conn(c, task, ctx, x)
            denom = 1.0 + sum(v * v for v in feats.values())
            for head in HEADS:
                err = deltas[head] - pred[head]
                w = self._weights(c, task, ctx, head)
                for f, v in feats.items():
                    if v == 0.0:
                        continue
                    nw = max(-4.0, min(4.0, w.get(f, 0.0)
                                       + 0.5 * err * v / denom))
                    c.execute(
                        "INSERT INTO socfac_w(task,ctx,head,feat,w,n) "
                        "VALUES(?,?,?,?,?,1) ON CONFLICT(task,ctx,head,feat) "
                        "DO UPDATE SET w=excluded.w, n=n+1",
                        (task, ctx, head, f, nw))
            for k, v in x.items():
                r = c.execute("SELECT lo,hi FROM socfac_range WHERE task=? "
                              "AND ctx=? AND feat=?",
                              (task, ctx, k)).fetchone()
                if r is None:
                    c.execute("INSERT INTO socfac_range VALUES(?,?,?,?,?)",
                              (task, ctx, k, v, v))
                else:
                    c.execute("UPDATE socfac_range SET lo=?, hi=? WHERE "
                              "task=? AND ctx=? AND feat=?",
                              (min(r["lo"], v), max(r["hi"], v),
                               task, ctx, k))
            c.execute("INSERT INTO socfac_ep(task,ctx,audience,feats_json,"
                      "d_quality,d_speed,d_effort,d_dominant,"
                      "d_interference,trained,ts) "
                      "VALUES(?,?,?,?,?,?,?,?,?,1,?)",
                      (task, ctx, audience, json.dumps(x), deltas["quality"],
                       deltas["speed"], deltas["effort"], deltas["dominant"],
                       deltas["interference"], ts))
            return {"trained": True, "deltas": deltas, "predicted": pred}

    def predict(self, task, ctx, x):
        self._validate(x)
        with self._lock, self._db() as c:
            pred, _ = self._predict_conn(c, task, ctx, x)
            base = c.execute("SELECT n FROM socfac_base WHERE task=? "
                             "AND ctx=?", (task, ctx)).fetchone()
            eps = c.execute("SELECT COUNT(*) n FROM socfac_ep WHERE task=? "
                            "AND ctx=? AND trained=1",
                            (task, ctx)).fetchone()["n"]
            oor = 0
            for k, v in x.items():
                r = c.execute("SELECT lo,hi FROM socfac_range WHERE task=? "
                              "AND ctx=? AND feat=?",
                              (task, ctx, k)).fetchone()
                if r and (v < r["lo"] or v > r["hi"]):
                    oor += 1
            out = {f"{h}_delta_hat": pred[h] for h in HEADS}
            out.update({"n_baseline": base["n"] if base else 0,
                        "n_episodes": eps, "out_of_range": oor,
                        "felt_presence": False, "felt_anxiety": False,
                        "felt_evaluation": False})
            return out

    def compare(self, task, ctx, candidates, objective):
        """Rank caller arrangements by caller objective weights over heads.
        Owner instruction overrides any recommendation."""
        scored = []
        for cid, x in candidates:
            pred = self.predict(task, ctx, x)
            score = sum(objective.get(h, 0.0) * pred[f"{h}_delta_hat"]
                        for h in HEADS)
            scored.append((cid, score))
        return sorted(scored, key=lambda t: -t[1])

    def stats(self):
        with self._lock, self._db() as c:
            bases = c.execute("SELECT COUNT(*) n FROM socfac_base") \
                .fetchone()["n"]
            eps = c.execute("SELECT COUNT(*) n, SUM(trained) t "
                            "FROM socfac_ep").fetchone()
            norms = {}
            for head in HEADS:
                r = c.execute("SELECT SUM(w*w) s FROM socfac_w WHERE head=?",
                              (head,)).fetchone()
                norms[head] = round(math.sqrt(r["s"] or 0.0), 4)
            return {"baselines": bases, "episodes": eps["n"],
                    "trained_episodes": eps["t"] or 0,
                    "weight_norms": norms, "felt_presence": False,
                    "felt_anxiety": False, "felt_evaluation": False}
