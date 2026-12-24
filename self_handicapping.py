"""Self-handicapping: anticipatory obstacle creation/claim, shield cycle.

Delay-as-relief (procrastination), worth contingency, post-investment
justification (escalation) and presentation gates exist; missing was
the pre-outcome obstacle itself: claimed vs behavioural channels never
summed (different cost/credibility/audience penalty), timing lock
definitional (obstacle after outcome is post-hoc, counted only, never
trained as anticipatory), discount trained only on failure and augment
only on success, diagnosticity/learning loss made visible, relief ->
repeat cycle statistic. Trigger is ability uncertainty under threat,
not low ability; defensive pessimism separated by preparation delta.
This module models and detects only: it manufactures no excuse,
generates no wording, asserts no obstacle; unsupported claims are
data about a tendency, never admissible presentation (self_presentation
gate remains outbound authority). Admissible interventions are
subtractive/truthful only. felt_esteem=False, felt_shame=False, no
diagnosis/trait label/ranking; population correlations never priors.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("claimed", "behavioural", "discount", "augment", "worth_delta",
         "performance_cost", "relief", "audience_penalty",
         "learning_loss", "repeat")
INPUTS = ("threat", "ability_uncertainty", "worth_contingency",
          "expectancy", "importance", "diagnosticity",
          "prior_noncontingent", "prior_failure", "audience_presence",
          "audience_salience_public", "audience_salience_private",
          "obstacle_credibility", "obstacle_cost",
          "obstacle_reversibility", "effort_available",
          "preparation_delta", "chosen", "foreseeable",
          "self_esteem_level")


class SelfHandicappingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS shc_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain_id INTEGER,
              audience_id INTEGER, feats TEXT, obstacle TEXT,
              outcomes TEXT, resolved INTEGER DEFAULT 0,
              outcome_ts REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS shc_w(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS shc_meta(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @staticmethod
    def _features(f, obstacle=None):
        g = {k: float(f.get(k, 0.0)) for k in INPUTS}
        claimed = float((obstacle or {}).get("claimed", 0.0))
        behav = float((obstacle or {}).get("behavioural", 0.0))
        g.update({
            "threat_x_uncertainty": g["threat"] * g["ability_uncertainty"],
            "threat_x_contingency": g["threat"] * g["worth_contingency"],
            "uncertainty_x_noncontingent": g["ability_uncertainty"]
            * g["prior_noncontingent"],
            "audience_x_salience_public": g["audience_presence"]
            * g["audience_salience_public"],
            "salience_private_x_threat": g["audience_salience_private"]
            * g["threat"],
            "credibility_x_claimed": g["obstacle_credibility"] * claimed,
            "credibility_x_behavioural": g["obstacle_credibility"] * behav,
            "cost_x_reversibility": g["obstacle_cost"]
            * g["obstacle_reversibility"],
            "diagnosticity_x_threat": g["diagnosticity"] * g["threat"],
            "claimed_in": claimed, "behavioural_in": behav,
            "esteem_x_threat": g["self_esteem_level"] * g["threat"],
        })
        return g

    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM shc_w WHERE head=?", (head,))}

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
            r = c.execute("SELECT w,n FROM shc_w WHERE head=? AND feat=?",
                          (head, k)).fetchone()
            cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
            lr = 0.5 / math.sqrt(1.0 + cn)
            nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
            c.execute("INSERT INTO shc_w VALUES(?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET "
                      "w=excluded.w, n=n+1", (head, k, nw))

    def predict(self, feats, obstacle=None):
        fv = self._features(feats, obstacle)
        with self._lock, self._db() as c:
            out = {}
            for head in HEADS:
                n = c.execute("SELECT COALESCE(MAX(n),0) n FROM shc_w "
                              "WHERE head=?", (head,)).fetchone()["n"]
                out[head] = {"value": self._predict_head(c, head, fv),
                             "n": n, "calibrated": n > 0}
            return out

    def begin(self, domain_id, audience_id, feats, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO shc_ep(domain_id,audience_id,"
                            "feats,ts) VALUES(?,?,?,?)",
                            (domain_id, audience_id, json.dumps(feats), ts))
            return {"episode_id": cur.lastrowid,
                    "predictions": self.predict(feats)}

    def record_obstacle(self, episode_id, obstacle_id, claimed=0.0,
                        behavioural=0.0, credibility=0.0, cost=0.0,
                        preparation_delta=0.0, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM shc_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None:
                return {"recorded": False}
            if e["resolved"] or (e["outcome_ts"] is not None
                                 and ts >= e["outcome_ts"]):
                c.execute("INSERT INTO shc_meta VALUES('posthoc',1) "
                          "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"recorded": False, "posthoc": True}
            obstacle = {"obstacle_id": obstacle_id, "claimed": claimed,
                        "behavioural": behavioural,
                        "credibility": credibility, "cost": cost,
                        "preparation_delta": preparation_delta, "ts": ts}
            c.execute("UPDATE shc_ep SET obstacle=? WHERE id=?",
                      (json.dumps(obstacle), episode_id))
            feats = json.loads(e["feats"])
            feats["obstacle_credibility"] = credibility
            feats["obstacle_cost"] = cost
            feats["preparation_delta"] = preparation_delta
            fv = self._features(feats, obstacle)
            self._train(c, "claimed", fv, float(claimed))
            self._train(c, "behavioural", fv, float(behavioural))
            return {"recorded": True, "posthoc": False}

    def resolve(self, episode_id, outcome_valence, outcomes=None, ts=None):
        outcomes = outcomes or {}
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM shc_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats"])
            obstacle = json.loads(e["obstacle"]) if e["obstacle"] else None
            if obstacle:
                feats["obstacle_credibility"] = obstacle.get(
                    "credibility", 0.0)
                feats["obstacle_cost"] = obstacle.get("cost", 0.0)
                feats["preparation_delta"] = obstacle.get(
                    "preparation_delta", 0.0)
            fv = self._features(feats, obstacle)
            # discount only on failure, augment only on success
            if outcome_valence < 0 and "discount" in outcomes:
                self._train(c, "discount", fv, float(outcomes["discount"]))
            if outcome_valence > 0 and "augment" in outcomes:
                self._train(c, "augment", fv, float(outcomes["augment"]))
            for head in ("worth_delta", "performance_cost", "relief",
                         "audience_penalty", "learning_loss", "repeat"):
                if head in outcomes:
                    self._train(c, head, fv, float(outcomes[head]))
            stored = dict(outcomes)
            stored["outcome_valence"] = outcome_valence
            c.execute("UPDATE shc_ep SET resolved=1, outcomes=?, "
                      "outcome_ts=? WHERE id=?",
                      (json.dumps(stored), ts, episode_id))
            return {"trained": True}

    def profile(self, domain_id=None):
        with self._lock, self._db() as c:
            if domain_id is None:
                rows = c.execute("SELECT * FROM shc_ep ORDER BY id").fetchall()
            else:
                rows = c.execute("SELECT * FROM shc_ep WHERE domain_id=? "
                                 "ORDER BY id", (domain_id,)).fetchall()
            claimed_vals, behav_vals = [], []
            seq = []
            for r in rows:
                ob = json.loads(r["obstacle"]) if r["obstacle"] else None
                o = json.loads(r["outcomes"] or "{}")
                if ob:
                    claimed_vals.append(ob.get("claimed", 0.0))
                    behav_vals.append(ob.get("behavioural", 0.0))
                seq.append((o.get("relief"),
                            (ob.get("claimed", 0.0)
                             + ob.get("behavioural", 0.0)) if ob else 0.0))
            # cycle: obstacle level after relief-positive vs other
            after_pos, after_other = [], []
            for idx in range(len(seq) - 1):
                relief = seq[idx][0]
                if relief is None:
                    continue
                (after_pos if relief > 0 else after_other).append(
                    seq[idx + 1][1])
            cycle = None
            if after_pos and after_other:
                cycle = sum(after_pos) / len(after_pos) \
                    - sum(after_other) / len(after_other)
            return {"episodes": len(rows),
                    "mean_claimed": (sum(claimed_vals) / len(claimed_vals)
                                     if claimed_vals else None),
                    "mean_behavioural": (sum(behav_vals) / len(behav_vals)
                                         if behav_vals else None),
                    "cycle_statistic": cycle, "label": None}

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM shc_ep"
                          ).fetchone()
            post = c.execute("SELECT v FROM shc_meta WHERE k='posthoc'"
                             ).fetchone()
            heads = {}
            for h in HEADS:
                r = c.execute("SELECT COALESCE(MAX(n),0) n FROM shc_w "
                              "WHERE head=?", (h,)).fetchone()
                heads[h] = r["n"]
            return {"episodes": e["n"], "resolved": e["r"] or 0,
                    "posthoc_rejected": int(post["v"]) if post else 0,
                    "head_n": heads, "felt": False,
                    "felt_esteem": False, "felt_shame": False,
                    "excuse_generation_api": False}
