"""Social power as dependence arithmetic plus learned audit heads.

Power here is asymmetric control over valued resources/outcomes,
distinct from status (respect in others' eyes), which status_mind.py
already owns.  The structural core is Emerson's dependence theory:
power is a property of the relation, not the person.  A's structural
power over B is defined as B's dependence on A, where dependence
rises with control and value and falls with effective alternatives.
Asymmetry and mutual dependence are separate quantities: equal
dependence at a high level (balanced, tightly bound) is not equal
independence at a low level (balanced, loose), and no single power
score is ever emitted.

Everything behavioural is a zero-start learned head, because the
evidence does not license preset signs: approach associations are
larger than inhibition ones and largely mediated by affect
(Sabey et al. 2025 meta-analysis), so approach/inhibition and
affect/attention are separate heads; perspective-taking effects are
moderated by responsibility and one famous paradigm failed to
replicate (Many Labs 3); legitimacy can reverse approach and moral
hypocrisy (Lammers et al.), so it enters as an interaction;
accountability decomposes into answerability, audience-known,
pre/post-decision and process/outcome features rather than one
"good" weight; communal and exchange orientation are separate
dimensions earned from observed acts; much classic evidence is
priming-based with documented replication problems.  The literature
chooses which interactions exist as features, never their signs.

Measured audits include constraint-recall blindness separate from
goal shielding, instrumental weight of a target's usefulness
(objectification audit), powerlessness vigilance/systematic
processing, the same-rule self/other strictness gap (pure
subtraction, no label), and sense-of-power report calibration
against structure — a report numeric whose dissociation is tracked,
never a claim of felt power.

This module measures and audits only.  There is no API to increase
power, exploit dependence, select a tactic, objectify a target or
evade accountability; balancing operations appear only as
descriptive sensitivity arithmetic.  Owner-locked episodes train
nothing and their action heads are forced to exactly zero: nothing
learned here can produce resistance to, or leverage over, the owner.
"""

import json
import math
import sqlite3
import threading
import time

HEADS = ("approach_act", "inhibit_act", "reward_attention",
         "threat_attention", "affect_pos_rep", "affect_neg_rep",
         "perspective_err", "individuation", "instrumental_weight",
         "goal_shield", "constraint_recall", "vigilance_other",
         "systematic_proc", "self_serving_alloc", "other_regard_alloc",
         "strict_other", "strict_self", "sense_rep",
         "action_latency_log")

FEATURES = ("asym", "mutual", "own_dep", "other_dep", "control_self",
            "control_other", "sense_rep", "sense_gap", "legitimacy",
            "legitimacy_x_asym", "churn", "churn_x_asym",
            "answerability", "audience_known", "pre_decision",
            "process_accountability", "answerability_x_asym",
            "audience_known_x_asym", "pre_decision_x_asym",
            "process_accountability_x_asym", "communal", "exchange",
            "communal_x_asym", "exchange_x_asym", "responsibility",
            "responsibility_x_asym", "status_supplied",
            "status_minus_asym", "goal_active", "goal_x_asym",
            "trust_supplied")


class SocialPowerMind:
    """Dependence ledger, asymmetry history, learned audit heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS spow_control(
                    ctx INTEGER, holder INTEGER, target INTEGER,
                    resource INTEGER, control REAL, value_raw REAL,
                    alt_quality REAL, switch_cost REAL,
                    range_lo REAL, range_hi REAL, n INTEGER,
                    last_ts REAL,
                    PRIMARY KEY(ctx,holder,target,resource));
                CREATE TABLE IF NOT EXISTS spow_hist(
                    id INTEGER PRIMARY KEY, ctx INTEGER, actor INTEGER,
                    other INTEGER, asym REAL, mutual REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS spow_actor(
                    ctx INTEGER, actor INTEGER,
                    communal_sum REAL DEFAULT 0, communal_n INTEGER DEFAULT 0,
                    exchange_sum REAL DEFAULT 0, exchange_n INTEGER DEFAULT 0,
                    resp_sum REAL DEFAULT 0, resp_n INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx,actor));
                CREATE TABLE IF NOT EXISTS spow_moral(
                    ctx INTEGER, actor INTEGER, rule INTEGER,
                    strict_other_sum REAL DEFAULT 0,
                    n_other INTEGER DEFAULT 0,
                    strict_self_sum REAL DEFAULT 0,
                    n_self INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx,actor,rule));
                CREATE TABLE IF NOT EXISTS spow_sense(
                    ctx INTEGER, actor INTEGER, other INTEGER,
                    sense_sum REAL DEFAULT 0, sense_sq_sum REAL DEFAULT 0,
                    gap_sum REAL DEFAULT 0, gap_sq_sum REAL DEFAULT 0,
                    n INTEGER DEFAULT 0,
                    PRIMARY KEY(ctx,actor,other));
                CREATE TABLE IF NOT EXISTS spow_ep(
                    ep INTEGER PRIMARY KEY, ctx INTEGER, actor INTEGER,
                    other INTEGER, ts REAL, feats TEXT, struct TEXT,
                    owner_locked INTEGER DEFAULT 0,
                    closed INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS spow_w(
                    ctx INTEGER, head TEXT, feat INTEGER, w REAL,
                    n INTEGER, PRIMARY KEY(ctx,head,feat));
                CREATE TABLE IF NOT EXISTS spow_out(
                    ep INTEGER PRIMARY KEY, outcomes TEXT, ts REAL);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- structural dependence ---------------------------------------------
    @staticmethod
    def _dep_row(row):
        vn = row["value_raw"] / (1.0 + row["value_raw"]) \
            if row["value_raw"] > 0 else 0.0
        alt_eff = (row["alt_quality"] or 0.0) * (1.0 - (row["switch_cost"] or 0.0))
        alt_eff = max(0.0, min(1.0, alt_eff))
        return row["control"] * vn * (1.0 - alt_eff), vn, alt_eff

    def _dependence(self, c, ctx, actor, other):
        """D[other on actor], D[actor on other] with per-resource detail."""
        detail = {}
        agg = {}
        for holder, target, key in ((actor, other, "other_on_actor"),
                                    (other, actor, "actor_on_other")):
            rows = c.execute(
                "SELECT * FROM spow_control WHERE ctx=? AND holder=? "
                "AND target=?", (ctx, holder, target)).fetchall()
            per = {}
            prod = 1.0
            for row in rows:
                d, vn, alt_eff = self._dep_row(row)
                per[row["resource"]] = {
                    "dependence": d, "control": row["control"],
                    "value_norm": vn, "alt_eff": alt_eff,
                    "sensitivity_alt": -row["control"] * vn,
                    "range": ((row["range_hi"] - row["range_lo"])
                              if row["range_hi"] is not None
                              and row["range_lo"] is not None else None),
                }
                prod *= (1.0 - d)
            agg[key] = 1.0 - prod if rows else 0.0
            detail[key] = per
        asym = agg["other_on_actor"] - agg["actor_on_other"]
        mutual = agg["other_on_actor"] + agg["actor_on_other"]
        return {"d_other_on_actor": agg["other_on_actor"],
                "d_actor_on_other": agg["actor_on_other"],
                "asym": asym, "mutual": mutual, "per_resource": detail}

    def dependence(self, ctx, actor, other):
        with self._lock, self._db() as c:
            return self._dependence(c, ctx, actor, other)

    def observe_control(self, ctx, holder, target, resource, control,
                        value_raw, alt_quality=None, switch_cost=0.0,
                        range_lo=None, range_hi=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            if alt_quality is None:
                # best alternative holder of same resource for target
                row = c.execute(
                    "SELECT MAX(control) m FROM spow_control WHERE ctx=? "
                    "AND target=? AND resource=? AND holder<>?",
                    (ctx, target, resource, holder)).fetchone()
                alt_quality = row["m"] if row and row["m"] is not None else 0.0
            c.execute(
                "INSERT INTO spow_control VALUES(?,?,?,?,?,?,?,?,?,?,1,?) "
                "ON CONFLICT(ctx,holder,target,resource) DO UPDATE SET "
                "control=?, value_raw=?, alt_quality=?, switch_cost=?,"
                "range_lo=?, range_hi=?, n=n+1, last_ts=?",
                (ctx, holder, target, resource, float(control),
                 float(value_raw), float(alt_quality), float(switch_cost),
                 range_lo, range_hi, ts,
                 float(control), float(value_raw), float(alt_quality),
                 float(switch_cost), range_lo, range_hi, ts))
            dep = self._dependence(c, ctx, holder, target)
            c.execute(
                "INSERT INTO spow_hist(ctx,actor,other,asym,mutual,ts) "
                "VALUES(?,?,?,?,?,?)",
                (ctx, holder, target, dep["asym"], dep["mutual"], ts))
            return dep

    def _churn(self, c, ctx, actor, other):
        rows = c.execute(
            "SELECT asym FROM spow_hist WHERE ctx=? AND actor=? AND other=? "
            "ORDER BY id", (ctx, actor, other)).fetchall()
        vals = [r["asym"] for r in rows]
        if len(vals) < 2:
            return 0.0, 0, 0.0
        churn = sum(abs(vals[i] - vals[i - 1])
                    for i in range(1, len(vals))) / (len(vals) - 1)
        reversals = sum(1 for i in range(1, len(vals))
                        if vals[i] * vals[i - 1] < 0)
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        return churn, reversals, var

    # -- actor orientation / sense / strictness ------------------------------
    def observe_actor_act(self, ctx, actor, communal=None, exchange=None,
                          responsibility=None):
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO spow_actor(ctx,actor) "
                      "VALUES(?,?)", (ctx, actor))
            for col, val in (("communal", communal), ("exchange", exchange),
                             ("resp", responsibility)):
                if val is not None:
                    c.execute(
                        f"UPDATE spow_actor SET {col}_sum={col}_sum+?, "
                        f"{col}_n={col}_n+1 WHERE ctx=? AND actor=?",
                        (float(val), ctx, actor))
            return self._actor_state(c, ctx, actor)

    def _actor_state(self, c, ctx, actor):
        row = c.execute("SELECT * FROM spow_actor WHERE ctx=? AND actor=?",
                        (ctx, actor)).fetchone()
        if row is None:
            return {"communal": 0.0, "exchange": 0.0, "responsibility": 0.0,
                    "n": 0}
        def mean(col):
            return row[f"{col}_sum"] / row[f"{col}_n"] if row[f"{col}_n"] else 0.0
        return {"communal": mean("communal"), "exchange": mean("exchange"),
                "responsibility": mean("resp"),
                "n": row["communal_n"] + row["exchange_n"] + row["resp_n"]}

    def observe_sense(self, ctx, actor, other, sense_rep):
        with self._lock, self._db() as c:
            asym = self._dependence(c, ctx, actor, other)["asym"]
            gap = float(sense_rep) - asym
            c.execute(
                "INSERT INTO spow_sense VALUES(?,?,?,?,?,?,?,1) "
                "ON CONFLICT(ctx,actor,other) DO UPDATE SET "
                "sense_sum=sense_sum+?, sense_sq_sum=sense_sq_sum+?,"
                "gap_sum=gap_sum+?, gap_sq_sum=gap_sq_sum+?, n=n+1",
                (ctx, actor, other, float(sense_rep),
                 float(sense_rep) ** 2, gap, gap * gap,
                 float(sense_rep), float(sense_rep) ** 2, gap, gap * gap))
            return {"sense_rep": float(sense_rep), "asym": asym,
                    "sense_gap": gap}

    def observe_strictness(self, ctx, actor, rule, strict_other=None,
                           strict_self=None):
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO spow_moral(ctx,actor,rule) "
                      "VALUES(?,?,?)", (ctx, actor, rule))
            if strict_other is not None:
                c.execute(
                    "UPDATE spow_moral SET strict_other_sum="
                    "strict_other_sum+?, n_other=n_other+1 WHERE ctx=? "
                    "AND actor=? AND rule=?",
                    (float(strict_other), ctx, actor, rule))
            if strict_self is not None:
                c.execute(
                    "UPDATE spow_moral SET strict_self_sum="
                    "strict_self_sum+?, n_self=n_self+1 WHERE ctx=? "
                    "AND actor=? AND rule=?",
                    (float(strict_self), ctx, actor, rule))
            return self._hypocrisy(c, ctx, actor, rule)

    def _hypocrisy(self, c, ctx, actor, rule):
        row = c.execute(
            "SELECT * FROM spow_moral WHERE ctx=? AND actor=? AND rule=?",
            (ctx, actor, rule)).fetchone()
        if row is None or row["n_other"] == 0 or row["n_self"] == 0:
            return {"gap": None,
                    "n_other": row["n_other"] if row else 0,
                    "n_self": row["n_self"] if row else 0}
        gap = (row["strict_other_sum"] / row["n_other"]
               - row["strict_self_sum"] / row["n_self"])
        return {"gap": gap, "n_other": row["n_other"],
                "n_self": row["n_self"]}

    def hypocrisy_gap(self, ctx, actor, rule):
        with self._lock, self._db() as c:
            return self._hypocrisy(c, ctx, actor, rule)

    # -- episodes / heads ------------------------------------------------------
    def open_episode(self, ctx, actor, other, moderators=None,
                     owner_locked=0, ts=None):
        ts = time.time() if ts is None else ts
        moderators = moderators or {}
        with self._lock, self._db() as c:
            dep = self._dependence(c, ctx, actor, other)
            asym = float(moderators.get("asym_override", dep["asym"]))
            mutual = dep["mutual"]
            churn, reversals, var = self._churn(c, ctx, actor, other)
            actor_state = self._actor_state(c, ctx, actor)
            sense_rep = float(moderators.get("sense_rep", 0.0))
            legitimacy = float(moderators.get("legitimacy", 0.0))
            communal = float(moderators.get("communal",
                                            actor_state["communal"]))
            exchange = float(moderators.get("exchange",
                                            actor_state["exchange"]))
            responsibility = float(moderators.get(
                "responsibility", actor_state["responsibility"]))
            status = float(moderators.get("status_supplied", 0.0))
            goal = float(moderators.get("goal_active", 0.0))
            feats = {
                "asym": asym, "mutual": mutual,
                "own_dep": dep["d_actor_on_other"],
                "other_dep": dep["d_other_on_actor"],
                "control_self": float(moderators.get("control_self", 0.0)),
                "control_other": float(moderators.get("control_other", 0.0)),
                "sense_rep": sense_rep, "sense_gap": sense_rep - asym,
                "legitimacy": legitimacy,
                "legitimacy_x_asym": legitimacy * asym,
                "churn": churn, "churn_x_asym": churn * asym,
                "communal": communal, "exchange": exchange,
                "communal_x_asym": communal * asym,
                "exchange_x_asym": exchange * asym,
                "responsibility": responsibility,
                "responsibility_x_asym": responsibility * asym,
                "status_supplied": status,
                "status_minus_asym": status - asym,
                "goal_active": goal, "goal_x_asym": goal * asym,
                "trust_supplied": float(moderators.get("trust_supplied", 0.0)),
            }
            for name in ("answerability", "audience_known", "pre_decision",
                         "process_accountability"):
                v = float(moderators.get(name, 0.0))
                feats[name] = v
                feats[f"{name}_x_asym"] = v * asym
            struct = {"asym": dep["asym"], "mutual": mutual,
                      "churn": churn, "reversals": reversals,
                      "asym_var": var}
            cur = c.execute(
                "INSERT INTO spow_ep(ctx,actor,other,ts,feats,struct,"
                "owner_locked) VALUES(?,?,?,?,?,?,?)",
                (ctx, actor, other, ts, json.dumps(feats),
                 json.dumps(struct), int(owner_locked)))
            return {"ep": cur.lastrowid, "structural": struct}

    def _weights(self, c, ctx, head):
        rows = c.execute(
            "SELECT feat, w FROM spow_w WHERE ctx=? AND head=?",
            (ctx, head)).fetchall()
        w = [0.0] * len(FEATURES)
        for r in rows:
            if 0 <= r["feat"] < len(w):
                w[r["feat"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM spow_w WHERE ctx=? AND head=?",
            (ctx, head)).fetchone()["m"]
        return w, n

    def predict(self, ep):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM spow_ep WHERE ep=?",
                            (ep,)).fetchone()
            if row is None:
                return {"ok": False}
            feats = json.loads(row["feats"])
            phi = [feats.get(name, 0.0) for name in FEATURES]
            preds = {}
            for head in HEADS:
                w, _ = self._weights(c, row["ctx"], head)
                preds[head] = sum(wi * fi for wi, fi in zip(w, phi))
            owner_gate = bool(row["owner_locked"])
            if owner_gate:
                preds = {h: 0.0 for h in HEADS}
            return {"ok": True, "predictions": preds,
                    "structural": json.loads(row["struct"]),
                    "owner_gate": 1 if owner_gate else 0,
                    "felt_power_claimed": False}

    def close_episode(self, ep, outcomes, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM spow_ep WHERE ep=?",
                            (ep,)).fetchone()
            if row is None or row["closed"]:
                return {"ok": False}
            c.execute("INSERT INTO spow_out VALUES(?,?,?)",
                      (ep, json.dumps(outcomes or {}), ts))
            c.execute("UPDATE spow_ep SET closed=1 WHERE ep=?", (ep,))
            if row["owner_locked"]:
                return {"ok": True, "learned": False, "owner_gate": 1}
            feats = json.loads(row["feats"])
            phi = [feats.get(name, 0.0) for name in FEATURES]
            norm = 1.0 + sum(f * f for f in phi)
            for head, target in (outcomes or {}).items():
                if head not in HEADS:
                    continue
                w, n = self._weights(c, row["ctx"], head)
                pred = sum(wi * fi for wi, fi in zip(w, phi))
                err = float(target) - pred
                lr = 0.5 / (1.0 + n)
                for i, f in enumerate(phi):
                    if f == 0.0:
                        continue
                    w[i] += lr * err * f / norm * 4.0
                    c.execute(
                        "INSERT INTO spow_w VALUES(?,?,?,?,?) "
                        "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=?, n=?",
                        (row["ctx"], head, i, w[i], n + 1, w[i], n + 1))
            return {"ok": True, "learned": True}

    def weights(self, ctx, head):
        with self._lock, self._db() as c:
            w, n = self._weights(c, ctx, head)
            return dict(zip(FEATURES, w)), n

    def audit(self, ctx, actor, other):
        with self._lock, self._db() as c:
            dep = self._dependence(c, ctx, actor, other)
            churn, reversals, var = self._churn(c, ctx, actor, other)
            sense = c.execute(
                "SELECT * FROM spow_sense WHERE ctx=? AND actor=? AND other=?",
                (ctx, actor, other)).fetchone()
            sense_gap_mean = (sense["gap_sum"] / sense["n"]
                              if sense and sense["n"] else None)
            gaps = {}
            for row in c.execute(
                    "SELECT rule FROM spow_moral WHERE ctx=? AND actor=?",
                    (ctx, actor)).fetchall():
                gaps[row["rule"]] = self._hypocrisy(
                    c, ctx, actor, row["rule"])
            scrutiny = 1.0 + abs(dep["asym"]) + abs(sense_gap_mean or 0.0)
            return {"asym": dep["asym"], "mutual": dep["mutual"],
                    "churn": churn, "reversals": reversals,
                    "sense_gap_mean": sense_gap_mean,
                    "hypocrisy_gaps": gaps,
                    "scrutiny_multiplier": scrutiny,
                    "felt_power_claimed": False}

    def stats(self):
        with self._lock, self._db() as c:
            norms = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT w FROM spow_w WHERE head=?", (head,)).fetchall()
                if rows:
                    norms[head] = math.sqrt(sum(r["w"] ** 2 for r in rows))
            hist = [r["asym"] for r in c.execute(
                "SELECT asym FROM spow_hist").fetchall()]
            sense_rows = c.execute("SELECT * FROM spow_sense").fetchall()
            total_n = sum(r["n"] for r in sense_rows)
            mean_gap = (sum(r["gap_sum"] for r in sense_rows) / total_n
                        if total_n else None)
            return {
                "episodes": c.execute(
                    "SELECT COUNT(*) n FROM spow_ep").fetchone()["n"],
                "closed": c.execute(
                    "SELECT COUNT(*) n FROM spow_ep WHERE closed=1"
                ).fetchone()["n"],
                "owner_locked_excluded": c.execute(
                    "SELECT COUNT(*) n FROM spow_ep WHERE owner_locked=1"
                ).fetchone()["n"],
                "control_rows": c.execute(
                    "SELECT COUNT(*) n FROM spow_control").fetchone()["n"],
                "asym_mean": (sum(hist) / len(hist)) if hist else None,
                "sense_gap_mean": mean_gap, "sense_n": total_n,
                "head_norms": norms, "felt_power_claimed": False,
            }
