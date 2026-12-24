"""Retrospective evaluation: remembered summary versus experienced integral.

Experienced utility integrates momentary value over time; remembered
utility is the retrospective report; decision utility is the weight
in choice, and the three diverge systematically.  Global evaluations
often follow a snapshot pattern dominated by peak and final moments
with striking duration neglect, trend sensitivity, and even
preference for a longer worse episode with a better end.  Remembered
pain correlates with peak and last minutes while duration matters
little.  But the claims are separable and bounded: meta-analytic
peak-end effects are large yet only comparable to the plain average,
exact magnitudes are contested, multi-episode days are better
predicted by duration-weighted averages, segmentation reduces trend
impact, duration salience switches duration attention back on, item
framing changes peak/end weight, and end is not recency.  Peak, end,
mean, slope and first are correlated in natural profiles, so grouped
contributions are reported instead of causal claims per weight.

Nothing here aggregates a profile by preset rule: structural
operators describe the profile, and whether each description moves
this mind's retrospective reports or choices is learned zero-start
per context and head.  A cold mind reports remembered as None and
choice probability exactly 0.5; only the integral and mean, which
are arithmetic identities, are always exported alongside, so a
remembered summary can never hide a worse integral.  This is
descriptive only: it must never become a licence to add negative
integral to improve a memory, and there is no recommendation or
manipulation API.  Owner instruction overrides module output; if the
owner says judge by integral, the integral is the verdict.  No felt
pleasure or pain is claimed.
"""

import json
import math
import sqlite3
import threading

N_FEATURES = 23
GROUPS = {"mass": (1, 2), "extremes": (3, 4, 6), "end": (5, 8),
          "trend": (7, 22), "duration": (10,), "moderators": tuple(
              range(11, 21)), "spread": (9, 21)}


class RetrospectiveMind:
    """Profile operators, learned retrospective heads, choice head."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS rmem_ep(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
                    ctx INTEGER, head INTEGER, feat TEXT,
                    integral REAL, mean REAL, duration REAL,
                    pred_before REAL, target REAL, err REAL);
                CREATE TABLE IF NOT EXISTS rmem_w(
                    ctx INTEGER, head INTEGER, feat INTEGER,
                    w REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS rmem_choice(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
                    ctx INTEGER, feat_delta TEXT, chosen INTEGER,
                    p_before REAL, correct INTEGER);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- structural profile ---------------------------------------------------------
    @staticmethod
    def profile(xs, dts=None, seg=1, salience=0.0, delay=0.0,
                current=0.0, comparative=0.0, familiarity=0.0):
        xs = [float(x) for x in xs]
        if not xs or any(not math.isfinite(x) for x in xs):
            raise ValueError("profile needs finite samples")
        dts = [1.0] * len(xs) if dts is None else [float(d) for d in dts]
        if len(dts) != len(xs) or any(d <= 0 for d in dts):
            raise ValueError("durations must be positive and aligned")
        duration = sum(dts)
        integral = sum(x * d for x, d in zip(xs, dts))
        mean = integral / duration
        pos_mass = sum(d * max(x, 0.0) for x, d in zip(xs, dts)) / duration
        neg_mass = sum(d * min(x, 0.0) for x, d in zip(xs, dts)) / duration
        hi, lo, first, end = max(xs), min(xs), xs[0], xs[-1]
        # normalised midpoints
        midpoints, acc = [], 0.0
        for d in dts:
            midpoints.append((acc + d / 2.0) / duration)
            acc += d
        if len(xs) >= 2:
            mu = sum(u * d for u, d in zip(midpoints, dts)) / duration
            var_u = sum(d * (u - mu) ** 2
                        for u, d in zip(midpoints, dts)) / duration
            cov = sum(d * (u - mu) * (x - mean)
                      for u, x, d in zip(midpoints, xs, dts)) / duration
            slope = cov / var_u if var_u > 0 else 0.0
        else:
            slope = 0.0
        recency_mean = (sum(u * x * d for u, x, d in zip(midpoints, xs, dts))
                        / sum(u * d for u, d in zip(midpoints, dts)))
        sd = math.sqrt(sum(d * (x - mean) ** 2
                           for x, d in zip(xs, dts)) / duration)
        # spreading deviation of cumulative from linear accumulation
        cumulative, acc, dev = 0.0, 0.0, 0.0
        for x, d in zip(xs, dts):
            cumulative += x * d
            acc += d
            dev += d * abs(cumulative - (acc / duration) * integral)
        mean_abs = sum(abs(x) * d for x, d in zip(xs, dts)) / duration
        spread_dev = (dev / duration) / (mean_abs + 1e-9)
        seg_share = (seg - 1.0) / seg if seg >= 1 else 0.0
        log_t = math.log1p(duration)
        log_delay = math.log1p(max(0.0, delay))
        extreme_resid = (hi - mean if abs(hi - mean) >= abs(lo - mean)
                         else lo - mean)
        feats = [
            1.0, pos_mass, neg_mass, hi - mean, lo - mean, end - mean,
            first - mean, slope, recency_mean - mean, sd, log_t,
            seg_share, mean * seg_share, slope * seg_share,
            log_t * salience, log_delay, (end - mean) * log_delay,
            extreme_resid * log_delay, float(current),
            float(comparative),
            log_t * math.log1p(max(0.0, familiarity)), spread_dev,
            slope / duration if duration else 0.0,
        ]
        return {"integral": integral, "mean": mean, "duration": duration,
                "pos_mass": pos_mass, "neg_mass": neg_mass, "hi": hi,
                "lo": lo, "first": first, "end": end, "slope": slope,
                "recency_mean": recency_mean, "sd": sd,
                "spread_dev": spread_dev, "feats": feats,
                "felt": False}

    # -- learned heads ------------------------------------------------------------------
    def _weights(self, c, ctx, head):
        rows = c.execute(
            "SELECT feat, w, n FROM rmem_w WHERE ctx=? AND head=?",
            (ctx, head)).fetchall()
        weights = [0.0] * N_FEATURES
        n = 0
        for row in rows:
            weights[row["feat"]] = row["w"]
            n = max(n, row["n"])
        return weights, n

    def weights(self, ctx, head=0):
        with self._lock, self._db() as c:
            return self._weights(c, ctx, head)[0]

    def evaluate(self, ctx, xs, head=0, **kwargs):
        prof = self.profile(xs, **kwargs)
        with self._lock, self._db() as c:
            weights, n = self._weights(c, ctx, head)
        remembered = (sum(w * f for w, f in zip(weights, prof["feats"]))
                      if n > 0 else None)
        grouped = {name: sum(weights[i] * prof["feats"][i] for i in idx)
                   for name, idx in GROUPS.items()}
        return {"experienced_integral": prof["integral"],
                "experienced_mean": prof["mean"],
                "duration": prof["duration"],
                "remembered_analogue": remembered, "trained_n": n,
                "uncertainty": 1.0 / math.sqrt(1.0 + n),
                "grouped_contributions": grouped,
                "profile": {k: v for k, v in prof.items() if k != "feats"},
                "felt": False, "felt_pleasure": False,
                "felt_pain": False, "descriptive_only": True}

    def observe(self, ctx, xs, target, head=0, ts=0.0, **kwargs):
        prof = self.profile(xs, **kwargs)
        feats = prof["feats"]
        with self._lock, self._db() as c:
            weights, n = self._weights(c, ctx, head)
            pred_before = sum(w * f for w, f in zip(weights, feats))
            err = float(target) - pred_before
            eta = 4.0 / (10.0 + n)
            norm = 1.0 + sum(f * f for f in feats)
            for i, f in enumerate(feats):
                if f == 0.0:
                    continue
                w = max(-5.0, min(5.0, weights[i] + eta * err * f / norm))
                c.execute(
                    "INSERT INTO rmem_w VALUES(?,?,?,?,?) "
                    "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                    (ctx, head, i, w, n + 1, w, n + 1))
            c.execute(
                "INSERT INTO rmem_ep(ts,ctx,head,feat,integral,mean,"
                "duration,pred_before,target,err) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (ts, ctx, head, json.dumps(feats), prof["integral"],
                 prof["mean"], prof["duration"], pred_before,
                 float(target), err))
            return {"pred_before": pred_before, "err": err, "n": n + 1,
                    "experienced_integral": prof["integral"],
                    "felt": False}

    def divergence(self, ctx, xs, head=0, **kwargs):
        ev = self.evaluate(ctx, xs, head=head, **kwargs)
        remembered = ev["remembered_analogue"]
        return {"remembered_minus_mean": (remembered - ev["experienced_mean"]
                                          if remembered is not None
                                          else None),
                "experienced_integral": ev["experienced_integral"],
                "experienced_mean": ev["experienced_mean"],
                "remembered_analogue": remembered, "felt": False}

    # -- choice head -----------------------------------------------------------------------
    def choice_prob(self, ctx, a, b, **kwargs):
        prof_a = self.profile(a, **kwargs)
        prof_b = self.profile(b, **kwargs)
        delta = [fb - fa for fa, fb in zip(prof_a["feats"], prof_b["feats"])]
        with self._lock, self._db() as c:
            weights, n = self._weights(c, ctx, 2)
        raw = sum(w * d for w, d in zip(weights, delta))
        p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw))))
        return {"p_choose_b": p, "trained_n": n,
                "integral_a": prof_a["integral"],
                "integral_b": prof_b["integral"], "felt": False}

    def observe_choice(self, ctx, a, b, chosen, ts=0.0, **kwargs):
        prof_a = self.profile(a, **kwargs)
        prof_b = self.profile(b, **kwargs)
        delta = [fb - fa for fa, fb in zip(prof_a["feats"], prof_b["feats"])]
        with self._lock, self._db() as c:
            weights, n = self._weights(c, ctx, 2)
            raw = sum(w * d for w, d in zip(weights, delta))
            p_before = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw))))
            eta = 4.0 / (10.0 + n)
            norm = 1.0 + sum(d * d for d in delta)
            err = float(chosen) - p_before
            for i, d in enumerate(delta):
                if d == 0.0:
                    continue
                w = max(-5.0, min(5.0, weights[i] + eta * err * d / norm))
                c.execute(
                    "INSERT INTO rmem_w VALUES(?,?,?,?,?) "
                    "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                    (ctx, 2, i, w, n + 1, w, n + 1))
            correct = int((p_before >= 0.5) == bool(chosen))
            c.execute(
                "INSERT INTO rmem_choice(ts,ctx,feat_delta,chosen,"
                "p_before,correct) VALUES(?,?,?,?,?,?)",
                (ts, ctx, json.dumps(delta), int(chosen), p_before,
                 correct))
            return {"p_before": p_before, "n": n + 1, "felt": False}

    def stats(self):
        with self._lock, self._db() as c:
            by_head = {}
            for head in (0, 1, 2):
                rows = c.execute(
                    "SELECT err FROM rmem_ep WHERE head=?",
                    (head,)).fetchall()
                by_head[head] = {
                    "episodes": len(rows),
                    "prequential_mae": (sum(abs(r["err"]) for r in rows)
                                        / len(rows) if rows else None),
                }
            choices = c.execute(
                "SELECT correct FROM rmem_choice").fetchall()
            duration_weights = {}
            for ctx, head in c.execute(
                    "SELECT DISTINCT ctx, head FROM rmem_w").fetchall():
                weights, _ = self._weights(c, ctx, head)
                duration_weights[f"{ctx}:{head}"] = weights[10]
            return {"by_head": by_head, "choices": len(choices),
                    "choice_accuracy": (
                        sum(r["correct"] for r in choices) / len(choices)
                        if choices else None),
                    "w_log_duration": duration_weights,
                    "felt": False, "felt_pleasure": False,
                    "felt_pain": False, "descriptive_only": True,
                    "owner_gate": True}
