"""Sustained attention / vigilance (Round 138).

Per-task trajectories of sensitivity d' and criterion c over
time-on-task, learned from lived monitoring blocks. Criterion shift
(caution from low prevalence) and sensitivity loss (high event rate x
demand) are separate heads with separate remedies. Decoupling/
boredom/arousal coefficients learned, can stay ~0. Arousal inverted-U
derived from learned weights. Break recovery credited at next block.
Feedback format features separate. Untrained mind predicts no
decrement. Functional analogue only.
"""
import json, math, sqlite3, threading, time
from statistics import NormalDist

_ND = NormalDist()
def _z(p): return _ND.inv_cdf(max(0.001, min(0.999, p)))
def _phi(x): return _ND.cdf(x)

class VigilanceMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS vig_task(task_id TEXT PRIMARY KEY,
              d_cur REAL, c_cur REAL, rt_mean REAL, rt_sd REAL,
              sig_n INT DEFAULT 0, noise_n INT DEFAULT 0,
              bout_min REAL DEFAULT 0, n_blocks INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS vig_block(id INTEGER PRIMARY KEY AUTOINCREMENT,
              task_id TEXT, ts REAL, minutes REAL, d_obs REAL, c_obs REAL);
            CREATE TABLE IF NOT EXISTS vig_w(head TEXT, k TEXT, v REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(head,k));
            CREATE TABLE IF NOT EXISTS vig_pending(task_id TEXT PRIMARY KEY,
              break_min REAL DEFAULT 0, detachment REAL DEFAULT 0,
              overlap REAL DEFAULT 0, novelty REAL DEFAULT 0, known_resume REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS vig_meta(k TEXT PRIMARY KEY, v REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _task(self, c, task_id):
        c.execute("INSERT OR IGNORE INTO vig_task(task_id) VALUES(?)", (task_id,))
        return dict(c.execute("SELECT * FROM vig_task WHERE task_id=?", (task_id,)).fetchone())
    def _feats(self, minutes, ctx, expectancy, pending):
        m = minutes
        rate = math.log1p(ctx.get("event_rate", 0))
        demand = ctx.get("demand", 0.0)
        arousal = ctx.get("arousal", 0.0)
        rarity = -math.log(max(0.001, expectancy)) if expectancy else 0.0
        feats = {
            "minutes": m, "sqrt_minutes": math.sqrt(m),
            "min_rate": m * rate, "min_demand": m * demand,
            "min_demand_rate": m * demand * rate,
            "min_monotony": m * ctx.get("monotony", 0.0),
            "min_boredom": m * ctx.get("boredom", 0.0),
            "min_decoupling": m * ctx.get("decoupling", 0.0),
            "min_passive": m * (1 - ctx.get("active_control", 1.0)),
            "min_fatigue": m * ctx.get("fatigue_load", 0.0),
            "min_interest": m * ctx.get("interest", 0.0),
            "min_arousal": m * arousal, "min_arousal2": m * arousal * arousal,
            "min_arousal_demand": m * arousal * demand,
            "min_rarity": m * rarity, "sqrt_rarity": math.sqrt(m) * rarity,
            "min_payoff": m * math.log((ctx.get("miss_cost", 1) + 0.01) /
                                       (ctx.get("fa_cost", 1) + 0.01)),
            "kr_hit": ctx.get("kr_hit", 0.0), "kr_fa": ctx.get("kr_fa", 0.0),
            "kr_miss": ctx.get("kr_miss", 0.0), "kr_complete": ctx.get("kr_complete", 0.0),
        }
        if pending:
            bm = pending["break_min"]
            feats.update({
                "break_detach": bm * pending["detachment"],
                "break_nooverlap": bm * (1 - pending["overlap"]),
                "break_novelty": bm * pending["novelty"],
                "break_known": bm * pending["known_resume"],
                "break_min": bm})
        return feats
    def _predict_head(self, c, head, feats):
        w = {r["k"]: r["v"] for r in c.execute(
            "SELECT k,v FROM vig_w WHERE head=?", (head,))}
        return sum(w.get(k, 0.0) * v for k, v in feats.items())
    def _train_head(self, c, head, feats, y):
        pred = self._predict_head(c, head, feats)
        err = y - pred
        norm = 1 + sum(v * v for v in feats.values())
        for name, x in feats.items():
            if x == 0: continue
            r = c.execute("SELECT v,n FROM vig_w WHERE head=? AND k=?",
                          (head, name)).fetchone()
            cur, n = (r["v"], r["n"]) if r else (0.0, 0)
            cur = cur + 0.3 * err * x / norm
            c.execute("""INSERT INTO vig_w(head,k,v,n) VALUES(?,?,?,1)
              ON CONFLICT(head,k) DO UPDATE SET v=excluded.v,n=n+1""", (head, name, cur))
        return pred, err
    def observe_block(self, task_id, minutes, hits, misses, fa, cr, rt_mean=None,
                      rt_sd=None, now=None, **ctx):
        now = time.time() if now is None else now
        with self.lock, self._db() as c:
            task = self._task(c, task_id)
            h_rate = (hits + 0.5) / (hits + misses + 1)
            f_rate = (fa + 0.5) / (fa + cr + 1)
            d_obs = _z(h_rate) - _z(f_rate)
            c_obs = -0.5 * (_z(h_rate) + _z(f_rate))
            sig_n = task["sig_n"] + hits + misses
            noise_n = task["noise_n"] + fa + cr
            expectancy = sig_n / (sig_n + noise_n) if sig_n + noise_n else 0.5
            pending_row = c.execute("SELECT * FROM vig_pending WHERE task_id=?",
                                    (task_id,)).fetchone()
            pending = dict(pending_row) if pending_row else None
            pred_dd = pred_dc = err_d = err_c = 0.0
            if task["n_blocks"] > 0 and task["d_cur"] is not None:
                feats = self._feats(minutes, ctx, expectancy, pending)
                pred_dd, err_d = self._train_head(c, "dd", feats, d_obs - task["d_cur"])
                pred_dc, err_c = self._train_head(c, "dc", feats, c_obs - task["c_cur"])
                if rt_mean is not None and task["rt_mean"]:
                    self._train_head(c, "drt", feats,
                                     math.log(rt_mean) - math.log(task["rt_mean"]))
            c.execute("""UPDATE vig_task SET d_cur=?,c_cur=?,rt_mean=?,rt_sd=?,sig_n=?,
              noise_n=?,bout_min=bout_min+?,n_blocks=n_blocks+1 WHERE task_id=?""",
              (d_obs, c_obs, rt_mean if rt_mean is not None else task["rt_mean"],
               rt_sd if rt_sd is not None else task["rt_sd"], sig_n, noise_n,
               minutes, task_id))
            c.execute("DELETE FROM vig_pending WHERE task_id=?", (task_id,))
            c.execute("INSERT INTO vig_block(task_id,ts,minutes,d_obs,c_obs) VALUES(?,?,?,?,?)",
                      (task_id, now, minutes, d_obs, c_obs))
            # global baseline means
            for key, val in (("base_d", d_obs), ("base_c", c_obs)):
                r = c.execute("SELECT v FROM vig_meta WHERE k=?", (key,)).fetchone()
                cur = r["v"] if r else val
                c.execute("INSERT INTO vig_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                          (key, cur + 0.05 * (val - cur)))
            return {"d_obs": d_obs, "c_obs": c_obs, "pred_dd": pred_dd,
                    "pred_dc": pred_dc, "err_d": err_d, "err_c": err_c,
                    "expectancy": expectancy}
    def break_episode(self, task_id, minutes, detachment=0.0, overlap=0.0,
                      novelty=0.0, known_resume=0.0):
        with self.lock, self._db() as c:
            self._task(c, task_id)
            c.execute("""INSERT OR REPLACE INTO vig_pending VALUES(?,?,?,?,?,?)""",
                      (task_id, minutes, detachment, overlap, novelty, known_resume))
            c.execute("UPDATE vig_task SET bout_min=0 WHERE task_id=?", (task_id,))
            return {"break_recorded": minutes}
    def predict(self, task_id, horizon_min=0.0, expected_prevalence=None,
                break_features=None, **ctx):
        with self.lock, self._db() as c:
            task = self._task(c, task_id)
            known = task["d_cur"] is not None
            if known:
                d_cur, c_cur = task["d_cur"], task["c_cur"]
                expectancy = task["sig_n"] / (task["sig_n"] + task["noise_n"]) \
                    if task["sig_n"] + task["noise_n"] else 0.5
            else:
                rd = c.execute("SELECT v FROM vig_meta WHERE k='base_d'").fetchone()
                rc = c.execute("SELECT v FROM vig_meta WHERE k='base_c'").fetchone()
                d_cur = rd["v"] if rd else 1.0
                c_cur = rc["v"] if rc else 0.0
                expectancy = 0.5
            if expected_prevalence is not None:
                expectancy = expected_prevalence
            pending = None
            if break_features:
                pending = {"break_min": break_features.get("minutes", 0),
                           "detachment": break_features.get("detachment", 0),
                           "overlap": break_features.get("overlap", 0),
                           "novelty": break_features.get("novelty", 0),
                           "known_resume": break_features.get("known_resume", 0)}
            feats = self._feats(horizon_min, ctx, expectancy, pending)
            d = max(-1.0, min(4.0, d_cur + self._predict_head(c, "dd", feats)))
            crit = max(-2.0, min(3.0, c_cur + self._predict_head(c, "dc", feats)))
            return {"d": d, "c": crit, "p_hit": _phi(d / 2 - crit),
                    "p_fa": _phi(-d / 2 - crit), "expectancy": expectancy,
                    "baseline_known": known}
    def trajectory(self, task_id, horizons, **ctx):
        return [self.predict(task_id, h, **ctx) for h in horizons]
    def choose(self, task_id, candidates, miss_cost=10.0, fa_cost=1.0, time_cost=0.0):
        scored = []
        for cand in candidates:
            ctx = {k: v for k, v in cand.items()
                   if k not in ("id", "minutes", "cost", "break_features")}
            pred = self.predict(task_id, cand.get("minutes", 0),
                                break_features=cand.get("break_features"), **ctx)
            expectancy = pred["expectancy"]
            loss = (expectancy * miss_cost * (1 - pred["p_hit"])
                    + (1 - expectancy) * fa_cost * pred["p_fa"]
                    + time_cost * cand.get("minutes", 0) + cand.get("cost", 0.0))
            scored.append({"id": cand["id"], "expected_loss": loss,
                           "p_hit": pred["p_hit"], "p_fa": pred["p_fa"]})
        scored.sort(key=lambda d: d["expected_loss"])
        return {"chosen": scored[0]["id"] if scored else None, "candidates": scored}
    def stats(self):
        with self.lock, self._db() as c:
            w_ar = c.execute("SELECT v FROM vig_w WHERE head='dd' AND k='min_arousal'").fetchone()
            w_ar2 = c.execute("SELECT v FROM vig_w WHERE head='dd' AND k='min_arousal2'").fetchone()
            optimum = None
            if w_ar and w_ar2 and w_ar2["v"] < 0:
                optimum = -w_ar["v"] / (2 * w_ar2["v"])
            return {"tasks": c.execute("SELECT COUNT(*) n FROM vig_task").fetchone()["n"],
                    "blocks": c.execute("SELECT COUNT(*) n FROM vig_block").fetchone()["n"],
                    "arousal_optimum": optimum, "felt": False}
