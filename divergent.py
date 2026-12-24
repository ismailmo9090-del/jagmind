"""Divergent thinking pool dynamics: deconfounded indices, learned routes.

Blend/insight/wandering existed; missing was the generated pool itself:
fluency/flexibility/originality/elaboration accounting deconfounded
(fluency confounds the rest, r up to .79 -- never one composite score,
per-idea means and effective counts with n), serial-order trajectory,
dominant-response suppression state (access dynamics, not a preset
flat hierarchy -- Benedek 2013), flexibility-vs-persistence dual
pathway with route learned from outcomes (mood routing never preset),
Geneplore pool->explore emergence measured against outcome, incubation
route shift (flexibility up / persistence down recorded separately),
learned constraint curve (quadratic, peak only if curvature learned
negative), evaluation apprehension separated from production blocking
and anonymity/identifiability/criteria/autonomy. Semantic distance is
a novelty-side signal paired with separate usefulness/adoption heads.
All weights zero-start: cold recommend abstains, predict_context 0.
Numeric vectors + opaque IDs only, returns numbers never prose ideas.
felt_creativity_claimed=False; indices predict achievement modestly.
"""
import json
import math
import sqlite3
import threading
import time

CTX_FEATS = ("activation", "valence", "threat", "reward", "load",
             "eval_intensity", "identifiability", "anonymity", "blocking",
             "criteria_clarity", "autonomy", "feedback_during",
             "constraint_in", "constraint_proc", "constraint_out",
             "challenge", "controlling", "switch_cost")
IDEA_FEATS = ("rarity", "dist_prompt", "redundancy", "detail",
              "completeness", "pos_norm", "run_len", "switched")


def _cos(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    da = math.sqrt(sum(x * x for x in a))
    db = math.sqrt(sum(x * x for x in b))
    if da == 0 or db == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (da * db)


class DivergentMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS dvt_w(
              scope INTEGER, head TEXT, dim TEXT, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(scope, head, dim));
            CREATE TABLE IF NOT EXISTS dvt_session(
              sid INTEGER PRIMARY KEY, ctx INTEGER, feats TEXT,
              prompt_vec TEXT, ts REAL, closed INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dvt_idea(
              sid INTEGER, iid INTEGER, pos INTEGER, cat INTEGER,
              vec TEXT, detail REAL, completeness REAL, latency REAL,
              rarity REAL, dist_prompt REAL, redundancy REAL,
              run_len INTEGER, switched INTEGER,
              PRIMARY KEY(sid, iid));
            CREATE TABLE IF NOT EXISTS dvt_park(
              sid INTEGER PRIMARY KEY, ts REAL, snapshot TEXT, feats TEXT);
            CREATE TABLE IF NOT EXISTS dvt_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, sid INTEGER,
              kind TEXT, payload TEXT, ts REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _weights(self, c, scope, head):
        w = {}
        for sc in (0, scope):
            for r in c.execute("SELECT dim,w FROM dvt_w WHERE scope=? "
                               "AND head=?", (sc, head)):
                w[r["dim"]] = w.get(r["dim"], 0.0) + r["w"]
        return w

    def _train(self, c, scope, head, feats, y):
        w = self._weights(c, scope, head)
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        err = y - pred
        denom = 1.0 + sum(v * v for v in feats.values())
        for sc in (0, scope):
            for k, v in feats.items():
                if v == 0.0:
                    continue
                r = c.execute("SELECT w,n FROM dvt_w WHERE scope=? AND "
                              "head=? AND dim=?", (sc, head, k)).fetchone()
                cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                lr = 0.5 / math.sqrt(1.0 + cn)
                nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
                c.execute("INSERT INTO dvt_w VALUES(?,?,?,?,1) "
                          "ON CONFLICT(scope,head,dim) DO UPDATE SET "
                          "w=excluded.w, n=n+1", (sc, head, k, nw))
        return pred

    def _predict(self, c, scope, head, feats):
        w = self._weights(c, scope, head)
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    @staticmethod
    def _ctx_vector(feats):
        f = {k: float(feats.get(k, 0.0)) for k in CTX_FEATS}
        for k in ("constraint_in", "constraint_proc", "constraint_out",
                  "eval_intensity"):
            f[k + "_sq"] = f[k] * f[k]
        f["eval_x_ident"] = f["eval_intensity"] * f["identifiability"]
        f["anon_x_ident"] = f["anonymity"] * f["identifiability"]
        f["feedback_x_eval"] = f["feedback_during"] * f["eval_intensity"]
        f["activation_x_valence"] = f["activation"] * f["valence"]
        return f

    def open_session(self, sid, ctx=1, feats=None, prompt_vec=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO dvt_session VALUES(?,?,?,?,?,0)",
                      (sid, ctx, json.dumps(feats or {}),
                       json.dumps(prompt_vec or []), ts))
            return {"sid": sid}

    def emit(self, sid, iid, vec, cat=None, detail=0.0, completeness=0.0,
             latency=0.0):
        with self._lock, self._db() as c:
            s = c.execute("SELECT * FROM dvt_session WHERE sid=?",
                          (sid,)).fetchone()
            prior = c.execute("SELECT * FROM dvt_idea WHERE sid=? "
                              "ORDER BY pos", (sid,)).fetchall()
            pos = len(prior)
            redundancy = max((_cos(vec, json.loads(r["vec"]))
                              for r in prior), default=0.0)
            history = c.execute("SELECT vec FROM dvt_idea WHERE sid!=?",
                                (sid,)).fetchall()
            near = max((_cos(vec, json.loads(r["vec"])) for r in history),
                       default=0.0)
            rarity = 1.0 - max(redundancy, near)
            prompt_vec = json.loads(s["prompt_vec"]) if s else []
            dist_prompt = 1.0 - _cos(vec, prompt_vec) if prompt_vec else 0.0
            if prior and cat is not None and prior[-1]["cat"] == cat:
                run_len = prior[-1]["run_len"] + 1
                switched = 0
            else:
                run_len = 1
                switched = 1 if prior else 0
            c.execute("INSERT OR REPLACE INTO dvt_idea VALUES"
                      "(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (sid, iid, pos, cat, json.dumps(vec), detail,
                       completeness, latency, rarity, dist_prompt,
                       redundancy, run_len, switched))
            return {"pos": pos, "rarity": rarity, "redundancy": redundancy,
                    "dist_prompt": dist_prompt, "run_len": run_len,
                    "switched": switched}

    def metrics(self, sid):
        with self._lock, self._db() as c:
            ideas = c.execute("SELECT * FROM dvt_idea WHERE sid=? "
                              "ORDER BY pos", (sid,)).fetchall()
            n = len(ideas)
            if n == 0:
                return {"n": 0, "effective_fluency": 0.0,
                        "effective_categories": 0.0, "mean_rarity": 0.0,
                        "mean_detail": 0.0, "persistence": 0.0,
                        "switch_rate": 0.0}
            eff = sum(1.0 - max(0.0, r["redundancy"]) for r in ideas)
            cats = {}
            for r in ideas:
                if r["cat"] is not None:
                    cats[r["cat"]] = cats.get(r["cat"], 0) + 1
            if cats:
                shares = [v / sum(cats.values()) for v in cats.values()]
                entropy = -sum(s * math.log(s) for s in shares)
                eff_cats = math.exp(entropy)
            else:
                eff_cats = 0.0
            # dominant suppression: refractory load on most-used category
            suppression = max(cats.values()) / n if cats else 0.0
            return {"n": n, "raw_fluency": n, "effective_fluency": eff,
                    "effective_categories": eff_cats,
                    "mean_rarity": sum(r["rarity"] for r in ideas) / n,
                    "mean_detail": sum(r["detail"] for r in ideas) / n,
                    "total_detail": sum(r["detail"] for r in ideas),
                    "persistence": max(r["run_len"] for r in ideas),
                    "switch_rate": sum(r["switched"] for r in ideas)
                    / max(1, n - 1),
                    "dominant_suppression": suppression,
                    "rarity_trajectory": [round(r["rarity"], 4)
                                          for r in ideas]}

    @staticmethod
    def hierarchy(strengths):
        total = sum(strengths)
        if total <= 0:
            return {"entropy": 0.0, "top_share": 0.0, "tail_mass": 0.0}
        shares = sorted((s / total for s in strengths), reverse=True)
        entropy = -sum(s * math.log(s) for s in shares if s > 0)
        med = shares[len(shares) // 2]
        tail = sum(s for s in shares if s < med)
        return {"entropy": entropy, "top_share": shares[0],
                "tail_mass": tail}

    def _idea_feats(self, c, sid, iid):
        r = c.execute("SELECT * FROM dvt_idea WHERE sid=? AND iid=?",
                      (sid, iid)).fetchone()
        n = c.execute("SELECT COUNT(*) n FROM dvt_idea WHERE sid=?",
                      (sid,)).fetchone()["n"]
        return {"rarity": r["rarity"], "dist_prompt": r["dist_prompt"],
                "redundancy": r["redundancy"], "detail": r["detail"],
                "completeness": r["completeness"],
                "pos_norm": r["pos"] / max(1, n),
                "run_len": float(r["run_len"]),
                "switched": float(r["switched"]),
                "rarity_x_detail": r["rarity"] * r["detail"]}

    def evaluate(self, sid, iid, novelty_rated=None, usefulness=None,
                 adopted=None):
        with self._lock, self._db() as c:
            s = c.execute("SELECT ctx FROM dvt_session WHERE sid=?",
                          (sid,)).fetchone()
            ctx = s["ctx"] if s else 1
            feats = self._idea_feats(c, sid, iid)
            out = {}
            for head, y in (("novelty", novelty_rated),
                            ("usefulness", usefulness),
                            ("adoption", adopted)):
                out[head + "_pred"] = self._predict(c, ctx, head, feats)
                if y is not None:
                    self._train(c, ctx, head, feats, y)
            return out

    def predict_idea(self, sid, iid):
        with self._lock, self._db() as c:
            s = c.execute("SELECT ctx FROM dvt_session WHERE sid=?",
                          (sid,)).fetchone()
            ctx = s["ctx"] if s else 1
            feats = self._idea_feats(c, sid, iid)
            return {h: self._predict(c, ctx, h, feats)
                    for h in ("novelty", "usefulness", "adoption")}

    def _route_feats(self, c, sid):
        s = c.execute("SELECT * FROM dvt_session WHERE sid=?",
                      (sid,)).fetchone()
        ctx_feats = self._ctx_vector(json.loads(s["feats"]) if s else {})
        m = self.metrics(sid)
        feats = dict(ctx_feats)
        feats.update({"eff_fluency": m["effective_fluency"] / 10.0,
                      "flexibility": m["effective_categories"] / 5.0,
                      "persistence": m["persistence"] / 5.0,
                      "mean_rarity": m["mean_rarity"],
                      "suppression": m.get("dominant_suppression", 0.0)})
        return (s["ctx"] if s else 1), feats

    def recommend(self, sid):
        with self._lock, self._db() as c:
            ctx, feats = self._route_feats(c, sid)
            scores = {r: self._predict(c, ctx, "route_" + r, feats)
                      for r in ("broaden", "deepen", "elaborate",
                                "incubate", "stop")}
            if all(v == 0.0 for v in scores.values()):
                return {"scores": scores, "abstain": True, "route": None}
            route = max(sorted(scores), key=lambda r: scores[r])
            return {"scores": scores, "abstain": False, "route": route}

    def close(self, sid, yield_quality=None, route_taken=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            s = c.execute("SELECT * FROM dvt_session WHERE sid=?",
                          (sid,)).fetchone()
            ctx = s["ctx"] if s else 1
            ctx_feats = self._ctx_vector(json.loads(s["feats"]) if s else {})
            if yield_quality is not None:
                self._train(c, ctx, "yield", ctx_feats, yield_quality)
                self._train(c, ctx, "suppress", ctx_feats, -yield_quality)
            if route_taken is not None:
                _, feats = self._route_feats(c, sid)
                for r in ("broaden", "deepen", "elaborate", "incubate",
                          "stop"):
                    self._train(c, ctx, "route_" + r, feats,
                                1.0 if r == route_taken else 0.0)
            c.execute("UPDATE dvt_session SET closed=1 WHERE sid=?", (sid,))
            c.execute("INSERT INTO dvt_ep(sid,kind,payload,ts) "
                      "VALUES(?,'close',?,?)",
                      (sid, json.dumps({"yield": yield_quality}), ts))
            return {"closed": True}

    def predict_context(self, ctx, feats):
        with self._lock, self._db() as c:
            v = self._ctx_vector(feats)
            w = self._weights(c, ctx, "yield")
            quad = w.get("constraint_out_sq", 0.0)
            lin = w.get("constraint_out", 0.0)
            peak = (-lin / (2 * quad)) if quad < -1e-9 else None
            return {"yield_pred": self._predict(c, ctx, "yield", v),
                    "suppress_pred": self._predict(c, ctx, "suppress", v),
                    "constraint_quad": quad, "constraint_peak": peak}

    def park(self, sid, filler_load=0.0, decoupling=0.0, awareness=0.0,
             ts=None):
        ts = time.time() if ts is None else ts
        snap = self.metrics(sid)
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO dvt_park VALUES(?,?,?,?)",
                      (sid, ts, json.dumps(snap),
                       json.dumps({"filler_load": filler_load,
                                   "decoupling": decoupling,
                                   "awareness": awareness,
                                   "prep_n": snap["n"]})))
            return {"parked": True, "snapshot": snap}

    def resume(self, sid, delay=0.0, ctx_changed=0.0, cue_exposure=0.0):
        snap_m = self.metrics(sid)
        with self._lock, self._db() as c:
            p = c.execute("SELECT * FROM dvt_park WHERE sid=?",
                          (sid,)).fetchone()
            if p is None:
                return {"resumed": False}
            snap = json.loads(p["snapshot"])
            pf = json.loads(p["feats"])
            s = c.execute("SELECT ctx FROM dvt_session WHERE sid=?",
                          (sid,)).fetchone()
            ctx = s["ctx"] if s else 1
            feats = {"prep_n": pf["prep_n"] / 10.0,
                     "filler_load": pf["filler_load"],
                     "decoupling": pf["decoupling"],
                     "awareness": pf["awareness"],
                     "log_delay": math.log1p(max(0.0, delay)),
                     "ctx_changed": ctx_changed,
                     "cue_exposure": cue_exposure,
                     "prep_x_filler": pf["prep_n"] / 10.0
                     * pf["filler_load"]}
            d_flex = snap_m["effective_categories"] \
                - snap["effective_categories"]
            d_persist = snap_m["persistence"] - snap["persistence"]
            d_orig = snap_m["mean_rarity"] - snap["mean_rarity"]
            self._train(c, ctx, "inc_flex", feats, d_flex)
            self._train(c, ctx, "inc_persist", feats, d_persist)
            self._train(c, ctx, "inc_orig", feats, d_orig)
            return {"resumed": True, "delta_flexibility": d_flex,
                    "delta_persistence": d_persist,
                    "delta_originality": d_orig}

    def stats(self):
        with self._lock, self._db() as c:
            s = c.execute("SELECT COUNT(*) n FROM dvt_session").fetchone()["n"]
            i = c.execute("SELECT COUNT(*) n FROM dvt_idea").fetchone()["n"]
            return {"sessions": s, "ideas": i,
                    "felt_creativity_claimed": False,
                    "composite_score": None}
