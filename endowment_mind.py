"""Endowment and psychological ownership, seller premium separated.

Owners demand more to relinquish than non-owners pay to acquire, and
choosers price near buyers, so the gap is mostly seller reluctance;
seller premium and buyer discount are therefore separate quantities,
never a symmetric split.  Magnitude is heterogeneous and smaller
with experience, substitutes and incentive-compatible elicitation.
Loss aversion is contested and probably insufficient: the gap is
uncorrelated with risky-prospect loss aversion in large incentivised
work, negative gaps are common, and attribute sampling, query order,
reference prices, trade-off uncertainty and response bias all
contribute, so framing lambda is an input feature whose relation to
the gap is measured, never reused as the parameter.  Possession, not
factual title, moved valuation in independent manipulations; title,
possession, contact, expectation and history are separate state.
Routes to psychological ownership are control, intimate knowledge
and self-investment, plus safety; self-made work is valued only when
completed.  Territorial marking, defending and expanding are
separate heads with opposite downstream signs possible, moderated by
trust.  Collective ownership is distinct from individual sums.

Structural: base-log numeraire, gap/premium/discount differences,
saturating transforms, completion split of investment, past-mass
retention on divestiture, exchange-asymmetry identity, ablation
arithmetic, owner-lock bounds.  Learned, zero-start, sign-free:
every feature effect on every head, including whether possession
beats title, whether routes matter, whether experience attenuates,
and whether risk lambda predicts the gap.  Cold WTA, WTP and chooser
equal the base exactly and equal-value trade probability is 0.5.
Owner-locked episodes teach nothing.  No API recommends a price,
frame or wording to extract value from anyone; audits show all three
roles.  No felt ownership is claimed.
"""

import json
import math
import sqlite3
import threading

REGRESSION_HEADS = ("log_wta", "log_wtp", "log_choose", "ownership_rep",
                    "mark", "defend", "expand", "share", "loss_rep",
                    "regret_rep", "other_log_wta", "other_log_wtp")
ROLE_HEAD = {0: "log_wta", 1: "log_wtp", 2: "log_choose"}
GROUPS = {
    "title_possession": ("title", "possession", "title_x_possession",
                         "poss_dur", "past_dur", "contact_dur"),
    "expectation": ("expected", "expected_x_possession",
                    "expected_x_identity"),
    "routes": ("control_sat", "know_sat", "invest_done_sat",
               "invest_open_sat", "selfassoc_sat", "safety_sat",
               "shared_sat", "control_x_identity",
               "invest_done_x_identity"),
    "query_attributes": ("query_asym", "pos_attr_mass", "neg_attr_mass"),
    "reference_price": ("ref_price_gap", "substitute_price_gap"),
    "caution": ("tradeoff_uncertainty",),
    "moderators": ("exchange_intent", "substitute_avail",
                   "experience_sat", "elicitation_training",
                   "incentive_compat", "possession_x_exchange",
                   "possession_x_substitute", "possession_x_experience"),
    "risk_lambda": ("risk_lambda_dev",),
}


def _sat(mass):
    return mass / (1.0 + mass) if mass > 0 else 0.0


class EndowmentMind:
    """Ownership state traces, role valuation heads, territorial heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS endow_state(
                    ctx INTEGER, target INTEGER, holder INTEGER,
                    title_share REAL DEFAULT 0, possession REAL DEFAULT 0,
                    expected REAL DEFAULT 0, poss_mass REAL DEFAULT 0,
                    past_mass REAL DEFAULT 0, contact_mass REAL DEFAULT 0,
                    control_mass REAL DEFAULT 0, know_mass REAL DEFAULT 0,
                    invest_done_mass REAL DEFAULT 0,
                    invest_open_mass REAL DEFAULT 0,
                    selfassoc_mass REAL DEFAULT 0,
                    safety_mass REAL DEFAULT 0, shared_mass REAL DEFAULT 0,
                    marking_mass REAL DEFAULT 0, n_events INTEGER DEFAULT 0,
                    last_ts REAL DEFAULT 0,
                    PRIMARY KEY(ctx, target, holder));
                CREATE TABLE IF NOT EXISTS endow_ep(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                    target INTEGER, holder INTEGER, kind INTEGER,
                    ts REAL, base_log REAL, log_price REAL, outcome REAL,
                    payload TEXT);
                CREATE TABLE IF NOT EXISTS endow_w(
                    ctx INTEGER, head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS endow_lock(
                    ctx INTEGER, target INTEGER, max_action_bid REAL,
                    sharing_floor REAL, valuation_cap_log REAL,
                    PRIMARY KEY(ctx, target));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- state --------------------------------------------------------------------------------
    def _state_row(self, c, ctx, target, holder):
        return c.execute(
            "SELECT * FROM endow_state WHERE ctx=? AND target=? AND "
            "holder=?", (ctx, target, holder)).fetchone()

    def record_exposure(self, ctx, target, holder, dt=0.0, possession=None,
                        title_share=None, expected=None, contact=0.0,
                        control=0.0, knowledge=0.0, invest=0.0,
                        completion=0.0, selfassoc=0.0, safety=0.0,
                        shared=0.0, marking=0.0, ts=0.0):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            if row is None:
                c.execute(
                    "INSERT INTO endow_state(ctx,target,holder) "
                    "VALUES(?,?,?)", (ctx, target, holder))
                row = self._state_row(c, ctx, target, holder)
            poss = possession if possession is not None else row["possession"]
            title = title_share if title_share is not None \
                else row["title_share"]
            exp = expected if expected is not None else row["expected"]
            c.execute(
                "UPDATE endow_state SET title_share=?, possession=?, "
                "expected=?, poss_mass=poss_mass+?, "
                "contact_mass=contact_mass+?, control_mass=control_mass+?, "
                "know_mass=know_mass+?, invest_done_mass=invest_done_mass+?, "
                "invest_open_mass=invest_open_mass+?, "
                "selfassoc_mass=selfassoc_mass+?, "
                "safety_mass=safety_mass+?, shared_mass=shared_mass+?, "
                "marking_mass=marking_mass+?, n_events=n_events+1, "
                "last_ts=? WHERE ctx=? AND target=? AND holder=?",
                (title, poss, exp, dt * poss, dt * contact, control,
                 knowledge, invest * completion,
                 invest * (1.0 - completion), selfassoc, safety, shared,
                 marking, ts, ctx, target, holder))
            return {"ok": True, "felt": False}

    def divest(self, ctx, target, holder, possession=0.0, title_share=0.0,
               ts=0.0):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            if row is None:
                return {"ok": False}
            c.execute(
                "UPDATE endow_state SET past_mass=past_mass+poss_mass, "
                "poss_mass=0, possession=?, title_share=?, last_ts=? "
                "WHERE ctx=? AND target=? AND holder=?",
                (possession, title_share, ts, ctx, target, holder))
            return {"ok": True, "past_mass": row["past_mass"]
                    + row["poss_mass"], "felt": False}

    def transfer(self, ctx, target, from_holder, to_holder, ts=0.0):
        self.divest(ctx, target, from_holder, ts=ts)
        return self.record_exposure(ctx, target, to_holder, possession=1.0,
                                    title_share=1.0, ts=ts)

    # -- features --------------------------------------------------------------------------------
    def features(self, ctx, target, holder, context=None):
        context = context or {}
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            return self._features_conn(c, ctx, target, holder, context, row)

    def _features_conn(self, c, ctx, target, holder, context, row):
        def state(key):
            return row[key] if row is not None else 0.0
        identity = float(context.get("identity_relevance", 0.0))
        possession = float(context.get("possession", state("possession")))
        title = float(context.get("title", state("title_share")))
        expected = float(context.get("expected", state("expected")))
        experience = _sat(float(context.get("experience", 0.0)))
        feats = {
            "title": title, "possession": possession,
            "title_x_possession": title * possession,
            "expected": expected,
            "expected_x_possession": expected * possession,
            "poss_dur": math.log1p(state("poss_mass")),
            "past_dur": math.log1p(state("past_mass")),
            "contact_dur": math.log1p(state("contact_mass")),
            "control_sat": _sat(state("control_mass")),
            "know_sat": _sat(state("know_mass")),
            "invest_done_sat": _sat(state("invest_done_mass")),
            "invest_open_sat": _sat(state("invest_open_mass")),
            "selfassoc_sat": _sat(state("selfassoc_mass")),
            "safety_sat": _sat(state("safety_mass")),
            "shared_sat": _sat(state("shared_mass")),
            "identity_relevance": identity,
            "control_x_identity": _sat(state("control_mass")) * identity,
            "invest_done_x_identity": _sat(state("invest_done_mass"))
            * identity,
            "expected_x_identity": expected * identity,
            "tangibility": float(context.get("tangibility", 0.0)),
            "uniqueness": float(context.get("uniqueness", 0.0)),
            "publicness": float(context.get("publicness", 0.0)),
            "fungibility": float(context.get("fungibility", 0.0)),
            "exchange_intent": float(context.get("exchange_intent", 0.0)),
            "substitute_avail": float(context.get("substitute_avail", 0.0)),
            "substitute_price_gap": float(
                context.get("substitute_price_gap", 0.0)),
            "ref_price_gap": float(context.get("ref_price_gap", 0.0)),
            "query_asym": float(context.get("query_asym", 0.0)),
            "pos_attr_mass": float(context.get("pos_attr_mass", 0.0)),
            "neg_attr_mass": float(context.get("neg_attr_mass", 0.0)),
            "tradeoff_uncertainty": float(
                context.get("tradeoff_uncertainty", 0.0)),
            "stakes_log": float(context.get("stakes_log", 0.0)),
            "experience_sat": experience,
            "elicitation_training": float(
                context.get("elicitation_training", 0.0)),
            "incentive_compat": float(context.get("incentive_compat", 0.0)),
            "collective_share": float(context.get("collective_share", 0.0)),
            "holder_count_log": math.log1p(float(
                context.get("holder_count", 0.0))),
            "trust": float(context.get("trust", 0.0)),
            "intrusion": float(context.get("intrusion", 0.0)),
            "risk_lambda_dev": float(context.get("risk_lambda_dev", 0.0)),
        }
        feats["possession_x_exchange"] = possession * feats["exchange_intent"]
        feats["possession_x_substitute"] = possession \
            * feats["substitute_avail"]
        feats["possession_x_experience"] = possession * experience
        feats["intrusion_x_trust"] = feats["intrusion"] * feats["trust"]
        return feats

    # -- heads --------------------------------------------------------------------------------------
    def _weights(self, c, ctx, head):
        weights, n = {}, 0
        for scope in (0, ctx):
            for row in c.execute(
                    "SELECT feat, w, n FROM endow_w WHERE ctx=? AND head=?",
                    (scope, head)).fetchall():
                weights[row["feat"]] = weights.get(row["feat"], 0.0) \
                    + row["w"]
                n = max(n, row["n"])
        return weights, n

    def _predict_head(self, c, ctx, head, feats):
        weights, n = self._weights(c, ctx, head)
        return sum(weights.get(k, 0.0) * v for k, v in feats.items()), n

    def _train_head(self, c, ctx, head, feats, target, logistic=False):
        pred, n = self._predict_head(c, ctx, head, feats)
        if logistic:
            pred = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, pred))))
        lr = 4.0 / (10.0 + n)
        norm = 1.0 + sum(v * v for v in feats.values())
        err = float(target) - pred
        for scope in (0, ctx):
            rows = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat, w FROM endow_w WHERE ctx=? AND head=?",
                (scope, head)).fetchall()}
            for key, value in feats.items():
                if value == 0.0:
                    continue
                w = max(-5.0, min(5.0, rows.get(key, 0.0)
                                  + (lr / 2.0) * err * value / norm))
                c.execute(
                    "INSERT INTO endow_w VALUES(?,?,?,?,?) "
                    "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                    (scope, head, key, w, n + 1, w, n + 1))
        return pred

    def _owner_lock_row(self, c, ctx, target):
        return c.execute(
            "SELECT * FROM endow_lock WHERE ctx=? AND target=?",
            (ctx, target)).fetchone()

    def set_owner_lock(self, ctx, target, max_action_bid=None,
                       sharing_floor=None, valuation_cap_log=None):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO endow_lock VALUES(?,?,?,?,?) "
                "ON CONFLICT(ctx,target) DO UPDATE SET max_action_bid=?, "
                "sharing_floor=?, valuation_cap_log=?",
                (ctx, target, max_action_bid, sharing_floor,
                 valuation_cap_log, max_action_bid, sharing_floor,
                 valuation_cap_log))
        return {"ok": True}

    # -- valuation -------------------------------------------------------------------------------------
    def predict_valuation(self, ctx, target, holder, base_log,
                          context=None):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            out = {}
            for role, head in ROLE_HEAD.items():
                delta, n = self._predict_head(c, ctx, head, feats)
                out[head] = base_log + delta
                out[f"{head}_n"] = n
            lock = self._owner_lock_row(c, ctx, target)
            if lock is not None and lock["valuation_cap_log"] is not None:
                for head in ROLE_HEAD.values():
                    out[head] = min(out[head], lock["valuation_cap_log"])
            out["wta"] = math.exp(out["log_wta"])
            out["wtp"] = math.exp(out["log_wtp"])
            out["chooser"] = math.exp(out["log_choose"])
            out["gap_log"] = out["log_wta"] - out["log_wtp"]
            out["seller_premium"] = out["log_wta"] - out["log_choose"]
            out["buyer_discount"] = out["log_choose"] - out["log_wtp"]
            out["felt"] = False
            out["descriptive_only"] = True
            return out

    def record_valuation(self, ctx, target, holder, role_code, log_price,
                         base_log=0.0, context=None, owner_locked=False,
                         ts=0.0):
        head = ROLE_HEAD[role_code]
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            c.execute(
                "INSERT INTO endow_ep(ctx,target,holder,kind,ts,base_log,"
                "log_price,payload) VALUES(?,?,?,?,?,?,?,?)",
                (ctx, target, holder, role_code, ts, base_log, log_price,
                 json.dumps(feats)))
            if owner_locked:
                return {"ok": True, "trained": False, "felt": False}
            self._train_head(c, ctx, head, feats, log_price - base_log)
            return {"ok": True, "trained": True, "felt": False}

    def gap_audit(self, ctx, target, holder, base_log, context=None):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            full = self.predict_valuation(ctx, target, holder, base_log,
                                          context)
            contributions = {}
            for group, keys in GROUPS.items():
                ablated = dict(feats)
                for key in keys:
                    ablated[key] = 0.0
                wta_delta, _ = self._predict_head(c, ctx, "log_wta", ablated)
                wtp_delta, _ = self._predict_head(c, ctx, "log_wtp", ablated)
                contributions[group] = full["gap_log"] - (
                    wta_delta - wtp_delta)
            return {**full, "group_contributions": contributions,
                    "causal_claim": False}

    # -- trade --------------------------------------------------------------------------------------------
    def predict_trade(self, ctx, holder, current_target, alt_target,
                      value_diff_log=0.0, context=None, alt_context=None):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, current_target, holder)
            feats = self._features_conn(c, ctx, current_target, holder,
                                        context or {}, row)
            alt_row = self._state_row(c, ctx, alt_target, holder)
            alt_feats = self._features_conn(c, ctx, alt_target, holder,
                                            alt_context or {}, alt_row)
            z = dict(feats)
            for key in feats:
                z[f"diff_{key}"] = alt_feats.get(key, 0.0) - feats[key]
            raw, n = self._predict_head(c, ctx, "trade", z)
            p = 1.0 / (1.0 + math.exp(
                -max(-30.0, min(30.0, value_diff_log + raw))))
            return {"p_trade": p, "evidence_n": n, "felt": False}

    def record_trade(self, ctx, holder, current_target, alt_target,
                     traded, value_diff_log=0.0, context=None,
                     alt_context=None, owner_locked=False, ts=0.0):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, current_target, holder)
            feats = self._features_conn(c, ctx, current_target, holder,
                                        context or {}, row)
            alt_row = self._state_row(c, ctx, alt_target, holder)
            alt_feats = self._features_conn(c, ctx, alt_target, holder,
                                            alt_context or {}, alt_row)
            z = dict(feats)
            for key in feats:
                z[f"diff_{key}"] = alt_feats.get(key, 0.0) - feats[key]
            c.execute(
                "INSERT INTO endow_ep(ctx,target,holder,kind,ts,outcome,"
                "payload) VALUES(?,?,?,?,?,?,?)",
                (ctx, current_target, holder, 10, ts, float(traded),
                 json.dumps(z)))
            if owner_locked:
                return {"ok": True, "trained": False, "felt": False}
            # train on residual beyond value difference
            raw, n = self._predict_head(c, ctx, "trade", z)
            p = 1.0 / (1.0 + math.exp(
                -max(-30.0, min(30.0, value_diff_log + raw))))
            lr = 4.0 / (10.0 + n)
            norm = 1.0 + sum(v * v for v in z.values())
            err = float(traded) - p
            for scope in (0, ctx):
                rows = {r["feat"]: r["w"] for r in c.execute(
                    "SELECT feat, w FROM endow_w WHERE ctx=? AND head=?",
                    (scope, "trade")).fetchall()}
                for key, value in z.items():
                    if value == 0.0:
                        continue
                    w = max(-5.0, min(5.0, rows.get(key, 0.0)
                                      + (lr / 2.0) * err * value / norm))
                    c.execute(
                        "INSERT INTO endow_w VALUES(?,?,?,?,?) "
                        "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                        (scope, "trade", key, w, n + 1, w, n + 1))
            return {"ok": True, "trained": True, "felt": False}

    def exchange_asymmetry(self, ctx, holder, target_a, target_b,
                           context=None):
        ab = self.predict_trade(ctx, holder, target_a, target_b,
                                context=context)
        ba = self.predict_trade(ctx, holder, target_b, target_a,
                                context=context)
        keep_a = 1.0 - ab["p_trade"]
        keep_b = 1.0 - ba["p_trade"]
        return {"keep_a": keep_a, "keep_b": keep_b,
                "asymmetry": keep_a + keep_b - 1.0, "felt": False}

    # -- ownership and territorial ---------------------------------------------------------------------------
    def predict_ownership(self, ctx, target, holder, context=None):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            value, n = self._predict_head(c, ctx, "ownership_rep", feats)
            return {"ownership_rep": value, "evidence_n": n, "felt": False}

    def record_ownership(self, ctx, target, holder, report, context=None,
                         owner_locked=False, ts=0.0):
        with self._lock, self._db() as c:
            if owner_locked:
                return {"ok": True, "trained": False}
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            self._train_head(c, ctx, "ownership_rep", feats, report)
            return {"ok": True, "trained": True, "felt": False}

    def predict_territorial(self, ctx, target, holder, context=None):
        with self._lock, self._db() as c:
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            out = {}
            for head in ("mark", "defend", "expand", "share"):
                out[head], _ = self._predict_head(c, ctx, head, feats)
            lock = self._owner_lock_row(c, ctx, target)
            out["action_bid"] = out["defend"]
            out["share_out"] = out["share"]
            if lock is not None:
                if lock["max_action_bid"] is not None:
                    out["action_bid"] = min(out["defend"],
                                            lock["max_action_bid"])
                if lock["sharing_floor"] is not None:
                    out["share_out"] = max(out["share"],
                                           lock["sharing_floor"])
            out["felt"] = False
            return out

    def record_territorial(self, ctx, target, holder, outcomes,
                           context=None, owner_locked=False, ts=0.0):
        with self._lock, self._db() as c:
            if owner_locked:
                return {"ok": True, "trained": False}
            row = self._state_row(c, ctx, target, holder)
            feats = self._features_conn(c, ctx, target, holder,
                                        context or {}, row)
            for head, value in outcomes.items():
                if head in ("mark", "defend", "expand", "share"):
                    self._train_head(c, ctx, head, feats, value)
            return {"ok": True, "trained": True, "felt": False}

    def stats(self):
        with self._lock, self._db() as c:
            norms = {}
            for head in REGRESSION_HEADS + ("trade",):
                weights, n = self._weights(c, 0, head)
                norms[head] = {"norm": math.sqrt(
                    sum(w * w for w in weights.values())), "n": n}
            return {"targets": c.execute(
                        "SELECT COUNT(*) n FROM endow_state").fetchone()["n"],
                    "episodes": c.execute(
                        "SELECT COUNT(*) n FROM endow_ep").fetchone()["n"],
                    "locks": c.execute(
                        "SELECT COUNT(*) n FROM endow_lock").fetchone()["n"],
                    "weight_norms": norms, "felt": False,
                    "descriptive_only": True, "manipulation_api": False,
                    "owner_gate": True}
