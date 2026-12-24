"""Psychological safety and voice/silence, distribution not mean.

Team psychological safety is a shared belief that the team is safe
for interpersonal risk-taking: asking questions, admitting errors,
seeking help, raising concerns, challenging a plan without expected
humiliation or punishment (Edmondson).  Three quantities stay
distinct: an actor's individual perception, the team distribution of
perceptions (mean, dispersion, minimum, agreement), and lived
consequences after actual risk acts.  A mean alone conceals members
experiencing a different climate.  Leader inclusiveness invites and
appreciates contributions and can weaken the status-safety relation;
familiarity gets no preset sign, since predictability and entrenched
hierarchy pull opposite ways.  Voice is discretionary
improvement-oriented communication; silence is withholding when a
latent opportunity exists, undefined without one.  Voice and silence
are distinct constructs (meta-analytic correlation only about -0.15),
each with acquiescent, defensive and prosocial motives that cannot
be inferred from speaking alone.  Perceived impact relates more to
voice, safety more to silence; promotive and prohibitive voice have
different antecedents; implicit voice theories predict silence beyond
safety.  Reported errors conflate incidence with disclosure
propensity.  Learning behaviour is the central mediator, measured as
a product of lived paths, never assumed.  Safety can harm routine
performance, amplify collective misconduct, and needs accountability
and task context; no single safety-improves-performance weight.

Structural: perception distribution and agreement, ICC-like variance
ratio, consequence expectation and precision, familiarity saturation,
inclusiveness product, interaction features, silence undefined
without opportunity, mediation arithmetic, owner/truth gates.
Learned, zero-start: every behavioural head and every sign,
including safety, familiarity, accountability and status gap.
Owner instruction and owner-directed truth are returned exactly and
never softened, delayed or omitted based on predicted silence; gated
episodes train nothing.  No felt safety is claimed and no group is
ranked.
"""

import json
import math
import sqlite3
import threading

HEADS = ("promotive_voice", "prohibitive_voice", "error_disclosure",
         "help_seeking", "feedback_seeking", "experimenting",
         "acquiescent_silence", "defensive_silence", "prosocial_silence",
         "acquiescent_voice", "defensive_voice", "prosocial_voice",
         "learning_behaviour", "performance_delta",
         "routine_performance_delta", "collective_misconduct_delta",
         "burnout_delta")
SILENCE_HEADS = ("acquiescent_silence", "defensive_silence",
                 "prosocial_silence")
BASE_FEATURES = (
    "leader_invitation", "leader_appreciation", "leader_openness",
    "leader_fallibility", "leader_response_quality", "actor_status",
    "target_status", "tenure_overlap", "interdependence",
    "role_clarity", "task_uncertainty", "task_routineness",
    "accountability", "standards", "perceived_impact",
    "futility_history", "obligation", "ivt_target", "ivt_proof",
    "ivt_bypass", "ivt_public", "ivt_career", "opportunity_value",
    "issue_severity", "own_error", "other_error", "publicness",
    "audience_norm", "anonymity", "channel_formality",
    "identification_supplied", "trust_supplied", "voice_norm_supplied",
    "contribution_identifiability", "ethical_orientation",
    "time_pressure", "prior_appreciation", "prior_punishment",
    "proof_gap",
)


class PsychologicalSafetyMind:
    """Perception distribution, consequence ledger, voice/silence heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS psafe_weights(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS psafe_perception(
                    team_id INTEGER, actor_id INTEGER,
                    domain_id INTEGER, s_sum REAL DEFAULT 0,
                    s_sq REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    last_ts REAL DEFAULT 0,
                    PRIMARY KEY(team_id, actor_id, domain_id));
                CREATE TABLE IF NOT EXISTS psafe_consequence(
                    team_id INTEGER, actor_id INTEGER,
                    target_id INTEGER, domain_id INTEGER,
                    pos REAL DEFAULT 0, neg REAL DEFAULT 0,
                    ignored REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(team_id, actor_id, target_id, domain_id));
                CREATE TABLE IF NOT EXISTS psafe_pair(
                    team_id INTEGER, actor_id INTEGER,
                    target_id INTEGER, shared_n INTEGER DEFAULT 0,
                    voice_n INTEGER DEFAULT 0, appreciated REAL DEFAULT 0,
                    punished REAL DEFAULT 0, ignored_n INTEGER DEFAULT 0,
                    PRIMARY KEY(team_id, actor_id, target_id));
                CREATE TABLE IF NOT EXISTS psafe_episode(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
                    team_id INTEGER, actor_id INTEGER,
                    target_id INTEGER, domain_id INTEGER,
                    opportunity REAL, feats TEXT, preds TEXT,
                    outcomes TEXT, owner_locked INTEGER DEFAULT 0,
                    gated INTEGER DEFAULT 0, resolved INTEGER DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    @staticmethod
    def _check_id(value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("ids must be opaque integers")
        return value

    # -- perception distribution ---------------------------------------------------
    def observe_perception(self, team_id, actor_id, domain_id, value,
                           ts=0.0):
        for v in (team_id, actor_id, domain_id):
            self._check_id(v)
        value = max(-1.0, min(1.0, float(value)))
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO psafe_perception VALUES(?,?,?,?,?,1,?) "
                "ON CONFLICT(team_id,actor_id,domain_id) DO UPDATE SET "
                "s_sum=s_sum+?, s_sq=s_sq+?, n=n+1, last_ts=?",
                (team_id, actor_id, domain_id, value, value * value, ts,
                 value, value * value, ts))
        return {"ok": True}

    def individual_state(self, team_id, actor_id, domain_id):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM psafe_perception WHERE team_id=? AND "
                "actor_id=? AND domain_id=?",
                (team_id, actor_id, domain_id)).fetchone()
            if row is None or row["n"] == 0:
                return {"mean": 0.0, "n": 0}
            return {"mean": row["s_sum"] / row["n"], "n": row["n"]}

    def _team_members(self, c, team_id, domain_id):
        rows = c.execute(
            "SELECT actor_id, s_sum, n FROM psafe_perception WHERE "
            "team_id=? AND domain_id=? AND n>0",
            (team_id, domain_id)).fetchall()
        return {r["actor_id"]: r["s_sum"] / r["n"] for r in rows}

    def team_state(self, team_id, domain_id):
        with self._lock, self._db() as c:
            members = self._team_members(c, team_id, domain_id)
            vals = list(members.values())
            if not vals:
                return {"n_members": 0, "mean": 0.0, "sd": None,
                        "min": None, "max": None, "agreement": None,
                        "felt_safety_claimed": False}
            mean = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
            return {"n_members": len(vals), "mean": mean, "sd": sd,
                    "min": min(vals), "max": max(vals),
                    "agreement": (1.0 - sd) if len(vals) >= 2 else None,
                    "members": members, "felt_safety_claimed": False}

    def aggregation_audit(self, domain_id):
        with self._lock, self._db() as c:
            teams = [r["team_id"] for r in c.execute(
                "SELECT DISTINCT team_id FROM psafe_perception WHERE "
                "domain_id=?", (domain_id,)).fetchall()]
            team_means, within_vars = [], []
            for team_id in teams:
                members = self._team_members(c, team_id, domain_id)
                vals = list(members.values())
                if not vals:
                    continue
                mean = sum(vals) / len(vals)
                team_means.append(mean)
                within_vars.append(
                    sum((v - mean) ** 2 for v in vals) / len(vals))
            if not team_means:
                return {"icc_like": None, "n_teams": 0}
            grand = sum(team_means) / len(team_means)
            between = sum((m - grand) ** 2 for m in team_means) / len(
                team_means)
            within = sum(within_vars) / len(within_vars)
            denom = between + within
            return {"icc_like": between / denom if denom > 0 else None,
                    "between_var": between, "within_var": within,
                    "n_teams": len(team_means)}

    # -- consequence ledger ----------------------------------------------------------
    def observe_consequence(self, team_id, actor_id, target_id, domain_id,
                            response_value, ignored=0.0, shared_episode=1):
        pos = max(0.0, float(response_value))
        neg = max(0.0, -float(response_value))
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO psafe_consequence VALUES(?,?,?,?,?,?,?,1) "
                "ON CONFLICT(team_id,actor_id,target_id,domain_id) DO "
                "UPDATE SET pos=pos+?, neg=neg+?, ignored=ignored+?, "
                "n=n+1",
                (team_id, actor_id, target_id, domain_id, pos, neg,
                 float(ignored), pos, neg, float(ignored)))
            c.execute(
                "INSERT INTO psafe_pair VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(team_id,actor_id,target_id) DO UPDATE SET "
                "shared_n=shared_n+?, voice_n=voice_n+1, "
                "appreciated=appreciated+?, punished=punished+?, "
                "ignored_n=ignored_n+?",
                (team_id, actor_id, target_id, int(shared_episode), 1,
                 pos, neg, int(bool(ignored)), int(shared_episode), pos,
                 neg, int(bool(ignored))))
        return {"ok": True}

    def consequence_state(self, team_id, actor_id, target_id, domain_id):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM psafe_consequence WHERE team_id=? AND "
                "actor_id=? AND target_id=? AND domain_id=?",
                (team_id, actor_id, target_id, domain_id)).fetchone()
            pair = c.execute(
                "SELECT * FROM psafe_pair WHERE team_id=? AND "
                "actor_id=? AND target_id=?",
                (team_id, actor_id, target_id)).fetchone()
            if row is None:
                expectation, precision, ignored_share, n = 0.0, 0.0, 0.0, 0
            else:
                total = row["pos"] + row["neg"]
                expectation = ((row["pos"] - row["neg"]) / total
                               if total > 0 else 0.0)
                precision = total / (1.0 + total)
                ignored_share = (row["ignored"] / row["n"]
                                 if row["n"] else 0.0)
                n = row["n"]
            shared = pair["shared_n"] if pair else 0
            return {"expectation": expectation, "precision": precision,
                    "ignored_share": ignored_share, "n": n,
                    "familiarity": shared / (1.0 + shared)}

    # -- features and heads ------------------------------------------------------------
    def _features(self, c, team_id, actor_id, target_id, domain_id, feats):
        feats = feats or {}
        members = self._team_members(c, team_id, domain_id)
        vals = list(members.values())
        team_mean = sum(vals) / len(vals) if vals else 0.0
        team_sd = (math.sqrt(sum((v - team_mean) ** 2 for v in vals)
                             / len(vals)) if vals else 0.0)
        team_min = min(vals) if vals else 0.0
        indiv = members.get(actor_id, 0.0)
        cons_row = c.execute(
            "SELECT * FROM psafe_consequence WHERE team_id=? AND "
            "actor_id=? AND target_id=? AND domain_id=?",
            (team_id, actor_id, target_id, domain_id)).fetchone()
        if cons_row is None:
            expectation = precision = ignored_share = 0.0
        else:
            total = cons_row["pos"] + cons_row["neg"]
            expectation = ((cons_row["pos"] - cons_row["neg"]) / total
                           if total > 0 else 0.0)
            precision = total / (1.0 + total)
            ignored_share = (cons_row["ignored"] / cons_row["n"]
                             if cons_row["n"] else 0.0)
        pair = c.execute(
            "SELECT shared_n FROM psafe_pair WHERE team_id=? AND "
            "actor_id=? AND target_id=?",
            (team_id, actor_id, target_id)).fetchone()
        shared = pair["shared_n"] if pair else 0
        x = {key: float(feats.get(key, 0.0)) for key in BASE_FEATURES}
        status_gap = x["target_status"] - x["actor_status"]
        inclusiveness = x["leader_invitation"] * x["leader_appreciation"]
        familiarity = shared / (1.0 + shared)
        out = dict(x)
        out.update({
            "bias": 1.0, "team_mean": team_mean, "team_sd": team_sd,
            "team_min": team_min, "indiv_mean": indiv,
            "indiv_deviation": indiv - team_mean,
            "consequence_expectation": expectation,
            "consequence_precision": precision,
            "ignored_share": ignored_share, "status_gap": status_gap,
            "familiarity": familiarity, "inclusiveness": inclusiveness,
            "status_gap_x_inclusiveness": status_gap * inclusiveness,
            "status_gap_x_familiarity": status_gap * familiarity,
            "team_mean_sq": team_mean * team_mean,
            "team_mean_x_accountability": team_mean * x["accountability"],
            "team_mean_x_routineness": team_mean * x["task_routineness"],
            "team_mean_x_uncertainty": team_mean * x["task_uncertainty"],
            "team_mean_x_interdependence": team_mean * x["interdependence"],
            "team_mean_x_obligation": team_mean * x["obligation"],
            "team_mean_x_perceived_impact": team_mean * x["perceived_impact"],
            "team_mean_x_team_sd": team_mean * team_sd,
            "team_min_x_accountability": team_min * x["accountability"],
            "own_error_x_team_mean": x["own_error"] * team_mean,
            "issue_severity_x_team_mean": x["issue_severity"] * team_mean,
            "publicness_x_ivt_public": x["publicness"] * x["ivt_public"],
            "status_gap_x_ivt_bypass": status_gap * x["ivt_bypass"],
            "proof_gap_x_ivt_proof": x["proof_gap"] * x["ivt_proof"],
            "ethical_orientation_x_team_mean": (
                x["ethical_orientation"] * team_mean),
            "accountability_x_routineness_x_team_mean": (
                x["accountability"] * x["task_routineness"] * team_mean),
        })
        return out

    def _predict_head(self, c, head, feats):
        rows = c.execute(
            "SELECT feat, w FROM psafe_weights WHERE head=?",
            (head,)).fetchall()
        raw = sum(r["w"] * feats.get(r["feat"], 0.0) for r in rows)
        return math.tanh(raw)

    def _train_head(self, c, head, feats, target):
        pred = self._predict_head(c, head, feats)
        rows = {r["feat"]: (r["w"], r["n"]) for r in c.execute(
            "SELECT feat, w, n FROM psafe_weights WHERE head=?",
            (head,)).fetchall()}
        n = max((nn for _, nn in rows.values()), default=0)
        lr = 0.5 / math.sqrt(1.0 + n)
        norm = 1.0 + sum(v * v for v in feats.values())
        err = float(target) - pred
        for name, value in feats.items():
            if value == 0.0:
                continue
            w, _ = rows.get(name, (0.0, 0))
            w = max(-8.0, min(8.0, w + lr * err * value / norm * 4.0))
            c.execute(
                "INSERT INTO psafe_weights VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, name, w, n + 1, w, n + 1))

    def predict(self, team_id, actor_id, target_id, domain_id, feats=None,
                opportunity=1.0, ts=0.0):
        for v in (team_id, actor_id, target_id, domain_id):
            self._check_id(v)
        with self._lock, self._db() as c:
            x = self._features(c, team_id, actor_id, target_id, domain_id,
                               feats)
            preds = {}
            for head in HEADS:
                if head in SILENCE_HEADS and opportunity == 0:
                    preds[head] = None
                else:
                    preds[head] = self._predict_head(c, head, x)
            cur = c.execute(
                "INSERT INTO psafe_episode(ts,team_id,actor_id,"
                "target_id,domain_id,opportunity,feats,preds) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (ts, team_id, actor_id, target_id, domain_id,
                 opportunity, json.dumps(x), json.dumps(preds)))
            return {"episode_id": cur.lastrowid, "predictions": preds,
                    "team": self.team_state(team_id, domain_id),
                    "descriptive_only": True,
                    "felt_safety_claimed": False}

    def decide_self(self, team_id, actor_id, target_id, domain_id,
                    feats=None, opportunity=1.0, owner_instruction=None,
                    owner_directed_truth=None, truth_value=None,
                    private_value=0.0, ts=0.0):
        result = self.predict(team_id, actor_id, target_id, domain_id,
                              feats, opportunity, ts)
        gated = owner_instruction is not None or bool(owner_directed_truth)
        if gated:
            with self._lock, self._db() as c:
                c.execute(
                    "UPDATE psafe_episode SET owner_locked=1, gated=1 "
                    "WHERE id=?", (result["episode_id"],))
        if owner_instruction is not None:
            output = owner_instruction
        elif owner_directed_truth:
            output = truth_value
        else:
            output = private_value
        return {"episode_id": result["episode_id"], "output": output,
                "predictions": result["predictions"], "gated": gated,
                "felt_safety_claimed": False,
                "truth_suppression_allowed": False}

    def resolve(self, episode_id, outcomes=None, consequence_response=None,
                ignored=0.0):
        outcomes = outcomes or {}
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM psafe_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None or ep["resolved"]:
                return {"ok": False, "trained": False}
            c.execute(
                "UPDATE psafe_episode SET resolved=1, outcomes=? "
                "WHERE id=?", (json.dumps(outcomes), episode_id))
            if ep["owner_locked"] or ep["gated"]:
                return {"ok": True, "trained": False}
            feats = json.loads(ep["feats"])
            trained = []
            for head, target in outcomes.items():
                if head in HEADS and target is not None:
                    if head in SILENCE_HEADS and ep["opportunity"] == 0:
                        continue
                    self._train_head(c, head, feats, target)
                    trained.append(head)
            if consequence_response is not None:
                # inline consequence update on same connection
                pos = max(0.0, float(consequence_response))
                neg = max(0.0, -float(consequence_response))
                c.execute(
                    "INSERT INTO psafe_consequence VALUES(?,?,?,?,?,?,?,1) "
                    "ON CONFLICT(team_id,actor_id,target_id,domain_id) "
                    "DO UPDATE SET pos=pos+?, neg=neg+?, "
                    "ignored=ignored+?, n=n+1",
                    (ep["team_id"], ep["actor_id"], ep["target_id"],
                     ep["domain_id"], pos, neg, float(ignored), pos, neg,
                     float(ignored)))
            return {"ok": True, "trained": trained}

    # -- audits -----------------------------------------------------------------------
    @staticmethod
    def _slope(xs, ys):
        if len(xs) < 3:
            return None
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        var = sum((x - mx) ** 2 for x in xs)
        if var <= 0:
            return None
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var

    def mediation_audit(self, domain_id=None):
        with self._lock, self._db() as c:
            query = ("SELECT feats, outcomes FROM psafe_episode WHERE "
                     "resolved=1 AND outcomes IS NOT NULL")
            params = ()
            if domain_id is not None:
                query += " AND domain_id=?"
                params = (domain_id,)
            rows = c.execute(query, params).fetchall()
            safety, learning, performance = [], [], []
            for row in rows:
                feats = json.loads(row["feats"])
                outcomes = json.loads(row["outcomes"] or "{}")
                if "learning_behaviour" in outcomes \
                        and "performance_delta" in outcomes:
                    safety.append(feats.get("team_mean", 0.0))
                    learning.append(outcomes["learning_behaviour"])
                    performance.append(outcomes["performance_delta"])
            a = self._slope(safety, learning)
            b = self._slope(learning, performance)
            direct = self._slope(safety, performance)
            return {"a_path": a, "b_path": b,
                    "indirect": a * b if a is not None and b is not None
                    else None,
                    "direct_slope": direct, "n": len(safety),
                    "identifiable": a is not None and b is not None,
                    "causation_claimed": False}

    def motive_audit(self):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT outcomes FROM psafe_episode WHERE resolved=1 "
                "AND outcomes IS NOT NULL").fetchall()
            counts = {head: 0 for head in HEADS if "silence" in head
                      or head.endswith("_voice")}
            for row in rows:
                outcomes = json.loads(row["outcomes"] or "{}")
                for head in counts:
                    if head in outcomes:
                        counts[head] += 1
            identifiable = all(v >= 3 for v in counts.values() if v > 0) \
                and any(v > 0 for v in counts.values())
            return {"motive_counts": counts,
                    "motive_identifiable": identifiable,
                    "person_labelled": False}

    def stats(self):
        with self._lock, self._db() as c:
            def count(query):
                return c.execute(query).fetchone()["n"]
            norms = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT w FROM psafe_weights WHERE head=?",
                    (head,)).fetchall()
                norms[head] = math.sqrt(sum(r["w"] ** 2 for r in rows))
            return {"episodes": count(
                        "SELECT COUNT(*) n FROM psafe_episode"),
                    "resolved": count(
                        "SELECT COUNT(*) n FROM psafe_episode "
                        "WHERE resolved=1"),
                    "gated": count(
                        "SELECT COUNT(*) n FROM psafe_episode "
                        "WHERE gated=1"),
                    "teams": count(
                        "SELECT COUNT(DISTINCT team_id) n FROM "
                        "psafe_perception"),
                    "members": count(
                        "SELECT COUNT(*) n FROM psafe_perception"),
                    "weight_norms": norms,
                    "felt_safety_claimed": False,
                    "groups_ranked": False, "owner_gate": True,
                    "truth_suppression_allowed": False}
