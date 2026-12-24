"""Grit traces: perseverance residual and interest stability, audited.

Total grit is not defensible (higher-order structure unconfirmed,
rho=.84 with conscientiousness, incremental validity ~zero; PE facet
carries modest validity, CI weak/possible wording artefact). So: two
separate behavioural traces, never a composite. PE = effort return
after setback residualised against diligence/commitment/interest/
attainability baseline, weighted by setback x voluntary (easy success
teaches nothing, coerced persistence is not PE). CI reported as
allocation stability and interest stability separately, adaptive
switching from dead goals barely dents it, compliance without interest
dissociates visibly. Incremental-validity audit runs continuously:
baseline vs augmented (PE+CI+product) prequential log-loss; if
augmented never beats baseline the module says so numerically. Bid
advisory only, attainability x value gated, never overrides goal
adjustment release, sunk cost not an input. Estimates None until
evidence, uncertainty continuous. felt passion/stamina not claimed,
no causal or trainability claim, passion itself not measured.
"""
import json
import math
import sqlite3
import threading

BASE_FEATS = ("diligence", "commitment", "interest", "attainability")


class GritMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS grit_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, goal_id INTEGER,
              t REAL, feats TEXT);
            CREATE TABLE IF NOT EXISTS grit_goal(
              goal_id INTEGER PRIMARY KEY, pe_w REAL DEFAULT 0,
              pe_ws REAL DEFAULT 0, ci_a_w REAL DEFAULT 0,
              ci_a_ws REAL DEFAULT 0, ci_b_w REAL DEFAULT 0,
              ci_b_ws REAL DEFAULT 0, last_t REAL, last_interest REAL,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS grit_w(
              model TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(model, feat));
            CREATE TABLE IF NOT EXISTS grit_meta(
              id INTEGER PRIMARY KEY, n INTEGER DEFAULT 0,
              loss_base REAL DEFAULT 0, loss_aug REAL DEFAULT 0,
              pe_w REAL DEFAULT 0, pe_ws REAL DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _weights(self, c, model):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM grit_w WHERE model=?", (model,))}

    def _train(self, c, model, feats, y, logistic=True):
        w = self._weights(c, model)
        z = sum(w.get(k, 0.0) * v for k, v in feats.items())
        pred = 1.0 / (1.0 + math.exp(-z)) if logistic else z
        err = y - pred
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            r = c.execute("SELECT w,n FROM grit_w WHERE model=? AND feat=?",
                          (model, k)).fetchone()
            cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
            lr = 0.5 / math.sqrt(1.0 + cn)
            nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
            c.execute("INSERT INTO grit_w VALUES(?,?,?,1) "
                      "ON CONFLICT(model,feat) DO UPDATE SET "
                      "w=excluded.w, n=n+1", (model, k, nw))
        return pred

    def _goal_row(self, c, goal_id):
        r = c.execute("SELECT * FROM grit_goal WHERE goal_id=?",
                      (goal_id,)).fetchone()
        if r is None:
            c.execute("INSERT INTO grit_goal(goal_id) VALUES(?)", (goal_id,))
            r = c.execute("SELECT * FROM grit_goal WHERE goal_id=?",
                          (goal_id,)).fetchone()
        return r

    @staticmethod
    def _pe_ci(row, meta):
        pe = row["pe_ws"] / row["pe_w"] if row["pe_w"] > 0 else None
        ci_a = row["ci_a_ws"] / row["ci_a_w"] if row["ci_a_w"] > 0 else None
        ci_b = row["ci_b_ws"] / row["ci_b_w"] if row["ci_b_w"] > 0 else None
        return pe, ci_a, ci_b

    def observe(self, goal_id, t, effort=0.0, setback=0.0, progress=0.0,
                cost=0.0, returned=0.0, switched=0.0, interest=0.0,
                diligence=0.0, commitment=0.0, attainability=0.0,
                value=0.0, distress=0.0, voluntary=1.0):
        feats_in = {"effort": effort, "setback": setback,
                    "progress": progress, "cost": cost,
                    "returned": returned, "switched": switched,
                    "interest": interest, "diligence": diligence,
                    "commitment": commitment,
                    "attainability": attainability, "value": value,
                    "distress": distress, "voluntary": voluntary}
        with self._lock, self._db() as c:
            row = self._goal_row(c, goal_id)
            meta = c.execute("SELECT * FROM grit_meta WHERE id=1").fetchone()
            pe_before, ci_a_before, ci_b_before = self._pe_ci(row, meta)
            base_feats = {k: float(feats_in[k]) for k in BASE_FEATS}
            # audit prequential: score both models before training
            wb = self._weights(c, "baseline")
            zb = sum(wb.get(k, 0.0) * v for k, v in base_feats.items())
            p_base = 1.0 / (1.0 + math.exp(-zb))
            aug_feats = dict(base_feats)
            aug_feats["pe"] = pe_before or 0.0
            aug_feats["ci_a"] = ci_a_before or 0.0
            aug_feats["ci_b"] = ci_b_before or 0.0
            aug_feats["pe_x_ci_a"] = (pe_before or 0.0) * (ci_a_before or 0.0)
            wa = self._weights(c, "augmented")
            za = sum(wa.get(k, 0.0) * v for k, v in aug_feats.items())
            p_aug = 1.0 / (1.0 + math.exp(-za))
            eps = 1e-9
            loss_base = -(returned * math.log(max(eps, p_base))
                          + (1 - returned) * math.log(max(eps, 1 - p_base)))
            loss_aug = -(returned * math.log(max(eps, p_aug))
                         + (1 - returned) * math.log(max(eps, 1 - p_aug)))
            # PE signal: residual vs baseline regression prediction
            wr = self._weights(c, "residual")
            # baseline expectation: diligence-family mean, plus learned
            # correction (zero-start) -- residual is what diligence
            # alone does not explain
            base_mean = sum(base_feats.values()) / len(base_feats)
            pred_return = base_mean + sum(wr.get(k, 0.0) * v
                                          for k, v in base_feats.items())
            signal = returned - pred_return
            weight = setback * voluntary
            pe_w = row["pe_w"] + weight
            pe_ws = row["pe_ws"] + weight * signal
            # CI allocation + interest stability
            dt = 1.0 if row["last_t"] is None else max(0.0, t - row["last_t"])
            alloc_weight = dt * voluntary
            if switched:
                alloc_weight *= attainability * value
            ci_a_w = row["ci_a_w"] + alloc_weight
            ci_a_ws = row["ci_a_ws"] + alloc_weight * (1.0 - switched)
            prev_interest = row["last_interest"]
            interest_stability = interest if prev_interest is None else \
                interest * (1.0 - abs(interest - prev_interest))
            ci_b_w = row["ci_b_w"] + dt
            ci_b_ws = row["ci_b_ws"] + dt * interest_stability
            c.execute("UPDATE grit_goal SET pe_w=?, pe_ws=?, ci_a_w=?, "
                      "ci_a_ws=?, ci_b_w=?, ci_b_ws=?, last_t=?, "
                      "last_interest=?, n=n+1 WHERE goal_id=?",
                      (pe_w, pe_ws, ci_a_w, ci_a_ws, ci_b_w, ci_b_ws, t,
                       interest, goal_id))
            # train models after scoring
            self._train(c, "residual", base_feats, returned - base_mean, logistic=False)
            self._train(c, "baseline", base_feats, returned)
            self._train(c, "augmented", aug_feats, returned)
            c.execute("INSERT INTO grit_ep(goal_id,t,feats) VALUES(?,?,?)",
                      (goal_id, t, json.dumps(feats_in)))
            c.execute("INSERT INTO grit_meta VALUES(1,1,?,?,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET n=n+1, "
                      "loss_base=loss_base+excluded.loss_base, "
                      "loss_aug=loss_aug+excluded.loss_aug, "
                      "pe_w=pe_w+excluded.pe_w, pe_ws=pe_ws+excluded.pe_ws",
                      (loss_base, loss_aug, weight, weight * signal))
            return {"pe_signal": signal, "predicted_return": pred_return,
                    "loss_base": loss_base, "loss_aug": loss_aug}

    def snapshot(self, goal_id):
        with self._lock, self._db() as c:
            row = c.execute("SELECT * FROM grit_goal WHERE goal_id=?",
                            (goal_id,)).fetchone()
            if row is None:
                return {"pe": None, "ci_a": None, "ci_b": None, "n": 0,
                        "uncertainty": 1.0}
            pe, ci_a, ci_b = self._pe_ci(row, None)
            eff_n = row["pe_w"] + row["ci_a_w"]
            return {"pe": pe, "ci_a": ci_a, "ci_b": ci_b, "n": row["n"],
                    "uncertainty": 1.0 / (1.0 + eff_n)}

    def audit(self):
        with self._lock, self._db() as c:
            meta = c.execute("SELECT * FROM grit_meta WHERE id=1").fetchone()
            if meta is None:
                return {"n": 0, "loss_base": 0.0, "loss_aug": 0.0,
                        "advantage": 0.0}
            return {"n": meta["n"], "loss_base": meta["loss_base"],
                    "loss_aug": meta["loss_aug"],
                    "advantage": meta["loss_base"] - meta["loss_aug"],
                    "augmented_weights": self._weights(c, "augmented")}

    def bid(self, goal_id, attainability=0.0, value=0.0, distress=0.0):
        snap = self.snapshot(goal_id)
        with self._lock, self._db() as c:
            wa = self._weights(c, "augmented")
            pe = snap["pe"] or 0.0
            ci_a = snap["ci_a"] or 0.0
            ci_b = snap["ci_b"] or 0.0
            contribution = (wa.get("pe", 0.0) * pe + wa.get("ci_a", 0.0) * ci_a
                            + wa.get("ci_b", 0.0) * ci_b
                            + wa.get("pe_x_ci_a", 0.0) * pe * ci_a)
            return {"bid": contribution * attainability * value
                    * (1.0 - distress),
                    "contribution": contribution, "advisory_only": True}

    def stats(self):
        with self._lock, self._db() as c:
            goals = c.execute("SELECT COUNT(*) n FROM grit_goal").fetchone()["n"]
            eps = c.execute("SELECT COUNT(*) n FROM grit_ep").fetchone()["n"]
            audit = self.audit()
            return {"goals": goals, "episodes": eps,
                    "audit_advantage": audit["advantage"],
                    "total_score": None, "felt_passion_claimed": False}
