"""Impostor phenomenon: competence-evidence internalization failure.

Neighbours own standards (perfectionism), worth, causal style,
meta-perception and presentation; missing was the transfer function:
objective success evidence and praise arrive, private competence belief
barely moves, others are believed to overestimate competence, and an
evaluative exposure event is forecast as costly. Fake-gap, discounting,
external/luck share and exposure forecast stay separate ledgers, never
one score, no bands or diagnosis (not DSM/ICD; prevalence spread is a
cutoff artefact). Anticipatory load, performance and belief updating
are independent heads (anxiety need not cost performance); other-focus
upside head sign-free; concerns-not-strivings coupling learned, never
assumed; context numeric only, no demographic prior. Cold predictions
exactly 0 uncalibrated; consolidating lived data learns consolidation,
no impostor prior baked in. felt_fraudulence=False, felt_anxiety=False,
diagnosis_claimed=False, deception_claimed=False always. A meta-gap is
not evidence of actual fraud or incompetence; exposure forecast is
never advice to conceal or avoid legitimate evaluation.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("belief_delta", "praise_uptake", "external_share",
         "effort_nonability", "exposure_prob", "exposure_cost",
         "anticipatory_load", "overprep_delta", "delay_delta",
         "relief_delta", "next_expectancy_delta", "other_focus",
         "performance_delta")


class ImpostorMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS imp_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain_id INTEGER,
              audience_id INTEGER, feats TEXT, outcomes TEXT,
              resolved INTEGER DEFAULT 0, ts REAL);
            CREATE TABLE IF NOT EXISTS imp_w(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @staticmethod
    def _features(f):
        ev = float(f.get("evidence", 0.0))
        priv = float(f.get("private_belief", 0.0))
        meta = float(f.get("meta_estimate", 0.0))
        meta_gap = meta - priv
        ev_gap = ev - priv
        return {
            "evidence": ev, "private_belief": priv, "meta_estimate": meta,
            "meta_gap": meta_gap, "evidence_gap": ev_gap,
            "praise": float(f.get("praise", 0.0)),
            "scrutiny": float(f.get("scrutiny", 0.0)),
            "novelty": float(f.get("novelty", 0.0)),
            "feedback_ambiguity": float(f.get("feedback_ambiguity", 0.0)),
            "comparison_salience": float(f.get("comparison_salience", 0.0)),
            "importance": float(f.get("importance", 0.0)),
            "effort": float(f.get("effort", 0.0)),
            "help_received": float(f.get("help_received", 0.0)),
            "delay": float(f.get("delay", 0.0)),
            "overprep": float(f.get("overprep", 0.0)),
            "prior_successes": float(f.get("prior_successes", 0.0)),
            "worth_slope": float(f.get("worth_slope", 0.0)),
            "concern_mistake": float(f.get("concern_mistake", 0.0)),
            "locus_positive": float(f.get("locus_positive", 0.0)),
            "meta_gap_x_scrutiny": meta_gap * float(f.get("scrutiny", 0.0)),
            "evidence_gap_x_praise": ev_gap * float(f.get("praise", 0.0)),
            "meta_gap_x_novelty": meta_gap * float(f.get("novelty", 0.0)),
            "meta_gap_x_ambiguity": meta_gap
            * float(f.get("feedback_ambiguity", 0.0)),
            "success_x_effort": max(0.0, ev) * float(f.get("effort", 0.0)),
            "success_x_delay": max(0.0, ev) * float(f.get("delay", 0.0)),
            "gap_x_importance": meta_gap * float(f.get("importance", 0.0)),
        }

    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM imp_w WHERE head=?", (head,))}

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
            r = c.execute("SELECT w,n FROM imp_w WHERE head=? AND feat=?",
                          (head, k)).fetchone()
            cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
            lr = 0.5 / math.sqrt(1.0 + cn)
            nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
            c.execute("INSERT INTO imp_w VALUES(?,?,?,1) "
                      "ON CONFLICT(head,feat) DO UPDATE SET "
                      "w=excluded.w, n=n+1", (head, k, nw))

    def predict(self, feats):
        fv = self._features(feats)
        with self._lock, self._db() as c:
            out = {}
            for head in HEADS:
                n = c.execute("SELECT COALESCE(MAX(n),0) n FROM imp_w "
                              "WHERE head=?", (head,)).fetchone()["n"]
                out[head] = {"value": self._predict_head(c, head, fv),
                             "n": n, "calibrated": n > 0}
            return out

    def begin(self, domain_id, audience_id, feats, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute("INSERT INTO imp_ep(domain_id,audience_id,"
                            "feats,ts) VALUES(?,?,?,?)",
                            (domain_id, audience_id, json.dumps(feats), ts))
            return cur.lastrowid

    def resolve(self, episode_id, outcomes):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM imp_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            fv = self._features(json.loads(e["feats"]))
            for head in HEADS:
                if head in outcomes:
                    self._train(c, head, fv, float(outcomes[head]))
            c.execute("UPDATE imp_ep SET resolved=1, outcomes=? WHERE id=?",
                      (json.dumps(outcomes), episode_id))
            return {"trained": True}

    def profile(self, domain_id=None):
        with self._lock, self._db() as c:
            if domain_id is None:
                rows = c.execute("SELECT * FROM imp_ep WHERE resolved=1"
                                 ).fetchall()
            else:
                rows = c.execute("SELECT * FROM imp_ep WHERE resolved=1 "
                                 "AND domain_id=?", (domain_id,)).fetchall()
            pos_bd = pos_gap = neg_bd = neg_gap = 0.0
            pos_n = neg_n = 0
            praise_sum = uptake_sum = 0.0
            meta_gaps, ev_gaps = [], []
            consol_num = consol_den = 0.0
            exp_forecast = exp_actual = 0.0
            exp_n = 0
            for r in rows:
                f = json.loads(r["feats"])
                o = json.loads(r["outcomes"] or "{}")
                fv = self._features(f)
                meta_gaps.append(fv["meta_gap"])
                ev_gaps.append(fv["evidence_gap"])
                if fv["evidence_gap"] > 0 and "belief_delta" in o:
                    pos_bd += o["belief_delta"]
                    pos_gap += fv["evidence_gap"]
                    pos_n += 1
                if fv["evidence_gap"] < 0 and "belief_delta" in o:
                    neg_bd += o["belief_delta"]
                    neg_gap += fv["evidence_gap"]
                    neg_n += 1
                if f.get("praise", 0) > 0 and "praise_uptake" in o:
                    praise_sum += f["praise"]
                    uptake_sum += o["praise_uptake"]
                if fv["evidence_gap"] > 0 \
                        and "next_expectancy_delta" in o:
                    consol_num += o["next_expectancy_delta"]
                    consol_den += fv["evidence_gap"]
                if "exposure_prob" in o and "exposure_actual" in o:
                    exp_forecast += o["exposure_prob"]
                    exp_actual += o["exposure_actual"]
                    exp_n += 1

            def ratio(num, den, n):
                if den == 0 or n == 0:
                    return None
                return (num / den) * (n / (n + 2))

            return {
                "n": len(rows),
                "internalization_pos": ratio(pos_bd, pos_gap, pos_n),
                "internalization_neg": ratio(neg_bd, neg_gap, neg_n),
                "praise_discount": (1 - uptake_sum / praise_sum)
                if praise_sum > 0 else None,
                "mean_meta_gap": (sum(meta_gaps) / len(meta_gaps)
                                  if meta_gaps else None),
                "mean_evidence_gap": (sum(ev_gaps) / len(ev_gaps)
                                      if ev_gaps else None),
                "consolidation": (consol_num / consol_den
                                  if consol_den > 0 else None),
                "exposure_calibration_error":
                    (abs(exp_forecast / exp_n - exp_actual / exp_n)
                     if exp_n else None),
                "total_score": None, "label": None,
            }

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n, SUM(resolved) r FROM imp_ep"
                          ).fetchone()
            return {"episodes": e["n"], "resolved": e["r"] or 0,
                    "felt_fraudulence": False, "felt_anxiety": False,
                    "diagnosis_claimed": False,
                    "deception_claimed": False}
