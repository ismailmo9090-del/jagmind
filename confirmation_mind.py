"""Confirmation / myside bias measurement (Round 191).

Selective exposure (meta d~0.36, heterogeneous, reverses when
uncongenial information is more useful) and identical-evidence
evaluation (r~0.245) are meta-analytically robust; backlash/
polarization is rare, not default (Guess & Coppock); biased memory is
sign-unstable (sensitivity often favours incongruent items). Central
design constraint: observational equivalence — differential updating is
equally consistent with accuracy-seeking plus differing credibility
priors, so assimilation/update episodes train only with blind-recorded
evidence quality or a swapped-congruence pair; otherwise they are
stored unidentifiable, never trained. Evidence quality q is insert-only
and recorded before congruence is computed; there is no code path from
agreement with the prior to q, and agreement is never treated as
evidence of truth. Positive test strategy is accounted via
diagnosticity in the structural exposure term, not counted as bias.
Debiasing dose is a learned sign-free feature (consider-the-opposite
evidence is partial; can come out zero or backfiring). Audit: belief.py
hard-codes a threat discount on con-evidence — flagged for deprecation
in favour of this measured update head; single-writer routing: an
episode trains exactly one of confb update head / belief gain_*, and
bias.py one_sided_evidence must not stack with the exposure premium.

Five zero-start sign-free heads (exposure premium, assimilation
residual, update gain deviation, recall residual, scrutiny residual);
cold predictions exactly 0 and exposure choice exactly sigmoid of the
structural difference. Blind evaluation sets c_eff=0 by identity.
Owner-directive episodes never train; owner rating returned exactly.
No manipulation API. felt=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

HEAD_NAMES = {0: "exposure_premium", 1: "assimilation",
              2: "update_gain_dev", 3: "recall_residual",
              4: "scrutiny_residual"}
MODS = ("ambiguity", "commitment", "identity_load", "accuracy_goal",
        "directional_goal", "stakes", "usefulness_uncongenial",
        "consider_opposite", "alternative_count", "precommit",
        "delay", "set_size", "knowledge")


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class ConfirmationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS confb_prior(
                  claim_id INTEGER PRIMARY KEY, logodds REAL, seq INTEGER,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS confb_item(
                  item_id INTEGER PRIMARY KEY, claim_id INTEGER, dir REAL,
                  q_blind REAL, q_seq INTEGER, pair_id INTEGER);
                CREATE TABLE IF NOT EXISTS confb_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  head INTEGER, claim_id INTEGER, item_id INTEGER,
                  phi_json TEXT, pred_before REAL, target REAL, err REAL,
                  trained INTEGER, refuse_code TEXT);
                CREATE TABLE IF NOT EXISTS confb_w(
                  ctx_id INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx_id, head, feat));
                CREATE TABLE IF NOT EXISTS confb_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- records ----------
    def register_prior(self, claim_id, logodds, seq=0, owner_directive=0):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO confb_prior VALUES (?,?,?,?)",
                      (claim_id, float(logodds), int(seq),
                       int(owner_directive)))
        return {"claim_id": claim_id, "logodds": float(logodds)}

    def record_item(self, item_id, claim_id, dir, q_blind=None, q_seq=0,
                    pair_id=None):
        """Blind quality is insert-only: first q wins, never rewritten."""
        with self._lock, self._db() as c:
            row = c.execute("SELECT q_blind FROM confb_item WHERE item_id=?",
                            (item_id,)).fetchone()
            if row is not None:
                return {"item_id": item_id, "q_blind": row["q_blind"],
                        "idempotent": True}
            c.execute("INSERT INTO confb_item VALUES (?,?,?,?,?,?)",
                      (item_id, claim_id, float(dir), q_blind, int(q_seq),
                       pair_id))
        return {"item_id": item_id, "q_blind": q_blind, "idempotent": False}

    def congruence(self, claim_id, item_id, _c=None):
        own = _c is None
        c = self._db() if own else _c
        try:
            p = c.execute("SELECT logodds FROM confb_prior WHERE claim_id=?",
                          (claim_id,)).fetchone()
            it = c.execute("SELECT dir FROM confb_item WHERE item_id=?",
                           (item_id,)).fetchone()
        finally:
            if own:
                c.close()
        if p is None or it is None:
            return 0.0
        return it["dir"] * math.tanh(p["logodds"])

    # ---------- heads ----------
    def _phi(self, c_cong, mods):
        mods = mods or {}
        phi = {"intercept": 1.0, "c": float(c_cong)}
        for k in MODS:
            phi[f"c_x_{k}"] = float(c_cong) * float(mods.get(k, 0.0))
        return phi

    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM confb_w WHERE ctx_id=? AND head=?",
            (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM confb_meta WHERE k=?",
                      (f"n:{ctx}:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def predict(self, ctx, head, c_cong, mods=None):
        phi = self._phi(c_cong, mods)
        with self._lock, self._db() as c:
            pred = self._score(self._weights(c, ctx, head), phi)
            n = self._head_n(c, ctx, head)
        return {"prediction": pred, "head": HEAD_NAMES[head],
                "trained_n": n, "felt": False, "descriptive_only": True}

    def contrast(self, ctx, head, mods_a=None, mods_b=None, c_a=1.0, c_b=-1.0):
        a = self.predict(ctx, head, c_a, mods_a)["prediction"]
        b = self.predict(ctx, head, c_b, mods_b)["prediction"]
        return {"pred_a": a, "pred_b": b, "difference": a - b,
                "felt": False, "descriptive_only": True}

    def _episode(self, c, ctx, head, claim_id, item_id, phi, target,
                 refuse=None, logistic_D=None):
        pred = self._score(self._weights(c, ctx, head), phi)
        trained = refuse is None and target is not None
        if logistic_D is not None:
            err = target - 1.0 / (1.0 + math.exp(
                -_clip(logistic_D + pred, -30, 30)))
        else:
            err = (target - pred) if target is not None else None
        c.execute("INSERT INTO confb_ep(ctx_id,head,claim_id,item_id,phi_json,"
                  "pred_before,target,err,trained,refuse_code) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (ctx, head, claim_id, item_id, json.dumps(phi), pred,
                   target, err, int(trained), refuse))
        if trained:
            n = self._head_n(c, ctx, head)
            eta = 4.0 / (10.0 + n)
            norm = 1.0 + sum(v * v for v in phi.values())
            w = self._weights(c, ctx, head)
            for k, v in phi.items():
                if v == 0.0:
                    continue
                nw = _clip(w.get(k, 0.0) + eta * err * v / norm, -5.0, 5.0)
                c.execute("INSERT INTO confb_w(ctx_id,head,feat,w,n) "
                          "VALUES (?,?,?,?,1) ON CONFLICT(ctx_id,head,feat) "
                          "DO UPDATE SET w=excluded.w, n=n+1",
                          (ctx, head, k, nw))
            c.execute("INSERT INTO confb_meta(k,v) VALUES (?,1) "
                      "ON CONFLICT(k) DO UPDATE SET v=v+1",
                      (f"n:{ctx}:{head}",))
        return pred, trained

    def _item(self, c, item_id):
        return c.execute("SELECT * FROM confb_item WHERE item_id=?",
                         (item_id,)).fetchone()

    def _identifiable(self, item):
        return item is not None and (item["q_blind"] is not None
                                     or item["pair_id"] is not None)

    # ---------- stage episodes ----------
    def record_choice(self, ctx, claim_id, c_advantage, chosen_a,
                      util_diff=0.0, cost_diff=0.0, diag_diff=0.0,
                      q_diff_logit=0.0, mods=None, owner_directive=0):
        """Exposure: structural D plus learned premium; c_advantage is the
        congruence advantage of option A over B."""
        D = q_diff_logit + util_diff - cost_diff + diag_diff
        phi = self._phi(c_advantage, mods)
        with self._lock, self._db() as c:
            pred, trained = self._episode(
                c, ctx, 0, claim_id, None, phi, float(chosen_a),
                refuse="owner" if owner_directive else None, logistic_D=D)
        p = 1.0 / (1.0 + math.exp(-_clip(D + pred, -30, 30)))
        return {"trained": trained, "pred_p_choose_a": p,
                "structural_D": D, "premium": pred}

    def record_eval(self, ctx, claim_id, item_id, rating, mods=None,
                    blind=False, owner_directive=0, owner_rating=None):
        with self._lock, self._db() as c:
            item = self._item(c, item_id)
            cong = 0.0 if blind else self.congruence(claim_id, item_id, _c=c)
            phi = self._phi(cong, mods)
            target = (float(rating) - item["q_blind"]
                      if item is not None and item["q_blind"] is not None
                      else None)
            refuse = None
            if owner_directive:
                refuse = "owner"
            elif not self._identifiable(item):
                refuse = "unidentifiable"
            else:
                already = c.execute(
                    "SELECT COUNT(*) n FROM confb_ep WHERE head=1 AND "
                    "item_id=? AND trained=1", (item_id,)).fetchone()["n"]
                if already:
                    refuse = "repeat"
            pred, trained = self._episode(c, ctx, 1, claim_id, item_id, phi,
                                          target, refuse=refuse)
        return {"trained": trained, "refuse_code": refuse,
                "congruence": cong, "pred_residual": pred,
                "final_rating": owner_rating if owner_rating is not None
                else float(rating),
                "owner_gate": owner_rating is not None}

    def record_update(self, ctx, claim_id, item_id, delta_logodds,
                      s_benchmark, mods=None, owner_directive=0):
        with self._lock, self._db() as c:
            item = self._item(c, item_id)
            cong = self.congruence(claim_id, item_id, _c=c)
            phi = self._phi(cong, mods)
            target = None
            if item is not None and abs(s_benchmark) > 1e-9 and item["dir"]:
                gain = delta_logodds / (item["dir"] * s_benchmark)
                target = gain - 1.0
            refuse = None
            if owner_directive:
                refuse = "owner"
            elif not self._identifiable(item):
                refuse = "unidentifiable"
            pred, trained = self._episode(c, ctx, 2, claim_id, item_id, phi,
                                          target, refuse=refuse)
        return {"trained": trained, "refuse_code": refuse,
                "congruence": cong, "gain_dev_target": target,
                "pred_gain_dev": pred}

    def record_recall(self, ctx, claim_id, item_id, recalled, p_mem_blind,
                      item_present=1, mods=None, owner_directive=0):
        with self._lock, self._db() as c:
            cong = self.congruence(claim_id, item_id, _c=c)
            phi = self._phi(cong, mods)
            target = float(recalled) - float(p_mem_blind)
            pred, trained = self._episode(
                c, ctx, 3, claim_id, item_id, phi, target,
                refuse="owner" if owner_directive else None)
        return {"trained": trained, "congruence": cong,
                "item_present": int(item_present), "pred_residual": pred}

    def record_scrutiny(self, ctx, claim_id, item_id, effort, effort_bench,
                        mods=None, owner_directive=0):
        with self._lock, self._db() as c:
            cong = self.congruence(claim_id, item_id, _c=c)
            phi = self._phi(cong, mods)
            target = math.log1p(effort) - math.log1p(effort_bench)
            pred, trained = self._episode(
                c, ctx, 4, claim_id, item_id, phi, target,
                refuse="owner" if owner_directive else None)
        return {"trained": trained, "congruence": cong,
                "pred_residual": pred}

    def audit_claim(self, claim_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT head, trained, refuse_code, target FROM confb_ep "
                "WHERE claim_id=?", (claim_id,)).fetchall()
            prior = c.execute("SELECT logodds FROM confb_prior WHERE "
                              "claim_id=?", (claim_id,)).fetchone()
        stages = {}
        for head, name in HEAD_NAMES.items():
            rs = [r for r in rows if r["head"] == head]
            stages[name] = {
                "episodes": len(rs),
                "trained": sum(r["trained"] for r in rs),
                "refused": [r["refuse_code"] for r in rs if r["refuse_code"]],
                "mean_target": (sum(r["target"] for r in rs
                                    if r["target"] is not None)
                                / max(1, sum(1 for r in rs
                                             if r["target"] is not None))
                                if rs else None),
            }
        return {"claim_id": claim_id,
                "prior_logodds": prior["logodds"] if prior else None,
                "stages": stages, "felt": False, "descriptive_only": True}

    def stats(self):
        with self._lock, self._db() as c:
            heads = {}
            for head, name in HEAD_NAMES.items():
                rows = c.execute(
                    "SELECT trained, refuse_code, err FROM confb_ep "
                    "WHERE head=?", (head,)).fetchall()
                trained = [r for r in rows if r["trained"]]
                heads[name] = {
                    "trained_n": len(trained),
                    "prequential_mae": (sum(abs(r["err"]) for r in trained)
                                        / len(trained) if trained else None),
                    "refused": {code: sum(1 for r in rows
                                          if r["refuse_code"] == code)
                                for code in ("owner", "unidentifiable",
                                             "repeat")},
                }
        return {"heads": heads, "felt": False, "descriptive_only": True}
