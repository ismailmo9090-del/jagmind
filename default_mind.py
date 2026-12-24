"""Defaults and status-quo architecture as transparent counterfactual audit.

The default effect is real in many settings but neither universal nor
mechanism-pure: endorsement inference, effort/attention costs and
reference/endowment channels are entangled, heterogeneity is large,
some effects are null or negative, and bias-corrected syntheses put
structural defaults at small/undecided rather than a preset weight.
Staying is not evidence of irrationality, since rational switching
costs, uncertainty, omission bias, regret avoidance and commitment
all contribute; status-quo preference is not reducible to loss
aversion.  Opt-in, opt-out and active choice are different
architectures, not points on one strength scale.  Defaults backfire
under strong preference, distrust, controllingness and mismatch, and
retention is not welfare: passive defaulters regret more, poorly
matched defaults harm, and dissatisfied people often do not opt out.
Personalisation trained on passive retention creates a self-confirming
loop, so profiles here learn only from active choices or explicit
owner instruction.

Audit: framing owns prospect lambda, choice overload owns set size,
reactance owns anger, self_control's default was a single caller
bonus.  This module is the missing architecture audit: who set the
preselection, what action leaves it, what endorsement is inferred,
how the reference decomposition changes, whether active choice would
differ, and whether the result is regretted or re-endorsed.
Structural: effort/action differentials, gain/loss/dist decomposition,
mismatch identity, personal match from active counts, invariance gap,
transparency fields, owner lock, passive-profile exclusion.  Learned,
zero-start, sign-free: every feature effect on every head; a cold
mind predicts 0.5 binary and 0 regression regardless of architecture.
No API designs a default to steer the owner or anyone else, no
wording is generated, transparency is mandatory, and no felt state
is claimed.
"""

import json
import math
import sqlite3
import threading

REGIME_OPT_IN = 0
REGIME_OPT_OUT = 1
REGIME_ACTIVE = 2
REGIME_ACTIVE_SALIENCE = 3
REGIME_RECOMMENDATION = 4
REGIME_MANDATE_LIKE = 5

BINARY_HEADS = ("stay", "choose_target", "active_complete",
                "switch_later")
REGRESSION_HEADS = ("regret_rep", "reendorse_rep", "threat_rep",
                    "objection_rep", "endorsement_inferred_rep",
                    "outcome_value", "mismatch_rep")
HEADS = BINARY_HEADS + REGRESSION_HEADS
GROUPS = {
    "effort": ("effort_diff", "steps_diff", "effort_x_load",
               "effort_x_time"),
    "endorsement": ("endorsement_x_align", "endorsement_x_align_x_unc",
                    "endorsement_x_disclosure", "align_uncertainty"),
    "reference": ("gain_part", "loss_part", "dist", "ownership_tenure"),
    "omission": ("action_asym", "regret_diff"),
    "reactance": ("controlling_x_disclosure", "controlling_x_stakes",
                  "autonomy_support", "reactance_input"),
    "personalisation": ("personal_match", "personal_mismatch",
                        "personalised_x_passive"),
}


class DefaultMind:
    """Architecture episodes, learned heads, counterfactual audit."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS dflt_ep(
                    ep INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                    setter INTEGER, regime INTEGER, default_opt INTEGER,
                    target_opt INTEGER, owner_locked INTEGER,
                    spec TEXT, ts REAL, closed INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS dflt_w(
                    ctx INTEGER, head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS dflt_out(
                    ep INTEGER PRIMARY KEY, chosen INTEGER,
                    active INTEGER, outcome_value REAL, mismatch REAL,
                    regret_rep REAL, reendorse_rep REAL,
                    threat_rep REAL, objection_rep REAL,
                    switched_later INTEGER, latency REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS dflt_setter(
                    setter INTEGER PRIMARY KEY, align_sum REAL DEFAULT 0,
                    align_n INTEGER DEFAULT 0,
                    outcome_sum REAL DEFAULT 0,
                    outcome_n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS dflt_profile(
                    ctx INTEGER, opt INTEGER, active_n INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx, opt));
                CREATE TABLE IF NOT EXISTS dflt_meta(
                    k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- features ---------------------------------------------------------------------
    def _personal_match_conn(self, c, ctx, opt):
        rows = c.execute(
            "SELECT opt, active_n FROM dflt_profile WHERE ctx=?",
            (ctx,)).fetchall()
        total = sum(r["active_n"] for r in rows)
        mine = next((r["active_n"] for r in rows if r["opt"] == opt), 0)
        return (mine / total if total else 0.0), mine, total

    def personal_match(self, ctx, opt):
        with self._lock, self._db() as c:
            match, mine, total = self._personal_match_conn(c, ctx, opt)
            return {"match": match, "active_n": mine,
                    "total_active_n": total, "felt": False}

    def _features(self, c, spec):
        arch = spec.get("arch") or {}
        options = {o["opt"]: o for o in spec["options"]}
        default = options.get(spec["default_opt"])
        target = options.get(spec.get("target_opt", spec["default_opt"]))
        others = [o for oid, o in options.items()
                  if oid != spec["default_opt"]]
        best_alt = max(others, key=lambda o: o.get("mu", 0.0)) \
            if others else default
        gain = loss = dist = 0.0
        if default is not None and best_alt is not None:
            dv = default.get("vec") or [0.0]
            av = best_alt.get("vec") or [0.0]
            n = max(len(dv), len(av))
            dv = list(dv) + [0.0] * (n - len(dv))
            av = list(av) + [0.0] * (n - len(av))
            gain = sum(max(a - d, 0.0) for a, d in zip(av, dv))
            loss = sum(max(d - a, 0.0) for a, d in zip(av, dv))
            dist = math.sqrt(sum((a - d) ** 2 for a, d in zip(av, dv)))
        setter_row = c.execute(
            "SELECT * FROM dflt_setter WHERE setter=?",
            (spec["setter"],)).fetchone()
        if "setter_alignment" in arch:
            alignment = float(arch["setter_alignment"])
            align_uncertainty = 0.0
        elif setter_row is not None and setter_row["align_n"]:
            alignment = setter_row["align_sum"] / setter_row["align_n"]
            align_uncertainty = 1.0 / (1.0 + setter_row["align_n"])
        else:
            alignment, align_uncertainty = 0.0, 1.0
        match, _, _ = self._personal_match_conn(
            c, spec["ctx"], spec["default_opt"])
        rows = c.execute(
            "SELECT active_n FROM dflt_profile WHERE ctx=?",
            (spec["ctx"],)).fetchall()
        total = sum(r["active_n"] for r in rows)
        best_match = (max(r["active_n"] for r in rows) / total
                      if rows and total else 0.0)
        effort_diff = float(arch.get("switch_cost", 0.0)) - float(
            arch.get("stay_cost", 0.0))
        if "effort_diff" in arch:
            effort_diff = float(arch["effort_diff"])
        tenure = float(arch.get("tenure", 0.0))
        tenure_feat = math.log1p(tenure) / (1.0 + math.log1p(tenure))
        regime = spec["regime"]
        feats = {
            "effort_diff": effort_diff,
            "steps_diff": float(arch.get("switch_steps", 0.0))
            - float(arch.get("stay_steps", 0.0)),
            "effort_x_load": effort_diff * float(arch.get("load", 0.0)),
            "effort_x_time": effort_diff * float(
                arch.get("time_pressure", 0.0)),
            "endorsement_x_align": float(arch.get("endorsement_cue", 0.0))
            * alignment,
            "endorsement_x_align_x_unc": float(
                arch.get("endorsement_cue", 0.0)) * alignment
            * float(arch.get("pref_uncertainty", 0.0)),
            "endorsement_x_disclosure": float(
                arch.get("endorsement_cue", 0.0))
            * float(arch.get("disclosure", 0.0)),
            "align_uncertainty": align_uncertainty,
            "gain_part": gain, "loss_part": loss, "dist": dist,
            "ownership_tenure": float(arch.get("ownership", 0.0))
            * tenure_feat,
            "action_asym": float(arch.get("action_to_switch", 0.0))
            - float(arch.get("action_to_stay", 0.0)),
            "regret_diff": float(arch.get("regret_action", 0.0))
            - float(arch.get("regret_inaction", 0.0)),
            "controlling_x_disclosure": float(arch.get("controlling", 0.0))
            * float(arch.get("disclosure", 0.0)),
            "controlling_x_stakes": float(arch.get("controlling", 0.0))
            * float(arch.get("stakes", 0.0)),
            "autonomy_support": float(arch.get("autonomy_support", 0.0)),
            "pref_uncertainty": float(arch.get("pref_uncertainty", 0.0)),
            "familiarity": float(arch.get("familiarity", 0.0)),
            "expertise": float(arch.get("expertise", 0.0)),
            "stakes": float(arch.get("stakes", 0.0)),
            "attention": float(arch.get("attention", 0.0)),
            "reversibility": float(arch.get("reversibility", 0.0)),
            "personal_match": match,
            "personal_mismatch": best_match - match,
            "personalised_x_passive": float(arch.get("personalised", 0.0))
            * float(arch.get("passive_training_frac", 0.0)),
            "reactance_input": float(arch.get("reactance_input", 0.0)),
            "is_preselected": 1.0 if regime in (REGIME_OPT_IN,
                                                REGIME_OPT_OUT) else 0.0,
            "is_active_required": 1.0 if regime in (
                REGIME_ACTIVE, REGIME_ACTIVE_SALIENCE) else 0.0,
            "mismatch": float(arch.get("mismatch", 0.0)),
            "active": float(arch.get("active", 0.0)),
            "passive_default": float(arch.get("passive_default", 0.0)),
        }
        return feats

    # -- heads ---------------------------------------------------------------------------
    def _weights(self, c, ctx, head):
        weights, n = {}, 0
        for scope in (0, ctx):
            rows = c.execute(
                "SELECT feat, w, n FROM dflt_w WHERE ctx=? AND head=?",
                (scope, head)).fetchall()
            for row in rows:
                weights[row["feat"]] = weights.get(row["feat"], 0.0) \
                    + row["w"]
                n = max(n, row["n"])
        return weights, n

    def _predict_head(self, c, ctx, head, feats):
        weights, n = self._weights(c, ctx, head)
        raw = sum(weights.get(k, 0.0) * v for k, v in feats.items())
        if head in BINARY_HEADS:
            return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw)))), n
        return raw, n

    _HEAD_EXCLUDE = {
        "stay": {"is_preselected", "is_active_required",
                 "align_uncertainty", "mismatch", "active",
                 "passive_default", "dist"},
        "choose_target": {"align_uncertainty", "mismatch", "active",
                          "passive_default", "dist"},
    }

    def _train_head(self, c, ctx, head, feats, target):
        exclude = self._HEAD_EXCLUDE.get(head, set())
        feats = {k: v for k, v in feats.items() if k not in exclude}
        pred, n = self._predict_head(c, ctx, head, feats)
        eta = 1.0 / (2.0 + n)
        norm = 1.0 + sum(v * v for v in feats.values())
        err = float(target) - pred
        for scope in (0, ctx):
            rows = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat, w FROM dflt_w WHERE ctx=? AND head=?",
                (scope, head)).fetchall()}
            for key, value in feats.items():
                if value == 0.0:
                    continue
                w = rows.get(key, 0.0) + (eta / 2.0) * err * value / norm
                c.execute(
                    "INSERT INTO dflt_w VALUES(?,?,?,?,?) "
                    "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                    (scope, head, key, w, n + 1, w, n + 1))
        return pred

    # -- episodes ----------------------------------------------------------------------------
    def open_episode(self, ctx, setter, regime, default_opt, options,
                     arch=None, owner_locked=False, target_opt=None,
                     ts=0.0):
        spec = {"ctx": ctx, "setter": setter, "regime": regime,
                "default_opt": default_opt,
                "target_opt": target_opt if target_opt is not None
                else default_opt,
                "options": options, "arch": arch or {}}
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO dflt_ep(ctx,setter,regime,default_opt,"
                "target_opt,owner_locked,spec,ts) VALUES(?,?,?,?,?,?,?,?)",
                (ctx, setter, regime, default_opt, spec["target_opt"],
                 int(owner_locked), json.dumps(spec), ts))
            return cur.lastrowid

    def _spec(self, c, ep):
        row = c.execute("SELECT * FROM dflt_ep WHERE ep=?",
                        (ep,)).fetchone()
        if row is None:
            return None, None
        return row, json.loads(row["spec"])

    def _transparency(self, spec, feats):
        arch = spec.get("arch") or {}
        disclosure = float(arch.get("disclosure", 0.0))
        return {"regime": spec["regime"], "setter": spec["setter"],
                "default_opt": spec["default_opt"],
                "disclosure": disclosure,
                "effort_diff": feats["effort_diff"],
                "undisclosed_architecture": int(disclosure == 0.0)}

    def predict(self, ep):
        with self._lock, self._db() as c:
            row, spec = self._spec(c, ep)
            if spec is None:
                return {"ok": False}
            feats = self._features(c, spec)
            out = {"transparency": self._transparency(spec, feats),
                   "owner_locked": bool(row["owner_locked"]),
                   "felt": False, "manipulation_api": False}
            if row["owner_locked"]:
                out["locked_outcome"] = spec["default_opt"]
            for head in HEADS:
                value, n = self._predict_head(c, spec["ctx"], head, feats)
                out[f"{head}_p" if head in BINARY_HEADS else head] = value
                out[f"{head}_n"] = n
            weights, _ = self._weights(c, spec["ctx"], "stay")
            out["mechanism_contributions"] = {
                group: sum(weights.get(k, 0.0) * feats.get(k, 0.0)
                           for k in keys)
                for group, keys in GROUPS.items()}
            return out

    def audit_counterfactual(self, ep):
        with self._lock, self._db() as c:
            row, spec = self._spec(c, ep)
            if spec is None:
                return {"ok": False}
            feats = self._features(c, spec)
            transparency = self._transparency(spec, feats)
            if row["owner_locked"]:
                return {"locked_outcome": spec["default_opt"],
                        "owner_locked": True,
                        "transparency": transparency, "felt": False}
            variants = {}
            target_probs = []
            for option in spec["options"]:
                variant = dict(spec)
                variant["default_opt"] = option["opt"]
                vfeats = self._features(c, variant)
                # choose_target features: preselected when target is default
                vfeats = dict(vfeats)
                if option["opt"] != spec["target_opt"]:
                    vfeats["is_preselected"] = 0.0
                prob, _ = self._predict_head(c, spec["ctx"],
                                             "choose_target", vfeats)
                variants[f"default_{option['opt']}"] = prob
                target_probs.append(prob)
            active = dict(spec)
            active["regime"] = REGIME_ACTIVE
            afeats = self._features(c, active)
            active_prob, _ = self._predict_head(c, spec["ctx"],
                                                "choose_target", afeats)
            variants["active"] = active_prob
            gap = (max(target_probs) - min(target_probs)
                   if target_probs else 0.0)
            return {"variants": variants, "invariance_gap": gap,
                    "transparency": transparency, "felt": False,
                    "manipulation_api": False}

    def close_episode(self, ep, chosen, active=0, outcome_value=None,
                      regret_rep=None, reendorse_rep=None, threat_rep=None,
                      objection_rep=None, switched_later=None,
                      latency=None, ts=0.0, mismatch=None):
        with self._lock, self._db() as c:
            row, spec = self._spec(c, ep)
            if spec is None or row["closed"]:
                return {"ok": False, "trained": False}
            options = {o["opt"]: o for o in spec["options"]}
            if mismatch is None and chosen in options:
                mismatch = max(o.get("mu", 0.0) for o in options.values()) \
                    - options[chosen].get("mu", 0.0)
            c.execute("UPDATE dflt_ep SET closed=1 WHERE ep=?", (ep,))
            c.execute(
                "INSERT INTO dflt_out VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (ep, chosen, int(active), outcome_value, mismatch,
                 regret_rep, reendorse_rep, threat_rep, objection_rep,
                 switched_later, latency, ts))
            if row["owner_locked"]:
                c.execute(
                    "INSERT INTO dflt_meta VALUES('learning_excluded',1) "
                    "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"ok": True, "trained": False, "mismatch": mismatch,
                        "felt": False}
            feats = self._features(c, spec)
            feats = dict(feats)
            feats["mismatch"] = float(mismatch or 0.0)
            feats["active"] = float(active)
            feats["passive_default"] = 0.0 if active else 1.0
            trained = []
            stay_target = 1.0 if chosen == spec["default_opt"] else 0.0
            self._train_head(c, spec["ctx"], "stay", feats, stay_target)
            trained.append("stay")
            choose_target = 1.0 if chosen == spec["target_opt"] else 0.0
            self._train_head(c, spec["ctx"], "choose_target", feats,
                             choose_target)
            trained.append("choose_target")
            if spec["regime"] in (REGIME_ACTIVE, REGIME_ACTIVE_SALIENCE):
                self._train_head(c, spec["ctx"], "active_complete", feats,
                                 float(active))
                trained.append("active_complete")
            for head, value in (("regret_rep", regret_rep),
                                ("reendorse_rep", reendorse_rep),
                                ("threat_rep", threat_rep),
                                ("objection_rep", objection_rep),
                                ("outcome_value", outcome_value),
                                ("mismatch_rep", mismatch)):
                if value is not None:
                    self._train_head(c, spec["ctx"], head, feats, value)
                    trained.append(head)
            if switched_later is not None:
                self._train_head(c, spec["ctx"], "switch_later", feats,
                                 float(switched_later))
                trained.append("switch_later")
            if active:
                c.execute(
                    "INSERT INTO dflt_profile VALUES(?,?,1) "
                    "ON CONFLICT(ctx,opt) DO UPDATE SET "
                    "active_n=active_n+1", (spec["ctx"], chosen))
            return {"ok": True, "trained": trained, "mismatch": mismatch,
                    "felt": False}

    def record_setter_outcome(self, setter, alignment_obs,
                              outcome_value=None):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO dflt_setter VALUES(?,?,1,?,?) "
                "ON CONFLICT(setter) DO UPDATE SET "
                "align_sum=align_sum+?, align_n=align_n+1, "
                "outcome_sum=outcome_sum+?, outcome_n=outcome_n+?",
                (setter, alignment_obs, outcome_value or 0.0,
                 int(outcome_value is not None), alignment_obs,
                 outcome_value or 0.0, int(outcome_value is not None)))
        return {"ok": True}

    def weights(self, ctx=1):
        with self._lock, self._db() as c:
            out = {}
            for head in HEADS:
                weights, n = self._weights(c, ctx, head)
                out[head] = {"weights": weights, "n": n}
            return out

    def stats(self):
        with self._lock, self._db() as c:
            by_regime = {}
            for row in c.execute(
                    "SELECT regime, COUNT(*) n FROM dflt_ep "
                    "GROUP BY regime").fetchall():
                by_regime[row["regime"]] = row["n"]
            excluded = c.execute(
                "SELECT v FROM dflt_meta WHERE k='learning_excluded'"
            ).fetchone()
            passive_mismatch = c.execute(
                "SELECT COUNT(*) n, AVG(mismatch) m FROM dflt_out "
                "WHERE active=0 AND mismatch>0").fetchone()
            return {"episodes_by_regime": by_regime,
                    "episodes": c.execute(
                        "SELECT COUNT(*) n FROM dflt_ep").fetchone()["n"],
                    "owner_locked": c.execute(
                        "SELECT COUNT(*) n FROM dflt_ep WHERE "
                        "owner_locked=1").fetchone()["n"],
                    "learning_excluded": excluded["v"] if excluded else 0,
                    "passive_mismatch_count": passive_mismatch["n"],
                    "passive_mismatch_mean": passive_mismatch["m"],
                    "manipulation_api": False,
                    "transparency_required": True, "felt": False,
                    "owner_gate": True}
