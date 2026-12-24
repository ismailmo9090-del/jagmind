"""Performance / error monitoring & post-error adjustment.

Trial-level monitor separating three quantities never assumed coupled:
internal detection (learned probability, cold 0.5), pre-feedback
awareness probe (rejected after resolve -- hindsight guard), and the
adjustment vector (threshold, drift/attention, inhibit, switch,
evidence sampling, revisit). Adjustment signs are learned per context
from whether applied adjustments actually paid (net advantage vs
baseline minus time price), so post-error slowing or speeding can each
earn their sign -- error cause features (speed pressure, evidence
quality, latency) interact with the error signal. Feedback credit
scales with information gain |error - awareness| (redundant feedback
teaches little), discounted by delay/reliability; value updates scale
with prediction error so hypercorrection emerges. Corrections bind
erroneous -> correction action with strength toward verified retention.
Unresolved error traces: adaptive revisits (new info + verified) shrink
them; information-free dwell only grows rumination load -- continuous
quantities, no clinical label. Previous-conflict competes against
repetition features (Gratton confound control). Functional analogue:
no ERN/Pe, no consciousness claim; awareness only as valid as the
caller's pre-feedback probe; weights causal only if applied
adjustments actually varied.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("threshold", "drift", "inhibit", "switch", "sample", "revisit")
DETECT_FEATS = ("conflict", "confidence", "evidence", "speed_press",
                "latency_z", "affect", "stakes")


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


class PerformanceMonitorMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS pmon_trial(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ctx TEXT, action TEXT,
              intended TEXT, rival_act REAL, own_act REAL,
              confidence REAL, evidence REAL, speed_press REAL,
              stakes REAL, affect REAL, latency_z REAL,
              conflict_pre REAL, pred REAL, detection REAL, probe REAL,
              correctness REAL, payoff REAL, info_gain REAL,
              prev_trial INTEGER, applied TEXT, adj_feats TEXT,
              resolved INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS pmon_value(
              ctx TEXT, action TEXT, value REAL DEFAULT 0,
              n INTEGER DEFAULT 0, sum_pay REAL DEFAULT 0,
              PRIMARY KEY(ctx, action));
            CREATE TABLE IF NOT EXISTS pmon_w(
              ctx TEXT, head TEXT, feat TEXT, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
            CREATE TABLE IF NOT EXISTS pmon_detect(
              feat TEXT PRIMARY KEY, w REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pmon_correction(
              ctx TEXT, from_action TEXT, to_action TEXT,
              strength REAL DEFAULT 0, n INTEGER DEFAULT 0,
              verified_sum REAL DEFAULT 0,
              PRIMARY KEY(ctx, from_action, to_action));
            CREATE TABLE IF NOT EXISTS pmon_open(
              trial INTEGER PRIMARY KEY, ctx TEXT, unresolved REAL,
              rumination REAL DEFAULT 0, revisits INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pmon_ctx(
              ctx TEXT PRIMARY KEY, n INTEGER DEFAULT 0,
              sum_pay REAL DEFAULT 0, last_conflict REAL DEFAULT 0,
              last_action TEXT, orient_load REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pmon_meta(
              k TEXT PRIMARY KEY, v REAL, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _ctx(self, c, ctx):
        r = c.execute("SELECT * FROM pmon_ctx WHERE ctx=?",
                      (str(ctx),)).fetchone()
        if r is None:
            c.execute("INSERT INTO pmon_ctx(ctx) VALUES(?)", (str(ctx),))
            r = c.execute("SELECT * FROM pmon_ctx WHERE ctx=?",
                          (str(ctx),)).fetchone()
        return r

    def _value(self, c, ctx, action):
        r = c.execute("SELECT value FROM pmon_value WHERE ctx=? AND "
                      "action=?", (str(ctx), str(action))).fetchone()
        return r["value"] if r else 0.0

    def begin(self, ctx, action, intended=None, own_act=1.0, rival_act=0.0,
              confidence=0.5, evidence=0.5, speed_press=0.0, stakes=0.0,
              affect=0.0, latency_z=0.0, prev_trial=None,
              applied=(0.0,) * 6, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            self._ctx(c, ctx)
            pred = _sigmoid(self._value(c, ctx, action))
            conflict = own_act * rival_act
            dfeats = {"conflict": conflict, "confidence": confidence,
                      "evidence": evidence, "speed_press": speed_press,
                      "latency_z": latency_z, "affect": affect,
                      "stakes": stakes}
            dw = {r["feat"]: r["w"] for r in
                  c.execute("SELECT feat,w FROM pmon_detect")}
            detection = _sigmoid(sum(dw.get(k, 0.0) * v
                                     for k, v in dfeats.items()))
            cur = c.execute(
                "INSERT INTO pmon_trial(ctx,action,intended,rival_act,"
                "own_act,confidence,evidence,speed_press,stakes,affect,"
                "latency_z,conflict_pre,pred,detection,prev_trial,applied,"
                "ts) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(ctx), str(action),
                 str(intended) if intended is not None else None,
                 rival_act, own_act, confidence, evidence, speed_press,
                 stakes, affect, latency_z, conflict, pred, detection,
                 prev_trial, json.dumps(list(applied)), ts))
            return {"trial": cur.lastrowid, "pred_success": pred,
                    "conflict": conflict, "detection": detection,
                    "error_likelihood": detection}

    def probe(self, trial, self_report_error_prob):
        with self._lock, self._db() as c:
            t = c.execute("SELECT resolved FROM pmon_trial WHERE id=?",
                          (trial,)).fetchone()
            if t is None or t["resolved"]:
                return {"accepted": False,
                        "reason": "probe_after_resolve_rejected"}
            c.execute("UPDATE pmon_trial SET probe=? WHERE id=?",
                      (self_report_error_prob, trial))
            return {"accepted": True}

    def _adj_feats(self, c, t, error_label, info_gain, surprise,
                   unresolved):
        ctx = self._ctx(c, t["ctx"])
        awareness = t["probe"] if t["probe"] is not None else t["detection"]
        return {
            "intercept": 1.0,
            "conflict_pre": t["conflict_pre"],
            "conflict_post": t["conflict_pre"],
            "detection": t["detection"],
            "awareness": awareness,
            "info_gain": info_gain,
            "surprise": surprise,
            "neg_error": max(0.0, t["pred"] - (1.0 - error_label)),
            "confidence": t["confidence"],
            "speed_press": t["speed_press"],
            "evidence": t["evidence"],
            "stakes": t["stakes"],
            "affect": t["affect"],
            "unresolved": unresolved,
            "latency_z": t["latency_z"],
            "prev_conflict": ctx["last_conflict"],
            "same_action": 1.0 if ctx["last_action"] == t["action"] else 0.0,
            "orient_load": ctx["orient_load"],
            "detection_x_surprise": t["detection"] * surprise,
            "speed_x_error": t["speed_press"] * error_label,
            "evidence_x_error": t["evidence"] * error_label,
            "affect_x_unresolved": t["affect"] * unresolved,
        }

    def _recommend(self, c, ctx, feats):
        out = {}
        for head in HEADS:
            w = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat,w FROM pmon_w WHERE ctx=? AND head=?",
                (str(ctx), head))}
            out[head] = math.tanh(sum(w.get(k, 0.0) * v
                                      for k, v in feats.items()))
        return out

    def resolve(self, trial, correctness, payoff, feedback_delay=0.0,
                feedback_reliability=1.0, correction_action=None,
                correction_verified=0.0, price_of_time=0.0):
        with self._lock, self._db() as c:
            t = c.execute("SELECT * FROM pmon_trial WHERE id=?",
                          (trial,)).fetchone()
            if t is None or t["resolved"]:
                return {"trained": False}
            error_label = 1.0 - correctness
            awareness = t["probe"] if t["probe"] is not None \
                else t["detection"]
            info_gain = feedback_reliability * abs(error_label - awareness)
            eligibility = (1 - (1 - t["detection"]) * (1 - info_gain)) \
                / (1.0 + feedback_delay)
            signed_err = payoff - t["pred"]
            surprise = abs(signed_err)
            # value update (hypercorrection via prediction error)
            old_v = self._value(c, t["ctx"], t["action"])
            delta_v = eligibility * signed_err
            c.execute("INSERT INTO pmon_value(ctx,action,value,n,sum_pay) "
                      "VALUES(?,?,?,?,?) ON CONFLICT(ctx,action) DO UPDATE "
                      "SET value=excluded.value, n=n+1, "
                      "sum_pay=sum_pay+excluded.sum_pay",
                      (t["ctx"], t["action"], old_v + delta_v, 1, payoff))
            # detection weights logistic gradient on error label
            dfeats = {"conflict": t["conflict_pre"],
                      "confidence": t["confidence"],
                      "evidence": t["evidence"],
                      "speed_press": t["speed_press"],
                      "latency_z": t["latency_z"], "affect": t["affect"],
                      "stakes": t["stakes"]}
            dw = {r["feat"]: r["w"] for r in
                  c.execute("SELECT feat,w FROM pmon_detect")}
            denom = 1.0 + sum(v * v for v in dfeats.values())
            for k, v in dfeats.items():
                if v == 0.0:
                    continue
                nw = max(-6.0, min(6.0, dw.get(k, 0.0)
                                   + 0.5 * (error_label - t["detection"])
                                   * v / denom * 4.0))
                c.execute("INSERT INTO pmon_detect(feat,w,n) VALUES(?,?,1) "
                          "ON CONFLICT(feat) DO UPDATE SET w=excluded.w, "
                          "n=n+1", (k, nw))
            for name, pred_p in (("detect_brier", t["detection"]),
                                 ("probe_brier", t["probe"])):
                if pred_p is None:
                    continue
                r = c.execute("SELECT v,n FROM pmon_meta WHERE k=?",
                              (name,)).fetchone()
                n = (r["n"] + 1) if r else 1
                old = r["v"] if r else 0.0
                c.execute("INSERT INTO pmon_meta(k,v,n) VALUES(?,?,?) "
                          "ON CONFLICT(k) DO UPDATE SET v=excluded.v, "
                          "n=excluded.n",
                          (name, old + ((error_label - pred_p) ** 2
                                        - old) / n, n))
            # correction binding
            if correction_action is not None:
                r = c.execute("SELECT strength FROM pmon_correction WHERE "
                              "ctx=? AND from_action=? AND to_action=?",
                              (t["ctx"], t["action"],
                               str(correction_action))).fetchone()
                old_s = r["strength"] if r else 0.0
                new_s = old_s + 0.5 * (correction_verified - old_s) \
                    if r else 0.5 * correction_verified
                c.execute("INSERT INTO pmon_correction VALUES(?,?,?,?,1,?) "
                          "ON CONFLICT(ctx,from_action,to_action) DO "
                          "UPDATE SET strength=excluded.strength, n=n+1, "
                          "verified_sum=verified_sum+excluded.verified_sum",
                          (t["ctx"], t["action"], str(correction_action),
                           new_s, correction_verified))
            unresolved = error_label * eligibility \
                * (1.0 - correction_verified)
            if unresolved > 0:
                c.execute("INSERT OR REPLACE INTO pmon_open"
                          "(trial,ctx,unresolved) VALUES(?,?,?)",
                          (trial, t["ctx"], unresolved))
            feats = self._adj_feats(c, t, error_label, info_gain, surprise,
                                    unresolved)
            # credit previous trial's applied adjustment
            ctx_row = self._ctx(c, t["ctx"])
            baseline = (ctx_row["sum_pay"] / ctx_row["n"]
                        if ctx_row["n"] else 0.0)
            if t["prev_trial"] is not None:
                prev = c.execute("SELECT * FROM pmon_trial WHERE id=?",
                                 (t["prev_trial"],)).fetchone()
                if prev and prev["adj_feats"]:
                    x_prev = json.loads(prev["adj_feats"])
                    applied = json.loads(t["applied"])
                    advantage = payoff - baseline \
                        - price_of_time * t["latency_z"]
                    w_by_head = {}
                    pred_a = 0.0
                    for hi, head in enumerate(HEADS):
                        w = {r["feat"]: r["w"] for r in c.execute(
                            "SELECT feat,w FROM pmon_w WHERE ctx=? AND "
                            "head=?", (t["ctx"], head))}
                        w_by_head[head] = w
                        pred_a += applied[hi] * sum(
                            w.get(k, 0.0) * v for k, v in x_prev.items())
                    err_a = advantage - pred_a
                    denom_a = 1.0 + sum(v * v for v in x_prev.values()) \
                        + sum(a * a for a in applied)
                    for hi, head in enumerate(HEADS):
                        if applied[hi] == 0.0:
                            continue
                        w = w_by_head[head]
                        for k, v in x_prev.items():
                            if v == 0.0:
                                continue
                            nw = max(-6.0, min(6.0, w.get(k, 0.0)
                                               + 0.5 * err_a * applied[hi]
                                               * v / denom_a * 4.0))
                            c.execute(
                                "INSERT INTO pmon_w(ctx,head,feat,w,n) "
                                "VALUES(?,?,?,?,1) ON CONFLICT(ctx,head,"
                                "feat) DO UPDATE SET w=excluded.w, n=n+1",
                                (t["ctx"], head, k, nw))
            c.execute("UPDATE pmon_ctx SET n=n+1, sum_pay=sum_pay+?, "
                      "last_conflict=?, last_action=?, "
                      "orient_load=0.8*orient_load+? WHERE ctx=?",
                      (payoff, t["conflict_pre"], t["action"], surprise,
                       t["ctx"]))
            c.execute("UPDATE pmon_trial SET correctness=?, payoff=?, "
                      "info_gain=?, adj_feats=?, resolved=1 WHERE id=?",
                      (correctness, payoff, info_gain, json.dumps(feats),
                       trial))
            return {"trained": True, "signed_error": signed_err,
                    "surprise": surprise, "info_gain": info_gain,
                    "eligibility": eligibility, "value_delta": delta_v,
                    "unresolved": unresolved,
                    "recommended": self._recommend(c, t["ctx"], feats)}

    def adjustment(self, ctx, trial=None):
        with self._lock, self._db() as c:
            if trial is not None:
                t = c.execute("SELECT adj_feats FROM pmon_trial WHERE id=?",
                              (trial,)).fetchone()
                feats = json.loads(t["adj_feats"]) if t and t["adj_feats"] \
                    else {"intercept": 1.0}
            else:
                t = c.execute("SELECT adj_feats FROM pmon_trial WHERE "
                              "ctx=? AND resolved=1 ORDER BY id DESC "
                              "LIMIT 1", (str(ctx),)).fetchone()
                feats = json.loads(t["adj_feats"]) if t and t["adj_feats"] \
                    else {"intercept": 1.0}
            ctx_row = self._ctx(c, ctx)
            open_load = c.execute("SELECT COALESCE(SUM(unresolved),0) u, "
                                  "COALESCE(SUM(rumination),0) r FROM "
                                  "pmon_open WHERE ctx=?",
                                  (str(ctx),)).fetchone()
            return {"vector": self._recommend(c, ctx, feats),
                    "orient_load": ctx_row["orient_load"],
                    "unresolved_load": open_load["u"],
                    "rumination_load": open_load["r"]}

    def revisit(self, trial, dwell, new_info, correction_verified=0.0):
        with self._lock, self._db() as c:
            r = c.execute("SELECT * FROM pmon_open WHERE trial=?",
                          (trial,)).fetchone()
            if r is None:
                return {"unresolved": 0.0, "rumination": 0.0}
            unresolved = r["unresolved"] \
                * (1.0 - new_info * correction_verified)
            rumination = r["rumination"] \
                + dwell * r["unresolved"] * (1.0 - new_info)
            c.execute("UPDATE pmon_open SET unresolved=?, rumination=?, "
                      "revisits=revisits+1 WHERE trial=?",
                      (unresolved, rumination, trial))
            return {"unresolved": unresolved, "rumination": rumination,
                    "revisits": r["revisits"] + 1}

    def correction(self, ctx, from_action):
        with self._lock, self._db() as c:
            r = c.execute("SELECT to_action, strength FROM "
                          "pmon_correction WHERE ctx=? AND from_action=? "
                          "ORDER BY strength DESC LIMIT 1",
                          (str(ctx), str(from_action))).fetchone()
            if r is None:
                return {"to_action": None, "strength": 0.0}
            return {"to_action": r["to_action"], "strength": r["strength"],
                    "from_value": _sigmoid(self._value(c, ctx, from_action)),
                    "to_value": _sigmoid(self._value(c, ctx,
                                                     r["to_action"]))}

    def stats(self):
        with self._lock, self._db() as c:
            trials = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM "
                               "pmon_trial").fetchone()
            meta = {r["k"]: round(r["v"], 4) for r in
                    c.execute("SELECT k,v FROM pmon_meta")}
            open_r = c.execute("SELECT COUNT(*) n, "
                               "COALESCE(SUM(rumination),0) rum FROM "
                               "pmon_open").fetchone()
            norms = {}
            for head in HEADS:
                r = c.execute("SELECT SUM(w*w) s FROM pmon_w WHERE head=?",
                              (head,)).fetchone()
                norms[head] = round(math.sqrt(r["s"] or 0.0), 4)
            return {"trials": trials["n"], "resolved": trials["r"] or 0,
                    "brier": meta, "open_traces": open_r["n"],
                    "rumination_load": round(open_r["rum"], 4),
                    "weight_norms": norms,
                    "consciousness_claimed": False}
