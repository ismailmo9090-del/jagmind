"""Habit formation & automaticity deeper: fitted growth curves.

Automaticity is cue-triggered, not frequency (Gardner). Per habit, an
asymptotic Mitscherlich curve y = a0 + (amax-a0)(1-exp(-k n)) is fitted
from lived reps (Lally): plateau height and rate are individual, early
reps gain most, time-to-95% varies hugely. Context multipliers and
first-exposure drop (context-change sensitivity) are estimated from
observed switches -- varied-context training yields low sensitivity,
single-context training high; return to the home context recovers
(renewal, Bouton: inhibition, not erasure). Lapses: decay rate delta
and recovery rate k_rec (savings) fitted from lived gaps, so a single
miss costs little because the data says so, not by a grace rule.
Arbitration vs goal-directed control is reliability-based (Daw):
habit precision from fit quality x context certainty. Anchor stacking
benefit and identity linkage are learned covariates, never assumed.
Opaque IDs, numeric inputs; no felt effortlessness claimed.
"""
import math
import sqlite3
import threading
import time


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


class AutomaticityMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS auto_rep(
              habit_id TEXT, ctx_id TEXT, seq INTEGER, ts REAL,
              performed INTEGER, y REAL, reward REAL, anchor_id TEXT,
              appraisal REAL, identity_vote REAL, n_perf INTEGER,
              kind TEXT, PRIMARY KEY(habit_id, seq));
            CREATE TABLE IF NOT EXISTS auto_curve(
              habit_id TEXT PRIMARY KEY, a0 REAL, amax REAL, k REAL,
              n_obs INTEGER, sse REAL, resid_var REAL, fitted_seq INTEGER,
              delta REAL DEFAULT 0, k_rec REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS auto_ctx(
              habit_id TEXT, ctx_id TEXT, n INTEGER DEFAULT 0,
              mult REAL DEFAULT 1, mean_y REAL DEFAULT 0,
              last_seq INTEGER, PRIMARY KEY(habit_id, ctx_id));
            CREATE TABLE IF NOT EXISTS auto_transfer(
              habit_id TEXT, from_ctx TEXT, to_ctx TEXT,
              n_switch INTEGER DEFAULT 0, mean_drop REAL DEFAULT 0,
              PRIMARY KEY(habit_id, from_ctx, to_ctx));
            CREATE TABLE IF NOT EXISTS auto_lapse(
              habit_id TEXT, start_seq INTEGER, gap INTEGER DEFAULT 0,
              pre_y REAL, return_y REAL, ctx_same INTEGER,
              return_seq INTEGER, recov_reps INTEGER DEFAULT 0,
              recovered INTEGER DEFAULT 0,
              PRIMARY KEY(habit_id, start_seq));
            CREATE TABLE IF NOT EXISTS auto_param(
              k TEXT PRIMARY KEY, v REAL, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS auto_anchor(
              habit_id TEXT, anchor_id TEXT, n_anchor INTEGER DEFAULT 0,
              n_follow INTEGER DEFAULT 0, mean_y_with REAL DEFAULT 0,
              n_y INTEGER DEFAULT 0,
              PRIMARY KEY(habit_id, anchor_id));
            CREATE TABLE IF NOT EXISTS auto_w(
              feature TEXT PRIMARY KEY, w REAL, n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS auto_habit(
              habit_id TEXT PRIMARY KEY, identity REAL DEFAULT 0,
              last_ctx TEXT, consec_miss INTEGER DEFAULT 0,
              last_y REAL, n_perf INTEGER DEFAULT 0,
              open_lapse INTEGER, recovering INTEGER DEFAULT 0,
              last_appraisal REAL DEFAULT 0, last_ctx_changed INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _habit(self, c, hid):
        r = c.execute("SELECT * FROM auto_habit WHERE habit_id=?",
                      (hid,)).fetchone()
        if r is None:
            c.execute("INSERT INTO auto_habit(habit_id) VALUES(?)", (hid,))
            r = c.execute("SELECT * FROM auto_habit WHERE habit_id=?",
                          (hid,)).fetchone()
        return r

    def _param(self, c, k):
        r = c.execute("SELECT v FROM auto_param WHERE k=?", (k,)).fetchone()
        return r["v"] if r else None

    def _set_param(self, c, k, v):
        c.execute("INSERT INTO auto_param(k,v,n) VALUES(?,?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=excluded.v, n=n+1",
                  (k, v))

    # -- observation ------------------------------------------------------
    def observe_rep(self, habit_id, ctx_id, performed, y=None, reward=None,
                    anchor_id=None, appraisal=None, identity_vote=None,
                    ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            h = self._habit(c, habit_id)
            seq = (c.execute("SELECT COALESCE(MAX(seq),0) m FROM auto_rep "
                             "WHERE habit_id=?", (habit_id,))
                   .fetchone()["m"] + 1)
            ctx_changed = 1 if (h["last_ctx"] is not None
                                and ctx_id != h["last_ctx"]) else 0
            # learn P(miss) weights from previous state -> this outcome
            feats = {"bias": 1.0, "gap": float(h["consec_miss"]),
                     "appraisal": h["last_appraisal"],
                     "ctx_changed": float(h["last_ctx_changed"]),
                     "identity": h["identity"]}
            if seq > 1:
                p = self._miss_p(c, feats)
                err = (0.0 if performed else 1.0) - p
                for f, x in feats.items():
                    w = self._w(c, f)
                    c.execute("INSERT INTO auto_w(feature,w,n) VALUES(?,?,1) "
                              "ON CONFLICT(feature) DO UPDATE SET "
                              "w=excluded.w, n=n+1",
                              (f, _clip(w + 0.1 * err * x, -3, 3)))
            # anchor ledger (anchor_id None = baseline row)
            aid = anchor_id if anchor_id is not None else "__none__"
            c.execute("INSERT OR IGNORE INTO auto_anchor(habit_id,anchor_id) "
                      "VALUES(?,?)", (habit_id, aid))
            a = c.execute("SELECT * FROM auto_anchor WHERE habit_id=? "
                          "AND anchor_id=?", (habit_id, aid)).fetchone()
            mean_y, n_y = a["mean_y_with"], a["n_y"]
            if performed and y is not None:
                mean_y = (mean_y * n_y + y) / (n_y + 1)
                n_y += 1
            c.execute("UPDATE auto_anchor SET n_anchor=n_anchor+1, "
                      "n_follow=n_follow+?, mean_y_with=?, n_y=? "
                      "WHERE habit_id=? AND anchor_id=?",
                      (1 if performed else 0, mean_y, n_y, habit_id, aid))
            n_perf = h["n_perf"] + (1 if performed else 0)
            kind = "normal"
            open_lapse, recovering = h["open_lapse"], h["recovering"]
            consec = h["consec_miss"]
            if not performed:
                kind = "miss"
                if consec == 0:
                    pre = h["last_y"] if h["last_y"] is not None else 0.0
                    c.execute("INSERT OR REPLACE INTO auto_lapse"
                              "(habit_id,start_seq,gap,pre_y) VALUES(?,?,1,?)",
                              (habit_id, seq, pre))
                    open_lapse = seq
                else:
                    c.execute("UPDATE auto_lapse SET gap=gap+1 WHERE "
                              "habit_id=? AND start_seq=?",
                              (habit_id, open_lapse))
                consec += 1
            else:
                if open_lapse is not None and consec > 0:
                    kind = "return"
                    lap = c.execute("SELECT * FROM auto_lapse WHERE "
                                    "habit_id=? AND start_seq=?",
                                    (habit_id, open_lapse)).fetchone()
                    c.execute("UPDATE auto_lapse SET return_y=?, ctx_same=?, "
                              "return_seq=? WHERE habit_id=? AND start_seq=?",
                              (y, 0 if ctx_changed else 1, seq,
                               habit_id, open_lapse))
                    recovering = 1
                    if y is not None and lap and lap["pre_y"] \
                            and y >= 0.95 * lap["pre_y"]:
                        c.execute("UPDATE auto_lapse SET recovered=1, "
                                  "recov_reps=0 WHERE habit_id=? AND "
                                  "start_seq=?", (habit_id, open_lapse))
                        recovering = 0
                        open_lapse = None
                    consec = 0
                elif recovering:
                    kind = "recovery"
                    lap = c.execute("SELECT * FROM auto_lapse WHERE "
                                    "habit_id=? AND recovered=0 AND "
                                    "return_seq IS NOT NULL ORDER BY "
                                    "start_seq DESC LIMIT 1",
                                    (habit_id,)).fetchone()
                    if lap:
                        c.execute("UPDATE auto_lapse SET "
                                  "recov_reps=recov_reps+1 WHERE habit_id=? "
                                  "AND start_seq=?",
                                  (habit_id, lap["start_seq"]))
                        if y is not None and lap["pre_y"] \
                                and y >= 0.95 * lap["pre_y"]:
                            c.execute("UPDATE auto_lapse SET recovered=1 "
                                      "WHERE habit_id=? AND start_seq=?",
                                      (habit_id, lap["start_seq"]))
                            recovering = 0
                # context ledger + transfer drop on first exposure
                ctx_row = c.execute("SELECT * FROM auto_ctx WHERE "
                                    "habit_id=? AND ctx_id=?",
                                    (habit_id, ctx_id)).fetchone()
                first_in_ctx = ctx_row is None or ctx_row["n"] == 0
                if first_in_ctx and h["last_ctx"] is not None \
                        and ctx_id != h["last_ctx"] and y is not None:
                    if kind == "normal":
                        kind = "transfer"
                    n_norm = c.execute(
                        "SELECT COUNT(*) n FROM auto_rep WHERE habit_id=? "
                        "AND kind='normal' AND y IS NOT NULL",
                        (habit_id,)).fetchone()["n"]
                    if n_norm >= 3:
                        self._fit_conn(c, habit_id)
                    pred = self._curve_pred(c, habit_id, n_perf)
                    ref = pred  # no fitted curve -> drop unmeasured, never fabricated
                    if ref and ref > 0:
                        drop = _clip(1.0 - y / ref, -1.0, 1.0)
                        tr = c.execute("SELECT * FROM auto_transfer WHERE "
                                       "habit_id=? AND from_ctx=? AND "
                                       "to_ctx=?", (habit_id, h["last_ctx"],
                                                    ctx_id)).fetchone()
                        if tr:
                            md = (tr["mean_drop"] * tr["n_switch"] + drop) \
                                / (tr["n_switch"] + 1)
                            c.execute("UPDATE auto_transfer SET "
                                      "n_switch=n_switch+1, mean_drop=? "
                                      "WHERE habit_id=? AND from_ctx=? AND "
                                      "to_ctx=?", (md, habit_id,
                                                   h["last_ctx"], ctx_id))
                        else:
                            c.execute("INSERT INTO auto_transfer VALUES"
                                      "(?,?,?,?,?)", (habit_id, h["last_ctx"],
                                                      ctx_id, 1, drop))
                if ctx_row is None:
                    c.execute("INSERT INTO auto_ctx(habit_id,ctx_id,n,mean_y,"
                              "last_seq) VALUES(?,?,1,?,?)",
                              (habit_id, ctx_id, y or 0.0, seq))
                else:
                    nn = ctx_row["n"] + 1
                    my = ctx_row["mean_y"]
                    if y is not None:
                        my = (my * ctx_row["n"] + y) / nn
                    c.execute("UPDATE auto_ctx SET n=?, mean_y=?, last_seq=? "
                              "WHERE habit_id=? AND ctx_id=?",
                              (nn, my, seq, habit_id, ctx_id))
            identity = h["identity"]
            if performed and identity_vote is not None:
                identity = 0.9 * identity + 0.1 * _clip(identity_vote, -1, 1)
            c.execute("INSERT INTO auto_rep VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (habit_id, ctx_id, seq, ts, 1 if performed else 0, y,
                       reward, anchor_id, appraisal, identity_vote, n_perf,
                       kind))
            c.execute("UPDATE auto_habit SET identity=?, last_ctx=?, "
                      "consec_miss=?, last_y=?, n_perf=?, open_lapse=?, "
                      "recovering=?, last_appraisal=?, last_ctx_changed=? "
                      "WHERE habit_id=?",
                      (identity, ctx_id, consec,
                       y if (performed and y is not None) else h["last_y"],
                       n_perf, open_lapse, recovering,
                       appraisal if appraisal is not None else 0.0,
                       ctx_changed, habit_id))
            return {"seq": seq, "kind": kind, "n_perf": n_perf}

    def _w(self, c, f):
        r = c.execute("SELECT w FROM auto_w WHERE feature=?",
                      (f,)).fetchone()
        return r["w"] if r else 0.0

    def _miss_p(self, c, feats):
        z = sum(self._w(c, f) * x for f, x in feats.items())
        return 1.0 / (1.0 + math.exp(-_clip(z, -20, 20)))

    def miss_risk(self, habit_id, gap=0, appraisal=0.0, ctx_changed=0):
        with self._lock, self._db() as c:
            h = self._habit(c, habit_id)
            return self._miss_p(c, {"bias": 1.0, "gap": float(gap),
                                    "appraisal": appraisal,
                                    "ctx_changed": float(ctx_changed),
                                    "identity": h["identity"]})

    # -- curve fitting ------------------------------------------------------
    def _curve_pred(self, c, habit_id, n):
        r = c.execute("SELECT * FROM auto_curve WHERE habit_id=?",
                      (habit_id,)).fetchone()
        if not r:
            return None
        return r["a0"] + (r["amax"] - r["a0"]) * (1 - math.exp(-r["k"] * n))

    def fit(self, habit_id):
        with self._lock, self._db() as c:
            return self._fit_conn(c, habit_id)

    def _fit_conn(self, c, habit_id):
            rows = c.execute(
                "SELECT n_perf, y, ctx_id FROM auto_rep WHERE habit_id=? "
                "AND performed=1 AND y IS NOT NULL AND kind='normal' "
                "ORDER BY seq", (habit_id,)).fetchall()
            if not rows:
                return None
            mult = {r["ctx_id"]: 1.0 for r in rows}
            best = None
            for _ in range(3):
                pts = [(r["n_perf"], r["y"] / mult[r["ctx_id"]])
                       for r in rows]
                best = self._grid(pts)
                a0, amax, k, sse = best
                # re-estimate context multipliers
                acc = {}
                for r in rows:
                    pred = a0 + (amax - a0) * (1 - math.exp(-k * r["n_perf"]))
                    if pred > 1e-9:
                        acc.setdefault(r["ctx_id"], []).append(r["y"] / pred)
                raw = {ctx: _clip(sum(v) / len(v), 0.2, 1.5)
                       for ctx, v in acc.items()}
                mx = max(raw.values()) if raw else 1.0
                mult = {ctx: v / mx for ctx, v in raw.items()}
            a0, amax, k, sse = best
            amax = amax * mx
            n_obs = len(rows)
            # shrinkage toward learned population for young habits
            g_amax, g_k = self._param(c, "amax"), self._param(c, "k")
            if n_obs < 10 and g_amax is not None:
                wgt = n_obs / 10.0
                amax = wgt * amax + (1 - wgt) * g_amax
                k = wgt * k + (1 - wgt) * g_k
            resid_var = sse / max(1, n_obs)
            delta, k_rec = self._lapse_params(c, habit_id, amax)
            max_seq = c.execute("SELECT COALESCE(MAX(seq),0) m FROM "
                                "auto_rep WHERE habit_id=?",
                                (habit_id,)).fetchone()["m"]
            c.execute("INSERT INTO auto_curve VALUES(?,?,?,?,?,?,?,?,?,?) "
                      "ON CONFLICT(habit_id) DO UPDATE SET a0=excluded.a0, "
                      "amax=excluded.amax, k=excluded.k, "
                      "n_obs=excluded.n_obs, sse=excluded.sse, "
                      "resid_var=excluded.resid_var, "
                      "fitted_seq=excluded.fitted_seq, delta=excluded.delta, "
                      "k_rec=excluded.k_rec",
                      (habit_id, a0, amax, k, n_obs, sse, resid_var,
                       max_seq, delta, k_rec))
            for ctx, m in mult.items():
                c.execute("UPDATE auto_ctx SET mult=? WHERE habit_id=? "
                          "AND ctx_id=?", (m, habit_id, ctx))
            # population params = mean over fitted habits
            agg = c.execute("SELECT AVG(amax) a, AVG(k) kk FROM auto_curve") \
                .fetchone()
            self._set_param(c, "amax", agg["a"])
            self._set_param(c, "k", agg["kk"])
            return {"a0": a0, "amax": amax, "k": k, "n_obs": n_obs,
                    "resid_var": resid_var, "delta": delta, "k_rec": k_rec,
                    "mult": mult}

    def _grid(self, pts):
        best = None
        a0s = [0.0, 0.05, 0.1, 0.2]
        amaxs = [0.3 + 0.05 * i for i in range(15)]
        ks = [0.005 * (1.35 ** i) for i in range(16)]
        for _ in range(3):
            for a0 in a0s:
                for amax in amaxs:
                    if amax <= a0:
                        continue
                    for k in ks:
                        sse = sum((y - (a0 + (amax - a0)
                                        * (1 - math.exp(-k * n)))) ** 2
                                  for n, y in pts)
                        if best is None or sse < best[3]:
                            best = (a0, amax, k, sse)
            a0, amax, k, _ = best
            a0s = [max(0.0, a0 + d) for d in (-0.02, -0.01, 0, 0.01, 0.02)]
            amaxs = [amax + d for d in (-0.04, -0.02, -0.01, 0, 0.01,
                                        0.02, 0.04)]
            ks = [k * f for f in (0.8, 0.9, 0.95, 1.0, 1.05, 1.1, 1.25)]
        return best

    def _lapse_params(self, c, habit_id, amax):
        lapses = c.execute("SELECT * FROM auto_lapse WHERE habit_id=? "
                           "AND return_y IS NOT NULL AND pre_y>0",
                           (habit_id,)).fetchall()
        num = den = 0.0
        for lap in lapses:
            ratio = _clip(lap["return_y"] / lap["pre_y"], 0.01, 1.0)
            if lap["gap"] > 0:
                num += -math.log(ratio)
                den += lap["gap"]
        delta = num / den if den else 0.0
        # recovery rate: per-lapse deficit-decay slope, weighted average
        estimates = []
        for lap in lapses:
            if lap["return_seq"] is None:
                continue
            reps = c.execute("SELECT y FROM auto_rep WHERE habit_id=? "
                             "AND seq>=? AND performed=1 AND y IS NOT NULL "
                             "ORDER BY seq LIMIT 30",
                             (habit_id, lap["return_seq"])).fetchall()
            xs, ys = [], []
            for r_idx, r in enumerate(reps):
                deficit = amax - r["y"]
                if deficit > 1e-6:
                    xs.append(float(r_idx))
                    ys.append(math.log(deficit))
                if lap["pre_y"] and r["y"] >= 0.95 * lap["pre_y"] \
                        and r_idx > 0:
                    break
            if len(xs) >= 2:
                mx = sum(xs) / len(xs)
                my = sum(ys) / len(ys)
                var = sum((x - mx) ** 2 for x in xs)
                if var > 0:
                    slope = sum((x - mx) * (y - my)
                                for x, y in zip(xs, ys)) / var
                    estimates.append((max(0.0, -slope), len(xs)))
        k_rec = (sum(kk * w for kk, w in estimates)
                 / sum(w for _, w in estimates)) if estimates else 0.0
        return delta, k_rec

    def time_to_fraction(self, habit_id, f=0.95):
        with self._lock, self._db() as c:
            r = c.execute("SELECT k FROM auto_curve WHERE habit_id=?",
                          (habit_id,)).fetchone()
            if not r or r["k"] <= 0:
                return None
            return -math.log(1 - _clip(f, 0.01, 0.999)) / r["k"]

    def sensitivity(self, habit_id):
        with self._lock, self._db() as c:
            rows = c.execute("SELECT n_switch, mean_drop FROM auto_transfer "
                             "WHERE habit_id=?", (habit_id,)).fetchall()
            if not rows:
                g = self._param(c, "sens")
                return g if g is not None else 0.0
            tot = sum(r["n_switch"] for r in rows)
            mean = sum(r["n_switch"] * r["mean_drop"] for r in rows) / tot
            g = self._param(c, "sens")
            if g is not None and tot < 5:
                mean = (tot * mean + (5 - tot) * g) / 5.0
            agg = c.execute("SELECT SUM(n_switch) n, "
                            "SUM(n_switch*mean_drop) s FROM auto_transfer") \
                .fetchone()
            if agg["n"]:
                self._set_param(c, "sens", agg["s"] / agg["n"])
            return mean

    def predict(self, habit_id, ctx_id, extra_reps=0):
        with self._lock, self._db() as c:
            h = self._habit(c, habit_id)
            curve = c.execute("SELECT * FROM auto_curve WHERE habit_id=?",
                              (habit_id,)).fetchone()
            if curve is None:
                self.fit(habit_id)
                curve = c.execute("SELECT * FROM auto_curve WHERE "
                                  "habit_id=?", (habit_id,)).fetchone()
            if curve is None:
                return 0.0
            n = h["n_perf"] + extra_reps
            base = curve["a0"] + (curve["amax"] - curve["a0"]) \
                * (1 - math.exp(-curve["k"] * n))
            ctx = c.execute("SELECT mult FROM auto_ctx WHERE habit_id=? "
                            "AND ctx_id=?", (habit_id, ctx_id)).fetchone()
            if ctx:
                return base * ctx["mult"]
            return base * (1.0 - self.sensitivity(habit_id))

    def recovery_forecast(self, habit_id, gap):
        with self._lock, self._db() as c:
            h = self._habit(c, habit_id)
            curve = c.execute("SELECT * FROM auto_curve WHERE habit_id=?",
                              (habit_id,)).fetchone()
            if curve is None:
                self.fit(habit_id)
                curve = c.execute("SELECT * FROM auto_curve WHERE "
                                  "habit_id=?", (habit_id,)).fetchone()
            pre = self._curve_pred(c, habit_id, h["n_perf"]) or 0.0
            delta = curve["delta"] if curve else 0.0
            k_rec = curve["k_rec"] if curve else 0.0
            amax = curve["amax"] if curve else pre
            return_y = pre * math.exp(-delta * gap)
            target = 0.95 * pre
            if return_y >= target:
                reps = 0.0
            elif k_rec > 0 and amax > target:
                reps = math.log((amax - return_y) / (amax - target)) / k_rec
            else:
                reps = float("inf")
            return {"pre_y": pre, "return_y": return_y, "delta": delta,
                    "k_rec": k_rec, "reps_to_95": reps,
                    "savings": (k_rec / curve["k"]) if curve and curve["k"]
                    else None}

    def arbitrate(self, habit_id, ctx_id, goal_value=0.0,
                  goal_uncertainty=0.5):
        with self._lock, self._db() as c:
            curve = c.execute("SELECT * FROM auto_curve WHERE habit_id=?",
                              (habit_id,)).fetchone()
            if curve is None:
                self.fit(habit_id)
                curve = c.execute("SELECT * FROM auto_curve WHERE "
                                  "habit_id=?", (habit_id,)).fetchone()
            if curve is None:
                return {"w_habit": 0.0, "devaluation_sensitivity": 1.0}
            ctx = c.execute("SELECT mult FROM auto_ctx WHERE habit_id=? "
                            "AND ctx_id=?", (habit_id, ctx_id)).fetchone()
            mult = ctx["mult"] if ctx else 1.0 - self.sensitivity(habit_id)
            prec_h = curve["n_obs"] / (curve["resid_var"] + 0.01) \
                * max(0.05, mult)
            prec_g = 1.0 / (goal_uncertainty ** 2 + 0.01)
            w = prec_h / (prec_h + prec_g)
            return {"w_habit": w, "devaluation_sensitivity": 1.0 - w,
                    "habit_pred": self.predict(habit_id, ctx_id),
                    "goal_value": goal_value}

    def anchor_benefit(self, habit_id, anchor_id):
        with self._lock, self._db() as c:
            a = c.execute("SELECT * FROM auto_anchor WHERE habit_id=? "
                          "AND anchor_id=?", (habit_id, anchor_id)).fetchone()
            base = c.execute("SELECT * FROM auto_anchor WHERE habit_id=? "
                             "AND anchor_id='__none__'",
                             (habit_id,)).fetchone()
            if not a or not base or not a["n_anchor"] or not base["n_anchor"]:
                return None
            follow_diff = a["n_follow"] / a["n_anchor"] \
                - base["n_follow"] / base["n_anchor"]
            y_diff = (a["mean_y_with"] - base["mean_y_with"]) \
                if a["n_y"] and base["n_y"] else 0.0
            return {"follow_diff": follow_diff, "y_diff": y_diff,
                    "benefit": follow_diff + y_diff}

    def stats(self):
        with self._lock, self._db() as c:
            habits = c.execute("SELECT COUNT(*) n FROM auto_habit") \
                .fetchone()["n"]
            reps = c.execute("SELECT COUNT(*) n FROM auto_rep") \
                .fetchone()["n"]
            curves = c.execute("SELECT COUNT(*) n FROM auto_curve") \
                .fetchone()["n"]
            lapses = c.execute("SELECT COUNT(*) n FROM auto_lapse") \
                .fetchone()["n"]
            params = {r["k"]: round(r["v"], 4) for r in
                      c.execute("SELECT k,v FROM auto_param")}
            return {"habits": habits, "reps": reps, "curves_fitted": curves,
                    "lapses": lapses, "population": params,
                    "felt_effortlessness": False}
