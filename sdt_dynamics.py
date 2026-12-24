"""Self-determination dynamics: satisfaction vs frustration, regulation.

The separations are the mechanism; the signs are learned.

- Need satisfaction and need frustration are distinct, asymmetric
  channels, not opposite ends of one axis: low support is not active
  thwarting, satisfaction mainly predicts growth/well-being and
  frustration ill-being and need-substitute pursuit (Vansteenkiste &
  Ryan 2013; Chen et al. 2015, effects not moderated by stated need
  valuation).  Support and thwarting inputs are therefore separate
  per need, can co-occur from different sources, and low support is
  its own feature distinct from thwarting.  Autonomy support is not
  absence of structure; structure and chaos are separate inputs
  (Jang, Reeve & Deci).
- Regulation is a raw intensity vector (amotivation, external,
  introjected-avoidance, introjected-approach, identified,
  integrated, intrinsic), never normalised into shares and never
  collapsed into a relative-autonomy scalar: high-autonomous plus
  high-controlled must not equal low plus low, and the profile
  interaction (external regulation detrimental mainly without
  autonomous forms; Howard et al. 2016) is a feature.  Introjected
  avoidance and approach are split because persistence bought by
  guilt is not equivalent persistence (Assor et al. 2009).
  Amotivation reasons (ability/effort/value/task; Legault et al.
  2006) are separate inputs.
- Aspiration content enters as relative centrality of contingent
  external markers versus direct need yield across active goals:
  crowding-out, not mere presence, carries the cost (Bradshaw et
  al. 2023 meta-analysis).  No goal content is labelled.
- Balance features (mean/SD/min across needs) and within-person
  deviation from own baseline are constructed arithmetically so
  balance-at-equal-sum (Sheldon & Niemiec 2006) and daily
  fluctuation (Reis et al. 2000) can be learned or not.  Relatedness
  inputs separate mutuality (min of care given/received), respect
  and contact quantity, and let a belonging-deficit input compete
  against mutuality as predictor rather than assuming either.
- Causality orientations (autonomy/controlled/impersonal) coexist
  as behavioural readout EMAs used only as moderator features,
  never a type assignment.  Need crafting selects only this mind's
  own contexts/activities, with its cost learned alongside yield.
- Energy (available-energy analogue) and happiness-report are
  separate heads so their dissociation can be learned or not
  (Nix et al. 1999).  No felt vitality is claimed.

Every weight is zero-start and sign-free, global plus per-context
scope: a fresh module predicts exactly zero on every head.  The
literature supplies features and separations; lived episodes supply
signs.  Owner-locked records teach nothing and change no trace;
an owner instruction to choose_craft is returned exactly.
"""

import json
import math
import sqlite3
import threading
import time

HEADS = (["dsat0", "dsat1", "dsat2", "dfrust0", "dfrust1", "dfrust2",
          "denergy", "dhappy", "dpersist", "dquality", "ddistress",
          "ddefense"]
         + [f"dreg{i}" for i in range(7)]
         + ["craft_yield0", "craft_yield1", "craft_yield2",
            "craft_cost"])

FEATURES = (
    [f"{p}{i}" for i in range(3)
     for p in ("sup", "thw", "low_sup", "sup_x_thw")]
    + ["structure", "chaos", "sup0_x_structure", "rationale", "choice",
       "perspective_ack", "cond_regard_pos", "cond_regard_neg",
       "involvement", "challenge_gap", "feedback_info", "feedback_ctrl",
       "care_received", "care_given", "mutuality", "respect",
       "contact_qty", "belonging_deficit"]
    + [f"reg{i}" for i in range(7)]
    + ["reg_total", "reg_ext_x_autonomous",
       "introj_avoid_x_worth", "introj_approach_x_worth",
       "amot_ability", "amot_effort", "amot_value", "amot_task",
       "centrality", "attainment_x_centrality", "attainment_x_direct",
       "frust_mean_x_centrality",
       "sat_mean", "sat_sd", "sat_min", "frust_mean", "frust_sd",
       "frust_max", "sat_frust_cooccur", "day_dev_mean",
       "o0_x_sup_mean", "o1_x_control", "o2_x_thw_mean",
       "craft0", "craft1", "craft2",
       "craft0_x_frust0", "craft1_x_frust1", "craft2_x_frust2",
       "craft_effort", "log_dt", "energy_state"]
)


def _vec3(x, default=0.0):
    if x is None:
        return [default] * 3
    v = [float(i) for i in x]
    return (v + [default] * 3)[:3]


class SdtDynamicsMind:
    """Need sat/frust channels, regulation vector, learned heads."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS sdt_ctx(
                    ctx_id INTEGER PRIMARY KEY,
                    sat0 REAL DEFAULT 0, sat1 REAL DEFAULT 0,
                    sat2 REAL DEFAULT 0, frust0 REAL DEFAULT 0,
                    frust1 REAL DEFAULT 0, frust2 REAL DEFAULT 0,
                    energy REAL DEFAULT 0, sat_mean_ema REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, last_ts REAL);
                CREATE TABLE IF NOT EXISTS sdt_act(
                    act_id INTEGER PRIMARY KEY, ctx_id INTEGER,
                    reg0 REAL DEFAULT 0, reg1 REAL DEFAULT 0,
                    reg2 REAL DEFAULT 0, reg3 REAL DEFAULT 0,
                    reg4 REAL DEFAULT 0, reg5 REAL DEFAULT 0,
                    reg6 REAL DEFAULT 0, n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sdt_src(
                    src_id INTEGER PRIMARY KEY,
                    sup0 REAL DEFAULT 0, sup1 REAL DEFAULT 0,
                    sup2 REAL DEFAULT 0, thw0 REAL DEFAULT 0,
                    thw1 REAL DEFAULT 0, thw2 REAL DEFAULT 0,
                    n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sdt_goal(
                    goal_id INTEGER PRIMARY KEY,
                    direct0 REAL DEFAULT 0, direct1 REAL DEFAULT 0,
                    direct2 REAL DEFAULT 0, marker REAL DEFAULT 0,
                    centrality REAL DEFAULT 0, active INTEGER DEFAULT 1,
                    n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sdt_orient(
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    o0 REAL DEFAULT 0, o1 REAL DEFAULT 0,
                    o2 REAL DEFAULT 0, n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS sdt_w(
                    scope_kind INTEGER, scope_id INTEGER, head TEXT,
                    feat INTEGER, w REAL, n INTEGER,
                    PRIMARY KEY(scope_kind, scope_id, head, feat));
                CREATE TABLE IF NOT EXISTS sdt_ep(
                    id INTEGER PRIMARY KEY, ctx_id INTEGER,
                    act_id INTEGER, src_id INTEGER, goal_id INTEGER,
                    phi TEXT, outcomes TEXT,
                    owner_locked INTEGER DEFAULT 0, ts REAL);
                INSERT OR IGNORE INTO sdt_orient VALUES(1,0,0,0,0);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    def _ctx(self, c, ctx_id):
        row = c.execute("SELECT * FROM sdt_ctx WHERE ctx_id=?",
                        (ctx_id,)).fetchone()
        if row is None:
            c.execute("INSERT INTO sdt_ctx(ctx_id) VALUES(?)", (ctx_id,))
            row = c.execute("SELECT * FROM sdt_ctx WHERE ctx_id=?",
                            (ctx_id,)).fetchone()
        return row

    def _act_reg(self, c, act_id):
        if act_id is None:
            return [0.0] * 7
        row = c.execute("SELECT * FROM sdt_act WHERE act_id=?",
                        (act_id,)).fetchone()
        if row is None:
            return [0.0] * 7
        return [row[f"reg{i}"] for i in range(7)]

    def _phi(self, c, ctx_id, act_id, x):
        x = x or {}
        ctx = self._ctx(c, ctx_id)
        sup = _vec3(x.get("sup"))
        thw = _vec3(x.get("thw"))
        sat = _vec3(x.get("sat_in")) if "sat_in" in x else \
            [ctx["sat0"], ctx["sat1"], ctx["sat2"]]
        frust = _vec3(x.get("frust_in")) if "frust_in" in x else \
            [ctx["frust0"], ctx["frust1"], ctx["frust2"]]
        reg = ([float(v) for v in x["reg"]] if "reg" in x
               else self._act_reg(c, act_id))
        reg = (reg + [0.0] * 7)[:7]
        craft = _vec3(x.get("craft"))
        orient = c.execute("SELECT * FROM sdt_orient WHERE id=1").fetchone()
        sat_mean = sum(sat) / 3
        frust_mean = sum(frust) / 3
        sat_sd = math.sqrt(sum((s - sat_mean) ** 2 for s in sat) / 3)
        frust_sd = math.sqrt(sum((s - frust_mean) ** 2 for s in frust) / 3)
        centrality = float(x.get("centrality", 0.0))
        attainment = float(x.get("attainment", 0.0))
        direct_mean = float(x.get("direct_mean", 0.0))
        worth = float(x.get("worth_contingency", 0.0))
        autonomous = reg[4] + reg[5] + reg[6]
        feats = {}
        for i in range(3):
            feats[f"sup{i}"] = sup[i]
            feats[f"thw{i}"] = thw[i]
            feats[f"low_sup{i}"] = 1.0 - sup[i]
            feats[f"sup_x_thw{i}"] = sup[i] * thw[i]
        feats.update({
            "structure": float(x.get("structure", 0.0)),
            "chaos": float(x.get("chaos", 0.0)),
            "sup0_x_structure": sup[0] * float(x.get("structure", 0.0)),
            "rationale": float(x.get("rationale", 0.0)),
            "choice": float(x.get("choice", 0.0)),
            "perspective_ack": float(x.get("perspective_ack", 0.0)),
            "cond_regard_pos": float(x.get("cond_regard_pos", 0.0)),
            "cond_regard_neg": float(x.get("cond_regard_neg", 0.0)),
            "involvement": float(x.get("involvement", 0.0)),
            "challenge_gap": abs(float(x.get("challenge", 0.0))
                                 - float(x.get("skill", 0.0))),
            "feedback_info": float(x.get("feedback_info", 0.0)),
            "feedback_ctrl": float(x.get("feedback_ctrl", 0.0)),
            "care_received": float(x.get("care_received", 0.0)),
            "care_given": float(x.get("care_given", 0.0)),
            "mutuality": min(float(x.get("care_received", 0.0)),
                             float(x.get("care_given", 0.0))),
            "respect": float(x.get("respect", 0.0)),
            "contact_qty": float(x.get("contact_qty", 0.0)),
            "belonging_deficit": float(x.get("belonging_deficit", 0.0)),
            "reg_total": sum(reg),
            "reg_ext_x_autonomous": reg[1] * autonomous,
            "introj_avoid_x_worth": reg[2] * worth,
            "introj_approach_x_worth": reg[3] * worth,
            "amot_ability": float(x.get("amot_ability", 0.0)),
            "amot_effort": float(x.get("amot_effort", 0.0)),
            "amot_value": float(x.get("amot_value", 0.0)),
            "amot_task": float(x.get("amot_task", 0.0)),
            "centrality": centrality,
            "attainment_x_centrality": attainment * centrality,
            "attainment_x_direct": attainment * direct_mean,
            "frust_mean_x_centrality": frust_mean * centrality,
            "sat_mean": sat_mean, "sat_sd": sat_sd, "sat_min": min(sat),
            "frust_mean": frust_mean, "frust_sd": frust_sd,
            "frust_max": max(frust),
            "sat_frust_cooccur": sum(s * f for s, f in zip(sat, frust)),
            "day_dev_mean": sat_mean - ctx["sat_mean_ema"],
            "o0_x_sup_mean": orient["o0"] * (sum(sup) / 3),
            "o1_x_control": orient["o1"] * float(x.get("control_in", 0.0)),
            "o2_x_thw_mean": orient["o2"] * (sum(thw) / 3),
            "craft_effort": float(x.get("craft_effort", 0.0)),
            "log_dt": math.log1p(max(0.0, float(x.get("dt", 0.0)))),
            "energy_state": ctx["energy"],
        })
        for i in range(7):
            feats[f"reg{i}"] = reg[i]
        for i in range(3):
            feats[f"craft{i}"] = craft[i]
            feats[f"craft{i}_x_frust{i}"] = craft[i] * frust[i]
        return [feats[name] for name in FEATURES], sat, frust, reg

    # -- weights -----------------------------------------------------------
    def _weights(self, c, scope_kind, scope_id, head):
        rows = c.execute(
            "SELECT feat, w FROM sdt_w WHERE scope_kind=? AND scope_id=? "
            "AND head=?", (scope_kind, scope_id, head)).fetchall()
        w = [0.0] * len(FEATURES)
        for r in rows:
            if 0 <= r["feat"] < len(w):
                w[r["feat"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM sdt_w WHERE scope_kind=? "
            "AND scope_id=? AND head=?",
            (scope_kind, scope_id, head)).fetchone()["m"]
        return w, n

    def _predict_head(self, c, ctx_id, head, phi):
        total = 0.0
        for scope_kind, scope_id in ((0, 0), (1, ctx_id)):
            w, _ = self._weights(c, scope_kind, scope_id, head)
            total += sum(wi * fi for wi, fi in zip(w, phi))
        return total

    def _train(self, c, ctx_id, head, phi, target):
        for scope_kind, scope_id in ((0, 0), (1, ctx_id)):
            w, n = self._weights(c, scope_kind, scope_id, head)
            pred = self._predict_head(c, ctx_id, head, phi)
            err = target - pred
            eta = 0.5 / math.sqrt(1 + n)
            norm = 1.0 + sum(f * f for f in phi)
            for i, f in enumerate(phi):
                if f == 0.0:
                    continue
                w[i] = max(-8.0, min(8.0, w[i] + eta * err * f / norm * 4.0))
                c.execute(
                    "INSERT INTO sdt_w VALUES(?,?,?,?,?,?) "
                    "ON CONFLICT(scope_kind,scope_id,head,feat) "
                    "DO UPDATE SET w=?, n=?",
                    (scope_kind, scope_id, head, i, w[i], n + 1,
                     w[i], n + 1))

    # -- API -----------------------------------------------------------------
    def predict(self, ctx_id, act_id=None, x=None):
        with self._lock, self._db() as c:
            phi, sat, frust, reg = self._phi(c, ctx_id, act_id, x)
            deltas = {h: self._predict_head(c, ctx_id, h, phi)
                      for h in HEADS}
            n = c.execute(
                "SELECT COUNT(*) n FROM sdt_ep WHERE owner_locked=0"
            ).fetchone()["n"]
            sat_mean = sum(sat) / 3
            return {"deltas": deltas, "sat": sat, "frust": frust,
                    "balance": {"sat_mean": sat_mean,
                                "sat_sd": math.sqrt(
                                    sum((s - sat_mean) ** 2
                                        for s in sat) / 3),
                                "sat_min": min(sat)},
                    "reg": reg, "reg_total": sum(reg),
                    "evidence_n": n, "felt": False, "diagnosis": None,
                    "rai": None}

    def record(self, ctx_id, act_id=None, src_id=None, goal_id=None,
               x=None, outcomes=None, ts=None, owner_locked=False):
        x = x or {}
        outcomes = outcomes or {}
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            phi, sat, frust, reg = self._phi(c, ctx_id, act_id, x)
            c.execute(
                "INSERT INTO sdt_ep(ctx_id,act_id,src_id,goal_id,phi,"
                "outcomes,owner_locked,ts) VALUES(?,?,?,?,?,?,?,?)",
                (ctx_id, act_id, src_id, goal_id, json.dumps(phi),
                 json.dumps({k: v for k, v in outcomes.items()
                             if not isinstance(v, (list, tuple))}),
                 1 if owner_locked else 0, ts))
            if owner_locked:
                return {"ok": True, "learned": False, "owner_locked": True}
            for head, target in outcomes.items():
                if head in HEADS:
                    self._train(c, ctx_id, head, phi, float(target))
            # traces: observed wins (alpha 0.8 measurement smoothing)
            ctx = self._ctx(c, ctx_id)
            new_sat = [ctx["sat0"], ctx["sat1"], ctx["sat2"]]
            new_frust = [ctx["frust0"], ctx["frust1"], ctx["frust2"]]
            energy = ctx["energy"]
            if "sat_obs" in outcomes:
                obs = _vec3(outcomes["sat_obs"])
                new_sat = [s + 0.8 * (o - s) for s, o in zip(new_sat, obs)]
            else:
                for i in range(3):
                    d = self._predict_head(c, ctx_id, f"dsat{i}", phi)
                    new_sat[i] = max(0.0, min(1.0, new_sat[i] + d))
            if "frust_obs" in outcomes:
                obs = _vec3(outcomes["frust_obs"])
                new_frust = [s + 0.8 * (o - s)
                             for s, o in zip(new_frust, obs)]
            else:
                for i in range(3):
                    d = self._predict_head(c, ctx_id, f"dfrust{i}", phi)
                    new_frust[i] = max(0.0, min(1.0, new_frust[i] + d))
            if "energy_obs" in outcomes:
                energy += 0.8 * (float(outcomes["energy_obs"]) - energy)
            sat_mean_ema = ctx["sat_mean_ema"] + 0.2 * (
                sum(new_sat) / 3 - ctx["sat_mean_ema"])
            c.execute(
                "UPDATE sdt_ctx SET sat0=?,sat1=?,sat2=?,frust0=?,"
                "frust1=?,frust2=?,energy=?,sat_mean_ema=?,n=n+1,"
                "last_ts=? WHERE ctx_id=?",
                (*new_sat, *new_frust, energy, sat_mean_ema, ts, ctx_id))
            if act_id is not None and "reg" in x:
                c.execute(
                    "INSERT INTO sdt_act VALUES(?,?,?,?,?,?,?,?,?,1) "
                    "ON CONFLICT(act_id) DO UPDATE SET ctx_id=?,"
                    "reg0=?,reg1=?,reg2=?,reg3=?,reg4=?,reg5=?,reg6=?,"
                    "n=n+1",
                    (act_id, ctx_id, *reg, ctx_id, *reg))
            if src_id is not None:
                sup, thw = _vec3(x.get("sup")), _vec3(x.get("thw"))
                row = c.execute("SELECT * FROM sdt_src WHERE src_id=?",
                                (src_id,)).fetchone()
                if row is None:
                    c.execute("INSERT INTO sdt_src VALUES(?,?,?,?,?,?,?,1)",
                              (src_id, *sup, *thw))
                else:
                    new_sup = [row[f"sup{i}"] + 0.2 * (sup[i] - row[f"sup{i}"])
                               for i in range(3)]
                    new_thw = [row[f"thw{i}"] + 0.2 * (thw[i] - row[f"thw{i}"])
                               for i in range(3)]
                    c.execute(
                        "UPDATE sdt_src SET sup0=?,sup1=?,sup2=?,thw0=?,"
                        "thw1=?,thw2=?,n=n+1 WHERE src_id=?",
                        (*new_sup, *new_thw, src_id))
            if goal_id is not None and ("goal_direct" in x
                                        or "goal_marker" in x):
                direct = _vec3(x.get("goal_direct"))
                marker = float(x.get("goal_marker", 0.0))
                c.execute(
                    "INSERT INTO sdt_goal VALUES(?,?,?,?,?,0,1,1) "
                    "ON CONFLICT(goal_id) DO UPDATE SET direct0=?,"
                    "direct1=?,direct2=?,marker=?,n=n+1",
                    (goal_id, *direct, marker, *direct, marker))
                goals = c.execute(
                    "SELECT * FROM sdt_goal WHERE active=1").fetchall()
                denom = (sum(g["marker"] for g in goals)
                         + sum((g["direct0"] + g["direct1"] + g["direct2"]) / 3
                               for g in goals) + 1e-9)
                for g in goals:
                    c.execute(
                        "UPDATE sdt_goal SET centrality=? WHERE goal_id=?",
                        (g["marker"] / denom, g["goal_id"]))
            return {"ok": True, "learned": True}

    def observe_orientation(self, readouts):
        o = _vec3(readouts)
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM sdt_orient WHERE id=1").fetchone()
            new = [row[f"o{i}"] + 0.3 * (o[i] - row[f"o{i}"])
                   for i in range(3)]
            c.execute("UPDATE sdt_orient SET o0=?,o1=?,o2=?,n=n+1 WHERE id=1",
                      tuple(new))
            return {"orientation": new, "n": row["n"] + 1}

    def report_act(self, act_id):
        with self._lock, self._db() as c:
            reg = self._act_reg(c, act_id)
            return {"reg": reg, "total": sum(reg),
                    "autonomous_sum": reg[4] + reg[5] + reg[6],
                    "controlled_sum": reg[1] + reg[2] + reg[3],
                    "rai": None}

    def choose_craft(self, ctx_id, candidates, owner_instruction=None):
        if owner_instruction is not None:
            return {"chosen": owner_instruction, "bias": 0.0,
                    "owner_locked": True}
        scored = []
        for cand in candidates:
            p = self.predict(ctx_id, x=cand.get("x"))
            score = (sum(p["deltas"][f"craft_yield{i}"] for i in range(3))
                     - p["deltas"]["craft_cost"])
            scored.append({"id": cand.get("id"), "score": score})
        scored.sort(key=lambda s: -s["score"])
        return {"ranked": scored, "chosen": scored[0]["id"] if scored else None,
                "bias": None, "owner_locked": False}

    def stats(self):
        with self._lock, self._db() as c:
            ctxs = c.execute("SELECT * FROM sdt_ctx").fetchall()
            if ctxs:
                mean_sat = [sum(r[f"sat{i}"] for r in ctxs) / len(ctxs)
                            for i in range(3)]
                mean_frust = [sum(r[f"frust{i}"] for r in ctxs) / len(ctxs)
                              for i in range(3)]
                sds = []
                for r in ctxs:
                    vals = [r["sat0"], r["sat1"], r["sat2"]]
                    m = sum(vals) / 3
                    sds.append(math.sqrt(sum((v - m) ** 2 for v in vals) / 3))
                mean_sd = sum(sds) / len(sds)
            else:
                mean_sat = mean_frust = [0.0, 0.0, 0.0]
                mean_sd = 0.0
            orient = c.execute(
                "SELECT * FROM sdt_orient WHERE id=1").fetchone()
            norms = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT w FROM sdt_w WHERE head=? AND scope_kind=0",
                    (head,)).fetchall()
                if rows:
                    norms[head] = math.sqrt(sum(r["w"] ** 2 for r in rows))
            return {
                "contexts": len(ctxs),
                "acts": c.execute("SELECT COUNT(*) n FROM sdt_act")
                .fetchone()["n"],
                "goals": c.execute("SELECT COUNT(*) n FROM sdt_goal")
                .fetchone()["n"],
                "episodes": c.execute("SELECT COUNT(*) n FROM sdt_ep")
                .fetchone()["n"],
                "episodes_trained": c.execute(
                    "SELECT COUNT(*) n FROM sdt_ep WHERE owner_locked=0")
                .fetchone()["n"],
                "owner_locked_excluded": c.execute(
                    "SELECT COUNT(*) n FROM sdt_ep WHERE owner_locked=1")
                .fetchone()["n"],
                "mean_sat": mean_sat, "mean_frust": mean_frust,
                "mean_sat_sd": mean_sd,
                "orientation": [orient["o0"], orient["o1"], orient["o2"]],
                "orientation_n": orient["n"],
                "head_norms": norms, "felt": False, "diagnosis": None,
                "rai": None,
            }
