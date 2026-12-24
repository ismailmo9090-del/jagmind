"""Mental contrasting with implementation intentions, learned not preset.

Fantasy Realization Theory separates operations by order, not by
positivity: indulging is desired future only, dwelling is present
reality only, mental contrasting is future first then the reality
standing in its way, and reverse contrasting does not produce the
same expectancy-dependent associations.  Positive fantasy alone
predicts less effort; contrasting makes expectancy relevant, raising
commitment when expectancy is high and weakening it, even releasing
the wish before costly attempts, when expectancy is low.  It does
not mainly change expectancy itself.  Energization in humans is a
measured mediator; here only a caller-supplied mobilisation proxy is
stored, never a felt claim.  MCII effects are small-to-moderate and
bias/context sensitive (meta-analytic g about 0.34, smaller after
bias correction), and implementation intentions are likewise smaller
than the famous d=0.65 (bias-corrected d about 0.15 in the largest
synthesis), larger with contingent if-then format, commitment and
rehearsal.  Plans amplify commitment, they do not create it.  A plan
whose cue is the identified obstacle is coping planning by identity;
an opportunity-cued plan is action planning.

Audit note: hope.contrast used a preset multiplier that always
boosted contrasting even at low expectancy, the wrong sign
structure, and goals.if_then was a hit counter with preset strength.
This module replaces those dynamics with learned heads while hope
pathways/agency remain numeric inputs.  Release is a continuous
advisory bid, never automatic abandonment.

Structural: order sign and contrast operator, fantasy/dwelling
loads, coping identity, specificity/distinctiveness geometry,
cosine cue match, count rates, match-scaling of the enactment bid,
association bookkeeping, owner override.  Learned, zero-start:
whether contrasting helps this mind, the expectancy interaction,
fantasy effects, mobilisation response, every plan-quality,
commitment, rehearsal, dilution and polarity effect on enactment,
obstacle blocking, persist value.  Owner-directive episodes never
train the heads, and owner-locked plans cannot be deactivated here.
"""

import json
import math
import sqlite3
import threading

EP_FEATURES = ("bias", "expectancy_c", "value", "commitment_before",
               "contrast_op", "contrast_x_expectancy", "contrast_x_value",
               "fantasy_load", "fantasy_x_expectancy", "dwelling_load",
               "reverse_op", "vivid_mean", "obstacle_controllability",
               "obstacle_predictability", "obstacle_surmountability",
               "practical_constraint", "guidance",
               "assoc_future_reality", "assoc_reality_action")
ENACT_FEATURES = ("bias", "match", "spec_cue", "spec_action",
                  "distinctiveness", "contingent", "coping_link",
                  "commitment", "expectancy", "commitment_x_contingent",
                  "log_rehearsals", "log_plans_goal", "log_plans_cue",
                  "detection_rate", "rate_known", "action_cost",
                  "response_polarity", "competing", "load",
                  "log_delay", "obstacle_surmountability")
BLOCK_FEATURES = ("bias", "impediment", "controllability", "predictability",
                  "surmountability", "practical_constraint", "block_rate",
                  "rate_known", "vivid")
HEADS = {"commit": EP_FEATURES, "act": EP_FEATURES,
         "mobilisation": EP_FEATURES, "persist_value": EP_FEATURES,
         "enact": ENACT_FEATURES, "block": BLOCK_FEATURES}
LOGISTIC = {"act", "enact", "block"}


def _clip(x, lo=-2.0, hi=2.0):
    return max(lo, min(hi, float(x)))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _specificity(vec):
    if not vec:
        return 0.0
    if len(vec) == 1:
        return 1.0
    total = sum(abs(v) for v in vec)
    if total <= 0:
        return 0.0
    probs = [abs(v) / total for v in vec]
    entropy = -sum(p * math.log(p) for p in probs if p > 0)
    return 1.0 - entropy / math.log(len(vec))


def _cosine(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(v * v for v in a[:n]))
    nb = math.sqrt(sum(v * v for v in b[:n]))
    if na <= 0 or nb <= 0:
        return 0.0
    return dot / (na * nb)


class MciiMind:
    """Contrast episodes, obstacle-cued plans, learned enactment."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS mcii_ep(
                    id INTEGER PRIMARY KEY, goal_id INTEGER, t REAL,
                    expectancy REAL, value REAL, commitment_before REAL,
                    practical_constraint REAL, guidance REAL,
                    owner_directive REAL DEFAULT 0, resolved INTEGER
                    DEFAULT 0, commitment_after REAL, acted REAL,
                    progress REAL, cost REAL, mobilisation_proxy REAL);
                CREATE TABLE IF NOT EXISTS mcii_step(
                    ep_id INTEGER, seq INTEGER, node_id INTEGER,
                    tau REAL, desirability REAL, impediment REAL,
                    vivid REAL, controllability REAL,
                    predictability REAL, surmountability REAL,
                    duration REAL, PRIMARY KEY(ep_id, seq));
                CREATE TABLE IF NOT EXISTS mcii_plan(
                    id INTEGER PRIMARY KEY, goal_id INTEGER,
                    ep_id INTEGER, cue_id INTEGER, action_id INTEGER,
                    obstacle_id INTEGER, cue_vec TEXT, action_vec TEXT,
                    contingent INTEGER, action_cost REAL,
                    response_polarity REAL, rehearsals INTEGER DEFAULT 0,
                    encounters INTEGER DEFAULT 0,
                    detections INTEGER DEFAULT 0,
                    enactments INTEGER DEFAULT 0,
                    active INTEGER DEFAULT 1, owner_lock INTEGER
                    DEFAULT 0, created_t REAL);
                CREATE TABLE IF NOT EXISTS mcii_encounter(
                    id INTEGER PRIMARY KEY, plan_id INTEGER, t REAL,
                    match REAL, detected INTEGER, enacted INTEGER,
                    latency REAL, load REAL, competing REAL,
                    progress REAL);
                CREATE TABLE IF NOT EXISTS mcii_node(
                    goal_id INTEGER, node_id INTEGER,
                    encounters INTEGER DEFAULT 0,
                    blocked INTEGER DEFAULT 0,
                    PRIMARY KEY(goal_id, node_id));
                CREATE TABLE IF NOT EXISTS mcii_assoc(
                    goal_id INTEGER, from_id INTEGER, to_id INTEGER,
                    w_sum REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(goal_id, from_id, to_id));
                CREATE TABLE IF NOT EXISTS mcii_w(
                    head TEXT, feat TEXT, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head, feat));
                CREATE TABLE IF NOT EXISTS mcii_meta(
                    k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- episodes -----------------------------------------------------------------
    def open_episode(self, goal_id, t=0.0, expectancy=0.5, value=0.0,
                     commitment_before=0.0, practical_constraint=0.0,
                     guidance=0.0, owner_directive=0.0):
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO mcii_ep(goal_id,t,expectancy,value,"
                "commitment_before,practical_constraint,guidance,"
                "owner_directive) VALUES(?,?,?,?,?,?,?,?)",
                (goal_id, t, expectancy, value, commitment_before,
                 practical_constraint, guidance, owner_directive))
            return cur.lastrowid

    def add_step(self, ep_id, node_id, tau, desirability=0.0,
                 impediment=0.0, vivid=0.0, controllability=0.0,
                 predictability=0.0, surmountability=0.0, duration=1.0):
        with self._lock, self._db() as c:
            seq = c.execute(
                "SELECT COALESCE(MAX(seq),-1)+1 s FROM mcii_step "
                "WHERE ep_id=?", (ep_id,)).fetchone()["s"]
            c.execute("INSERT INTO mcii_step VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (ep_id, seq, node_id, tau, desirability, impediment,
                       vivid, controllability, predictability,
                       surmountability, duration))
        return {"ok": True, "seq": seq}

    def _derive_conn(self, c, ep_id):
        steps = c.execute(
            "SELECT * FROM mcii_step WHERE ep_id=? ORDER BY seq",
            (ep_id,)).fetchall()
        future_mass = sum(max(s["tau"], 0.0) * s["desirability"]
                          * s["vivid"] * s["duration"]
                          for s in steps if s["tau"] > 0)
        reality_mass = sum(s["impediment"] * s["vivid"] * s["duration"]
                           for s in steps if s["tau"] <= 0)
        first_future = next((s["seq"] for s in steps if s["tau"] > 0), None)
        first_reality = next((s["seq"] for s in steps if s["tau"] <= 0),
                             None)
        if first_future is None or first_reality is None \
                or future_mass <= 0 or reality_mass <= 0:
            order = 0.0
            contrast_op = 0.0
        else:
            order = ((first_reality - first_future)
                     / (first_reality + first_future + 1.0))
            contrast_op = math.sqrt(future_mass * reality_mass) * order
        obstacle = None
        best = -1.0
        for s in steps:
            if s["tau"] <= 0 and s["impediment"] > best:
                best = s["impediment"]
                obstacle = s
        vivid_mean = (sum(s["vivid"] for s in steps) / len(steps)
                      if steps else 0.0)
        return {
            "contrast_op": contrast_op, "order": order,
            "future_mass": future_mass, "reality_mass": reality_mass,
            "fantasy_load": future_mass * math.exp(-reality_mass),
            "dwelling_load": reality_mass * math.exp(-future_mass),
            "obstacle_id": obstacle["node_id"] if obstacle else None,
            "future_node_id": next((s["node_id"] for s in steps
                                    if s["tau"] > 0), None),
            "vivid_mean": vivid_mean,
            "obstacle_controllability": (obstacle["controllability"]
                                         if obstacle else 0.0),
            "obstacle_predictability": (obstacle["predictability"]
                                        if obstacle else 0.0),
            "obstacle_surmountability": (obstacle["surmountability"]
                                         if obstacle else 0.0),
        }

    def derive(self, ep_id):
        with self._lock, self._db() as c:
            out = self._derive_conn(c, ep_id)
            out["felt"] = False
            return out

    def _assoc(self, c, goal_id, from_id, to_id):
        if from_id is None or to_id is None:
            return 0.0
        row = c.execute(
            "SELECT w_sum, n FROM mcii_assoc WHERE goal_id=? AND "
            "from_id=? AND to_id=?", (goal_id, from_id, to_id)).fetchone()
        if row is None or row["n"] == 0:
            return 0.0
        return row["w_sum"] / row["n"]

    def _ep_features(self, c, ep):
        d = self._derive_conn(c, ep["id"])
        exp_c = 2.0 * ep["expectancy"] - 1.0
        feats = {
            "bias": 1.0, "expectancy_c": exp_c, "value": ep["value"],
            "commitment_before": ep["commitment_before"],
            "contrast_op": d["contrast_op"],
            "contrast_x_expectancy": d["contrast_op"] * exp_c,
            "contrast_x_value": d["contrast_op"] * ep["value"],
            "fantasy_load": d["fantasy_load"],
            "fantasy_x_expectancy": d["fantasy_load"] * exp_c,
            "dwelling_load": d["dwelling_load"],
            "reverse_op": min(d["contrast_op"], 0.0),
            "vivid_mean": d["vivid_mean"],
            "obstacle_controllability": d["obstacle_controllability"],
            "obstacle_predictability": d["obstacle_predictability"],
            "obstacle_surmountability": d["obstacle_surmountability"],
            "practical_constraint": ep["practical_constraint"],
            "guidance": ep["guidance"],
            "assoc_future_reality": self._assoc(
                c, ep["goal_id"], d["future_node_id"], d["obstacle_id"]),
            "assoc_reality_action": self._assoc(
                c, ep["goal_id"], d["obstacle_id"], d["future_node_id"]),
        }
        return {k: _clip(v) for k, v in feats.items()}, d

    # -- learned heads --------------------------------------------------------------
    def _head_n(self, c, head):
        row = c.execute("SELECT v FROM mcii_meta WHERE k=?",
                        (f"n:{head}",)).fetchone()
        return int(row["v"]) if row else 0

    def _predict_head(self, c, head, feats):
        rows = c.execute("SELECT feat, w FROM mcii_w WHERE head=?",
                         (head,)).fetchall()
        raw = sum(r["w"] * feats.get(r["feat"], 0.0) for r in rows)
        return _sigmoid(raw) if head in LOGISTIC else raw

    def _train_head(self, c, head, feats, target):
        pred = self._predict_head(c, head, feats)
        loss = (pred - target) ** 2
        n = self._head_n(c, head)
        lr = 1.0 / (10.0 + n)
        err = float(target) - pred
        rows = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM mcii_w WHERE head=?", (head,)).fetchall()}
        for name in HEADS[head]:
            x = feats.get(name, 0.0)
            if x == 0.0:
                continue
            w = max(-6.0, min(6.0, rows.get(name, 0.0) + lr * err * x))
            c.execute(
                "INSERT INTO mcii_w VALUES(?,?,?,?) "
                "ON CONFLICT(head,feat) DO UPDATE SET w=?, n=?",
                (head, name, w, n + 1, w, n + 1))
        for key, delta in ((f"n:{head}", 1.0), (f"loss:{head}", loss)):
            c.execute(
                "INSERT INTO mcii_meta VALUES(?,?) "
                "ON CONFLICT(k) DO UPDATE SET v=v+?",
                (key, delta, delta))
        return pred

    def predict(self, ep_id):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mcii_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return {"ok": False}
            feats, d = self._ep_features(c, ep)
            commit_delta = self._predict_head(c, "commit", feats)
            out = {
                "commit_delta": commit_delta,
                "p_act": self._predict_head(c, "act", feats),
                "mobilisation_proxy_pred": self._predict_head(
                    c, "mobilisation", feats),
                "persist_value_pred": self._predict_head(
                    c, "persist_value", feats),
                "contrast_op": d["contrast_op"],
                "fantasy_load": d["fantasy_load"],
                "dwelling_load": d["dwelling_load"],
                "felt": False,
            }
            if ep["owner_directive"]:
                out["final_bid"] = max(-1.0, min(1.0,
                                                 ep["owner_directive"]))
            else:
                out["final_bid"] = commit_delta
            return out

    def release_bid(self, ep_id, alt_value):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mcii_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None:
                return None
            if ep["owner_directive"]:
                return -max(-1.0, min(1.0, ep["owner_directive"]))
            feats, _ = self._ep_features(c, ep)
            persist = self._predict_head(c, "persist_value", feats)
            return alt_value - persist

    def resolve_episode(self, ep_id, commitment_after=None, acted=None,
                        progress=None, cost=None, mobilisation_proxy=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM mcii_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None or ep["resolved"]:
                return {"ok": False}
            c.execute(
                "UPDATE mcii_ep SET resolved=1, commitment_after=?, "
                "acted=?, progress=?, cost=?, mobilisation_proxy=? "
                "WHERE id=?",
                (commitment_after, acted, progress, cost,
                 mobilisation_proxy, ep_id))
            if ep["owner_directive"]:
                return {"ok": True, "trained": False, "felt": False}
            feats, d = self._ep_features(c, ep)
            trained = []
            if commitment_after is not None:
                self._train_head(c, "commit", feats,
                                 commitment_after - ep["commitment_before"])
                trained.append("commit")
            if acted is not None:
                self._train_head(c, "act", feats, acted)
                trained.append("act")
            if mobilisation_proxy is not None:
                self._train_head(c, "mobilisation", feats,
                                 mobilisation_proxy)
                trained.append("mobilisation")
            if progress is not None and cost is not None:
                self._train_head(c, "persist_value", feats,
                                 progress - cost)
                trained.append("persist_value")
            # association bookkeeping from observed centred outcomes
            signals = []
            if acted is not None:
                signals.append(acted - 0.5)
            if commitment_after is not None:
                signals.append(commitment_after - ep["commitment_before"])
            if signals and d["future_node_id"] is not None \
                    and d["obstacle_id"] is not None:
                delta = sum(signals) / len(signals)
                for from_id, to_id in (
                        (d["future_node_id"], d["obstacle_id"]),
                        (d["obstacle_id"], d["future_node_id"])):
                    c.execute(
                        "INSERT INTO mcii_assoc VALUES(?,?,?,?,1) "
                        "ON CONFLICT(goal_id,from_id,to_id) DO UPDATE "
                        "SET w_sum=w_sum+?, n=n+1",
                        (ep["goal_id"], from_id, to_id, delta, delta))
            return {"ok": True, "trained": trained, "felt": False}

    # -- plans ----------------------------------------------------------------------
    def form_plan(self, goal_id, cue_id, action_id, cue_vec, action_vec,
                  contingent=1, obstacle_id=None, ep_id=None,
                  action_cost=0.0, response_polarity=0.0, owner_lock=0,
                  t=0.0):
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO mcii_plan(goal_id,ep_id,cue_id,action_id,"
                "obstacle_id,cue_vec,action_vec,contingent,action_cost,"
                "response_polarity,owner_lock,created_t) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (goal_id, ep_id, cue_id, action_id, obstacle_id,
                 json.dumps(list(cue_vec)), json.dumps(list(action_vec)),
                 int(contingent), action_cost, response_polarity,
                 int(owner_lock), t))
            return cur.lastrowid

    def rehearse(self, plan_id):
        with self._lock, self._db() as c:
            c.execute("UPDATE mcii_plan SET rehearsals=rehearsals+1 "
                      "WHERE id=?", (plan_id,))
        return {"ok": True}

    def deactivate_plan(self, plan_id):
        with self._lock, self._db() as c:
            row = c.execute("SELECT owner_lock FROM mcii_plan WHERE id=?",
                            (plan_id,)).fetchone()
            if row is None:
                return {"ok": False}
            if row["owner_lock"]:
                return {"ok": False, "owner_lock": True}
            c.execute("UPDATE mcii_plan SET active=0 WHERE id=?", (plan_id,))
            return {"ok": True}

    def _enact_features(self, c, plan, observed_vec, commitment, expectancy,
                        load, competing, t):
        cue_vec = json.loads(plan["cue_vec"])
        action_vec = json.loads(plan["action_vec"])
        match = _cosine(list(observed_vec), cue_vec)
        others = c.execute(
            "SELECT cue_vec FROM mcii_plan WHERE goal_id=? AND active=1 "
            "AND id!=?", (plan["goal_id"], plan["id"])).fetchall()
        if others:
            distinct = 1.0 - max(_cosine(cue_vec, json.loads(o["cue_vec"]))
                                 for o in others)
        else:
            distinct = 1.0
        n_goal = c.execute(
            "SELECT COUNT(*) n FROM mcii_plan WHERE goal_id=? AND active=1",
            (plan["goal_id"],)).fetchone()["n"]
        n_cue = c.execute(
            "SELECT COUNT(*) n FROM mcii_plan WHERE cue_id=? AND active=1",
            (plan["cue_id"],)).fetchone()["n"]
        rate_known = 1.0 if plan["encounters"] > 0 else 0.0
        detection_rate = (plan["detections"] / plan["encounters"]
                          if plan["encounters"] else 0.0)
        coping = 1.0 if plan["cue_id"] == plan["obstacle_id"] else 0.0
        feats = {
            "bias": 1.0, "match": match,
            "spec_cue": _specificity(cue_vec),
            "spec_action": _specificity(action_vec),
            "distinctiveness": distinct,
            "contingent": float(plan["contingent"]),
            "coping_link": coping, "commitment": commitment,
            "expectancy": expectancy,
            "commitment_x_contingent": commitment * plan["contingent"],
            "log_rehearsals": math.log1p(plan["rehearsals"]),
            "log_plans_goal": math.log1p(n_goal),
            "log_plans_cue": math.log1p(n_cue),
            "detection_rate": detection_rate, "rate_known": rate_known,
            "action_cost": plan["action_cost"],
            "response_polarity": plan["response_polarity"],
            "competing": competing, "load": load,
            "log_delay": math.log1p(max(0.0, t - (plan["created_t"] or 0.0))),
            "obstacle_surmountability": 0.0,
        }
        return {k: _clip(v) for k, v in feats.items()}, match, coping

    def enactment_bid(self, plan_id, observed_vec, commitment=0.0,
                      expectancy=0.5, load=0.0, competing=0.0, t=0.0):
        with self._lock, self._db() as c:
            plan = c.execute("SELECT * FROM mcii_plan WHERE id=?",
                             (plan_id,)).fetchone()
            if plan is None:
                return {"ok": False}
            feats, match, coping = self._enact_features(
                c, plan, observed_vec, commitment, expectancy, load,
                competing, t)
            p_enact = self._predict_head(c, "enact", feats)
            return {"bid": max(0.0, min(1.0, match)) * p_enact,
                    "match": match, "p_enact": p_enact,
                    "spec_cue": feats["spec_cue"],
                    "spec_action": feats["spec_action"],
                    "coping_link": coping, "felt": False}

    def encounter(self, plan_id, t=0.0, observed_vec=(), detected=0,
                  enacted=0, latency=None, load=0.0, competing=0.0,
                  progress=0.0, commitment=0.0, expectancy=0.5):
        with self._lock, self._db() as c:
            plan = c.execute("SELECT * FROM mcii_plan WHERE id=?",
                             (plan_id,)).fetchone()
            if plan is None:
                return {"ok": False}
            feats, match, coping = self._enact_features(
                c, plan, observed_vec, commitment, expectancy, load,
                competing, t)
            c.execute(
                "INSERT INTO mcii_encounter(plan_id,t,match,detected,"
                "enacted,latency,load,competing,progress) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (plan_id, t, match, int(detected), int(enacted), latency,
                 load, competing, progress))
            c.execute(
                "UPDATE mcii_plan SET encounters=encounters+1, "
                "detections=detections+?, enactments=enactments+? "
                "WHERE id=?", (int(detected), int(enacted), plan_id))
            if coping:
                c.execute(
                    "INSERT INTO mcii_node VALUES(?,?,1,?) "
                    "ON CONFLICT(goal_id,node_id) DO UPDATE SET "
                    "encounters=encounters+1, blocked=blocked+?",
                    (plan["goal_id"], plan["cue_id"],
                     0 if enacted else 1, 0 if enacted else 1))
            if not plan["owner_lock"]:
                self._train_head(c, "enact", feats, float(enacted))
            return {"ok": True, "match": match, "felt": False}

    def obstacle_candidates(self, goal_id, nodes):
        with self._lock, self._db() as c:
            out = []
            for node_id, impediment, ctrl, pred, surm in nodes:
                row = c.execute(
                    "SELECT encounters, blocked FROM mcii_node WHERE "
                    "goal_id=? AND node_id=?", (goal_id, node_id)).fetchone()
                known = 1.0 if row and row["encounters"] else 0.0
                rate = (row["blocked"] / row["encounters"]
                        if row and row["encounters"] else None)
                feats = {"bias": 1.0, "impediment": impediment,
                         "controllability": ctrl, "predictability": pred,
                         "surmountability": surm,
                         "practical_constraint": 0.0,
                         "block_rate": rate or 0.0, "rate_known": known,
                         "vivid": 0.0}
                feats = {k: _clip(v) for k, v in feats.items()}
                out.append({"node_id": node_id,
                            "p_block": self._predict_head(c, "block", feats),
                            "block_rate": rate})
            out.sort(key=lambda r: -r["p_block"])
            return out

    def stats(self):
        with self._lock, self._db() as c:
            def count(query, params=()):
                return c.execute(query, params).fetchone()["n"]
            episodes = count("SELECT COUNT(*) n FROM mcii_ep")
            resolved = count(
                "SELECT COUNT(*) n FROM mcii_ep WHERE resolved=1")
            plans = count("SELECT COUNT(*) n FROM mcii_plan")
            active = count(
                "SELECT COUNT(*) n FROM mcii_plan WHERE active=1")
            encounters = count("SELECT COUNT(*) n FROM mcii_encounter")
            detections = count(
                "SELECT COALESCE(SUM(detected),0) n FROM mcii_encounter")
            enactments = count(
                "SELECT COALESCE(SUM(enacted),0) n FROM mcii_encounter")
            coping = count(
                "SELECT COUNT(*) n FROM mcii_plan WHERE cue_id=obstacle_id")
            heads = {}
            for head in HEADS:
                n = self._head_n(c, head)
                loss_row = c.execute(
                    "SELECT v FROM mcii_meta WHERE k=?",
                    (f"loss:{head}",)).fetchone()
                heads[head] = {
                    "n": n,
                    "prequential_loss": (loss_row["v"] / n
                                         if loss_row and n else None),
                    "weights_learned": count(
                        "SELECT COUNT(*) n FROM mcii_w WHERE head=?",
                        (head,)),
                }
            return {"episodes": episodes, "resolved": resolved,
                    "plans": plans, "active_plans": active,
                    "encounters": encounters,
                    "detection_rate": (detections / encounters
                                       if encounters else None),
                    "enactment_rate": (enactments / detections
                                       if detections else None),
                    "coping_plans": coping,
                    "action_plans": plans - coping,
                    "heads": heads, "felt": False,
                    "mobilisation_is_proxy": True, "owner_gate": True}
