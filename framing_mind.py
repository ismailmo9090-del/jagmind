"""Framing / prospect theory deep: description invariance, learned.

Cold mind is exactly invariant: lambda=1, curvature alpha=1 both
branches, identity probability weighting, certainty/pseudocertainty/
isolation terms 0, attribute and goal shifts 0, reference offset 0.
No literature constants (0.88, 2.25, gamma presets banned); parameters
are elicited from this mind's lived choices per context, sign-free --
lambda may stay 1 or go below, goal framing may stay exactly zero.
Risky-choice, attribute and goal framing are separate heads with
separate weights, never pooled (Levin et al.). Rank-dependent
cumulative weighting per branch, certainty discontinuity at exact
p=1/p=0, pseudocertainty for staged conditional-sure, isolation
shared-mass term, competing reference candidates with learned weights,
gain/loss adaptation rates learned separately. Descriptive only:
predicts and audits how presentation moves choices, never recommends
a frame or wording to steer the owner or anyone; invariance_audit
always returns all presentations plus invariant EV. Equivalence is
checked before any difference is called a framing effect. felt=False.
"""
import json
import math
import sqlite3
import threading
import time

PARAMS = ("w_alpha_gain", "w_alpha_loss", "w_lambda", "w_lambda_mag",
          "w_lambda_sym", "w_lambda_ord", "w_weight_gain", "w_weight_loss",
          "w_weight_shift_gain", "w_weight_shift_loss", "c_certainty",
          "c_impossible", "c_pseudo", "w_iso", "w_ref_statusquo",
          "w_ref_expectation", "w_ref_goal", "w_ref_minimum",
          "w_eta_gain", "w_eta_loss", "w_attr", "w_attr_conf",
          "w_goal", "w_goal_cost", "w_reflect")


def _softplus(x):
    return math.log1p(math.exp(-abs(x))) + max(x, 0.0)


class FramingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS fram_w(
              ctx INTEGER, k TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(ctx, k));
            CREATE TABLE IF NOT EXISTS fram_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ctx INTEGER,
              kind TEXT, payload TEXT);
            CREATE TABLE IF NOT EXISTS fram_ref(
              ctx INTEGER PRIMARY KEY, ref REAL DEFAULT 0, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _params(self, c, ctx):
        p = {k: 0.0 for k in PARAMS}
        for r in c.execute("SELECT k,w FROM fram_w WHERE ctx IN (0,?) "
                           "ORDER BY ctx", (ctx,)):
            p[r["k"]] += r["w"] if r["k"] in p else 0.0
        return p

    def parameters(self, ctx=1):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            return {"lambda": math.exp(p["w_lambda"]),
                    "alpha_gain": math.exp(-_softplus(p["w_alpha_gain"])
                                           + math.log(2)),
                    "alpha_loss": math.exp(-_softplus(p["w_alpha_loss"])
                                           + math.log(2)),
                    "certainty_term": p["c_certainty"],
                    "pseudo_term": p["c_pseudo"],
                    "isolation": math.tanh(p["w_iso"]),
                    "attribute_weight": p["w_attr"],
                    "goal_weight": p["w_goal"], "felt": False}

    def _weight_fn(self, p, branch, prob):
        if prob <= 0.0:
            return 0.0
        if prob >= 1.0:
            return 1.0
        g = math.exp(p[f"w_weight_{branch}"])
        logit = math.log(prob / (1 - prob))
        z = g * logit + p[f"w_weight_shift_{branch}"]
        return 1.0 / (1.0 + math.exp(-z))

    def _value(self, p, d, magnitude=0.0, symmetry=0.0, order=0.0):
        if d >= 0:
            alpha = math.exp(-_softplus(p["w_alpha_gain"]) + math.log(2))
            return d ** alpha
        alpha = math.exp(-_softplus(p["w_alpha_loss"]) + math.log(2))
        lam = math.exp(p["w_lambda"] + p["w_lambda_mag"] * math.log1p(abs(d))
                       + p["w_lambda_sym"] * symmetry
                       + p["w_lambda_ord"] * order)
        return -lam * abs(d) ** alpha

    def _evaluate(self, p, prospect):
        outcomes = prospect["outcomes"]
        probs = prospect["probs"]
        cand = prospect.get("ref_candidates") or {}
        ref = (p["w_ref_statusquo"] * cand.get("status_quo", 0.0)
               + p["w_ref_expectation"] * cand.get("expectation", 0.0)
               + p["w_ref_goal"] * cand.get("goal", 0.0)
               + p["w_ref_minimum"] * cand.get("minimum", 0.0)
               + prospect.get("reference", 0.0))
        ev = sum(o * pr for o, pr in zip(outcomes, probs))
        pairs = sorted(zip(outcomes, probs))
        gains = [(o, pr) for o, pr in pairs if o >= ref]
        losses = [(o, pr) for o, pr in pairs if o < ref]
        total = 0.0
        # rank-dependent: gains decumulative from best, losses
        # cumulative from worst
        cum = 0.0
        for o, pr in reversed(gains):
            w = self._weight_fn(p, "gain", cum + pr) \
                - self._weight_fn(p, "gain", cum)
            total += w * self._value(p, o - ref,
                                     symmetry=prospect.get("symmetry", 0.0),
                                     order=prospect.get("order", 0.0))
            cum += pr
        cum = 0.0
        for o, pr in losses:
            w = self._weight_fn(p, "loss", cum + pr) \
                - self._weight_fn(p, "loss", cum)
            total += w * self._value(p, o - ref,
                                     symmetry=prospect.get("symmetry", 0.0),
                                     order=prospect.get("order", 0.0))
            cum += pr
        if any(pr == 1.0 for pr in probs):
            sign = 1.0 if outcomes[probs.index(1.0)] >= ref else -1.0
            total += p["c_certainty"] * sign
        if any(pr == 0.0 for pr in probs):
            total += p["c_impossible"]
        total += p["c_pseudo"] * prospect.get("conditional_sure", 0.0)
        total += math.tanh(p["w_iso"]) * prospect.get("shared_mass", 0.0) \
            * prospect.get("staged", 0.0)
        # reflection residual: sign x logit(p) interaction, learned
        for o, pr in pairs:
            if 0.0 < pr < 1.0:
                total += p["w_reflect"] * (1.0 if o >= ref else -1.0) \
                    * math.log(pr / (1 - pr)) * 0.1
        return {"ev": ev, "descriptive_value": total, "reference_used": ref,
                "felt": False}

    def evaluate_prospect(self, ctx, prospect):
        with self._lock, self._db() as c:
            return self._evaluate(self._params(c, ctx), prospect)

    @staticmethod
    def _equivalent(a, b):
        pa = sorted(zip(a["outcomes"], a["probs"]))
        pb = sorted(zip(b["outcomes"], b["probs"]))
        if len(pa) != len(pb):
            return False
        return all(abs(x[0] - y[0]) < 1e-9 and abs(x[1] - y[1]) < 1e-9
                   for x, y in zip(pa, pb))

    def compare_pair(self, ctx, a, b):
        eq = self._equivalent(a, b)
        ea = self.evaluate_prospect(ctx, a)
        eb = self.evaluate_prospect(ctx, b)
        return {"equivalent": eq, "a": ea, "b": eb,
                "divergence": (ea["descriptive_value"]
                               - eb["descriptive_value"]) if eq else None,
                "framing_effect_claimed": eq}

    def invariance_audit(self, ctx, presentations):
        vals = [self.evaluate_prospect(ctx, pr) for pr in presentations]
        dvs = [v["descriptive_value"] for v in vals]
        return {"presentations": vals,
                "divergence": (max(dvs) - min(dvs)) if dvs else 0.0,
                "invariant_ev": vals[0]["ev"] if vals else None,
                "all_frames_shown": True}

    def record_choice(self, ctx, presentations, chosen, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            n = c.execute("SELECT COUNT(*) n FROM fram_ep WHERE kind='choice'"
                          ).fetchone()["n"]
            lr = 4.0 / (10.0 + n)

            def loss(pp):
                vals = [self._evaluate(pp, pr)["descriptive_value"]
                        for pr in presentations]
                m = max(vals)
                exps = [math.exp(v - m) for v in vals]
                return -math.log(exps[chosen] / sum(exps))

            base = loss(p)
            for k in PARAMS:
                if k.startswith("w_attr") or k.startswith("w_goal"):
                    continue
                pp = dict(p)
                pp[k] += 1e-4
                grad = (loss(pp) - base) / 1e-4
                if grad == 0.0:
                    continue
                r = c.execute("SELECT w FROM fram_w WHERE ctx=? AND k=?",
                              (ctx, k)).fetchone()
                cw = r["w"] if r else 0.0
                nw = max(-5.0, min(5.0, cw - lr * grad * 0.1))
                c.execute("INSERT INTO fram_w VALUES(?,?,?,1) "
                          "ON CONFLICT(ctx,k) DO UPDATE SET "
                          "w=excluded.w, n=n+1", (ctx, k, nw))
            c.execute("INSERT INTO fram_ep(ts,ctx,kind,payload) "
                      "VALUES(?,?,'choice',?)",
                      (ts, ctx, json.dumps({"chosen": chosen})))
            return {"trained": True, "loss": base}

    def evaluate_attribute(self, ctx, proportion, valence, magnitude=1.0):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            return {"shift": p["w_attr"] * valence * proportion * magnitude,
                    "confidence_shift": p["w_attr_conf"] * valence
                    * proportion}

    def record_attribute(self, ctx, proportion, valence, rating,
                         magnitude=1.0, confidence=None):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            pred = p["w_attr"] * valence * proportion * magnitude
            err = rating - pred
            x = valence * proportion * magnitude
            self._upd(c, ctx, "w_attr", 0.2 * err * x / (1 + x * x))
            if confidence is not None:
                pc = p["w_attr_conf"] * valence * proportion
                self._upd(c, ctx, "w_attr_conf",
                          0.2 * (confidence - pc) * valence * proportion)
            c.execute("INSERT INTO fram_ep(ts,ctx,kind,payload) "
                      "VALUES(?,?,'attribute','{}')", (time.time(), ctx))
            return {"trained": True}

    def evaluate_goal(self, ctx, focus_valence, magnitude=1.0, prob=1.0,
                      cost=0.0):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            return {"action_logit_shift": p["w_goal"] * focus_valence
                    * magnitude * prob + p["w_goal_cost"] * cost}

    def record_goal(self, ctx, focus_valence, acted, magnitude=1.0,
                    prob=1.0, cost=0.0):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            z = p["w_goal"] * focus_valence * magnitude * prob \
                + p["w_goal_cost"] * cost
            pr = 1.0 / (1.0 + math.exp(-z))
            err = acted - pr
            self._upd(c, ctx, "w_goal",
                      0.3 * err * focus_valence * magnitude * prob)
            self._upd(c, ctx, "w_goal_cost", 0.3 * err * cost)
            c.execute("INSERT INTO fram_ep(ts,ctx,kind,payload) "
                      "VALUES(?,?,'goal','{}')", (time.time(), ctx))
            return {"trained": True}

    def _upd(self, c, ctx, k, delta):
        r = c.execute("SELECT w FROM fram_w WHERE ctx=? AND k=?",
                      (ctx, k)).fetchone()
        cw = r["w"] if r else 0.0
        nw = max(-5.0, min(5.0, cw + delta))
        c.execute("INSERT INTO fram_w VALUES(?,?,?,1) "
                  "ON CONFLICT(ctx,k) DO UPDATE SET w=excluded.w, n=n+1",
                  (ctx, k, nw))

    def observe_outcome(self, ctx, outcome, candidates=None,
                        observed_ref_after=None):
        with self._lock, self._db() as c:
            r = c.execute("SELECT ref FROM fram_ref WHERE ctx=?",
                          (ctx,)).fetchone()
            ref = r["ref"] if r else 0.0
            p = self._params(c, ctx)
            side = "w_eta_gain" if outcome >= ref else "w_eta_loss"
            eta = math.tanh(p[side])
            new_ref = ref + eta * (outcome - ref)
            if observed_ref_after is not None and outcome != ref:
                target_eta = (observed_ref_after - ref) / (outcome - ref)
                target_eta = max(-0.99, min(0.99, target_eta))
                target_w = math.atanh(target_eta)
                self._upd(c, ctx, side, 0.3 * (target_w - p[side]))
                new_ref = observed_ref_after
                if candidates:
                    pred = sum(p[f"w_ref_{k}"] * v
                               for k, v in candidates.items()
                               if f"w_ref_{k}" in p)
                    err = observed_ref_after - pred
                    denom = 1.0 + sum(v * v for v in candidates.values())
                    for k, v in candidates.items():
                        if f"w_ref_{k}" in p:
                            self._upd(c, ctx, f"w_ref_{k}",
                                      0.3 * err * v / denom)
            c.execute("INSERT INTO fram_ref VALUES(?,?,1) "
                      "ON CONFLICT(ctx) DO UPDATE SET "
                      "ref=excluded.ref, n=n+1", (ctx, new_ref))
            return {"reference": new_ref, "eta": eta}

    def reference_estimate(self, ctx, candidates):
        with self._lock, self._db() as c:
            p = self._params(c, ctx)
            return sum(p[f"w_ref_{k}"] * v for k, v in candidates.items()
                       if f"w_ref_{k}" in p)

    def stats(self):
        with self._lock, self._db() as c:
            kinds = {r["kind"]: r["n"] for r in c.execute(
                "SELECT kind, COUNT(*) n FROM fram_ep GROUP BY kind")}
            return {"episodes_by_kind": kinds, "felt": False,
                    "descriptive_only": True,
                    "frame_recommendation_api": False}
