"""Planning fallacy / duration-effort estimation bias (Round 186).

The simple ratio corrector already exists twice in JagMind (hope.py
reference-class shrinkage, procrastination.py work-factor EMA); this
module deliberately does not re-implement it. It models the conditional
structure of estimation error: elicitation format (packed vs unpacked
segmentation gap), self vs other target, interval/quantile calibration
with a learned residual-width head, remembered-vs-recorded actuals
(memory-bias route), effort vs calendar as separate never-pooled
targets, and scope-change adjustment before anything is called error.

Literature honesty: underestimation is not universal (Halkjelsvik &
Jorgensen 2012 — psychology studies differ from engineering ones; the
small-over/large-under pattern may be partly artifact), unpacking
lengthens estimates without guaranteeing accuracy, worst-case elicitation
does not debias the self, and reference-class forecasting's causal story
is disputed. So every direction is a zero-start sign-free hypothesis:
cold start predicts log-ratio error exactly 0 and corrected_est == est,
even when a reference class exists — its distribution is reported
descriptively but applied only as data earns the coefficient (a
ref_med_lr weight near 1 would mean full outside view, near 0 neglect).

Owner estimate always wins as final_est (corrected value reported
alongside, never substituted); owner episodes never train and are
excluded from reference classes. No recommendation/steering API;
incentive is a measured context feature only. Routing rule: a task with
a pf_ episode must not also train procrastination's work_factor EMA or
hope's duration ledger (single writer per task_id), and hope.calibrate
must never stack on a pf_ corrected estimate. felt=False.
"""
import math
import sqlite3
import threading
import time

ERR_FEATS = ("bias", "is_self_c", "seg_gap", "ref_med_lr", "ref_iqr",
             "recall_gap_ref", "plan_focus", "past_use", "obstacle_focus",
             "third_person", "log_temporal_dist", "complexity", "novelty",
             "concurrent_load", "incentive", "group_log",
             "interval_logwidth", "scope_uncertainty")
# kind: 0 effort/performance time, 1 calendar/completion time


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _quantile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


class PlanningFallacyMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS pf_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER,
                  ctx_id INTEGER, target_id INTEGER, kind INTEGER, t REAL,
                  est REAL, packed_est REAL, lo REAL, hi REAL,
                  lo_q REAL, hi_q REAL, is_self INTEGER DEFAULT 1,
                  prompt_mode INTEGER DEFAULT 0,
                  plan_focus REAL DEFAULT 0, past_use REAL DEFAULT 0,
                  obstacle_focus REAL DEFAULT 0, third_person REAL DEFAULT 0,
                  log_temporal_dist REAL DEFAULT 0, complexity REAL DEFAULT 0,
                  novelty REAL DEFAULT 0, concurrent_load REAL DEFAULT 0,
                  incentive REAL DEFAULT 0, group_n INTEGER DEFAULT 0,
                  scope_uncertainty REAL DEFAULT 0,
                  ref_n INTEGER DEFAULT 0, ref_med_lr REAL DEFAULT 0,
                  ref_iqr REAL DEFAULT 0, recall_gap_ref REAL DEFAULT 0,
                  owner_est REAL, owner_directive INTEGER DEFAULT 0,
                  resolved INTEGER DEFAULT 0, actual REAL,
                  scope_delta REAL DEFAULT 0, feedback_seen INTEGER DEFAULT 0,
                  remembered_actual REAL, recall_delay_log REAL DEFAULT 0,
                  y REAL);
                CREATE TABLE IF NOT EXISTS pf_part(
                  ep_id INTEGER, part_id INTEGER, est_part REAL,
                  PRIMARY KEY(ep_id, part_id));
                CREATE TABLE IF NOT EXISTS pf_w(
                  head TEXT, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS pf_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- episodes ----------
    def _reference_snapshot(self, c, ctx_id, kind, task_id):
        rows = c.execute(
            "SELECT y, remembered_actual, actual FROM pf_ep WHERE ctx_id=? "
            "AND kind=? AND resolved=1 AND owner_directive=0 "
            "AND owner_est IS NULL AND task_id IS NOT ? AND y IS NOT NULL",
            (ctx_id, kind, task_id)).fetchall()
        ys = sorted(r["y"] for r in rows)
        gaps = sorted(math.log(r["remembered_actual"] / r["actual"])
                      for r in rows
                      if r["remembered_actual"] and r["actual"])
        if not ys:
            return 0, 0.0, 0.0, 0.0
        return (len(ys), _quantile(ys, 0.5),
                _quantile(ys, 0.75) - _quantile(ys, 0.25),
                _quantile(gaps, 0.5) if gaps else 0.0)

    def open_episode(self, task_id, ctx_id, est, kind=0, target_id=0, t=None,
                     packed_est=None, lo=None, hi=None, lo_q=None, hi_q=None,
                     is_self=1, prompt_mode=0, owner_est=None,
                     owner_directive=0, **ctx):
        tt = time.time() if t is None else float(t)
        with self._lock, self._db() as c:
            ref_n, ref_med, ref_iqr, recall_gap = self._reference_snapshot(
                c, ctx_id, kind, task_id)
            cur = c.execute(
                "INSERT INTO pf_ep(task_id,ctx_id,target_id,kind,t,est,"
                "packed_est,lo,hi,lo_q,hi_q,is_self,prompt_mode,plan_focus,"
                "past_use,obstacle_focus,third_person,log_temporal_dist,"
                "complexity,novelty,concurrent_load,incentive,group_n,"
                "scope_uncertainty,ref_n,ref_med_lr,ref_iqr,recall_gap_ref,"
                "owner_est,owner_directive) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (task_id, ctx_id, target_id, int(kind), tt, float(est),
                 float(packed_est) if packed_est is not None else float(est),
                 lo, hi, lo_q, hi_q, int(is_self), int(prompt_mode),
                 float(ctx.get("plan_focus", 0.0)),
                 float(ctx.get("past_use", 0.0)),
                 float(ctx.get("obstacle_focus", 0.0)),
                 float(ctx.get("third_person", 0.0)),
                 float(ctx.get("log_temporal_dist", 0.0)),
                 float(ctx.get("complexity", 0.0)),
                 float(ctx.get("novelty", 0.0)),
                 float(ctx.get("concurrent_load", 0.0)),
                 float(ctx.get("incentive", 0.0)),
                 int(ctx.get("group_n", 0)),
                 float(ctx.get("scope_uncertainty", 0.0)),
                 ref_n, ref_med, ref_iqr, recall_gap,
                 owner_est, int(owner_directive)))
            ep_id = cur.lastrowid
        return {"ep_id": ep_id, "ref_n": ref_n, "ref_med_lr": ref_med,
                "ref_iqr": ref_iqr}

    def add_part(self, ep_id, part_id, est_part):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO pf_part VALUES (?,?,?)",
                      (int(ep_id), int(part_id), float(est_part)))

    def derive(self, ep_id, _c=None):
        own = _c is None
        c = self._db() if own else _c
        try:
            ep = c.execute("SELECT * FROM pf_ep WHERE id=?",
                           (int(ep_id),)).fetchone()
            parts = [r["est_part"] for r in c.execute(
                "SELECT est_part FROM pf_part WHERE ep_id=?", (int(ep_id),))]
        finally:
            if own:
                c.close()
        unpacked = sum(parts)
        seg_gap = (math.log(unpacked / ep["packed_est"])
                   if parts and ep["packed_est"] else 0.0)
        width = (math.log(ep["hi"] / ep["lo"])
                 if ep["lo"] and ep["hi"] else 0.0)
        return {"ep": ep, "n_parts": len(parts), "unpacked_sum": unpacked,
                "seg_gap": seg_gap, "interval_logwidth": width}

    def _err_feats(self, ep, seg_gap, width):
        return {
            "bias": 1.0, "is_self_c": ep["is_self"] - 0.5,
            "seg_gap": seg_gap, "ref_med_lr": ep["ref_med_lr"],
            "ref_iqr": ep["ref_iqr"], "recall_gap_ref": ep["recall_gap_ref"],
            "plan_focus": ep["plan_focus"], "past_use": ep["past_use"],
            "obstacle_focus": ep["obstacle_focus"],
            "third_person": ep["third_person"],
            "log_temporal_dist": ep["log_temporal_dist"],
            "complexity": ep["complexity"], "novelty": ep["novelty"],
            "concurrent_load": ep["concurrent_load"],
            "incentive": ep["incentive"],
            "group_log": math.log1p(ep["group_n"] or 0),
            "interval_logwidth": width,
            "scope_uncertainty": ep["scope_uncertainty"],
        }

    def _width_feats(self, ep, width, q):
        qc = q - 0.5
        return {"q_c": qc, "q_c_x_ref_iqr": qc * ep["ref_iqr"],
                "q_c_x_complexity": qc * ep["complexity"],
                "q_c_x_novelty": qc * ep["novelty"],
                "q_c_x_interval_logwidth": qc * width,
                "q_c_x_scope_uncertainty": qc * ep["scope_uncertainty"]}

    # ---------- learned heads ----------
    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in
                c.execute("SELECT feat, w FROM pf_w WHERE head=?", (head,))}

    def _head_n(self, c, head):
        r = c.execute("SELECT v FROM pf_meta WHERE k=?", (f"n:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, feats):
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _update(self, c, head, feats, grad):
        """grad = dLoss/dscore sign-flipped: caller passes (target-pred)
        for LMS, (q - 1{r<p}) for pinball."""
        n = self._head_n(c, head)
        lr = 0.5 / (1.0 + 0.01 * n)
        denom = 1.0 + sum(v * v for v in feats.values())
        w = self._weights(c, head)
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + lr * grad * v / denom * 4.0, -6.0, 6.0)
            c.execute("INSERT INTO pf_w(head,feat,w,n) VALUES (?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET w=excluded.w, n=n+1",
                      (head, k, nw))
        c.execute("INSERT INTO pf_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{head}",))

    def predict(self, ep_id):
        with self._lock, self._db() as c:
            d = self.derive(ep_id, _c=c)
            ep = d["ep"]
            feats = self._err_feats(ep, d["seg_gap"], d["interval_logwidth"])
            w = self._weights(c, "err%d" % ep["kind"])
            pred = self._score(w, feats)
            n_ev = self._head_n(c, "err%d" % ep["kind"])
        corrected = ep["est"] * math.exp(pred)
        final = ep["owner_est"] if ep["owner_est"] is not None else corrected
        return {"pred_logratio": pred, "corrected_est": corrected,
                "final_est": final,
                "owner_gate": ep["owner_est"] is not None,
                "components": {k: round(w.get(k, 0.0) * v, 4)
                               for k, v in feats.items() if v != 0.0},
                "seg_gap": d["seg_gap"], "ref_n": ep["ref_n"],
                "n_evidence": n_ev, "felt": False}

    def predict_distribution(self, ep_id, qs):
        with self._lock, self._db() as c:
            d = self.derive(ep_id, _c=c)
            ep = d["ep"]
            feats = self._err_feats(ep, d["seg_gap"], d["interval_logwidth"])
            err_pred = self._score(self._weights(c, "err%d" % ep["kind"]), feats)
            ww = self._weights(c, "width%d" % ep["kind"])
            vals, widths = [], []
            for q in qs:
                wp = self._score(ww, self._width_feats(
                    ep, d["interval_logwidth"], float(q)))
                widths.append(wp)
                vals.append(ep["est"] * math.exp(err_pred + wp))
        return {"qs": list(qs), "values": vals,
                "sorted_values": sorted(vals),
                "crossing": vals != sorted(vals),
                "degenerate": err_pred == 0.0 and all(x == 0.0 for x in widths),
                "felt": False}

    def resolve(self, ep_id, actual, scope_delta=0.0, feedback_seen=0,
                remembered_actual=None, recall_delay_log=0.0):
        with self._lock, self._db() as c:
            d = self.derive(ep_id, _c=c)
            ep = d["ep"]
            y = math.log(actual / (ep["est"] * (1.0 + scope_delta)))
            raw = math.log(actual / ep["est"])
            c.execute("UPDATE pf_ep SET resolved=1, actual=?, scope_delta=?, "
                      "feedback_seen=?, remembered_actual=?, "
                      "recall_delay_log=?, y=? WHERE id=?",
                      (float(actual), float(scope_delta), int(feedback_seen),
                       remembered_actual, float(recall_delay_log), y,
                       int(ep_id)))
            if ep["owner_directive"] or ep["owner_est"] is not None:
                c.execute("INSERT INTO pf_meta(k,v) VALUES('owner_gated',1) "
                          "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"trained": False, "owner_gate": True, "y": y,
                        "raw_logratio": raw}
            feats = self._err_feats(ep, d["seg_gap"], d["interval_logwidth"])
            head = "err%d" % ep["kind"]
            err_pred = self._score(self._weights(c, head), feats)
            self._update(c, head, feats, y - err_pred)
            # width head on pre-update residual, at stated levels only
            r = y - err_pred
            ww = self._weights(c, "width%d" % ep["kind"])
            for q in (ep["lo_q"], ep["hi_q"]):
                if q is None:
                    continue
                wf = self._width_feats(ep, d["interval_logwidth"], float(q))
                p = self._score(ww, wf)
                self._update(c, "width%d" % ep["kind"], wf,
                             float(q) - (1.0 if r < p else 0.0))
            if remembered_actual:
                rf = {"bias": 1.0,
                      "recall_delay_log": float(recall_delay_log),
                      "kind_c": ep["kind"] - 0.5,
                      "is_self_c": ep["is_self"] - 0.5}
                target = math.log(remembered_actual / actual)
                rp = self._score(self._weights(c, "recall"), rf)
                self._update(c, "recall", rf, target - rp)
        return {"trained": True, "owner_gate": False, "y": y,
                "raw_logratio": raw, "err_pred_pre": err_pred}

    def reference_class(self, ctx_id, kind=0):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT y FROM pf_ep WHERE ctx_id=? AND kind=? AND resolved=1 "
                "AND owner_directive=0 AND owner_est IS NULL AND y IS NOT NULL",
                (ctx_id, kind)).fetchall()
        ys = sorted(r["y"] for r in rows)
        if not ys:
            return {"n": 0, "median": None, "iqr": None}
        return {"n": len(ys), "median": _quantile(ys, 0.5),
                "iqr": _quantile(ys, 0.75) - _quantile(ys, 0.25),
                "q10": _quantile(ys, 0.1), "q90": _quantile(ys, 0.9)}

    def calibration(self, ctx_id=None, kind=None):
        q = ("SELECT * FROM pf_ep WHERE resolved=1 AND owner_directive=0 "
             "AND owner_est IS NULL")
        args = []
        if ctx_id is not None:
            q += " AND ctx_id=?"; args.append(ctx_id)
        if kind is not None:
            q += " AND kind=?"; args.append(kind)
        q += " ORDER BY id"
        with self._lock, self._db() as c:
            rows = c.execute(q, args).fetchall()
        cov = [r for r in rows if r["lo"] and r["hi"] and r["actual"]]
        coverage = (sum(1 for r in cov if r["lo"] <= r["actual"] <= r["hi"])
                    / len(cov)) if cov else None
        ys = [r["y"] for r in rows if r["y"] is not None]
        half = len(ys) // 2
        return {"n": len(rows), "coverage": coverage, "coverage_n": len(cov),
                "mean_y": sum(ys) / len(ys) if ys else None,
                "mean_y_early": sum(ys[:half]) / half if half else None,
                "mean_y_late": (sum(ys[half:]) / (len(ys) - half)
                                if len(ys) - half else None)}

    def stats(self):
        with self._lock, self._db() as c:
            counts = c.execute(
                "SELECT COUNT(*) n, SUM(resolved) res, "
                "SUM(CASE WHEN kind=0 THEN 1 ELSE 0 END) k0, "
                "SUM(CASE WHEN kind=1 THEN 1 ELSE 0 END) k1, "
                "SUM(is_self) self_n FROM pf_ep").fetchone()
            seg = [self.derive(r["id"], _c=c)["seg_gap"] for r in
                   c.execute("SELECT id FROM pf_ep")]
            heads = {}
            for head in ("err0", "err1", "width0", "width1", "recall"):
                w = self._weights(c, head)
                heads[head] = {
                    "n": self._head_n(c, head),
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                    "top": [(k, round(v, 4)) for k, v in
                            sorted(w.items(), key=lambda kv: -abs(kv[1]))[:3]],
                }
            gated = c.execute("SELECT v FROM pf_meta WHERE k='owner_gated'").fetchone()
        cal = self.calibration()
        return {"episodes": counts["n"], "resolved": counts["res"] or 0,
                "effort_eps": counts["k0"] or 0,
                "calendar_eps": counts["k1"] or 0,
                "self_eps": counts["self_n"] or 0,
                "mean_seg_gap": round(sum(seg) / len(seg), 4) if seg else 0.0,
                "coverage": cal["coverage"],
                "mean_y_early": cal["mean_y_early"],
                "mean_y_late": cal["mean_y_late"],
                "owner_gated": int(gated["v"]) if gated else 0,
                "heads": heads, "felt": False}
