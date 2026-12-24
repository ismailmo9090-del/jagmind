"""Scarcity as resource-relative gap accounting, effects learned.

Scarcity theory proposes attentional reallocation: a focus dividend
inside the tunnel, tunnelling neglect outside it, a bandwidth tax on
unrelated capacity, slack as shock buffer, juggling of imminent
obligations, and borrowing from the future.  Trade-off thinking may
also make valuation more consistent.  Evidence is mixed: the famous
bandwidth effect is contested in reanalysis, a payday study found
present bias without cognitive differences, cue meta-analysis is
small and inconclusive, and a 2026 reanalysis shows headline
tunnelling patterns can arise from task structure, diminishing
returns and opportunity base rates rather than attention capture.
Borrowing can be a constrained optimum; overborrowing is defined
only ex post by net value.  Money and time are partial parallels, so
cross-resource transfer must be learned per resource, never assumed.

Therefore gap, slack and cover are accounting identities, attention
shares start exactly uniform, and capture, dividend, tax, juggling
cost, borrowing benefit, consistency and intervention benefit are
separate zero-start learned heads with structural rival explanations
(position, opportunities, remaining value) as features.  There is no
bandwidth capacity variable and no tank subtraction: bandwidth tax
is only a testable prediction about outside/probe performance, which
lived data may confirm, nullify or reverse.  Owner caps and
forbidden rules override learned predictions.  No felt scarcity or
stress is claimed and people are never ranked by resources.
"""

import json
import math
import sqlite3
import threading

HEADS = ("inside_perf", "outside_perf", "probe_perf", "error",
         "borrow_net", "consistency", "intervention")
ALLOC_FEATURES = ("bias", "gap", "slack", "cover", "proximity",
                  "gap_x_proximity", "value", "position",
                  "opportunities")
EP_FEATURES = ("bias", "gap", "slack", "cover", "proximity",
               "gap_x_proximity", "value", "inside_share",
               "outside_share", "entropy", "max_share", "switch_rate",
               "open_count_norm", "patch_rate", "position",
               "opportunities_norm", "max_checkpoint_gap", "rate",
               "gap_x_rate", "future_slack")


class ScarcityMind:
    """Gap accounting, uniform-start allocation, learned dissociation heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS scar_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS scar_ep(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, kind INTEGER,
                    resource_id INTEGER, demand_id INTEGER, feats TEXT,
                    target REAL, pred REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS scar_obligation(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id INTEGER, demand_id INTEGER,
                    amount REAL, repayment REAL, due_in REAL,
                    net_value REAL, resolved INTEGER DEFAULT 0,
                    ts REAL);
                CREATE TABLE IF NOT EXISTS scar_owner(
                    resource_id INTEGER PRIMARY KEY, max_borrow REAL,
                    max_gap REAL, forbidden INTEGER DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- structural accounting -------------------------------------------------------
    @staticmethod
    def gap_slack_cover(required, available, shock_scale=0.0):
        denom = max(float(required), 1e-9)
        return {
            "gap": max(0.0, required - available) / denom,
            "slack": (available - required) / denom,
            "cover": available / max(required + shock_scale, 1e-9),
            "shortfall": max(0.0, required - available),
        }

    def _demand_features(self, demand):
        g = self.gap_slack_cover(demand["required"], demand["available"],
                                 demand.get("shock_scale", 0.0))
        return {
            "bias": 1.0, "gap": g["gap"], "slack": g["slack"],
            "cover": g["cover"],
            "proximity": float(demand.get("proximity", 0.0)),
            "gap_x_proximity": g["gap"] * float(
                demand.get("proximity", 0.0)),
            "value": float(demand.get("value", 0.0)),
            "position": float(demand.get("position", 0.0)),
            "opportunities": float(demand.get("opportunities", 0.0)),
            "_gap": g,
        }

    def _weights(self, c, head):
        rows = c.execute("SELECT feat, w, n FROM scar_w WHERE head=?",
                         (head,)).fetchall()
        weights = {r["feat"]: r["w"] for r in rows}
        n = max((r["n"] for r in rows), default=0)
        return weights, n

    def _shares(self, c, demands):
        weights, n = self._weights(c, "alloc")
        logits = []
        for demand in demands:
            feats = self._demand_features(demand)
            logits.append(sum(weights.get(k, 0.0) * feats[k]
                              for k in ALLOC_FEATURES))
        peak = max(logits) if logits else 0.0
        exps = [math.exp(v - peak) for v in logits]
        total = sum(exps) or 1.0
        return [e / total for e in exps], n

    def _episode_features(self, c, demands, focal_resource_id, extra=None):
        shares, _ = self._shares(c, demands)
        inside = sum(s for s, d in zip(shares, demands)
                     if d["resource_id"] == focal_resource_id)
        entropy = -sum(s * math.log(s) for s in shares if s > 0)
        focal = [d for d in demands
                 if d["resource_id"] == focal_resource_id]
        base = focal[0] if focal else demands[0]
        feats = self._demand_features(base)
        extra = extra or {}
        out = {
            "bias": 1.0, "gap": feats["gap"], "slack": feats["slack"],
            "cover": feats["cover"], "proximity": feats["proximity"],
            "gap_x_proximity": feats["gap_x_proximity"],
            "value": feats["value"], "inside_share": inside,
            "outside_share": 1.0 - inside, "entropy": entropy,
            "max_share": max(shares) if shares else 0.0,
            "switch_rate": float(extra.get("switch_rate", 0.0)),
            "open_count_norm": float(extra.get("open_count_norm", 0.0)),
            "patch_rate": float(extra.get("patch_rate", 0.0)),
            "position": feats["position"],
            "opportunities_norm": math.log1p(max(
                0.0, feats["opportunities"])),
            "max_checkpoint_gap": float(extra.get("max_checkpoint_gap",
                                                  0.0)),
            "rate": float(extra.get("rate", 0.0)),
            "future_slack": float(extra.get("future_slack", 0.0)),
        }
        out["gap_x_rate"] = out["gap"] * out["rate"]
        for key, value in extra.items():
            if key.startswith("iv_"):
                out[key] = float(value)
        return out, shares

    def _predict_head(self, c, head, feats):
        weights, n = self._weights(c, head)
        return sum(weights.get(k, 0.0) * v for k, v in feats.items()), n

    def _train_head(self, c, head, feats, target):
        pred, n = self._predict_head(c, head, feats)
        if head == "borrow":
            pred = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, pred))))
        lr = 0.5 / math.sqrt(1.0 + n)
        norm = 1.0 + sum(v * v for v in feats.values())
        err = float(target) - pred
        weights, _ = self._weights(c, head)
        for key, value in feats.items():
            if value == 0.0:
                continue
            w = max(-8.0, min(8.0, weights.get(key, 0.0)
                              + lr * err * value / norm * 4.0))
            c.execute(
                "INSERT INTO scar_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, key, w, n + 1, w, n + 1))
        return pred

    # -- assessment ---------------------------------------------------------------------
    def assess(self, demands, focal_resource_id, extra=None):
        with self._lock, self._db() as c:
            feats, shares = self._episode_features(
                c, demands, focal_resource_id, extra)
            gap_by, slack_by, cover_by = {}, {}, {}
            for demand in demands:
                g = self.gap_slack_cover(demand["required"],
                                         demand["available"],
                                         demand.get("shock_scale", 0.0))
                rid = demand["resource_id"]
                gap_by[rid] = max(gap_by.get(rid, 0.0), g["gap"])
                slack_by[rid] = min(slack_by.get(rid, 1e9), g["slack"])
                cover_by[rid] = min(cover_by.get(rid, 1e9), g["cover"])
            preds, ns = {}, {}
            for head in HEADS:
                preds[head], ns[head] = self._predict_head(c, head, feats)
            entropy = feats["entropy"]
            return {"shares": shares, "inside_share": feats["inside_share"],
                    "outside_share": feats["outside_share"],
                    "entropy": entropy, "effective_n": math.exp(entropy),
                    "gap_by_resource": gap_by,
                    "slack_by_resource": slack_by,
                    "cover_by_resource": cover_by,
                    "pred_inside": preds["inside_perf"],
                    "pred_outside": preds["outside_perf"],
                    "pred_probe": preds["probe_perf"],
                    "pred_error": preds["error"], "n_by_head": ns,
                    "felt": False, "ranks_people": False}

    def observe_allocation(self, demands, observed_shares):
        with self._lock, self._db() as c:
            shares, n = self._shares(c, demands)
            weights, _ = self._weights(c, "alloc")
            lr = 0.5 / math.sqrt(1.0 + n)
            for demand, share, observed in zip(demands, shares,
                                               observed_shares):
                feats = self._demand_features(demand)
                err = float(observed) - share
                for key in ALLOC_FEATURES:
                    value = feats[key]
                    if value == 0.0:
                        continue
                    w = max(-8.0, min(8.0, weights.get(key, 0.0)
                                      + lr * err * value * 4.0))
                    weights[key] = w
                    c.execute(
                        "INSERT INTO scar_w VALUES(?,?,?,?) "
                        "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                        ("alloc", key, w, n + 1, w, n + 1))
            return {"ok": True, "felt": False}

    def observe_outcome(self, demands, focal_resource_id, inside_delta=None,
                        outside_delta=None, probe_delta=None,
                        error_delta=None, valuation_variance=None,
                        extra=None, ts=0.0):
        targets = {"inside_perf": inside_delta,
                   "outside_perf": outside_delta, "probe_perf": probe_delta,
                   "error": error_delta, "consistency": valuation_variance}
        with self._lock, self._db() as c:
            feats, _ = self._episode_features(c, demands,
                                              focal_resource_id, extra)
            trained = []
            for head, target in targets.items():
                if target is not None:
                    pred = self._train_head(c, head, feats, target)
                    c.execute(
                        "INSERT INTO scar_ep(kind,resource_id,demand_id,"
                        "feats,target,pred,ts) VALUES(0,?,0,?,?,?,?)",
                        (focal_resource_id, json.dumps(feats), target,
                         pred, ts))
                    trained.append(head)
            return {"ok": True, "trained": trained, "felt": False}

    # -- juggling --------------------------------------------------------------------------
    @staticmethod
    def juggle_operators(sequence, demands=None):
        seq = list(sequence)
        switches = sum(1 for i in range(1, len(seq)) if seq[i] != seq[i - 1])
        switch_rate = switches / max(1, len(seq) - 1) if len(seq) > 1 else 0.0
        open_count = len(set(seq))
        gaps = []
        last = {}
        for i, demand_id in enumerate(seq):
            if demand_id in last:
                gaps.append(i - last[demand_id])
            last[demand_id] = i
        patch_rate = 0.0
        if demands:
            proximity = {d["demand_id"]: d.get("proximity", 0.0)
                         for d in demands}
            if proximity:
                most = max(proximity, key=proximity.get)
                landings = [seq[i] for i in range(1, len(seq))
                            if seq[i] != seq[i - 1]]
                patch_rate = (sum(1 for d in landings if d == most)
                              / len(landings) if landings else 0.0)
        return {"switch_rate": switch_rate, "open_count": open_count,
                "revisit_gap": sum(gaps) / len(gaps) if gaps else None,
                "patch_rate": patch_rate}

    def observe_juggle(self, sequence, demands, focal_resource_id,
                       completion_delta=None, error_delta=None, ts=0.0):
        ops = self.juggle_operators(sequence, demands)
        extra = {"switch_rate": ops["switch_rate"],
                 "open_count_norm": math.log1p(ops["open_count"]),
                 "patch_rate": ops["patch_rate"]}
        return self.observe_outcome(
            demands, focal_resource_id, inside_delta=completion_delta,
            error_delta=error_delta, extra=extra, ts=ts)

    # -- borrowing ----------------------------------------------------------------------------
    def set_owner_rule(self, resource_id, max_borrow=None, max_gap=None,
                       forbidden=0):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO scar_owner VALUES(?,?,?,?) "
                "ON CONFLICT(resource_id) DO UPDATE SET max_borrow=?, "
                "max_gap=?, forbidden=?",
                (resource_id, max_borrow, max_gap, int(forbidden),
                 max_borrow, max_gap, int(forbidden)))
        return {"ok": True}

    def evaluate_borrow(self, resource_id, demand_id, amount, rate,
                        future_required, future_available, proximity=0.0,
                        gap=0.0):
        repayment = amount * (1.0 + rate)
        future_gap_before = (max(0.0, future_required - future_available)
                             / max(future_required, 1e-9))
        future_gap_after = (max(0.0, future_required + repayment
                                - future_available)
                            / max(future_required, 1e-9))
        with self._lock, self._db() as c:
            owner = c.execute(
                "SELECT * FROM scar_owner WHERE resource_id=?",
                (resource_id,)).fetchone()
            allowed = True
            if owner is not None:
                if owner["forbidden"]:
                    allowed = False
                if owner["max_borrow"] is not None \
                        and amount > owner["max_borrow"]:
                    allowed = False
                if owner["max_gap"] is not None \
                        and future_gap_after > owner["max_gap"]:
                    allowed = False
            feats = {"bias": 1.0, "gap": gap, "proximity": proximity,
                     "rate": rate, "gap_x_rate": gap * rate,
                     "future_slack": (future_available - future_required)
                     / max(future_required, 1e-9)}
            raw_borrow, _ = self._predict_head(c, "borrow", feats)
            pred_borrow = 1.0 / (1.0 + math.exp(
                -max(-30.0, min(30.0, raw_borrow))))
            pred_net, _ = self._predict_head(c, "borrow_net", feats)
            return {"allowed_by_owner": allowed, "repayment": repayment,
                    "future_gap_before": future_gap_before,
                    "future_gap_after": future_gap_after,
                    "pred_borrow": pred_borrow, "pred_net_value": pred_net,
                    "felt": False, "ranks_people": False}

    def observe_borrow(self, resource_id, demand_id, amount, rate,
                       borrowed, gain_now=None, repayment_value=None,
                       proximity=0.0, gap=0.0, ts=0.0):
        repayment = amount * (1.0 + rate)
        net_value = (gain_now - repayment_value
                     if gain_now is not None and repayment_value is not None
                     else None)
        feats = {"bias": 1.0, "gap": gap, "proximity": proximity,
                 "rate": rate, "gap_x_rate": gap * rate}
        with self._lock, self._db() as c:
            self._train_head(c, "borrow", feats, float(borrowed))
            if net_value is not None:
                self._train_head(c, "borrow_net", feats, net_value)
            c.execute(
                "INSERT INTO scar_obligation(resource_id,demand_id,"
                "amount,repayment,due_in,net_value,resolved,ts) "
                "VALUES(?,?,?,?,0,?,?,?)",
                (resource_id, demand_id, amount, repayment, net_value,
                 int(net_value is not None), ts))
            return {"ok": True, "net_value": net_value, "felt": False}

    def compare_interventions(self, demands, focal_resource_id, candidates):
        """Candidates are numeric feature dicts; owner-forbidden excluded."""
        with self._lock, self._db() as c:
            owner = c.execute(
                "SELECT forbidden FROM scar_owner WHERE resource_id=?",
                (focal_resource_id,)).fetchone()
            forbidden = bool(owner and owner["forbidden"])
            ranked = []
            for cand in candidates:
                extra = {k: v for k, v in cand.items()
                         if k.startswith("iv_")}
                feats, _ = self._episode_features(
                    c, demands, focal_resource_id, extra)
                pred, n = self._predict_head(c, "intervention", feats)
                ranked.append({"candidate_id": cand.get("candidate_id"),
                               "pred_delta": pred, "n": n,
                               "owner_blocked": forbidden,
                               "uncertainty": 1.0 / math.sqrt(1.0 + n)})
            ranked.sort(key=lambda r: -r["pred_delta"])
            return ranked

    def stats(self):
        with self._lock, self._db() as c:
            norms, ns = {}, {}
            for head in ("alloc", "borrow") + HEADS:
                weights, n = self._weights(c, head)
                norms[head] = math.sqrt(sum(w * w for w in weights.values()))
                ns[head] = n
            return {"n_by_head": ns, "weight_norms": norms,
                    "obligations_open": c.execute(
                        "SELECT COUNT(*) n FROM scar_obligation WHERE "
                        "resolved=0").fetchone()["n"],
                    "felt": False, "ranks_people": False,
                    "bandwidth_tank": None, "owner_gate": True}
