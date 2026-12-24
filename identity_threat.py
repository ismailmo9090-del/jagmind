"""Identity contingency appraisal and belonging uncertainty: audit only.

Stereotype/identity threat is a situational predicament, not a trait
and not evidence about any group's ability.  This module models
only this mind's appraisal of a setting — "treatment or evaluation
here may be contingent on a salient identity" — from caller-supplied
numeric appraisals and opaque context/domain ids.  It stores no
identity labels, never encodes a stereotype as a belief, never ranks
groups, and never claims felt threat or anxiety.

Structure from the literature, signs from lived episodes:
- Exposure is an interaction (salience x perceived negative
  expectation x diagnosticity, x scrutiny), not a main effect.
- Three load channels are separate heads (vigilance, monitoring,
  suppression; Schmader, Johns & Forbes 2008), as are working-memory
  and performance deltas against a caller-supplied matched baseline.
  The mediation chain is measured, never assumed or summed.
- Moderators enter with squares (domain identification, cue
  explicitness, difficulty) because effects are non-monotonic and
  explicit reassurance can backfire by raising salience
  (Nguyen & Ryan 2008).
- Solo status is continuous (1 - own_share) with its square and
  interactions; numeric atypicality is not uniformly harmful, so
  the sign is learned.
- Belonging uncertainty is posterior precision about inclusion in a
  context x domain, distinct from low belonging: a fresh context
  has maximal uncertainty and neutral expectation.  Unambiguous
  inclusion evidence raises precision; ambiguous evidence teaches
  less.  Whether uncertainty changes setback interpretation is
  learned (Walton & Cohen).
- Wise interventions are measured episodes, never generated
  wording: numeric features (affirmation breadth, belonging
  normalisation, transient attribution, challenge reframe, safety
  cue change, delivery normalcy, timing) interact with measured
  belonging opportunity, because benefits appear only in fertile
  soil (Walton et al. 2023) and well-powered replications include
  exact nulls (Hanselman et al. 2017).  Null and backfire are
  learnable outcomes and are reported, not suppressed.
- Demand-minus-resource is a structural feature; threat and
  challenge appraisal heads learn its sign separately.

Replication honesty: meta-analytic effects are small, heterogeneous
and publication-biased; operational subsets approach zero.  Cold
predictions are therefore exactly 0.0 and every coefficient is
zero-start and sign-free.  If this mind's episodes show no effect,
the module stays at zero; if they show facilitation, it learns that.

Outputs are advisory audit quantities.  They never override owner
instruction, never justify avoiding legitimate evaluation, and never
assert that a setting actually discriminated — only that appraisal
and outcome deltas covaried in lived episodes.
"""

import json
import math
import sqlite3
import threading
import time

HEADS = ("vigilance_delta", "monitoring_delta", "suppression_delta",
         "wm_delta", "performance_delta", "persistence_delta",
         "belonging_delta", "trust_delta", "avoidance_delta",
         "identity_attribution_share", "threat_appraisal",
         "challenge_appraisal", "recursive_delta")

INTERVENTIONS = ("affirmation_breadth", "belonging_normalisation",
                 "transient_attribution", "challenge_reframe",
                 "safety_cue_change")


def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


class IdentityThreatMind:
    """Measure-only identity-contingency appraisal audit."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS idt_ep(
                    id INTEGER PRIMARY KEY, context_id INTEGER,
                    domain_id INTEGER, feats TEXT, outcomes TEXT,
                    resolved INTEGER DEFAULT 0, parent_id INTEGER,
                    ts REAL);
                CREATE TABLE IF NOT EXISTS idt_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS idt_state(
                    context_id INTEGER, domain_id INTEGER,
                    mu REAL DEFAULT 0, tau REAL DEFAULT 0,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(context_id, domain_id));
                CREATE TABLE IF NOT EXISTS idt_cue(
                    cue_id INTEGER, context_id INTEGER,
                    delta REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(cue_id, context_id));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    def _uncertainty(self, c, context_id, domain_id):
        if context_id is None or domain_id is None:
            return 1.0
        row = c.execute(
            "SELECT tau FROM idt_state WHERE context_id=? AND domain_id=?",
            (context_id, domain_id)).fetchone()
        tau = row["tau"] if row else 0.0
        return 1.0 / (1.0 + tau)

    def _features(self, c, feats, context_id=None, domain_id=None):
        f = {k: float(v) for k, v in (feats or {}).items()
             if isinstance(v, (int, float))}
        g = lambda k: f.get(k, 0.0)
        salience = g("identity_salience")
        expectation = g("perceived_negative_expectation")
        diagnosticity = g("diagnosticity")
        scrutiny = g("evaluative_scrutiny")
        exposure = salience * expectation * diagnosticity
        own_share = g("own_share") if "own_share" in f else 1.0
        solo = 1.0 - own_share
        domain_idn = g("domain_identification")
        explicitness = g("cue_explicitness")
        difficulty = g("difficulty")
        safety = g("safety_cue_strength")
        uncertainty = (g("belonging_uncertainty")
                       if "belonging_uncertainty" in f
                       else self._uncertainty(c, context_id, domain_id))
        ambiguity = g("ambiguity")
        demands = g("demands")
        resources = g("resources")
        opportunity = g("belonging_opportunity")
        out = {
            "identity_salience": salience,
            "perceived_negative_expectation": expectation,
            "diagnosticity": diagnosticity,
            "evaluative_scrutiny": scrutiny,
            "exposure": exposure,
            "exposure_x_scrutiny": exposure * scrutiny,
            "solo": solo, "solo_sq": solo * solo,
            "solo_x_exposure": solo * exposure,
            "solo_x_representativeness":
                solo * g("representativeness_burden"),
            "representativeness_burden": g("representativeness_burden"),
            "domain_identification": domain_idn,
            "domain_id_sq": domain_idn * domain_idn,
            "group_identification": g("group_identification"),
            "cue_explicitness": explicitness,
            "cue_explicitness_sq": explicitness * explicitness,
            "difficulty": difficulty,
            "difficulty_sq": difficulty * difficulty,
            "controlled_demand": g("controlled_demand"),
            "automaticity": g("automaticity"),
            "exposure_x_domain_id": exposure * domain_idn,
            "exposure_x_difficulty": exposure * difficulty,
            "exposure_x_controlled": exposure * g("controlled_demand"),
            "exposure_x_automaticity": exposure * g("automaticity"),
            "safety_cue_strength": safety,
            "safety_x_exposure": safety * exposure,
            "safety_x_explicitness": safety * explicitness,
            "representation_share": g("representation_share"),
            "belonging_opportunity": opportunity,
            "belonging_uncertainty": uncertainty,
            "uncertainty_x_ambiguity": uncertainty * ambiguity,
            "uncertainty_x_setback": uncertainty * g("setback"),
            "ambiguity": ambiguity,
            "demand_minus_resource": demands - resources,
            "demand_x_resource": demands * resources,
            "stakes": g("stakes"),
            "worth_slope": g("worth_slope"),
            "efficacy": g("efficacy"),
            "delivery_normalcy": g("delivery_normalcy"),
            "timing_before_setback": g("timing_before_setback"),
            "lag": g("lag"),
        }
        intervention_total = 0.0
        for name in INTERVENTIONS:
            v = g(name)
            intervention_total += v
            out[name] = v
            out[f"{name}_x_opportunity"] = v * opportunity
            out[f"{name}_x_exposure"] = v * exposure
            out[f"{name}_x_normalcy"] = v * g("delivery_normalcy")
        out["intervention_total"] = intervention_total
        out["intervention_x_opportunity"] = intervention_total * opportunity
        out["recursive_feature"] = intervention_total * g("lag")
        structural = {"exposure": exposure, "solo": solo,
                      "belonging_uncertainty": uncertainty,
                      "demand_minus_resource": demands - resources}
        return out, structural

    def predict(self, feats, context_id=None, domain_id=None):
        with self._lock, self._db() as c:
            phi, structural = self._features(c, feats, context_id, domain_id)
            heads = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT feat, w, n FROM idt_w WHERE head=?",
                    (head,)).fetchall()
                value = sum(r["w"] * phi.get(r["feat"], 0.0) for r in rows)
                n = max((r["n"] for r in rows), default=0)
                heads[head] = {"value": value, "n": n,
                               "calibrated": n > 0}
            return {"heads": heads, "structural": structural,
                    "felt_threat": False, "felt_anxiety": False,
                    "group_ranking": False,
                    "stereotype_belief_stored": False,
                    "total_score": None, "label": None}

    def begin(self, context_id, domain_id, feats, parent_id=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO idt_ep(context_id,domain_id,feats,parent_id,"
                "ts) VALUES(?,?,?,?,?)",
                (context_id, domain_id, json.dumps(feats or {}),
                 parent_id, ts))
            return cur.lastrowid

    def resolve(self, episode_id, outcomes):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM idt_ep WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None:
                return {"trained": False, "ok": False}
            if ep["resolved"]:
                return {"trained": False, "ok": True}
            feats = json.loads(ep["feats"])
            phi, _ = self._features(c, feats, ep["context_id"],
                                    ep["domain_id"])
            norm = 1.0 + sum(v * v for v in phi.values())
            for head, target in (outcomes or {}).items():
                if head not in HEADS:
                    continue
                rows = {r["feat"]: (r["w"], r["n"]) for r in c.execute(
                    "SELECT feat, w, n FROM idt_w WHERE head=?",
                    (head,)).fetchall()}
                pred = sum(w * phi.get(name, 0.0)
                           for name, (w, _) in rows.items())
                n = max((nn for _, nn in rows.values()), default=0)
                err = float(target) - pred
                lr = 0.5 / math.sqrt(1 + n)
                for name, v in phi.items():
                    if v == 0.0:
                        continue
                    w, _ = rows.get(name, (0.0, 0))
                    w = max(-8.0, min(8.0, w + lr * err * v / norm * 4.0))
                    c.execute(
                        "INSERT INTO idt_w VALUES(?,?,?,?) "
                        "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                        (head, name, w, n + 1, w, n + 1))
            cue_id = feats.get("cue_id")
            if cue_id is not None:
                for key in ("belonging_delta", "trust_delta"):
                    if key in (outcomes or {}):
                        row = c.execute(
                            "SELECT * FROM idt_cue WHERE cue_id=? AND "
                            "context_id=?",
                            (int(cue_id), ep["context_id"])).fetchone()
                        delta, n = (row["delta"], row["n"]) if row else (0.0, 0)
                        delta += (float(outcomes[key]) - delta) / (n + 2)
                        c.execute(
                            "INSERT INTO idt_cue VALUES(?,?,?,?) "
                            "ON CONFLICT(cue_id,context_id) DO UPDATE "
                            "SET delta=?, n=?",
                            (int(cue_id), ep["context_id"], delta, n + 1,
                             delta, n + 1))
            c.execute(
                "UPDATE idt_ep SET resolved=1, outcomes=? WHERE id=?",
                (json.dumps(outcomes or {}), episode_id))
            return {"trained": True, "ok": True}

    def observe_belonging(self, context_id, domain_id, inclusion_outcome,
                          ambiguity=0.0):
        gain = 1.0 - _clip(float(ambiguity))
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM idt_state WHERE context_id=? AND domain_id=?",
                (context_id, domain_id)).fetchone()
            mu, tau, n = (row["mu"], row["tau"], row["n"]) if row else (0.0, 0.0, 0)
            tau_new = tau + gain
            mu_new = ((tau * mu + gain * float(inclusion_outcome)) / tau_new
                      if tau_new > 0 else mu)
            c.execute(
                "INSERT INTO idt_state VALUES(?,?,?,?,?) "
                "ON CONFLICT(context_id,domain_id) DO UPDATE SET mu=?,"
                "tau=?,n=?",
                (context_id, domain_id, mu_new, tau_new, n + 1,
                 mu_new, tau_new, n + 1))
            return {"mu": mu_new, "tau": tau_new,
                    "uncertainty": 1.0 / (1.0 + tau_new), "n": n + 1}

    def contingency_audit(self, context_id, domain_id):
        with self._lock, self._db() as c:
            eps = c.execute(
                "SELECT * FROM idt_ep WHERE context_id=? AND domain_id=? "
                "AND resolved=1", (context_id, domain_id)).fetchall()
            out = {"context_id": context_id, "domain_id": domain_id,
                   "n": len(eps), "group_ranking": False, "label": None}
            for outcome, key in (("trust_delta", "trust_slope_on_salience"),
                                 ("belonging_delta",
                                  "belonging_slope_on_salience"),
                                 ("performance_delta",
                                  "performance_slope_on_salience")):
                pts = []
                for ep in eps:
                    outcomes = json.loads(ep["outcomes"] or "{}")
                    if outcome in outcomes:
                        feats = json.loads(ep["feats"])
                        pts.append((float(feats.get("identity_salience", 0.0)),
                                    float(outcomes[outcome])))
                if len(pts) < 3:
                    out[key] = None
                    continue
                mx = sum(p[0] for p in pts) / len(pts)
                my = sum(p[1] for p in pts) / len(pts)
                var = sum((p[0] - mx) ** 2 for p in pts)
                if var <= 0:
                    out[key] = None
                    continue
                slope = sum((p[0] - mx) * (p[1] - my) for p in pts) / var
                out[key] = slope * len(pts) / (len(pts) + 2)
            return out

    def intervention_audit(self):
        with self._lock, self._db() as c:
            eps = c.execute(
                "SELECT * FROM idt_ep WHERE resolved=1").fetchall()
            rows = []
            for ep in eps:
                feats = json.loads(ep["feats"])
                if any(feats.get(name) for name in INTERVENTIONS):
                    rows.append((float(feats.get("belonging_opportunity", 0.0)),
                                 json.loads(ep["outcomes"] or "{}")))
            if not rows:
                return {"n": 0, "fertile": None, "infertile": None}
            opps = sorted(r[0] for r in rows)
            mid = len(opps) // 2
            median = (opps[mid] if len(opps) % 2
                      else (opps[mid - 1] + opps[mid]) / 2)
            def summarise(group):
                if not group:
                    return {"n": 0, "means": {}}
                means = {}
                for head in HEADS:
                    vals = [o[head] for _, o in group if head in o]
                    if vals:
                        means[head] = sum(vals) / len(vals)
                return {"n": len(group), "means": means}
            return {"n": len(rows), "median_opportunity": median,
                    "fertile": summarise([r for r in rows if r[0] > median]),
                    "infertile": summarise([r for r in rows
                                            if r[0] <= median])}

    def stats(self):
        with self._lock, self._db() as c:
            return {
                "episodes": c.execute(
                    "SELECT COUNT(*) n FROM idt_ep").fetchone()["n"],
                "resolved": c.execute(
                    "SELECT COUNT(*) n FROM idt_ep WHERE resolved=1"
                ).fetchone()["n"],
                "state_contexts": c.execute(
                    "SELECT COUNT(*) n FROM idt_state").fetchone()["n"],
                "cues": c.execute(
                    "SELECT COUNT(*) n FROM idt_cue").fetchone()["n"],
                "felt_threat": False, "felt_anxiety": False,
                "group_ranking": False,
                "stereotype_belief_stored": False,
                "total_score": None, "label": None,
            }
