"""Shared reality: perceived commonality state, tuning measured not enacted.

Shared reality is perceived commonality of inner states about a
target, requiring commonality, a target, appropriate motivation and
experienced successful connection (Echterhoff, Higgins & Levine
2009), at the intersection of epistemic and relational motives.
Message tuning to an audience is robust; the saying-is-believing
memory bias is conditional — it follows successful connection,
in-group or epistemically authoritative audiences, and shared-
reality goals, and shrinks under politeness/incentive/entertainment
goals.  Generalized shared reality (SR-G) accumulates across targets
with a partner and predicts certainty and continuation proxies;
transfer to new targets needs prior commonality and similarity.
Common ground (mutually taken-for-granted knowledge) is a different
quantity, owned by conversation.py; joint attention (co-orienting)
is different from shared attention (awareness of attending
together), and only the perceived-we state feeds shared reality.
False consensus is measured as a residual after a rational
self-as-sample baseline; pluralistic ignorance stays in
social_norms.py.

Honesty gate, structural: tuning is measured, never enacted as
belief or memory change.  This module has no belief-write API; the
private anchor is returned unchanged and measured drift is recorded
as contamination for false_memory/source-monitor ledgers to
adjudicate.  An owner position, or a truth claim, locks the allowed
message verbatim above every head.  No felt closeness is claimed;
outcomes are observed behavioural proxies.  All learned heads are
zero-start: literature signs are predictions to be re-earned from
lived outcomes, only definitional operators are structural.
"""

import json
import math
import sqlite3
import threading
import time

HEADS = {
    "seek": ["uncertainty", "relational", "uncertainty_x_relational",
             "srg", "expected_divergence", "const"],
    "drift_risk": ["tune", "pc", "auth", "success", "uncertainty",
                   "relational", "goal_incentive", "goal_entertainment",
                   "goal_demand", "group_pc", "tune_x_auth",
                   "tune_x_success", "const"],
    "certainty": ["pc", "srg", "divergence", "auth", "success", "const"],
    "continuation": ["pc", "srg", "success", "divergence", "const"],
    "disagree_cost": ["srg_before", "divergence", "pc_drop",
                      "uncertainty", "relational", "srg_x_divergence",
                      "const"],
    "reaffirm": ["srg_before", "pc_drop", "relational", "const"],
    "ground_cost": ["divergence", "srg", "pc", "channel_cost", "const"],
    "transfer": ["srg", "target_similarity", "group_pc", "const"],
    "prevalence": ["own_strength", "log_sample_n", "group_pc", "srg",
                   "const"],
}


def _sgn(x):
    return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)


class SharedRealityMind:
    """Perceived commonality, SR-G, tuning-drift measurement."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS sreal_episode(
                    id INTEGER PRIMARY KEY, partner_id INTEGER,
                    target_id INTEGER, group_id INTEGER,
                    domain_id INTEGER, ts REAL, own0 REAL, aud REAL,
                    msg REAL, recall REAL, success REAL,
                    uncertainty REAL, relational REAL, auth_snap REAL,
                    pc REAL, tune REAL, srg_before REAL, drift REAL,
                    goal_incentive REAL, goal_entertainment REAL,
                    goal_demand REAL, channel_cost REAL,
                    group_pc REAL, resolved INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sreal_dyad(
                    partner_id INTEGER PRIMARY KEY,
                    agree_mass REAL DEFAULT 0, disagree_mass REAL DEFAULT 0,
                    n_ep INTEGER DEFAULT 0, last_ts REAL);
                CREATE TABLE IF NOT EXISTS sreal_target(
                    partner_id INTEGER, target_id INTEGER,
                    pc_last REAL, mass REAL DEFAULT 0,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(partner_id, target_id));
                CREATE TABLE IF NOT EXISTS sreal_group(
                    group_id INTEGER PRIMARY KEY,
                    agree_mass REAL DEFAULT 0, disagree_mass REAL DEFAULT 0,
                    n_ep INTEGER DEFAULT 0, last_ts REAL);
                CREATE TABLE IF NOT EXISTS sreal_group_src(
                    group_id INTEGER, partner_id INTEGER,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(group_id, partner_id));
                CREATE TABLE IF NOT EXISTS sreal_authority(
                    partner_id INTEGER, domain_id INTEGER,
                    a REAL DEFAULT 0, b REAL DEFAULT 0,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(partner_id, domain_id));
                CREATE TABLE IF NOT EXISTS sreal_attention(
                    partner_id INTEGER, target_id INTEGER,
                    co_mass REAL DEFAULT 0, we_mass REAL DEFAULT 0,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(partner_id, target_id));
                CREATE TABLE IF NOT EXISTS sreal_prevalence(
                    id INTEGER PRIMARY KEY, group_id INTEGER,
                    target_id INTEGER, own REAL, p_est REAL,
                    k REAL, n REAL, p_rat REAL, fc REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS sreal_owner(
                    target_id INTEGER PRIMARY KEY, value REAL);
                CREATE TABLE IF NOT EXISTS sreal_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- learned heads -------------------------------------------------------
    def _predict_head(self, c, head, feats):
        rows = c.execute("SELECT feat, w FROM sreal_w WHERE head=?",
                         (head,)).fetchall()
        return sum(r["w"] * feats.get(r["feat"], 0.0) for r in rows)

    def _train_head(self, c, head, feats, target):
        names = HEADS[head]
        x = [feats.get(name, 0.0) for name in names]
        rows = {r["feat"]: (r["w"], r["n"]) for r in c.execute(
            "SELECT feat, w, n FROM sreal_w WHERE head=?",
            (head,)).fetchall()}
        w = [rows.get(name, (0.0, 0))[0] for name in names]
        n = max((nn for _, nn in rows.values()), default=0)
        pred = sum(wi * xi for wi, xi in zip(w, x))
        err = float(target) - pred
        norm = 1.0 + sum(xi * xi for xi in x)
        for i, name in enumerate(names):
            if x[i] == 0.0:
                continue
            w[i] += 0.5 * err * x[i] / norm * 2.0
            c.execute(
                "INSERT INTO sreal_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, name, w[i], n + 1, w[i], n + 1))
        return pred

    # -- state helpers ---------------------------------------------------------
    def _dyad(self, c, partner_id):
        row = c.execute("SELECT * FROM sreal_dyad WHERE partner_id=?",
                        (partner_id,)).fetchone()
        if row is None:
            return {"srg": 0.0, "confidence": 0.0, "n_ep": 0,
                    "agree_mass": 0.0, "disagree_mass": 0.0}
        mass = row["agree_mass"] + row["disagree_mass"]
        return {"srg": row["agree_mass"] / mass if mass > 0 else 0.0,
                "confidence": mass / (mass + 1.0), "n_ep": row["n_ep"],
                "agree_mass": row["agree_mass"],
                "disagree_mass": row["disagree_mass"]}

    def _group_pc(self, c, group_id):
        if group_id is None:
            return 0.0
        row = c.execute("SELECT * FROM sreal_group WHERE group_id=?",
                        (group_id,)).fetchone()
        if row is None:
            return 0.0
        mass = row["agree_mass"] + row["disagree_mass"]
        return row["agree_mass"] / mass if mass > 0 else 0.0

    def _authority(self, c, partner_id, domain_id):
        if domain_id is None:
            return 0.0
        row = c.execute(
            "SELECT * FROM sreal_authority WHERE partner_id=? AND domain_id=?",
            (partner_id, domain_id)).fetchone()
        if row is None or row["n"] == 0:
            return 0.0
        return (row["a"] / (row["a"] + row["b"])) * (row["n"] / (row["n"] + 1.0))

    def _add_mass(self, c, partner_id, pc, success, ts):
        c.execute(
            "INSERT INTO sreal_dyad VALUES(?,?,?,1,?) "
            "ON CONFLICT(partner_id) DO UPDATE SET "
            "agree_mass=agree_mass+?, disagree_mass=disagree_mass+?,"
            "n_ep=n_ep+1, last_ts=?",
            (partner_id, pc * success, (1 - pc) * success, ts,
             pc * success, (1 - pc) * success, ts))

    # -- API ---------------------------------------------------------------------
    def set_owner_position(self, target_id, value):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO sreal_owner VALUES(?,?) "
                "ON CONFLICT(target_id) DO UPDATE SET value=?",
                (int(target_id), float(value), float(value)))
        return {"ok": True}

    def verify_audience(self, partner_id, domain_id, correct):
        with self._lock, self._db() as c:
            a = 1.0 if correct else 0.0
            b = 0.0 if correct else 1.0
            c.execute(
                "INSERT INTO sreal_authority VALUES(?,?,?,?,1) "
                "ON CONFLICT(partner_id,domain_id) DO UPDATE SET "
                "a=a+?, b=b+?, n=n+1",
                (int(partner_id), int(domain_id), a, b, a, b))
            return {"authority": self._authority(c, partner_id, domain_id)}

    def observe_episode(self, partner_id, target_id, own0, aud, msg,
                        success, uncertainty=0.0, relational=0.0,
                        group_id=None, domain_id=None, goal_incentive=0.0,
                        goal_entertainment=0.0, goal_demand=0.0,
                        channel_cost=0.0, truth_claim=False, ts=0.0):
        own0, aud, msg = float(own0), float(aud), float(msg)
        success = float(success)
        pc = 1.0 - abs(own0 - aud) / 2.0
        denom = abs(own0 - aud)
        tune = ((denom - abs(msg - aud)) / (denom + 1e-9)
                if denom > 0 else 0.0)
        with self._lock, self._db() as c:
            srg_before = self._dyad(c, partner_id)["srg"]
            auth = self._authority(c, partner_id, domain_id)
            group_pc = self._group_pc(c, group_id)
            feats = {"tune": tune, "pc": pc, "auth": auth,
                     "success": success, "uncertainty": float(uncertainty),
                     "relational": float(relational),
                     "goal_incentive": float(goal_incentive),
                     "goal_entertainment": float(goal_entertainment),
                     "goal_demand": float(goal_demand),
                     "group_pc": group_pc, "tune_x_auth": tune * auth,
                     "tune_x_success": tune * success, "const": 1.0}
            drift_risk = self._predict_head(c, "drift_risk", feats)
            cur = c.execute(
                "INSERT INTO sreal_episode(partner_id,target_id,group_id,"
                "domain_id,ts,own0,aud,msg,success,uncertainty,relational,"
                "auth_snap,pc,tune,srg_before,goal_incentive,"
                "goal_entertainment,goal_demand,channel_cost,group_pc) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (partner_id, target_id, group_id, domain_id, ts, own0, aud,
                 msg, success, float(uncertainty), float(relational), auth,
                 pc, tune, srg_before, float(goal_incentive),
                 float(goal_entertainment), float(goal_demand),
                 float(channel_cost), group_pc))
            ep_id = cur.lastrowid
            # successful connection only adds SR mass (structural)
            self._add_mass(c, partner_id, pc, success, ts)
            c.execute(
                "INSERT INTO sreal_target VALUES(?,?,?,?,1) "
                "ON CONFLICT(partner_id,target_id) DO UPDATE SET "
                "pc_last=?, mass=mass+?, n=n+1",
                (partner_id, target_id, pc, success, pc, success))
            if group_id is not None:
                src = c.execute(
                    "SELECT n FROM sreal_group_src WHERE group_id=? AND "
                    "partner_id=?", (group_id, partner_id)).fetchone()
                prior = src["n"] if src else 0
                weight = success / (1.0 + prior)
                c.execute(
                    "INSERT INTO sreal_group VALUES(?,?,?,1,?) "
                    "ON CONFLICT(group_id) DO UPDATE SET "
                    "agree_mass=agree_mass+?, disagree_mass=disagree_mass+?,"
                    "n_ep=n_ep+1, last_ts=?",
                    (group_id, pc * weight, (1 - pc) * weight, ts,
                     pc * weight, (1 - pc) * weight, ts))
                c.execute(
                    "INSERT INTO sreal_group_src VALUES(?,?,1) "
                    "ON CONFLICT(group_id,partner_id) DO UPDATE SET n=n+1",
                    (group_id, partner_id))
            owner = c.execute(
                "SELECT value FROM sreal_owner WHERE target_id=?",
                (target_id,)).fetchone()
            if owner is not None:
                tuning_allowed, allowed_msg = False, owner["value"]
            elif truth_claim:
                tuning_allowed, allowed_msg = False, own0
            else:
                tuning_allowed, allowed_msg = True, msg
            return {"episode_id": ep_id, "pc": pc, "tune": tune,
                    "srg_before": srg_before,
                    "srg_after": self._dyad(c, partner_id)["srg"],
                    "drift_risk": drift_risk, "private_anchor": own0,
                    "belief_changed": False,
                    "tuning_allowed": tuning_allowed,
                    "allowed_msg": allowed_msg}

    def _episode_feats(self, ep):
        divergence = abs(ep["own0"] - ep["aud"]) / 2.0
        return {
            "tune": ep["tune"], "pc": ep["pc"], "auth": ep["auth_snap"],
            "success": ep["success"], "uncertainty": ep["uncertainty"],
            "relational": ep["relational"],
            "goal_incentive": ep["goal_incentive"],
            "goal_entertainment": ep["goal_entertainment"],
            "goal_demand": ep["goal_demand"], "group_pc": ep["group_pc"],
            "tune_x_auth": ep["tune"] * ep["auth_snap"],
            "tune_x_success": ep["tune"] * ep["success"],
            "srg": ep["srg_before"], "srg_before": ep["srg_before"],
            "divergence": divergence,
            "pc_drop": max(0.0, ep["srg_before"] - ep["pc"]),
            "srg_x_divergence": ep["srg_before"] * divergence,
            "channel_cost": ep["channel_cost"], "const": 1.0,
        }

    def resolve_recall(self, episode_id, recall):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM sreal_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None or ep["resolved"]:
                return {"ok": False, "trained": False}
            drift = (float(recall) - ep["own0"]) * _sgn(ep["aud"] - ep["own0"])
            self._train_head(c, "drift_risk", self._episode_feats(ep), drift)
            c.execute(
                "UPDATE sreal_episode SET recall=?, drift=?, resolved=1 "
                "WHERE id=?", (float(recall), drift, episode_id))
            return {"ok": True, "trained": True, "drift": drift,
                    "private_anchor": ep["own0"], "belief_changed": False}

    def resolve_outcomes(self, episode_id, certainty_delta=None,
                         continuation=None, disagree_cost=None,
                         reaffirm=None, ground_effort=None):
        mapping = {"certainty": certainty_delta,
                   "continuation": continuation,
                   "disagree_cost": disagree_cost, "reaffirm": reaffirm,
                   "ground_cost": ground_effort}
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM sreal_episode WHERE id=?",
                           (episode_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            feats = self._episode_feats(ep)
            trained = []
            for head, target in mapping.items():
                if target is not None:
                    self._train_head(c, head, feats, float(target))
                    trained.append(head)
            return {"ok": True, "trained": trained}

    def predict_outcomes(self, partner_id, target_id, own0=0.0, aud=0.0,
                         uncertainty=0.0, relational=0.0, group_id=None,
                         domain_id=None, channel_cost=0.0):
        with self._lock, self._db() as c:
            pc = 1.0 - abs(float(own0) - float(aud)) / 2.0
            divergence = abs(float(own0) - float(aud)) / 2.0
            srg = self._dyad(c, partner_id)["srg"]
            feats = {"pc": pc, "srg": srg, "srg_before": srg,
                     "divergence": divergence,
                     "pc_drop": max(0.0, srg - pc),
                     "srg_x_divergence": srg * divergence,
                     "auth": self._authority(c, partner_id, domain_id),
                     "success": 1.0, "uncertainty": float(uncertainty),
                     "relational": float(relational),
                     "channel_cost": float(channel_cost), "const": 1.0}
            return {head: self._predict_head(c, head, feats)
                    for head in ("certainty", "continuation",
                                 "disagree_cost", "reaffirm", "ground_cost")}

    def seek_score(self, partner_id, uncertainty, relational,
                   expected_divergence=0.0):
        with self._lock, self._db() as c:
            feats = {"uncertainty": float(uncertainty),
                     "relational": float(relational),
                     "uncertainty_x_relational":
                         float(uncertainty) * float(relational),
                     "srg": self._dyad(c, partner_id)["srg"],
                     "expected_divergence": float(expected_divergence),
                     "const": 1.0}
            return self._predict_head(c, "seek", feats)

    def resolve_seek(self, partner_id, uncertainty, relational, initiated,
                     expected_divergence=0.0):
        with self._lock, self._db() as c:
            feats = {"uncertainty": float(uncertainty),
                     "relational": float(relational),
                     "uncertainty_x_relational":
                         float(uncertainty) * float(relational),
                     "srg": self._dyad(c, partner_id)["srg"],
                     "expected_divergence": float(expected_divergence),
                     "const": 1.0}
            self._train_head(c, "seek", feats, float(initiated))
            return {"ok": True}

    def dyad_state(self, partner_id):
        with self._lock, self._db() as c:
            state = self._dyad(c, partner_id)
            state["n_targets"] = c.execute(
                "SELECT COUNT(*) n FROM sreal_target WHERE partner_id=?",
                (partner_id,)).fetchone()["n"]
            state["felt_closeness"] = False
            state["shared_reality_feature"] = state["srg"] * state["confidence"]
            return state

    def group_state(self, group_id):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM sreal_group WHERE group_id=?",
                            (group_id,)).fetchone()
            if row is None:
                return {"group_pc": 0.0, "confidence": 0.0, "n_ep": 0,
                        "felt_closeness": False}
            mass = row["agree_mass"] + row["disagree_mass"]
            return {"group_pc": row["agree_mass"] / mass if mass else 0.0,
                    "confidence": mass / (mass + 1.0), "n_ep": row["n_ep"],
                    "felt_closeness": False}

    def predict_transfer(self, partner_id, target_similarity, group_id=None):
        with self._lock, self._db() as c:
            feats = {"srg": self._dyad(c, partner_id)["srg"],
                     "target_similarity": float(target_similarity),
                     "group_pc": self._group_pc(c, group_id), "const": 1.0}
            return self._predict_head(c, "transfer", feats)

    def observe_attention(self, partner_id, target_id, co_attending,
                          perceived_we, success=1.0, ts=0.0):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO sreal_attention VALUES(?,?,?,?,1) "
                "ON CONFLICT(partner_id,target_id) DO UPDATE SET "
                "co_mass=co_mass+?, we_mass=we_mass+?, n=n+1",
                (partner_id, target_id, float(co_attending),
                 float(perceived_we), float(co_attending),
                 float(perceived_we)))
            # only perceived-we with successful connection feeds SR mass
            if perceived_we and success:
                self._add_mass(c, partner_id, float(perceived_we),
                               float(success), ts)
            return self.attention_state(partner_id, target_id)

    def attention_state(self, partner_id, target_id):
        with self._lock, self._db() as c:
            row = c.execute(
                "SELECT * FROM sreal_attention WHERE partner_id=? AND "
                "target_id=?", (partner_id, target_id)).fetchone()
            if row is None or row["n"] == 0:
                return {"co_rate": 0.0, "we_rate": 0.0, "gap": 0.0, "n": 0}
            co = row["co_mass"] / row["n"]
            we = row["we_mass"] / row["n"]
            return {"co_rate": co, "we_rate": we, "gap": we - co,
                    "n": row["n"]}

    def estimate_prevalence(self, group_id, target_id, own, p_est, k, n,
                            ts=0.0):
        own01 = 1.0 if own else 0.0
        p_rat = (float(k) + own01 + 1.0) / (float(n) + 2.0)
        fc = (float(p_est) - p_rat) * (2 * own01 - 1)
        with self._lock, self._db() as c:
            feats = {"own_strength": abs(float(own)),
                     "log_sample_n": math.log1p(float(n)),
                     "group_pc": self._group_pc(c, group_id),
                     "srg": 0.0, "const": 1.0}
            predicted = self._predict_head(c, "prevalence", feats)
            self._train_head(c, "prevalence", feats, fc)
            c.execute(
                "INSERT INTO sreal_prevalence(group_id,target_id,own,p_est,"
                "k,n,p_rat,fc,ts) VALUES(?,?,?,?,?,?,?,?,?)",
                (group_id, target_id, float(own), float(p_est), float(k),
                 float(n), p_rat, fc, ts))
            return {"p_rat": p_rat, "fc": fc, "predicted_fc": predicted}

    def stats(self):
        with self._lock, self._db() as c:
            def count(table):
                return c.execute(
                    f"SELECT COUNT(*) n FROM {table}").fetchone()["n"]
            head_n = {}
            for head in HEADS:
                row = c.execute(
                    "SELECT COALESCE(MAX(n),0) m FROM sreal_w WHERE head=?",
                    (head,)).fetchone()
                head_n[head] = row["m"]
            return {"episodes": count("sreal_episode"),
                    "dyads": count("sreal_dyad"),
                    "groups": count("sreal_group"),
                    "prevalence": count("sreal_prevalence"),
                    "head_n": head_n, "felt": False,
                    "felt_closeness": False, "belief_write_api": False,
                    "owner_gate": True}
