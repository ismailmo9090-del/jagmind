"""Burnout dynamics: three slow traces, demands-resources, recovery.

Acute fatigue/stress/restoration/support exist; missing was the slow
per-context layer: exhaustion, mental distance/cynicism and reduced
efficacy as three separable traces never summed, no stage order or
profile labels (cross-lags learned sign-free), demands-resources
mismatch vectors with challenge vs hindrance separate (both can raise
exhaustion while engagement differs), resource stock with learned
loss/gain asymmetry and spiral feedback, recovery multi-channel
state-dependent with fade-out on re-exposure to unchanged demands,
structural-vs-individual intervention locus learned not assumed.
Zero-start: fresh traces 0, predicted deltas exactly 0, evidence_n
reported instead of thresholds. Functional analogue only: felt=False,
diagnosis=None, never labels a person or infers depression
(exhaustion-depression overlap is exactly why), no treatment advice.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("de", "dd", "di", "dvigor", "dstock", "detach_capacity")


def _mag(v):
    if isinstance(v, (list, tuple)):
        return math.sqrt(sum(float(x) ** 2 for x in v)) / math.sqrt(len(v)) \
            if v else 0.0
    return float(v or 0.0)


class BurnoutMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS brn_ctx(
              ctx_id INTEGER PRIMARY KEY, e REAL DEFAULT 0, d REAL DEFAULT 0,
              i REAL DEFAULT 0, vigor REAL DEFAULT 0, stock REAL DEFAULT 0,
              n INTEGER DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS brn_w(
              scope INTEGER, head TEXT, k TEXT, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(scope, head, k));
            CREATE TABLE IF NOT EXISTS brn_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
              phi TEXT, outcomes TEXT, ts REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _state(self, c, ctx_id):
        r = c.execute("SELECT * FROM brn_ctx WHERE ctx_id=?",
                      (ctx_id,)).fetchone()
        if r is None:
            return {"e": 0.0, "d": 0.0, "i": 0.0, "vigor": 0.0,
                    "stock": 0.0, "n": 0}
        return {"e": r["e"], "d": r["d"], "i": r["i"], "vigor": r["vigor"],
                "stock": r["stock"], "n": r["n"]}

    def _phi(self, state, x):
        demand = _mag(x.get("demand", 0.0))
        resource = _mag(x.get("resource", 0.0))
        mismatch = _mag(x.get("mismatch", 0.0))
        recovery = _mag(x.get("recovery", 0.0))
        control = float(x.get("control", 0.0))
        reward = float(x.get("reward", 0.0))
        challenge = float(x.get("challenge", 0.0))
        hindrance = float(x.get("hindrance", 0.0))
        dt = math.log1p(max(0.0, float(x.get("dt", 0.0))))
        rd = float(x.get("resource_delta", 0.0))
        loss = max(0.0, -rd)
        gain = max(0.0, rd)
        e, d, i, stock = state["e"], state["d"], state["i"], state["stock"]
        locus = float(x.get("locus", 0.0))
        phi = {
            "demand": demand, "resource": resource, "mismatch": mismatch,
            "gap": demand - resource,
            "demand_x_low_resource": demand * (1 - resource),
            "challenge": challenge, "hindrance": hindrance,
            "challenge_x_resource": challenge * resource,
            "hindrance_x_low_control": hindrance * (1 - control),
            "control": control, "reward": reward,
            "reward_x_perf": reward * float(x.get("perf_ratio", 0.0)),
            "e": e, "d": d, "i": i, "stock": stock,
            "e_x_d": e * d, "d_x_i": d * i, "e_x_i": e * i,
            "e_x_dt": e * dt, "d_x_dt": d * dt, "i_x_dt": i * dt,
            "loss": loss, "gain": gain, "loss_x_e": loss * e,
            "gain_x_stock": gain * stock,
            "undermining_x_e": float(x.get("undermining", 0.0)) * e,
            "crafting_x_low_e": float(x.get("crafting", 0.0)) * (1 - e),
            "stock_x_demand": stock * demand,
            "recovery": recovery, "recovery_x_e": recovery * e,
            "recovery_x_d": recovery * d,
            "recovery_x_return": recovery
            * float(x.get("return_demand", 0.0)),
            "recovery_x_locus": recovery * locus,
            "demand_change_x_locus": float(x.get("demand_change", 0.0))
            * locus,
            "resource_change_x_locus": float(x.get("resource_change", 0.0))
            * locus,
            "demand_change": float(x.get("demand_change", 0.0)),
            "resource_change": float(x.get("resource_change", 0.0)),
            "dt_x_recovery": dt * recovery, "dt_x_d": dt * d,
            "general_distress": float(x.get("general_distress", 0.0)),
        }
        for prefix in ("demand", "resource", "mismatch", "recovery"):
            v = x.get(prefix)
            if isinstance(v, (list, tuple)):
                for j, val in enumerate(v):
                    phi[f"{prefix}{j}"] = float(val)
        return phi

    def _weights(self, c, scope, head):
        w = {}
        for sc in (0, scope):
            for r in c.execute("SELECT k,w FROM brn_w WHERE scope=? AND "
                               "head=?", (sc, head)):
                w[r["k"]] = w.get(r["k"], 0.0) + r["w"]
        return w

    def _predict_head(self, c, scope, head, phi):
        w = self._weights(c, scope, head)
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _train(self, c, scope, head, phi, y):
        pred = self._predict_head(c, scope, head, phi)
        err = y - pred
        denom = 1.0 + sum(v * v for v in phi.values())
        for sc in (0, scope):
            for k, v in phi.items():
                if v == 0.0:
                    continue
                r = c.execute("SELECT w,n FROM brn_w WHERE scope=? AND "
                              "head=? AND k=?", (sc, head, k)).fetchone()
                cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                lr = 0.5 / math.sqrt(1.0 + cn)
                nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
                c.execute("INSERT INTO brn_w VALUES(?,?,?,?,1) "
                          "ON CONFLICT(scope,head,k) DO UPDATE SET "
                          "w=excluded.w, n=n+1", (sc, head, k, nw))
        return pred

    def predict(self, ctx_id, x=None):
        x = x or {}
        with self._lock, self._db() as c:
            state = self._state(c, ctx_id)
            phi = self._phi(state, x)
            deltas = {h: self._predict_head(c, ctx_id, h, phi)
                      for h in HEADS}
            return {"delta_e": deltas["de"], "delta_d": deltas["dd"],
                    "delta_i": deltas["di"],
                    "delta_vigor": deltas["dvigor"],
                    "delta_stock": deltas["dstock"],
                    "detach_capacity": deltas["detach_capacity"],
                    "next_e": state["e"] + deltas["de"],
                    "next_d": state["d"] + deltas["dd"],
                    "next_i": state["i"] + deltas["di"],
                    "state": state, "evidence_n": state["n"],
                    "felt": False, "diagnosis": None}

    def record(self, ctx_id, x=None, outcomes=None, ts=None):
        x = x or {}
        outcomes = outcomes or {}
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            state = self._state(c, ctx_id)
            phi = self._phi(state, x)
            targets = {}
            if "e_obs" in outcomes:
                targets["de"] = outcomes["e_obs"] - state["e"]
            if "d_obs" in outcomes:
                targets["dd"] = outcomes["d_obs"] - state["d"]
            if "i_obs" in outcomes:
                targets["di"] = outcomes["i_obs"] - state["i"]
            if "vigor_obs" in outcomes:
                targets["dvigor"] = outcomes["vigor_obs"] - state["vigor"]
            if "stock_obs" in outcomes:
                targets["dstock"] = outcomes["stock_obs"] - state["stock"]
            elif "resource_delta" in x:
                targets["dstock"] = float(x["resource_delta"])
            if "detach_obs" in outcomes:
                targets["detach_capacity"] = outcomes["detach_obs"]
            for head, y in targets.items():
                self._train(c, ctx_id, head, phi, float(y))
            # update traces: observed wins, else learned increment
            new = dict(state)
            for key, obs, head in (("e", "e_obs", "de"),
                                   ("d", "d_obs", "dd"),
                                   ("i", "i_obs", "di"),
                                   ("vigor", "vigor_obs", "dvigor"),
                                   ("stock", "stock_obs", "dstock")):
                if obs in outcomes:
                    new[key] = float(outcomes[obs])
                elif head in targets and head == "dstock":
                    new[key] = state[key] + targets[head]
                else:
                    new[key] = state[key] \
                        + self._predict_head(c, ctx_id, head, phi)
            c.execute("INSERT INTO brn_ctx VALUES(?,?,?,?,?,?,1,?) "
                      "ON CONFLICT(ctx_id) DO UPDATE SET e=excluded.e, "
                      "d=excluded.d, i=excluded.i, vigor=excluded.vigor, "
                      "stock=excluded.stock, n=n+1, last_ts=excluded.last_ts",
                      (ctx_id, new["e"], new["d"], new["i"], new["vigor"],
                       new["stock"], ts))
            c.execute("INSERT INTO brn_ep(ctx_id,phi,outcomes,ts) "
                      "VALUES(?,?,?,?)", (ctx_id, json.dumps(phi),
                                          json.dumps(outcomes), ts))
            return {"state": {k: new[k] for k in
                              ("e", "d", "i", "vigor", "stock")},
                    "evidence_n": state["n"] + 1}

    def choose(self, ctx_id, candidates):
        scored = []
        for cand in candidates:
            p = self.predict(ctx_id, cand.get("x", {}))
            scored.append({"candidate_id": cand.get("candidate_id"),
                           "delta_e": p["delta_e"], "delta_d": p["delta_d"],
                           "delta_i": p["delta_i"],
                           "delta_vigor": p["delta_vigor"]})
        pareto = []
        for s in scored:
            dominated = False
            for o in scored:
                if o is s:
                    continue
                if (o["delta_e"] <= s["delta_e"]
                        and o["delta_d"] <= s["delta_d"]
                        and o["delta_i"] <= s["delta_i"]
                        and o["delta_vigor"] >= s["delta_vigor"]
                        and (o["delta_e"] < s["delta_e"]
                             or o["delta_d"] < s["delta_d"]
                             or o["delta_i"] < s["delta_i"]
                             or o["delta_vigor"] > s["delta_vigor"])):
                    dominated = True
                    break
            if not dominated:
                pareto.append(s["candidate_id"])
        return {"candidates": scored, "pareto": pareto,
                "prescription": None}

    def steering(self, ctx_id):
        with self._lock, self._db() as c:
            state = self._state(c, ctx_id)
            return {**state, "felt": False, "diagnosis": None}

    def stats(self):
        with self._lock, self._db() as c:
            ctxs = {r["ctx_id"]: {"e": r["e"], "d": r["d"], "i": r["i"],
                                  "vigor": r["vigor"], "stock": r["stock"],
                                  "n": r["n"]}
                    for r in c.execute("SELECT * FROM brn_ctx")}
            norms = {}
            for h in HEADS:
                r = c.execute("SELECT SUM(w*w) s FROM brn_w WHERE head=?",
                              (h,)).fetchone()
                norms[h] = round(math.sqrt(r["s"] or 0.0), 4)
            return {"contexts": ctxs, "head_norms": norms,
                    "felt": False, "diagnosis": None, "total": None}
