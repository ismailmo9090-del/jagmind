"""Perfectionism: strivings and concerns never collapsed.

Strivings (standard height) and concerns (mistake concern, doubt,
discrepancy, socially prescribed pressure) are separable, correlated,
opposite-signed for delay (r=-.22 vs +.23) -- averaging them lies.
Interaction sign is disputed (buffer vs exacerbate) so it is a learned
product feature, no subtype labels or bands. Socially prescribed
standard is perception until resolved actuals calibrate it, dyadic
separate from generalized. Promote/nondisplay/nondisclose are three
presentation channels with distinct outcomes. Checking manufactures
doubt: confidence/vividness fall while accuracy barely moves, so each
check carries information gain and objective error, marginal value is
a learned vector, mandatory checks are a hard external gate. Bar reset
after success/failure and success discounting are learned heads;
discrepancy x worth-contingency is central, domain narrowing reported
as entropy without threshold. All weights zero-start, signs learned
per head, cold predictions exactly 0 and uncalibrated, unsupported
candidates inadmissible, no ranking without caller utility.
felt_shame/distress not claimed; functional analogue only.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("worth_delta", "distress_delta", "delay_total",
         "checking_total", "redo_total", "performance_gain", "approval",
         "social_disconnection", "help_blocked", "authenticity_cost",
         "success_discount", "standard_reset", "persisted_despite_cost")
CHECK_HEADS = ("confidence_delta", "doubt_delta", "error_found", "relief")


class PerfectionismMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS pfm_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain_id INTEGER,
              audience_id INTEGER, feats TEXT, resolved INTEGER DEFAULT 0,
              ts REAL);
            CREATE TABLE IF NOT EXISTS pfm_w(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS pfm_aud(
              audience_id INTEGER, domain_id INTEGER,
              perceived REAL DEFAULT 0, estimate REAL DEFAULT 0,
              contingency_est REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(audience_id, domain_id));
            CREATE TABLE IF NOT EXISTS pfm_check(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ep INTEGER,
              feats TEXT, outcomes TEXT);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @staticmethod
    def _features(f):
        std = float(f.get("standard_self", 0.0))
        att = f.get("attainment", f.get("expected_attainment", std))
        disc = std - float(att)
        soc_disc = float(f.get("standard_perceived_other", 0.0)) - float(att)
        concern = float(f.get("concern_mistake", 0.0))
        doubt = float(f.get("doubt_action", 0.0))
        cont = float(f.get("contingency_self", 0.0))
        vis = float(f.get("audience_visibility", 0.0))
        return {
            "striving": std, "concern_mistake": concern,
            "doubt_action": doubt, "discrepancy": disc,
            "social_discrepancy": soc_disc,
            "discrepancy_x_contingency": disc * cont,
            "social_x_contingency": soc_disc
            * float(f.get("contingency_perceived_other", 0.0)),
            "striving_x_concern": std * concern,
            "striving_x_doubt": std * doubt,
            "striving_x_social": std
            * float(f.get("standard_perceived_other", 0.0)),
            "importance_x_discrepancy":
                float(f.get("importance", 0.0)) * disc,
            "worth_slope_x_discrepancy":
                float(f.get("worth_slope", 0.0)) * disc,
            "promote": float(f.get("promote", 0.0)),
            "nondisplay": float(f.get("nondisplay", 0.0)),
            "nondisclose": float(f.get("nondisclose", 0.0)),
            "visibility_x_promote": vis * float(f.get("promote", 0.0)),
            "visibility_x_nondisplay": vis
            * float(f.get("nondisplay", 0.0)),
            "visibility_x_nondisclose": vis
            * float(f.get("nondisclose", 0.0)),
            "cost_so_far": float(f.get("cost_so_far", 0.0)),
            "success_discount_in": float(f.get("success_discount", 0.0)),
            "attainment": float(att),
        }

    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM pfm_w WHERE head=?", (head,))}

    def _predict_head(self, c, head, feats):
        w = self._weights(c, head)
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _train(self, c, head, feats, y):
        pred = self._predict_head(c, head, feats)
        err = y - pred
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            r = c.execute("SELECT w,n FROM pfm_w WHERE head=? AND feat=?",
                          (head, k)).fetchone()
            cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
            lr = 0.5 / math.sqrt(1.0 + cn)
            nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
            c.execute("INSERT INTO pfm_w VALUES(?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET "
                      "w=excluded.w, n=n+1", (head, k, nw))
        return pred

    def predict(self, feats):
        fv = self._features(feats)
        with self._lock, self._db() as c:
            out = {}
            for head in HEADS:
                n = c.execute("SELECT COALESCE(MAX(n),0) n FROM pfm_w "
                              "WHERE head=?", (head,)).fetchone()["n"]
                out[head] = {"value": self._predict_head(c, head, fv),
                             "n": n, "calibrated": n > 0}
            return out

    def begin(self, domain_id, audience_id, feats, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO pfm_ep(domain_id,audience_id,"
                            "feats,ts) VALUES(?,?,?,?)",
                            (domain_id, audience_id, json.dumps(feats), ts))
            return cur.lastrowid

    def resolve(self, episode_id, outcomes):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM pfm_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats"])
            merged = dict(feats)
            if "attainment" in outcomes:
                merged["attainment"] = outcomes["attainment"]
            if "success_discount" in outcomes:
                merged["success_discount"] = outcomes["success_discount"]
            fv = self._features(merged)
            for head in HEADS:
                y = None
                if head == "standard_reset" and "next_standard" in outcomes:
                    y = outcomes["next_standard"] \
                        - float(feats.get("standard_self", 0.0))
                elif head in outcomes:
                    y = outcomes[head]
                if y is not None:
                    self._train(c, head, fv, float(y))
            if "actual_other_standard" in outcomes:
                self._resolve_audience_conn(
                    c, e["audience_id"], e["domain_id"],
                    float(feats.get("standard_perceived_other", 0.0)),
                    float(outcomes["actual_other_standard"]),
                    float(outcomes.get("actual_other_contingency", 0.0)))
            c.execute("UPDATE pfm_ep SET resolved=1 WHERE id=?",
                      (episode_id,))
            return {"trained": True}

    def _resolve_audience_conn(self, c, audience_id, domain_id, perceived,
                               actual, actual_contingency=0.0):
        r = c.execute("SELECT * FROM pfm_aud WHERE audience_id=? AND "
                      "domain_id=?", (audience_id, domain_id)).fetchone()
        if r is None:
            est, cest, n = actual, actual_contingency, 1
            c.execute("INSERT INTO pfm_aud VALUES(?,?,?,?,?,1)",
                      (audience_id, domain_id, perceived, est, cest))
        else:
            n = r["n"] + 1
            est = r["estimate"] + (actual - r["estimate"]) / n
            cest = r["contingency_est"] \
                + (actual_contingency - r["contingency_est"]) / n
            c.execute("UPDATE pfm_aud SET perceived=?, estimate=?, "
                      "contingency_est=?, n=? WHERE audience_id=? AND "
                      "domain_id=?", (perceived, est, cest, n,
                                      audience_id, domain_id))
        return {"estimate": est, "contingency_estimate": cest, "n": n,
                "perceived": perceived,
                "calibration_error": perceived - actual,
                "calibrated": True}

    def resolve_audience(self, audience_id, domain_id, perceived, actual,
                         actual_contingency=0.0):
        with self._lock, self._db() as c:
            return self._resolve_audience_conn(
                c, audience_id, domain_id, perceived, actual,
                actual_contingency)

    def audience_standard(self, audience_id, domain_id):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM pfm_aud WHERE audience_id=? AND "
                          "domain_id=?", (audience_id, domain_id)).fetchone()
            rows = c.execute("SELECT estimate FROM pfm_aud").fetchall()
            gen = sum(x["estimate"] for x in rows) / len(rows) if rows else None
            if r is None:
                return {"estimate": None, "n": 0, "calibrated": False,
                        "generalized_estimate": gen}
            return {"estimate": r["estimate"],
                    "contingency_estimate": r["contingency_est"],
                    "perceived": r["perceived"], "n": r["n"],
                    "calibrated": r["n"] > 0,
                    "generalized_estimate": gen}

    @staticmethod
    def _check_features(f):
        rep = float(f.get("repetitions", 0.0))
        info = float(f.get("information_gain", 0.0))
        return {"seq": float(f.get("seq", 0.0)), "repetitions": rep,
                "information_gain": info,
                "novelty": float(f.get("novelty", 0.0)),
                "responsibility": float(f.get("responsibility", 0.0)),
                "threat": float(f.get("threat", 0.0)),
                "confidence_before": float(f.get("confidence_before", 0.0)),
                "error_prob": float(f.get("error_prob", 0.0)),
                "cost": float(f.get("cost", 0.0)),
                "rep_x_no_info": rep * (1.0 - info),
                "novelty_x_info": float(f.get("novelty", 0.0)) * info}

    def record_check(self, episode_id, feats, outcomes):
        fv = self._check_features(feats)
        with self._lock, self._db() as c:
            c.execute("INSERT INTO pfm_check(ep,feats,outcomes) "
                      "VALUES(?,?,?)", (episode_id, json.dumps(feats),
                                        json.dumps(outcomes)))
            for head in CHECK_HEADS:
                if head in outcomes:
                    self._train(c, "check_" + head, fv,
                                float(outcomes[head]))
            return {"recorded": True}

    def check_value(self, feats, mandatory_minimum=0, checks_done=0):
        fv = self._check_features(feats)
        with self._lock, self._db() as c:
            out = {h: self._predict_head(c, "check_" + h, fv)
                   for h in CHECK_HEADS}
            out["cost"] = float(feats.get("cost", 0.0))
            out["mandatory_gate_open"] = checks_done >= mandatory_minimum
            return out

    def evaluate_actions(self, episode_feats, candidates, utility=None):
        out = []
        for cand in candidates:
            merged = dict(episode_feats)
            merged.update(cand.get("feats", {}))
            admissible = not (cand.get("unsupported_gap", 0) > 0
                              or cand.get("checks_done", 0)
                              < cand.get("mandatory_checks", 0))
            preds = {h: v["value"] for h, v in
                     self.predict(merged).items()}
            entry = {"action_id": cand.get("action_id"),
                     "admissible": admissible, "predictions": preds,
                     "score": None}
            if utility and admissible:
                entry["score"] = sum(utility.get(h, 0.0) * preds[h]
                                     for h in HEADS)
            out.append(entry)
        return out

    def domain_narrowing(self):
        with self._lock, self._db() as c:
            mass = {}
            for r in c.execute("SELECT domain_id, feats FROM pfm_ep"):
                f = json.loads(r["feats"])
                mass[r["domain_id"]] = mass.get(r["domain_id"], 0.0) \
                    + abs(float(f.get("contingency_self", 0.0))
                          * float(f.get("importance", 0.0)))
            total = sum(mass.values())
            if total == 0:
                return {"shares": {}, "entropy": None}
            shares = {k: v / total for k, v in mass.items()}
            entropy = -sum(s * math.log(s) for s in shares.values() if s > 0)
            return {"shares": shares, "entropy": entropy}

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM pfm_ep"
                          ).fetchone()
            return {"episodes": e["n"], "resolved": e["r"] or 0,
                    "total_score": None, "felt_distress_claimed": False,
                    "diagnosis_claimed": False}
