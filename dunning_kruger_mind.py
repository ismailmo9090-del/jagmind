"""Metacognitive skill-assessment error (Round 193).

The descriptive Dunning-Kruger pattern replicates trivially; the
metacognitive interpretation is contested and, where artifact-resistant
tests find it, small. Regressing assessment error S-Y on contemporaneous
actual Y manufactures the pattern by identity (Cov(S-Y,Y) = -Var(e_y)
under an unbiased noisy assessor), and a constant better-than-average
lift plus regression to the mean plus bounded scales reproduce the
classic quartile graph from pure noise. This module is therefore an
excess-over-artifact estimator, not a DK detector: error is regressed
on a lagged independent skill estimate L (Cov = 0 under the null), the
constant absorbs BTA, prior-estimate features absorb shrinkage,
bound-room absorbs floor/ceiling asymmetry, and an artifact-null audit
simulates unbiased-noisy and BTA-only assessors through the same
training path. Returning "no excess" is a first-class, scientifically
respectable outcome. The popular confidence-vs-competence peak curve is
not in the original paper and is never encoded; no quartile labels.
Within-mind estimand across domains/episodes; aggregate descriptive
outputs only, never a label or diagnosis about the owner or anyone, no
per-person score endpoint. Self-estimates are recorded before outcomes
(sequence enforced, violations contaminated never trained); owner
episodes never train and owner values return exactly. Cold prediction
of every error is exactly 0.0. felt_confidence=False,
diagnosis_claimed=False, descriptive_only=True.
"""
import json
import math
import random
import sqlite3
import threading

HEAD_NAMES = {0: "err_abs", 1: "err_rel", 2: "peer_err",
              3: "item_resolution", 4: "feedback_update",
              5: "other_resolution"}


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class DunningKrugerMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS dk_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, domain_id INTEGER,
                  ctx INTEGER, target_id INTEGER, seq INTEGER,
                  prior_abs REAL, self_abs REAL, self_pct REAL,
                  peer_mean_est REAL, difficulty REAL, mods TEXT,
                  owner_directive INTEGER DEFAULT 0, resolved INTEGER DEFAULT 0,
                  actual_abs REAL, actual_pct REAL, peer_mean_actual REAL,
                  skill_lag REAL, skill_lag_n INTEGER, pred_before REAL,
                  trained INTEGER DEFAULT 0, order_ok INTEGER DEFAULT 1);
                CREATE TABLE IF NOT EXISTS dk_item(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ep_id INTEGER,
                  judged_correct REAL, correct INTEGER, other INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS dk_w(
                  ctx INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS dk_log(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                  head INTEGER, pred REAL, target REAL, err REAL,
                  trained INTEGER, owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS dk_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- features ----------
    def _phi(self, skill_lag, prior_abs=0.5, difficulty=0.5, mods=None,
             surprise=0.0, head=0):
        m = mods or {}
        g = lambda k, d=0.0: float(m.get(k, d))
        lag_c = (skill_lag - 0.5) if skill_lag is not None else 0.0
        prior_c = prior_abs - 0.5
        return {"const": 1.0, "skill_lag_c": lag_c,
                "skill_lag_sq_c": lag_c * lag_c - 1.0 / 12.0,
                "prior_c": prior_c, "prior_x_skill": prior_c * lag_c,
                "difficulty_c": difficulty - 0.5,
                "bound_asym_prior": 1.0 - 2.0 * prior_abs,
                "feedback_dose": g("feedback_dose"),
                "training_dose": g("training_dose"),
                "peer_exposure": g("peer_exposure"),
                "incentive": g("incentive"), "ambiguity": g("ambiguity"),
                "delay_log": math.log1p(max(0.0, g("delay"))),
                "training_x_skill": g("training_dose") * lag_c,
                "dose_x_surprise": (g("feedback_dose") * surprise
                                    if head == 4 else 0.0)}

    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM dk_w WHERE ctx=? AND head=?", (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM dk_meta WHERE k=?",
                      (f"n:{ctx}:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _train(self, c, ctx, head, phi, target, owner=0):
        pred = self._score(self._weights(c, ctx, head), phi)
        c.execute("INSERT INTO dk_log(ctx,head,pred,target,err,trained,"
                  "owner_directive) VALUES (?,?,?,?,?,?,?)",
                  (ctx, head, pred, target, target - pred,
                   0 if owner else 1, int(bool(owner))))
        if owner:
            return pred
        n = self._head_n(c, ctx, head)
        eta = 4.0 / (10.0 + n)
        norm = 1.0 + sum(v * v for v in phi.values())
        err = target - pred
        w = self._weights(c, ctx, head)
        for k, v in phi.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + eta * err * v / norm, -5.0, 5.0)
            c.execute("INSERT INTO dk_w(ctx,head,feat,w,n) VALUES (?,?,?,?,1) "
                      "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=excluded.w, "
                      "n=n+1", (ctx, head, k, nw))
        c.execute("INSERT INTO dk_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{ctx}:{head}",))
        return pred

    def predict_error(self, ctx, head, skill_lag, prior_abs=0.5,
                      difficulty=0.5, mods=None):
        phi = self._phi(skill_lag, prior_abs, difficulty, mods, head=head)
        with self._lock, self._db() as c:
            pred = self._score(self._weights(c, ctx, head), phi)
            n = self._head_n(c, ctx, head)
        return {"error": pred, "head": HEAD_NAMES[head], "trained_n": n,
                "uncertainty": 1.0 / math.sqrt(1 + n),
                "felt_confidence": False, "diagnosis_claimed": False,
                "descriptive_only": True}

    def contrast_skill(self, ctx, head, lag_a=0.2, lag_b=0.8, **kw):
        a = self.predict_error(ctx, head, lag_a, **kw)["error"]
        b = self.predict_error(ctx, head, lag_b, **kw)["error"]
        return {"err_at_lag_a": a, "err_at_lag_b": b, "difference": a - b,
                "descriptive_only": True, "diagnosis_claimed": False}

    # ---------- episodes ----------
    def register_episode(self, ctx, domain_id, self_abs, seq,
                         self_pct=None, peer_mean_est=None, prior_abs=0.5,
                         difficulty=0.5, skill_lag=None, target_id=0,
                         mods=None, owner_directive=0):
        with self._lock, self._db() as c:
            if skill_lag is None:
                row = c.execute(
                    "SELECT AVG(actual_abs) m, COUNT(*) n FROM dk_ep WHERE "
                    "domain_id=? AND resolved=1 AND owner_directive=0",
                    (domain_id,)).fetchone()
                skill_lag, lag_n = row["m"], row["n"]
            else:
                lag_n = int((mods or {}).get("skill_lag_n", 0))
            cur = c.execute(
                "INSERT INTO dk_ep(domain_id,ctx,target_id,seq,prior_abs,"
                "self_abs,self_pct,peer_mean_est,difficulty,mods,"
                "owner_directive,skill_lag,skill_lag_n) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (domain_id, ctx, target_id, int(seq), float(prior_abs),
                 float(self_abs), self_pct, peer_mean_est,
                 float(difficulty), json.dumps(mods or {}),
                 int(owner_directive), skill_lag, lag_n))
            return {"ep_id": cur.lastrowid, "skill_lag": skill_lag,
                    "skill_lag_n": lag_n}

    def resolve_episode(self, ep_id, actual_abs, seq, actual_pct=None,
                        peer_mean_actual=None, owner_value=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM dk_ep WHERE id=?",
                           (ep_id,)).fetchone()
            order_ok = int(seq) > ep["seq"]
            mods = json.loads(ep["mods"] or "{}")
            phi = self._phi(ep["skill_lag"], ep["prior_abs"],
                            ep["difficulty"], mods)
            owner = ep["owner_directive"] or owner_value is not None
            trained = bool(order_ok and not owner)
            pred = None
            if order_ok:
                targets = [(0, ep["self_abs"] - actual_abs)]
                if ep["self_pct"] is not None and actual_pct is not None:
                    targets.append((1, ep["self_pct"] - actual_pct))
                if (ep["peer_mean_est"] is not None
                        and peer_mean_actual is not None):
                    targets.append((2, ep["peer_mean_est"]
                                    - peer_mean_actual))
                for head, target in targets:
                    p = self._train(c, ep["ctx"], head, phi, target,
                                    owner=1 if owner else 0)
                    if head == 0:
                        pred = p
            c.execute("UPDATE dk_ep SET resolved=1, actual_abs=?, "
                      "actual_pct=?, peer_mean_actual=?, pred_before=?, "
                      "trained=?, order_ok=? WHERE id=?",
                      (float(actual_abs), actual_pct, peer_mean_actual, pred,
                       int(trained), int(order_ok), ep_id))
        return {"ep_id": ep_id, "trained": trained, "order_ok": order_ok,
                "err_abs": ep["self_abs"] - actual_abs,
                "final": owner_value if owner_value is not None
                else float(actual_abs),
                "owner_gate": owner_value is not None}

    def record_items(self, ep_id, judged, correct, other=False):
        """Item-level own-answer discrimination; undefined if one class."""
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM dk_ep WHERE id=?",
                           (ep_id,)).fetchone()
            for j, y in zip(judged, correct):
                c.execute("INSERT INTO dk_item(ep_id,judged_correct,correct,"
                          "other) VALUES (?,?,?,?)",
                          (ep_id, float(j), int(y), int(other)))
            pos = [j for j, y in zip(judged, correct) if y]
            neg = [j for j, y in zip(judged, correct) if not y]
            if not pos or not neg:
                return {"resolution": None, "trained": False}
            resolution = sum(pos) / len(pos) - sum(neg) / len(neg)
            auc = (sum(1.0 if p > n else 0.5 if p == n else 0.0
                       for p in pos for n in neg) / (len(pos) * len(neg)))
            head = 5 if other else 3
            phi = self._phi(ep["skill_lag"], ep["prior_abs"],
                            ep["difficulty"], json.loads(ep["mods"] or "{}"),
                            head=head)
            self._train(c, ep["ctx"], head, phi, resolution,
                        owner=ep["owner_directive"])
        return {"resolution": resolution, "auc": auc,
                "trained": not bool(ep["owner_directive"])}

    def record_feedback(self, ep_id, post_self, dose, seq, mods=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM dk_ep WHERE id=?",
                           (ep_id,)).fetchone()
            order_ok = ep["resolved"] and int(seq) > ep["seq"]
            surprise = (ep["actual_abs"] - ep["self_abs"]
                        if ep["actual_abs"] is not None else 0.0)
            m = dict(json.loads(ep["mods"] or "{}"))
            m.update(mods or {})
            m["feedback_dose"] = dose
            phi = self._phi(ep["skill_lag"], ep["prior_abs"],
                            ep["difficulty"], m, surprise=surprise, head=4)
            trained = bool(order_ok and not ep["owner_directive"])
            if order_ok:
                self._train(c, ep["ctx"], 4, phi,
                            float(post_self) - ep["self_abs"],
                            owner=ep["owner_directive"])
        return {"trained": trained, "order_ok": bool(order_ok),
                "update": float(post_self) - ep["self_abs"]}

    # ---------- artifact-null audit ----------
    def artifact_null_audit(self, seed=7, n=6000):
        """Simulate unbiased-noisy, BTA-only and insensitivity assessors
        through the same update rule; deterministic given seed."""
        out = {}
        for world in ("null", "bta_only", "insensitivity"):
            rng = random.Random(seed)
            w, cnt = {}, 0
            naive = []
            for _ in range(n):
                theta = rng.betavariate(2, 2)
                if world == "null":
                    s_est = _clip(theta + rng.gauss(0, 0.10), 0, 1)
                elif world == "bta_only":
                    s_est = _clip(theta + 0.08 + rng.gauss(0, 0.10), 0, 1)
                else:
                    s_est = _clip(0.5 + 0.35 * (theta - 0.5) + 0.05
                                  + rng.gauss(0, 0.10), 0, 1)
                y = _clip(theta + rng.gauss(0, 0.08), 0, 1)
                lag = _clip(theta + rng.gauss(0, 0.08), 0, 1)
                err = s_est - y
                naive.append((y, err))
                phi = self._phi(lag)
                pred = self._score(w, phi)
                eta = 4.0 / (10.0 + cnt)
                norm = 1.0 + sum(v * v for v in phi.values())
                for k, v in phi.items():
                    if v:
                        w[k] = _clip(w.get(k, 0.0)
                                     + eta * (err - pred) * v / norm, -5, 5)
                cnt += 1
            naive.sort()
            q = len(naive) // 4
            naive_low = [e for _, e in naive[:q]]
            naive_high = [e for _, e in naive[-q:]]
            lo = self._score(w, self._phi(0.2))
            hi = self._score(w, self._phi(0.8))
            out[world] = {
                "w_const": round(w.get("const", 0.0), 4),
                "w_skill_lag": round(w.get("skill_lag_c", 0.0), 4),
                "contrast_lag_0.2_vs_0.8": round(lo - hi, 4),
                "naive_y_split_gap": round(
                    sum(naive_low) / len(naive_low)
                    - sum(naive_high) / len(naive_high), 4),
            }
        return {"worlds": out, "n_per_world": n, "seed": seed,
                "note": "naive gap is artifact-prone by identity; lag "
                        "contrast is the headline",
                "diagnosis_claimed": False, "descriptive_only": True}

    def stats(self):
        with self._lock, self._db() as c:
            heads = {}
            for head, name in HEAD_NAMES.items():
                rows = c.execute(
                    "SELECT pred, target, err, trained, owner_directive "
                    "FROM dk_log WHERE head=?", (head,)).fetchall()
                trained = [r for r in rows if r["trained"]]
                heads[name] = {
                    "trained_n": len(trained),
                    "prequential_mae": (sum(abs(r["err"]) for r in trained)
                                        / len(trained) if trained else None),
                    "mean_target": (sum(r["target"] for r in trained)
                                    / len(trained) if trained else None),
                    "owner_excluded": sum(1 for r in rows
                                          if r["owner_directive"]),
                }
            eps = c.execute(
                "SELECT self_abs, actual_abs, skill_lag FROM dk_ep WHERE "
                "resolved=1 AND trained=1 AND skill_lag IS NOT NULL").fetchall()
        def slope(xs, ys):
            if len(xs) < 3:
                return None
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            den = sum((x - mx) ** 2 for x in xs)
            if den < 1e-9:
                return None
            return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
        errs = [r["self_abs"] - r["actual_abs"] for r in eps]
        lags = [r["skill_lag"] for r in eps]
        acts = [r["actual_abs"] for r in eps]
        return {"heads": heads,
                "slope_err_on_skill_lag": slope(lags, errs),
                "slope_err_on_contemporaneous_actual_artifact_prone":
                    slope(acts, errs),
                "skill_lag_variance": (sum((x - sum(lags) / len(lags)) ** 2
                                           for x in lags) / len(lags)
                                       if lags else None),
                "felt_confidence": False, "diagnosis_claimed": False,
                "descriptive_only": True}
