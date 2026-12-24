"""Wise reasoning as situated episode behaviour, never a trait score.

Wise reasoning about a concrete problem shows in facet behaviour:
intellectual humility, perspective diversity, recognition of
uncertainty and change, compromise/integration, and an outsider
vantage (Grossmann programme).  It is not general intelligence and
not indecision.  Situated episode measurement is reliable where
global self-report is bias-prone (Brienza et al. 2018), and most
variance is within-person across situations, so the unit of storage
is the episode and any trait summary is a density distribution with
variance decomposition, never a scalar.  The mind never rates its
own humility: unknowns enumerated, disconfirming information
sought, revision after counter-evidence, viewpoints actually
obtained are measured behaviour.

Solomon's paradox — wiser about others' problems than one's own —
is measured in paired structurally matched self/other episodes,
sign whatever the data says, knowledge coverage separated.
Self-distancing operators are separable doses (pronoun/name,
observer-visual, temporal, spatial, hypothetical/advice,
objective/professional); effects in the literature are small and
heterogeneous, so a fresh mind predicts no benefit and each
operator x outcome sign is learned.  Reconstrual versus recounting
is recorded as a mediator.  Perspective diversity is not accuracy:
imagined viewpoints contribute to diversity but zero to coverage or
getting, and later actual stances score obtained versus imagined
accuracy separately (Eyal, Steffel & Epley 2018).  No culture, age
or class labels or priors; ecological features (interdependence,
resource slack, power asymmetry) enter as learned interactions.
Forecasting benefit is unproven, so Brier score is a resolution
target the ledger can falsify, never an assumed benefit.

Structural: facet ratios, diversity/coverage/effective-n, future
entropy, candidate gain arithmetic and Pareto dominance, Brier,
asymmetry deltas, variance decomposition, owner harm floor and
locked value overriding every head.  Applying an operator never
alters the recorded pre-episode stance, harm or acknowledged
unknowns.  Learned: every outcome head, zero-start.  No composite
wisdom score is ever computed and no felt wisdom is claimed.
"""

import json
import math
import sqlite3
import threading
import time

HEADS = ("reactivity", "rumination", "reconstrual_ratio",
         "polarization", "cooperation", "resolution", "durability",
         "forecast_error")
FACETS = ("unknown_ack", "seek_rate", "counter_rate", "revision",
          "diversity", "getting_ratio", "coverage", "effective_n",
          "future_entropy", "top_mass", "horizon_spread")
FEATURES = (["d0", "d1", "d2", "d3", "d4", "d5", "self_involvement",
             "stakes", "arousal", "load", "interdependence",
             "resource_slack", "power_asym", "diversity",
             "getting_ratio", "coverage", "future_entropy", "seek_rate",
             "counter_rate", "abstract_feat", "concrete_feat",
             "abstract_x_concrete"]
            + [f"d{i}_x_self" for i in range(6)]
            + [f"d{i}_x_arousal" for i in range(6)]
            + ["practice_dose_cum", "practice_lag", "same_domain",
               "const"])


class WiseReasoningMind:
    """Situated facet-behaviour ledger, distancing doses, learned heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS wsr_episode(
                    id INTEGER PRIMARY KEY, ts REAL, domain_id INTEGER,
                    context_id INTEGER, self_involvement REAL,
                    stakes REAL, reversibility REAL, arousal REAL,
                    load REAL, interdependence REAL,
                    resource_slack REAL, power_asym REAL,
                    own_stance REAL, confidence REAL, conf_width REAL,
                    knowns_n REAL, unknowns_n REAL,
                    unknowns_sought REAL, counter_sought REAL,
                    counter_strength REAL, stance_after REAL,
                    affected_weight REAL, abstract_feat REAL,
                    concrete_feat REAL,
                    d0 REAL, d1 REAL, d2 REAL, d3 REAL, d4 REAL,
                    d5 REAL, practice INTEGER DEFAULT 0,
                    facets TEXT, resolved INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS wsr_viewpoint(
                    episode_id INTEGER, party_id INTEGER, stance REAL,
                    obtained REAL, independence REAL, evidence REAL,
                    weight REAL, actual_stance REAL,
                    PRIMARY KEY(episode_id, party_id));
                CREATE TABLE IF NOT EXISTS wsr_future(
                    episode_id INTEGER, future_id INTEGER, prob REAL,
                    valence REAL, horizon REAL,
                    PRIMARY KEY(episode_id, future_id));
                CREATE TABLE IF NOT EXISTS wsr_candidate(
                    episode_id INTEGER, candidate_id INTEGER, harm REAL,
                    PRIMARY KEY(episode_id, candidate_id));
                CREATE TABLE IF NOT EXISTS wsr_gain(
                    episode_id INTEGER, candidate_id INTEGER,
                    party_id INTEGER, gain REAL,
                    PRIMARY KEY(episode_id, candidate_id, party_id));
                CREATE TABLE IF NOT EXISTS wsr_pair(
                    pair_id INTEGER PRIMARY KEY, self_ep INTEGER,
                    other_ep INTEGER);
                CREATE TABLE IF NOT EXISTS wsr_outcome(
                    episode_id INTEGER PRIMARY KEY,
                    reactivity_delta REAL, rumination REAL,
                    reconstrual REAL, recounting REAL,
                    polarization_delta REAL, cooperation REAL,
                    resolution REAL, durability REAL,
                    forecast_prob REAL, forecast_outcome REAL,
                    brier REAL);
                CREATE TABLE IF NOT EXISTS wsr_owner(
                    domain_id INTEGER PRIMARY KEY, harm_floor REAL,
                    locked_value REAL);
                CREATE TABLE IF NOT EXISTS wsr_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    @staticmethod
    def _facets(knowns_n, unknowns_n, unknowns_sought, counter_sought,
                counter_strength, own_stance, stance_after,
                affected_weight, viewpoints, futures):
        denom = unknowns_n + knowns_n
        stances = [v[1] for v in viewpoints]
        if len(stances) >= 2:
            pairs = [abs(stances[i] - stances[j]) / 2.0
                     for i in range(len(stances))
                     for j in range(i + 1, len(stances))]
            diversity = sum(pairs) / len(pairs)
        else:
            diversity = 0.0
        total_w = sum(v[5] for v in viewpoints)
        getting = (sum(v[5] * v[2] for v in viewpoints) / total_w
                   if total_w else 0.0)
        coverage = (sum(v[5] * v[2] for v in viewpoints) / affected_weight
                    if affected_weight else 0.0)
        eff_weights = [v[5] * v[3] * v[2] for v in viewpoints]
        eff_n = ((sum(eff_weights) ** 2) / sum(w * w for w in eff_weights)
                 if eff_weights and sum(w * w for w in eff_weights) > 0
                 else 0.0)
        if len(futures) > 1:
            total_p = sum(f[1] for f in futures) or 1.0
            probs = [f[1] / total_p for f in futures]
            entropy = -sum(p * math.log(p) for p in probs if p > 0)
            future_entropy = entropy / math.log(len(futures))
            top_mass = max(probs)
            horizon_spread = max(f[3] for f in futures) - min(
                f[3] for f in futures)
        elif futures:
            future_entropy, top_mass, horizon_spread = 0.0, 1.0, 0.0
        else:
            future_entropy = top_mass = horizon_spread = 0.0
        return {
            "unknown_ack": unknowns_n / denom if denom else 0.0,
            "seek_rate": unknowns_sought / max(1.0, unknowns_n),
            "counter_rate": counter_sought / max(1.0, unknowns_n),
            "revision": abs(stance_after - own_stance)
                        / (counter_strength + 1e-9),
            "diversity": diversity, "getting_ratio": getting,
            "coverage": coverage, "effective_n": eff_n,
            "future_entropy": future_entropy, "top_mass": top_mass,
            "horizon_spread": horizon_spread,
        }

    def set_owner_rule(self, domain_id, harm_floor=None, locked_value=None):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM wsr_owner WHERE domain_id=?",
                            (domain_id,)).fetchone()
            floor = harm_floor if harm_floor is not None else (
                row["harm_floor"] if row else None)
            locked = locked_value if locked_value is not None else (
                row["locked_value"] if row else None)
            c.execute(
                "INSERT INTO wsr_owner VALUES(?,?,?) "
                "ON CONFLICT(domain_id) DO UPDATE SET harm_floor=?,"
                "locked_value=?",
                (domain_id, floor, locked, floor, locked))
        return {"ok": True}

    def open_episode(self, ts=0.0, domain_id=0, context_id=0,
                     self_involvement=0.0, stakes=0.0, reversibility=0.0,
                     arousal=0.0, load=0.0, interdependence=0.0,
                     resource_slack=0.0, power_asym=0.0, own_stance=0.0,
                     confidence=0.0, conf_width=0.0, knowns_n=0.0,
                     unknowns_n=0.0, unknowns_sought=0.0,
                     counter_sought=0.0, counter_strength=1.0,
                     stance_after=0.0, affected_weight=0.0,
                     abstract_feat=0.0, concrete_feat=0.0, doses=(0,) * 6,
                     viewpoints=(), futures=(), practice=0):
        doses = (list(doses) + [0.0] * 6)[:6]
        facets = self._facets(knowns_n, unknowns_n, unknowns_sought,
                              counter_sought, counter_strength, own_stance,
                              stance_after, affected_weight, viewpoints,
                              futures)
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO wsr_episode(ts,domain_id,context_id,"
                "self_involvement,stakes,reversibility,arousal,load,"
                "interdependence,resource_slack,power_asym,own_stance,"
                "confidence,conf_width,knowns_n,unknowns_n,"
                "unknowns_sought,counter_sought,counter_strength,"
                "stance_after,affected_weight,abstract_feat,concrete_feat,"
                "d0,d1,d2,d3,d4,d5,practice,facets) VALUES("
                + ",".join("?" * 31) + ")",
                (ts, domain_id, context_id, self_involvement, stakes,
                 reversibility, arousal, load, interdependence,
                 resource_slack, power_asym, own_stance, confidence,
                 conf_width, knowns_n, unknowns_n, unknowns_sought,
                 counter_sought, counter_strength, stance_after,
                 affected_weight, abstract_feat, concrete_feat,
                 *[float(d) for d in doses], int(practice),
                 json.dumps(facets)))
            ep_id = cur.lastrowid
            for v in viewpoints:
                c.execute(
                    "INSERT OR REPLACE INTO wsr_viewpoint VALUES"
                    "(?,?,?,?,?,?,?,NULL)",
                    (ep_id, v[0], float(v[1]), float(v[2]), float(v[3]),
                     float(v[4]), float(v[5])))
            for f in futures:
                c.execute("INSERT OR REPLACE INTO wsr_future VALUES"
                          "(?,?,?,?,?)",
                          (ep_id, f[0], float(f[1]), float(f[2]),
                           float(f[3])))
            owner = c.execute(
                "SELECT locked_value FROM wsr_owner WHERE domain_id=?",
                (domain_id,)).fetchone()
            recommendation = (owner["locked_value"]
                              if owner and owner["locked_value"] is not None
                              else stance_after)
            return {"episode_id": ep_id, "facets": facets,
                    "recommendation": recommendation,
                    "felt_wisdom": False, "composite": None}

    def evaluate_candidates(self, episode_id, candidates,
                            split_candidate_id=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM wsr_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            owner = c.execute(
                "SELECT * FROM wsr_owner WHERE domain_id=?",
                (ep["domain_id"],)).fetchone()
            floor = owner["harm_floor"] if owner else None
            locked = owner["locked_value"] if owner else None
            parsed = []
            for cand_id, harm, gains in candidates:
                c.execute("INSERT OR REPLACE INTO wsr_candidate VALUES"
                          "(?,?,?)", (episode_id, cand_id, float(harm)))
                for party_id, gain in gains.items():
                    c.execute("INSERT OR REPLACE INTO wsr_gain VALUES"
                              "(?,?,?,?)",
                              (episode_id, cand_id, party_id, float(gain)))
                vals = list(gains.values())
                parsed.append({
                    "candidate_id": cand_id, "harm": float(harm),
                    "min_gain": min(vals) if vals else None,
                    "mean_gain": sum(vals) / len(vals) if vals else None,
                    "joint": sum(vals),
                    "harm_allowed": (float(harm) <= floor
                                     if floor is not None else None),
                    "_gains": gains,
                })
            for cand in parsed:
                cand["pareto_dominated"] = any(
                    other is not cand
                    and all(other["_gains"].get(p, 0.0) >= g
                            for p, g in cand["_gains"].items())
                    and any(other["_gains"].get(p, 0.0) > g
                            for p, g in cand["_gains"].items())
                    for other in parsed)
            split_joint = None
            if split_candidate_id is not None:
                for cand in parsed:
                    if cand["candidate_id"] == split_candidate_id:
                        split_joint = cand["joint"]
            for cand in parsed:
                cand["integrative_gain"] = (
                    cand["joint"] - split_joint
                    if split_joint is not None else None)
                del cand["_gains"]
            return {"ok": True, "candidates": parsed,
                    "recommendation": locked,
                    "felt_wisdom": False}

    def pair_episodes(self, pair_id, self_ep, other_ep):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO wsr_pair VALUES(?,?,?)",
                      (pair_id, self_ep, other_ep))
        return {"ok": True}

    def asymmetry(self, pair_id):
        with self._lock, self._db() as c:
            pair = c.execute("SELECT * FROM wsr_pair WHERE pair_id=?",
                             (pair_id,)).fetchone()
            if pair is None:
                return {"ok": False}
            eps = {}
            for key, ep_id in (("self", pair["self_ep"]),
                               ("other", pair["other_ep"])):
                eps[key] = c.execute(
                    "SELECT * FROM wsr_episode WHERE id=?",
                    (ep_id,)).fetchone()
            self_f = json.loads(eps["self"]["facets"])
            other_f = json.loads(eps["other"]["facets"])
            out = {name: other_f[name] - self_f[name] for name in FACETS}
            out["coverage_diff"] = out["coverage"]
            out["self_involvement_diff"] = (
                eps["other"]["self_involvement"]
                - eps["self"]["self_involvement"])
            out["domain_match"] = (eps["self"]["domain_id"]
                                   == eps["other"]["domain_id"])
            out["context_match"] = (eps["self"]["context_id"]
                                    == eps["other"]["context_id"])
            out["ok"] = True
            return out

    # -- learned heads -----------------------------------------------------------
    def _features(self, c, ep):
        facets = json.loads(ep["facets"])
        doses = [ep[f"d{i}"] for i in range(6)]
        practice_cum = c.execute(
            "SELECT COUNT(*) n FROM wsr_episode WHERE practice=1 AND id<?",
            (ep["id"],)).fetchone()["n"]
        last_practice = c.execute(
            "SELECT MAX(ts) m FROM wsr_episode WHERE practice=1 AND id<?",
            (ep["id"],)).fetchone()["m"]
        practice_lag = (ep["ts"] - last_practice
                        if last_practice is not None else 0.0)
        feats = {
            "self_involvement": ep["self_involvement"],
            "stakes": ep["stakes"], "arousal": ep["arousal"],
            "load": ep["load"], "interdependence": ep["interdependence"],
            "resource_slack": ep["resource_slack"],
            "power_asym": ep["power_asym"],
            "diversity": facets["diversity"],
            "getting_ratio": facets["getting_ratio"],
            "coverage": facets["coverage"],
            "future_entropy": facets["future_entropy"],
            "seek_rate": facets["seek_rate"],
            "counter_rate": facets["counter_rate"],
            "abstract_feat": ep["abstract_feat"],
            "concrete_feat": ep["concrete_feat"],
            "abstract_x_concrete": ep["abstract_feat"] * ep["concrete_feat"],
            "practice_dose_cum": float(practice_cum),
            "practice_lag": float(practice_lag),
            "same_domain": 1.0 if ep["practice"] else 0.0,
            "const": 1.0,
        }
        for i, d in enumerate(doses):
            feats[f"d{i}"] = d
            feats[f"d{i}_x_self"] = d * ep["self_involvement"]
            feats[f"d{i}_x_arousal"] = d * ep["arousal"]
        return feats

    def _predict_head(self, c, head, feats):
        rows = c.execute("SELECT feat, w, n FROM wsr_w WHERE head=?",
                         (head,)).fetchall()
        value = sum(r["w"] * feats.get(r["feat"], 0.0) for r in rows)
        n = max((r["n"] for r in rows), default=0)
        return value, n

    def _train_head(self, c, head, feats, target):
        rows = {r["feat"]: (r["w"], r["n"]) for r in c.execute(
            "SELECT feat, w, n FROM wsr_w WHERE head=?", (head,)).fetchall()}
        pred = sum(w * feats.get(name, 0.0) for name, (w, _) in rows.items())
        n = max((nn for _, nn in rows.values()), default=0)
        err = float(target) - pred
        norm = 1.0 + sum(feats.get(name, 0.0) ** 2 for name in FEATURES)
        for name in FEATURES:
            x = feats.get(name, 0.0)
            if x == 0.0:
                continue
            w, _ = rows.get(name, (0.0, 0))
            w += err * x / norm
            c.execute(
                "INSERT INTO wsr_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, name, w, n + 1, w, n + 1))
        return pred

    def predict(self, episode_id):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM wsr_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            feats = self._features(c, ep)
            out = {}
            for head in HEADS:
                value, n = self._predict_head(c, head, feats)
                out[head] = value
                out[f"{head}_n"] = n
            out["felt_wisdom"] = False
            out["composite"] = None
            return out

    def resolve(self, episode_id, reactivity_delta=None, rumination=None,
                reconstrual=None, recounting=None, polarization_delta=None,
                cooperation=None, resolution=None, durability=None,
                forecast_prob=None, forecast_outcome=None,
                actual_stances=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM wsr_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            existing = c.execute(
                "SELECT * FROM wsr_outcome WHERE episode_id=?",
                (episode_id,)).fetchone()
            if existing is not None:
                return {"ok": True, "trained": False,
                        "brier": existing["brier"]}
            brier = ((forecast_prob - forecast_outcome) ** 2
                     if forecast_prob is not None
                     and forecast_outcome is not None else None)
            c.execute(
                "INSERT INTO wsr_outcome VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (episode_id, reactivity_delta, rumination, reconstrual,
                 recounting, polarization_delta, cooperation, resolution,
                 durability, forecast_prob, forecast_outcome, brier))
            c.execute("UPDATE wsr_episode SET resolved=1 WHERE id=?",
                      (episode_id,))
            feats = self._features(c, ep)
            targets = {"reactivity": reactivity_delta,
                       "rumination": rumination,
                       "polarization": polarization_delta,
                       "cooperation": cooperation,
                       "resolution": resolution, "durability": durability,
                       "forecast_error": brier}
            if reconstrual is not None and recounting is not None \
                    and (reconstrual + recounting) > 0:
                targets["reconstrual_ratio"] = (
                    reconstrual / (reconstrual + recounting))
            trained = []
            for head, target in targets.items():
                if target is not None:
                    self._train_head(c, head, feats, target)
                    trained.append(head)
            accuracy = {}
            if actual_stances:
                for party_id, actual in actual_stances.items():
                    c.execute(
                        "UPDATE wsr_viewpoint SET actual_stance=? WHERE "
                        "episode_id=? AND party_id=?",
                        (float(actual), episode_id, party_id))
                rows = c.execute(
                    "SELECT * FROM wsr_viewpoint WHERE episode_id=? AND "
                    "actual_stance IS NOT NULL", (episode_id,)).fetchall()
                for label, subset in (
                        ("obtained", [r for r in rows if r["obtained"] > 0.5]),
                        ("imagined", [r for r in rows if r["obtained"] <= 0.5])):
                    accuracy[label] = (
                        sum(abs(r["stance"] - r["actual_stance"])
                            for r in subset) / len(subset)
                        if subset else None)
            return {"ok": True, "trained": trained, "brier": brier,
                    "viewpoint_error": accuracy, "felt_wisdom": False}

    def practice_stats(self, domain_id=None):
        with self._lock, self._db() as c:
            query = "SELECT * FROM wsr_episode WHERE practice=1"
            params = ()
            if domain_id is not None:
                query += " AND domain_id=?"
                params = (domain_id,)
            rows = c.execute(query + " ORDER BY ts", params).fetchall()
            lags = [rows[i]["ts"] - rows[i - 1]["ts"]
                    for i in range(1, len(rows))]
            return {"practice_episodes": len(rows),
                    "dose_by_operator": [
                        sum(r[f"d{i}"] for r in rows) for i in range(6)],
                    "mean_lag": sum(lags) / len(lags) if lags else None}

    def state_trait(self, domain_id=None):
        with self._lock, self._db() as c:
            query = "SELECT * FROM wsr_episode"
            params = ()
            if domain_id is not None:
                query += " WHERE domain_id=?"
                params = (domain_id,)
            rows = c.execute(query, params).fetchall()
            out = {}
            for name in FACETS:
                by_ctx = {}
                for r in rows:
                    by_ctx.setdefault(r["context_id"], []).append(
                        json.loads(r["facets"])[name])
                all_vals = [v for vals in by_ctx.values() for v in vals]
                if not all_vals:
                    out[name] = {"mean": None, "within_var": None,
                                 "between_var": None, "n": 0,
                                 "n_contexts": 0}
                    continue
                mean = sum(all_vals) / len(all_vals)
                within = []
                ctx_means = []
                for vals in by_ctx.values():
                    cm = sum(vals) / len(vals)
                    ctx_means.append(cm)
                    within.append(sum((v - cm) ** 2 for v in vals)
                                  / len(vals))
                between = (sum((cm - mean) ** 2 for cm in ctx_means)
                           / len(ctx_means))
                out[name] = {"mean": mean,
                             "within_var": sum(within) / len(within),
                             "between_var": between,
                             "n": len(all_vals),
                             "n_contexts": len(by_ctx)}
            return out

    def stats(self):
        with self._lock, self._db() as c:
            def count(table):
                return c.execute(
                    f"SELECT COUNT(*) n FROM {table}").fetchone()["n"]
            head_n = {}
            for head in HEADS:
                head_n[head] = c.execute(
                    "SELECT COALESCE(MAX(n),0) m FROM wsr_w WHERE head=?",
                    (head,)).fetchone()["m"]
            pairs = c.execute("SELECT pair_id FROM wsr_pair").fetchall()
            asym_means = {}
            if pairs:
                for name in FACETS:
                    vals = [self.asymmetry(p["pair_id"])[name]
                            for p in pairs]
                    asym_means[name] = sum(vals) / len(vals)
            return {"episodes": count("wsr_episode"),
                    "resolved": c.execute(
                        "SELECT COUNT(*) n FROM wsr_episode WHERE resolved=1"
                    ).fetchone()["n"],
                    "pairs": count("wsr_pair"),
                    "mean_asymmetry": asym_means, "head_n": head_n,
                    "felt_wisdom": False, "composite": None,
                    "owner_gate": True}
