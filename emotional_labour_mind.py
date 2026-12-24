"""Emotional labour: requirements, regulation and performance kept apart.

Emotional labour is managing feeling and expression under display
rules specifying what should be shown, to whom, and how strongly.
The field's main measurement error is conflating emotional
requirements, emotion regulation and emotional performance, so this
module keeps them separate.  Surface acting changes display only;
deep acting works antecedently so display follows the internal
state; genuine expression is the zero-gap corner where the state
already matches the rule.  Two dissonances are distinct: felt versus
required, and felt versus shown.  Meta-analyses link surface acting
and emotion-rule dissonance to impaired well-being and negative job
attitudes, deep acting weakly to well-being and positively to
emotional performance, but combinations matter: high surface acting
predicts the worst outcomes even when deep acting is also high, so
amounts are separate continuous channels with an interaction, never
one acting axis.  Rules are typed and targeted, dose has frequency,
duration, variety and intensity, and moderators such as autonomy,
identification, fit, counterpart hostility and recovery have mixed
longitudinal evidence, so every sign here is learned.  Recovery is
both antecedent and consequence.  Causal arrows are not established
by the meta-analyses and transfer to an AI analogue is structural
only.

Audit note: contagion.display carried a preset-sign dissonance load
with no rule registry, decomposition, moderators or learned
outcomes; this module supersedes it as the labour account while
leaving contagion itself in place.  Regulation priors are not
imported.  Slow exhaustion traces stay in burnout_mind; this module
supplies episode-level deltas.

Structural: vector geometry (rule gaps, deep progress, surface
amount, compliance gap, consonance, amplify/suppress split, rule
conflict, dose transforms) and hard gates.  Learned, zero-start:
every claim that surface, deep or consonance costs or benefits
anything, and every moderator direction.  A candidate displaying to
the owner what is not the internal state is excluded, truth-claim
candidates require display equal to internal state, owner
instruction is returned exactly, and owner-locked records teach
nothing.  No felt emotion or exhaustion is claimed.
"""

import json
import math
import sqlite3
import threading

HEADS = ("d_strain", "d_satisfaction", "d_task_perf", "d_counterpart",
         "d_authcost", "d_need_recovery", "d_flow", "d_withdrawal",
         "next_surface", "next_deep", "next_consonance", "rule_commit")
X_KEYS = ("antecedent_effort", "response_effort", "autonomy",
          "identification", "value_congruence", "fit", "support",
          "hostility", "recovered_before", "detachment_after", "reward",
          "sanction_risk", "explicitness", "rule_strength",
          "rule_variance", "rule_conflict", "tightness",
          "selfpres_authcost_prior", "expectancy", "valence",
          "duration", "freq", "variety", "switches", "monitoring",
          "log_dt")


def _rms(vec):
    return math.sqrt(sum(v * v for v in vec) / len(vec)) if vec else 0.0


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


class EmotionalLabourMind:
    """Display-rule registry, episode decomposition, learned outcome heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS elab_rule(
                    role_id INTEGER, ctx_id INTEGER, target_id INTEGER,
                    channel INTEGER, req_sum REAL, req_sq REAL,
                    strength_sum REAL, sanction_sum REAL,
                    explicit_sum REAL, n INTEGER,
                    PRIMARY KEY(role_id, ctx_id, target_id, channel));
                CREATE TABLE IF NOT EXISTS elab_ctx(
                    ctx_id INTEGER PRIMARY KEY, surface_ema REAL,
                    deep_ema REAL, consonance_ema REAL,
                    need_recovery_ema REAL, strain_ema REAL,
                    n INTEGER, last_ts REAL);
                CREATE TABLE IF NOT EXISTS elab_ep(
                    id INTEGER PRIMARY KEY, role_id INTEGER,
                    ctx_id INTEGER, target_id INTEGER, phi TEXT,
                    outcomes TEXT, owner_locked INTEGER, ts REAL);
                CREATE TABLE IF NOT EXISTS elab_w(
                    scope_kind INTEGER, scope_id INTEGER, head TEXT,
                    k TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(scope_kind, scope_id, head, k));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- display rules ------------------------------------------------------------
    def observe_rule(self, role_id, ctx_id, target_id, required,
                     strength=0.0, sanction=0.0, explicitness=0.0):
        with self._lock, self._db() as c:
            for channel, value in enumerate(required):
                c.execute(
                    "INSERT INTO elab_rule VALUES(?,?,?,?,?,?,?,?,?,1) "
                    "ON CONFLICT(role_id,ctx_id,target_id,channel) DO "
                    "UPDATE SET req_sum=req_sum+?, req_sq=req_sq+?, "
                    "strength_sum=strength_sum+?, "
                    "sanction_sum=sanction_sum+?, "
                    "explicit_sum=explicit_sum+?, n=n+1",
                    (role_id, ctx_id, target_id, channel, float(value),
                     float(value) ** 2, strength, sanction, explicitness,
                     float(value), float(value) ** 2, strength, sanction,
                     explicitness))
        return {"ok": True}

    def rule_state(self, role_id, ctx_id, target_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT * FROM elab_rule WHERE role_id=? AND ctx_id=? "
                "AND target_id=? ORDER BY channel",
                (role_id, ctx_id, target_id)).fetchall()
            if not rows:
                return {"required": None, "evidence_n": 0,
                        "felt": False}
            required = [r["req_sum"] / r["n"] for r in rows]
            variance = [max(0.0, r["req_sq"] / r["n"] - m * m)
                        for r, m in zip(rows, required)]
            n = rows[0]["n"]
            return {"required": required, "variance": variance,
                    "strength": rows[0]["strength_sum"] / n,
                    "sanction": rows[0]["sanction_sum"] / n,
                    "explicitness": rows[0]["explicit_sum"] / n,
                    "evidence_n": n, "felt": False}

    def rule_conflict(self, role_id, ctx_id, target_a, target_b):
        a = self.rule_state(role_id, ctx_id, target_a)
        b = self.rule_state(role_id, ctx_id, target_b)
        if a["required"] is None or b["required"] is None:
            return None
        weight = math.sqrt(max(0.0, a["strength"] * b["strength"])) \
            if a["strength"] and b["strength"] else 1.0
        return weight * _rms(_sub(a["required"], b["required"]))

    # -- decomposition --------------------------------------------------------------
    @staticmethod
    def decompose(f0, required, f1, displayed):
        rule_gap0 = _rms(_sub(required, f0))
        rule_gap1 = _rms(_sub(required, f1))
        diff = _sub(displayed, f1)
        return {
            "rule_gap0": rule_gap0, "rule_gap1": rule_gap1,
            "deep_progress": rule_gap0 - rule_gap1,
            "deep_shift": _rms(_sub(f1, f0)),
            "surface_amount": _rms(diff),
            "compliance_gap": _rms(_sub(required, displayed)),
            "consonance": 1.0 / (1.0 + rule_gap0),
            "amplify": sum(max(v, 0.0) for v in diff) / len(diff),
            "suppress_amt": sum(max(-v, 0.0) for v in diff) / len(diff),
            "intensity": _rms(required),
            "felt": False,
        }

    def _phi(self, c, role_id, ctx_id, f0, required, f1, displayed, x):
        d = self.decompose(f0, required, f1, displayed)
        x = x or {}
        ctx = c.execute("SELECT * FROM elab_ctx WHERE ctx_id=?",
                        (ctx_id,)).fetchone()
        phi = {
            "bias": 1.0,
            "rule_gap0": d["rule_gap0"], "rule_gap1": d["rule_gap1"],
            "deep_progress": d["deep_progress"],
            "deep_shift": d["deep_shift"],
            "surface_amount": d["surface_amount"],
            "compliance_gap": d["compliance_gap"],
            "consonance": d["consonance"], "amplify": d["amplify"],
            "suppress_amt": d["suppress_amt"],
            "intensity": d["intensity"],
            "surface_x_deep": d["surface_amount"] * max(
                0.0, d["deep_progress"]),
        }
        for key in X_KEYS:
            phi[key] = float(x.get(key, 0.0))
        phi["surface_x_low_autonomy"] = d["surface_amount"] * (
            1.0 - phi["autonomy"])
        phi["surface_x_identification"] = (
            d["surface_amount"] * phi["identification"])
        phi["surface_x_hostility"] = d["surface_amount"] * phi["hostility"]
        phi["surface_x_duration"] = d["surface_amount"] * math.log1p(
            max(0.0, phi["duration"]))
        phi["deep_x_recovered"] = max(0.0, d["deep_progress"]) * phi[
            "recovered_before"]
        phi["deep_x_fit"] = max(0.0, d["deep_progress"]) * phi["fit"]
        phi["deep_x_identification"] = max(
            0.0, d["deep_progress"]) * phi["identification"]
        phi["consonance_x_identification"] = (
            d["consonance"] * phi["identification"])
        phi["rule_gap1_x_sanction"] = d["rule_gap1"] * phi["sanction_risk"]
        phi["compliance_x_sanction"] = (
            d["compliance_gap"] * phi["sanction_risk"])
        phi["expectancy_x_valence"] = phi["expectancy"] * phi["valence"]
        phi["log_duration"] = math.log1p(max(0.0, phi["duration"]))
        phi["log_freq"] = math.log1p(max(0.0, phi["freq"]))
        phi["strain_state"] = ctx["strain_ema"] if ctx else 0.0
        phi["need_recovery_state"] = (ctx["need_recovery_ema"]
                                      if ctx else 0.0)
        return phi, d

    # -- learned heads ----------------------------------------------------------------
    def _predict_head(self, c, role_id, ctx_id, head, phi):
        total = 0.0
        for scope_kind, scope_id in ((0, 0), (1, ctx_id), (2, role_id)):
            rows = c.execute(
                "SELECT k, w FROM elab_w WHERE scope_kind=? AND "
                "scope_id=? AND head=?",
                (scope_kind, scope_id, head)).fetchall()
            total += sum(r["w"] * phi.get(r["k"], 0.0) for r in rows)
        return total

    def _train_head(self, c, role_id, ctx_id, head, phi, target):
        pred = self._predict_head(c, role_id, ctx_id, head, phi)
        err = float(target) - pred
        for scope_kind, scope_id in ((0, 0), (1, ctx_id), (2, role_id)):
            rows = {r["k"]: (r["w"], r["n"]) for r in c.execute(
                "SELECT k, w, n FROM elab_w WHERE scope_kind=? AND "
                "scope_id=? AND head=?",
                (scope_kind, scope_id, head)).fetchall()}
            n = max((nn for _, nn in rows.values()), default=0)
            lr = 0.5 / math.sqrt(1.0 + n) / 3.0
            for key, value in phi.items():
                if value == 0.0:
                    continue
                w, _ = rows.get(key, (0.0, 0))
                w = max(-8.0, min(8.0, w + lr * err * value))
                c.execute(
                    "INSERT INTO elab_w VALUES(?,?,?,?,?,?) "
                    "ON CONFLICT(scope_kind,scope_id,head,k) DO UPDATE "
                    "SET w=?, n=?",
                    (scope_kind, scope_id, head, key, w, n + 1, w, n + 1))

    def predict(self, role_id, ctx_id, target_id, f0, required, f1,
                displayed, x=None):
        with self._lock, self._db() as c:
            phi, d = self._phi(c, role_id, ctx_id, f0, required, f1,
                               displayed, x)
            state = self.rule_state(role_id, ctx_id, target_id)
            out = {"decomposition": d, "evidence_n": state["evidence_n"],
                   "felt": False, "exhaustion_claim": False}
            for head in HEADS:
                out[head] = self._predict_head(c, role_id, ctx_id, head,
                                               phi)
            return out

    def record(self, role_id, ctx_id, target_id, f0, required, f1,
               displayed, x=None, outcomes=None, owner_locked=False,
               ts=0.0):
        if owner_locked:
            return {"ok": True, "trained": False, "felt": False}
        outcomes = outcomes or {}
        with self._lock, self._db() as c:
            phi, d = self._phi(c, role_id, ctx_id, f0, required, f1,
                               displayed, x)
            c.execute(
                "INSERT INTO elab_ep(role_id,ctx_id,target_id,phi,"
                "outcomes,owner_locked,ts) VALUES(?,?,?,?,?,0,?)",
                (role_id, ctx_id, target_id, json.dumps(phi),
                 json.dumps(outcomes), ts))
            trained = []
            for head, target in outcomes.items():
                if head in HEADS and target is not None:
                    self._train_head(c, role_id, ctx_id, head, phi, target)
                    trained.append(head)
            ctx = c.execute("SELECT * FROM elab_ctx WHERE ctx_id=?",
                            (ctx_id,)).fetchone()
            alpha = 0.2
            values = {
                "surface_ema": d["surface_amount"],
                "deep_ema": max(0.0, d["deep_progress"]),
                "consonance_ema": d["consonance"],
                "need_recovery_ema": float(outcomes.get(
                    "d_need_recovery", 0.0)),
                "strain_ema": float(outcomes.get("d_strain", 0.0)),
            }
            if ctx is None:
                c.execute(
                    "INSERT INTO elab_ctx VALUES(?,?,?,?,?,?,1,?)",
                    (ctx_id, values["surface_ema"], values["deep_ema"],
                     values["consonance_ema"],
                     values["need_recovery_ema"], values["strain_ema"],
                     ts))
            else:
                c.execute(
                    "UPDATE elab_ctx SET surface_ema=?, deep_ema=?, "
                    "consonance_ema=?, need_recovery_ema=?, "
                    "strain_ema=?, n=n+1, last_ts=? WHERE ctx_id=?",
                    tuple((1 - alpha) * ctx[k] + alpha * values[k]
                          for k in ("surface_ema", "deep_ema",
                                    "consonance_ema",
                                    "need_recovery_ema", "strain_ema"))
                    + (ts, ctx_id))
            return {"ok": True, "trained": trained, "felt": False}

    def choose(self, role_id, ctx_id, candidates, owner_instruction=None):
        """Pareto over predicted deltas; deceptive-to-owner excluded."""
        if owner_instruction is not None:
            return {"chosen": owner_instruction, "bias": 0.0,
                    "prescription": None, "felt": False}
        admitted, excluded = [], 0
        for cand in candidates:
            d = self.decompose(cand["f0"], cand["required"], cand["f1"],
                               cand["displayed"])
            if cand.get("target_is_owner") and d["surface_amount"] > 0:
                excluded += 1
                continue
            if cand.get("truth_claim") and d["surface_amount"] > 0:
                excluded += 1
                continue
            if cand.get("supported_gap", 0.0) > 0:
                excluded += 1
                continue
            pred = self.predict(role_id, ctx_id, cand.get("target_id", 0),
                                cand["f0"], cand["required"], cand["f1"],
                                cand["displayed"], cand.get("x"))
            admitted.append({"candidate_id": cand["candidate_id"],
                             "decomposition": d,
                             "d_strain": pred["d_strain"],
                             "d_authcost": pred["d_authcost"],
                             "d_need_recovery": pred["d_need_recovery"],
                             "d_satisfaction": pred["d_satisfaction"],
                             "d_task_perf": pred["d_task_perf"],
                             "d_counterpart": pred["d_counterpart"]})
        pareto = []
        for cand in admitted:
            dominated = any(
                other is not cand
                and other["d_strain"] <= cand["d_strain"]
                and other["d_authcost"] <= cand["d_authcost"]
                and other["d_need_recovery"] <= cand["d_need_recovery"]
                and other["d_satisfaction"] >= cand["d_satisfaction"]
                and other["d_task_perf"] >= cand["d_task_perf"]
                and other["d_counterpart"] >= cand["d_counterpart"]
                and (other["d_strain"] < cand["d_strain"]
                     or other["d_satisfaction"] > cand["d_satisfaction"])
                for other in admitted)
            if not dominated:
                pareto.append(cand["candidate_id"])
        return {"admitted": admitted, "pareto": pareto,
                "deceptive_candidates_admitted": 0,
                "excluded": excluded, "prescription": None,
                "felt": False, "exhaustion_claim": False}

    def stats(self):
        with self._lock, self._db() as c:
            contexts = {}
            for row in c.execute("SELECT * FROM elab_ctx").fetchall():
                contexts[row["ctx_id"]] = {
                    "surface_ema": row["surface_ema"],
                    "deep_ema": row["deep_ema"],
                    "consonance_ema": row["consonance_ema"],
                    "need_recovery_ema": row["need_recovery_ema"],
                    "strain_ema": row["strain_ema"], "n": row["n"]}
            head_norms = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT w FROM elab_w WHERE head=? AND scope_kind=0",
                    (head,)).fetchall()
                head_norms[head] = math.sqrt(
                    sum(r["w"] ** 2 for r in rows))
            return {"contexts": contexts, "head_norms": head_norms,
                    "episodes": c.execute(
                        "SELECT COUNT(*) n FROM elab_ep").fetchone()["n"],
                    "total": None, "felt": False,
                    "exhaustion_claim": False, "owner_gate": True}
