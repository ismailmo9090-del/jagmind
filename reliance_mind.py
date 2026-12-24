"""Appropriate reliance: warranted decision weight, measured discrimination.

Trust is an attitude; reliance is behaviour.  Appropriate reliance
needs calibration (reliance level matches capability), resolution
(reliance discriminates strong from weak cases) and specificity
(per function/context, updating over time) — not one global trust
score (Lee & See 2004).  Misuse (overreliance) and disuse
(underreliance) are two-sided failures; fixing one can create the
other.  The judge-advisor quadruple (prior, advice, final, truth)
is a measurement requirement: without a pre-advice prior, reliance
cannot be distinguished from independent agreement.  RAIR
(follow when prior wrong and advice correct) and RSR (resist when
prior correct and advice wrong) must be reported jointly;
calibration-in-the-large can look perfect while discrimination is
zero.  Explanations can raise acceptance regardless of correctness
(Bansal et al. 2021); cognitive forcing reduces overreliance at an
effort cost with heterogeneous returns (Bucinca et al. 2021);
miscalibrated confidence displays impair reliance and disclosing
miscalibration trades misuse for underreliance.  Automation bias
produces commission and omission errors, worsens with workload,
time pressure and rising reliability, and is not reliably removed
by training (Parasuraman & Manzey 2010).  Algorithm aversion is
heavily boundary-conditioned — appreciation also occurs — so
post-error drop, subjectivity, modifiability, expertise and time
pressure are learned-sign features, never preset penalties.
Selective adherence (advice adopted when it matches the prior) is a
first-class driver.  Trust repair effects are small and incomplete;
repair is evaluated on subsequent follow/verify behaviour and
correctness, never by resetting reliability.  Human-AI teams
underperform the best solo performer on average (Vaccaro et al.
2024), so complementarity must be measured against both solo
baselines and an oracle bound, never assumed.  Deferral is a priced
policy: follow/self/verify/defer by expected value with
owner-priced costs, realised gain tracked prequentially.

Structural: RAIR/RSR/D, weight-of-advice, calibration gap,
resolution slope, team/solo/oracle accounting, commission/omission
counts, EV argmax, owner override, hard gates.  Learned: every
head coefficient, zero-start and sign-free per (agent, domain).
No felt trust is claimed; outputs are behavioural rates with
denominators, None when a denominator is zero.

Owner firewall: an owner action is returned exactly and its episode
excluded from learning; irreversible-without-approval forces
escalation.  present() returns a neutral evidence bundle only —
there is no API that optimises owner acceptance.  Presentation or
friction optimisation is allowed for this mind's own agent-facing
protocol, or owner-facing only to maximise predicted final
correctness minus owner-priced effort with explicit owner consent.
"""

import json
import math
import sqlite3
import threading
import time

FEATURES = ("evid_diff", "p_agent", "p_self", "prior_conf", "conf_gap",
            "explanation_amount", "order_seq", "forcing", "modifiable",
            "time_pressure", "workload", "stakes", "agreement_prior",
            "reliability_hist", "recent_err", "repair_ack",
            "repair_explain", "repair_costly", "repair_promise",
            "repair_deny", "time_pressure_x_evid_diff",
            "workload_x_forcing", "workload_x_reliability",
            "explanation_x_conf_gap", "agreement_x_prior_conf",
            "subjectivity", "personalisation_need", "self_expertise",
            "const")
LOGISTIC_HEADS = ("follow", "final_correct", "check")
LINEAR_HEADS = ("defer_gain", "post_err_shift")


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _logit(p):
    p = max(1e-6, min(1 - 1e-6, float(p)))
    return math.log(p / (1 - p))


def _check_id(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an opaque integer id")
    return value


class RelianceMind:
    """Judge-advisor episodes, RAIR/RSR accounting, EV decide."""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS rely_ep(
                    id INTEGER PRIMARY KEY, agent_id INTEGER,
                    domain_id INTEGER, ctx_id INTEGER, ts REAL,
                    prior_id INTEGER, advice_id INTEGER,
                    final_id INTEGER, truth_id INTEGER,
                    alert_present INTEGER, prior_est REAL,
                    advice_est REAL, final_est REAL, truth_val REAL,
                    p_self REAL, p_agent REAL, conf_displayed REAL,
                    feats TEXT, action INTEGER, verified INTEGER,
                    owner_directed INTEGER DEFAULT 0,
                    value REAL, cost REAL, resolved INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS rely_w(
                    agent_id INTEGER, domain_id INTEGER, head TEXT,
                    k TEXT, v REAL DEFAULT 0, n INTEGER DEFAULT 0,
                    PRIMARY KEY(agent_id, domain_id, head, k));
                CREATE TABLE IF NOT EXISTS rely_err(
                    id INTEGER PRIMARY KEY, agent_id INTEGER,
                    domain_id INTEGER, ts REAL, severity REAL,
                    feats TEXT, observed_shift REAL);
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    def _phi(self, feats, p_self=None, p_agent=None, conf_displayed=None,
             agreement=None):
        f = dict(feats or {})
        if p_agent is not None:
            f.setdefault("p_agent", float(p_agent))
        if p_self is not None:
            f.setdefault("p_self", float(p_self))
        if "evid_diff" not in f and p_agent is not None and p_self is not None:
            f["evid_diff"] = _logit(p_agent) - _logit(p_self)
        if conf_displayed is not None and p_agent is not None:
            f.setdefault("conf_gap", float(conf_displayed) - float(p_agent))
        if agreement is not None:
            f.setdefault("agreement_prior", float(agreement))
        f.setdefault("const", 1.0)
        # interactions derived arithmetically when base features present
        pairs = (("time_pressure_x_evid_diff", "time_pressure", "evid_diff"),
                 ("workload_x_forcing", "workload", "forcing"),
                 ("workload_x_reliability", "workload", "reliability_hist"),
                 ("explanation_x_conf_gap", "explanation_amount", "conf_gap"),
                 ("agreement_x_prior_conf", "agreement_prior", "prior_conf"))
        for name, a, b in pairs:
            if name not in f and a in f and b in f:
                f[name] = float(f[a]) * float(f[b])
        return {name: float(f.get(name, 0.0)) for name in FEATURES}

    # -- heads -----------------------------------------------------------------
    def _weights(self, c, agent_id, domain_id, head):
        rows = c.execute(
            "SELECT k, v, n FROM rely_w WHERE agent_id=? AND domain_id=? "
            "AND head=?", (agent_id, domain_id, head)).fetchall()
        w = {r["k"]: r["v"] for r in rows}
        n = max((r["n"] for r in rows), default=0)
        return w, n

    def _predict_head(self, c, agent_id, domain_id, head, phi):
        w, n = self._weights(c, agent_id, domain_id, head)
        raw = sum(w.get(name, 0.0) * phi.get(name, 0.0) for name in FEATURES)
        if head in LOGISTIC_HEADS:
            return _sigmoid(raw), n
        return raw, n

    def _train_head(self, c, agent_id, domain_id, head, phi, target, lr):
        w, n = self._weights(c, agent_id, domain_id, head)
        pred, _ = self._predict_head(c, agent_id, domain_id, head, phi)
        err = float(target) - pred
        for name in FEATURES:
            x = phi.get(name, 0.0)
            if x == 0.0:
                continue
            new_w = w.get(name, 0.0) + lr * err * x
            c.execute(
                "INSERT INTO rely_w VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(agent_id,domain_id,head,k) DO UPDATE SET "
                "v=?, n=?",
                (agent_id, domain_id, head, name, new_w, n + 1,
                 new_w, n + 1))
        return pred

    def predict(self, agent_id, domain_id, feats=None):
        _check_id(agent_id, "agent_id")
        _check_id(domain_id, "domain_id")
        phi = self._phi(feats)
        with self._lock, self._db() as c:
            p_follow, n = self._predict_head(c, agent_id, domain_id,
                                             "follow", phi)
            p_correct, _ = self._predict_head(c, agent_id, domain_id,
                                              "final_correct", phi)
            p_check, _ = self._predict_head(c, agent_id, domain_id,
                                            "check", phi)
            return {"p_follow": p_follow, "p_final_correct": p_correct,
                    "p_check": p_check, "n_trained": n,
                    "untrained": n == 0, "felt_trust_claimed": False}

    # -- episodes ----------------------------------------------------------------
    def open_episode(self, agent_id, domain_id, prior_id=None,
                     advice_id=None, final_id=None, feats=None, ctx_id=None,
                     alert_present=None, prior_est=None, advice_est=None,
                     final_est=None, p_self=None, p_agent=None,
                     conf_displayed=None, action=None, verified=0,
                     owner_directed=0, value=None, cost=None, ts=None):
        _check_id(agent_id, "agent_id")
        _check_id(domain_id, "domain_id")
        ts = time.time() if ts is None else ts
        agreement = (1.0 if prior_id is not None and prior_id == advice_id
                     else 0.0)
        phi = self._phi(feats, p_self=p_self, p_agent=p_agent,
                        conf_displayed=conf_displayed, agreement=agreement)
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO rely_ep(agent_id,domain_id,ctx_id,ts,prior_id,"
                "advice_id,final_id,alert_present,prior_est,advice_est,"
                "final_est,p_self,p_agent,conf_displayed,feats,action,"
                "verified,owner_directed,value,cost) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (agent_id, domain_id, ctx_id, ts, prior_id, advice_id,
                 final_id, alert_present, prior_est, advice_est, final_est,
                 p_self, p_agent, conf_displayed, json.dumps(phi), action,
                 int(verified), int(owner_directed), value, cost))
            return cur.lastrowid

    def resolve(self, ep_id, truth_id=None, truth_val=None, lr=0.5):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM rely_ep WHERE id=?",
                           (ep_id,)).fetchone()
            if ep is None or ep["resolved"]:
                return {"ok": False, "trained": False}
            c.execute(
                "UPDATE rely_ep SET truth_id=?, truth_val=?, resolved=1 "
                "WHERE id=?", (truth_id, truth_val, ep_id))
            if ep["owner_directed"]:
                return {"ok": True, "trained": False,
                        "owner_directed": True}
            phi = json.loads(ep["feats"])
            trained = []
            if ep["prior_id"] is not None and ep["advice_id"] is not None \
                    and ep["prior_id"] != ep["advice_id"] \
                    and ep["final_id"] is not None:
                followed = 1.0 if ep["final_id"] == ep["advice_id"] else 0.0
                self._train_head(c, ep["agent_id"], ep["domain_id"],
                                 "follow", phi, followed, lr)
                trained.append("follow")
            if truth_id is not None and ep["final_id"] is not None:
                correct = 1.0 if ep["final_id"] == truth_id else 0.0
                self._train_head(c, ep["agent_id"], ep["domain_id"],
                                 "final_correct", phi, correct, lr)
                trained.append("final_correct")
            self._train_head(c, ep["agent_id"], ep["domain_id"], "check",
                             phi, float(ep["verified"] or 0), lr)
            trained.append("check")
            return {"ok": True, "trained": trained}

    # -- accounting ----------------------------------------------------------------
    def accounting(self, agent_id, domain_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT * FROM rely_ep WHERE agent_id=? AND domain_id=? "
                "AND resolved=1 AND truth_id IS NOT NULL",
                (agent_id, domain_id)).fetchall()
            def rate(num, den):
                return num / den if den else None
            rair_num = rair_den = rsr_num = rsr_den = 0
            commission = commission_den = omission = 0
            follow_dis = follow_dis_n = 0
            agree_follow = agree_n = 0
            advice_correct = 0
            team = self_acc = agent_acc = oracle = 0
            woas, woa_qualities = [], []
            evid_follow = []
            for r in rows:
                prior_ok = r["prior_id"] == r["truth_id"]
                advice_ok = r["advice_id"] == r["truth_id"]
                final_ok = r["final_id"] == r["truth_id"]
                disagree = r["prior_id"] != r["advice_id"]
                followed = r["final_id"] == r["advice_id"]
                if disagree and not prior_ok and advice_ok:
                    rair_den += 1
                    rair_num += 1 if followed else 0
                if disagree and prior_ok and not advice_ok:
                    rsr_den += 1
                    rsr_num += 0 if followed else 1
                if disagree:
                    follow_dis_n += 1
                    follow_dis += 1 if followed else 0
                    if not advice_ok:
                        commission_den += 1
                        if followed:
                            commission += 1
                    feats = json.loads(r["feats"])
                    evid_follow.append((feats.get("evid_diff", 0.0),
                                        1.0 if followed else 0.0))
                else:
                    agree_n += 1
                    agree_follow += 1 if followed else 0
                if r["alert_present"] == 0 and not final_ok:
                    omission += 1
                advice_correct += 1 if advice_ok else 0
                team += 1 if final_ok else 0
                self_acc += 1 if prior_ok else 0
                agent_acc += 1 if advice_ok else 0
                oracle += 1 if (prior_ok or advice_ok) else 0
                if None not in (r["prior_est"], r["advice_est"],
                                r["final_est"], r["truth_val"]) \
                        and abs(r["advice_est"] - r["prior_est"]) > 1e-9:
                    woa = ((r["final_est"] - r["prior_est"])
                           / (r["advice_est"] - r["prior_est"]))
                    woas.append(woa)
                    woa_qualities.append(
                        abs(r["prior_est"] - r["truth_val"])
                        - abs(r["final_est"] - r["truth_val"]))
            n = len(rows)
            rair, rsr = rate(rair_num, rair_den), rate(rsr_num, rsr_den)
            follow_rate = rate(follow_dis, follow_dis_n)
            advice_acc_dis = None
            if follow_dis_n:
                advice_acc_dis = sum(
                    1 for r in rows if r["prior_id"] != r["advice_id"]
                    and r["advice_id"] == r["truth_id"]) / follow_dis_n
            resolution_slope = None
            if len(evid_follow) >= 3:
                xs = [e for e, _ in evid_follow]
                ys = [f for _, f in evid_follow]
                mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
                var = sum((x - mx) ** 2 for x in xs)
                if var > 0:
                    resolution_slope = (sum((x - mx) * (y - my)
                                            for x, y in zip(xs, ys)) / var)
            team_acc, self_a, agent_a = rate(team, n), rate(self_acc, n), \
                rate(agent_acc, n)
            return {
                "n": n, "rair": rair, "rair_n": rair_den,
                "rsr": rsr, "rsr_n": rsr_den,
                "D": (rair + rsr - 1.0
                      if rair is not None and rsr is not None else None),
                "follow_rate": follow_rate,
                "advice_acc": rate(advice_correct, n),
                "calib_gap": (follow_rate - advice_acc_dis
                              if follow_rate is not None
                              and advice_acc_dis is not None else None),
                "resolution_slope": resolution_slope,
                "commission_rate": rate(commission, commission_den),
                "omission_rate": rate(omission, n),
                "woa_mean": (sum(woas) / len(woas)) if woas else None,
                "woa_quality": (sum(woa_qualities) / len(woa_qualities)
                                if woa_qualities else None),
                "team_acc": team_acc, "self_acc": self_a,
                "agent_acc": agent_a,
                "synergy": (team_acc - max(self_a, agent_a)
                            if n else None),
                "oracle_acc": rate(oracle, n),
                "headroom": (rate(oracle, n) - team_acc if n else None),
                "agree_follow_rate": rate(agree_follow, agree_n),
                "disagree_follow_rate": follow_rate,
                "selective_adherence_gap": (
                    rate(agree_follow, agree_n) - follow_rate
                    if agree_n and follow_rate is not None else None),
                "felt_trust_claimed": False,
            }

    # -- decide / presentation -------------------------------------------------------
    def decide(self, p_self, p_agent, p_verify_post=None, p_defer=None,
               value=1.0, c_follow=0.0, c_self=0.0, c_verify=0.0,
               c_defer=0.0, owner_action=None, irreversible=False,
               owner_approved=False):
        if owner_action is not None:
            return {"action": owner_action, "evs": {},
                    "owner_directed": True}
        if irreversible and not owner_approved:
            return {"action": "escalate_owner", "evs": {},
                    "owner_directed": False}
        evs = {0: p_agent * value - c_follow, 1: p_self * value - c_self}
        costs = {0: c_follow, 1: c_self}
        if p_verify_post is not None:
            evs[2] = p_verify_post * value - c_verify
            costs[2] = c_verify
        if p_defer is not None:
            evs[3] = p_defer * value - c_defer
            costs[3] = c_defer
        action = min(evs, key=lambda a: (-evs[a], costs[a], a))
        return {"action": action, "evs": evs, "owner_directed": False}

    def choose_presentation(self, agent_id, domain_id, candidates,
                            effort_price=0.0, owner_facing=False,
                            owner_consented_friction=False):
        if owner_facing and not owner_consented_friction:
            return {"ok": False, "refused": True,
                    "reason": "owner-facing friction optimisation "
                              "requires owner consent"}
        scored = []
        with self._lock, self._db() as c:
            for cand in candidates:
                phi = self._phi(cand.get("feats"))
                p_correct, _ = self._predict_head(
                    c, agent_id, domain_id, "final_correct", phi)
                score = p_correct - effort_price * phi.get("forcing", 0.0)
                scored.append({"id": cand.get("id"), "score": score})
        scored.sort(key=lambda s: -s["score"])
        return {"ok": True, "ranked": scored,
                "chosen": scored[0]["id"] if scored else None}

    def present(self, agent_id, domain_id, p_agent_calibrated,
                conf_displayed=None):
        acc = self.accounting(agent_id, domain_id)
        return {"p_agent_calibrated": p_agent_calibrated,
                "conf_displayed": conf_displayed,
                "displayed_minus_calibrated": (
                    conf_displayed - p_agent_calibrated
                    if conf_displayed is not None else None),
                "n": acc["n"], "rair": acc["rair"], "rsr": acc["rsr"],
                "D": acc["D"], "synergy": acc["synergy"],
                "felt_trust_claimed": False}

    # -- error / repair -----------------------------------------------------------------
    def record_error(self, agent_id, domain_id, severity=1.0,
                     repair_feats=None, observed_shift=None, lr=0.5,
                     ts=None):
        ts = time.time() if ts is None else ts
        repair_feats = repair_feats or {}
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO rely_err(agent_id,domain_id,ts,severity,feats,"
                "observed_shift) VALUES(?,?,?,?,?,?)",
                (agent_id, domain_id, ts, float(severity),
                 json.dumps(repair_feats), observed_shift))
            if observed_shift is not None:
                phi = self._phi(repair_feats)
                self._train_head(c, agent_id, domain_id, "post_err_shift",
                                 phi, float(observed_shift), lr)
            return {"ok": True}

    def recovery(self, agent_id, domain_id, repair_feats=None):
        with self._lock, self._db() as c:
            phi = self._phi(repair_feats or {"repair_costly": 1.0})
            predicted, n = self._predict_head(
                c, agent_id, domain_id, "post_err_shift", phi)
            errors = c.execute(
                "SELECT COUNT(*) n FROM rely_err WHERE agent_id=? AND "
                "domain_id=?", (agent_id, domain_id)).fetchone()["n"]
            return {"predicted_shift": predicted, "n_trained": n,
                    "n_errors": errors, "reliability_reset": False}

    def stats(self):
        with self._lock, self._db() as c:
            def count(where=""):
                return c.execute(
                    f"SELECT COUNT(*) n FROM rely_ep {where}"
                ).fetchone()["n"]
            return {"episodes": count(), "resolved": count("WHERE resolved=1"),
                    "owner_directed": count("WHERE owner_directed=1"),
                    "errors": c.execute(
                        "SELECT COUNT(*) n FROM rely_err").fetchone()["n"],
                    "agents": c.execute(
                        "SELECT COUNT(DISTINCT agent_id) n FROM rely_ep"
                    ).fetchone()["n"],
                    "felt_trust_claimed": False}
