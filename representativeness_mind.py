"""Representativeness / base-rate neglect (Round 194).

Base-rate underuse is graded, not binary neglect (Koehler): causal base
rates move judgments, incidental ones are superseded; natural-frequency
formats help reliably but most still fail Bayesian problems;
conjunction violations persist in frequency format in preregistered
replication yet are profile-sensitive; sample-size insensitivity is
contested. Similarity is often legitimately informative — a prototype
match is evidence exactly to the extent its likelihood ratio differs
from 1 — so base rate, diagnosticity (LLR) and similarity are three
independent ledgers, descriptive similarity pull is never labelled
error, and only the error head against realised truth (plus the
similarity-diagnosticity head) licenses calling pull excess. Head 0
coefficients are interpretable: coef(neg_base) = 1 - base weight, so
0 = full Bayes use, 1 = full neglect, negative = overweight, all
learnable, none seeded. Training is gated to matched-pair or
independent-variation episodes in valid sequence (similarity and LLR
are collinear in natural data); owner value exact, never trains. Cold
prediction equals the Bayesian benchmark B = base_logit + llr exactly
for every similarity/causal/n/mods. No manipulation API.
felt=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

HEAD_NAMES = {0: "descriptive_residual", 1: "error_residual",
              2: "similarity_diagnosticity", 3: "conjunction_residual",
              4: "regression_residual"}


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _logit(p):
    return math.log(p / (1 - p))


class RepresentativenessMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS rprs_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  cat_id INTEGER, pair_id INTEGER, indep INTEGER DEFAULT 0,
                  seq_open INTEGER, seq_close INTEGER, base_logit REAL,
                  llr REAL, sim_dev REAL, causal REAL, n_samp REAL,
                  mods_json TEXT, phi_json TEXT, pred_resid REAL,
                  stated_logit REAL, truth_logit REAL,
                  trained_desc INTEGER DEFAULT 0,
                  trained_err INTEGER DEFAULT 0, refuse_code TEXT,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS rprs_conj(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  pair_id INTEGER, indep INTEGER DEFAULT 0,
                  seq_open INTEGER, seq_close INTEGER, bench_logit REAL,
                  sim_gain REAL, p_a REAL, p_b REAL, phi_json TEXT,
                  pred_resid REAL, stated_logit REAL, violation REAL,
                  trained INTEGER DEFAULT 0, refuse_code TEXT,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS rprs_regr(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  pair_id INTEGER, indep INTEGER DEFAULT 0,
                  seq_open INTEGER, seq_close INTEGER, mu REAL, rho REAL,
                  x REAL, scale REAL, phi_json TEXT, pred_resid REAL,
                  stated_y REAL, trained INTEGER DEFAULT 0,
                  refuse_code TEXT, owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS rprs_w(
                  ctx_id INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx_id, head, feat));
                CREATE TABLE IF NOT EXISTS rprs_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @staticmethod
    def _counts_logit(hits, denom):
        if hits is None or denom is None or hits <= 0 or hits >= denom:
            return None
        return math.log(hits / (denom - hits))

    # ---------- features ----------
    def _phi(self, base_logit, llr, sim_dev, causal=0.5, n_samp=None,
             mods=None):
        phi = {"neg_base": -base_logit, "neg_llr": -llr,
               "sim_dev": sim_dev,
               "neg_base_x_causal_c": -base_logit * (causal - 0.5),
               "neg_llr_x_inv_sqrt_n": (-llr / math.sqrt(n_samp)
                                        if n_samp else 0.0)}
        for mid, val in (mods or {}).items():
            phi[f"sim_x_mod{mid}"] = sim_dev * float(val)
            phi[f"neg_base_x_mod{mid}"] = -base_logit * float(val)
        return phi

    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM rprs_w WHERE ctx_id=? AND head=?",
            (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM rprs_meta WHERE k=?",
                      (f"n:{ctx}:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _train(self, c, ctx, head, phi, target, pred):
        if all(v == 0.0 for v in phi.values()):
            return
        n = self._head_n(c, ctx, head)
        eta = 4.0 / (10.0 + n)
        norm = 1.0 + sum(v * v for v in phi.values())
        err = target - pred
        w = self._weights(c, ctx, head)
        for k, v in phi.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + eta * err * v / norm, -5.0, 5.0)
            c.execute("INSERT INTO rprs_w(ctx_id,head,feat,w,n) "
                      "VALUES (?,?,?,?,1) ON CONFLICT(ctx_id,head,feat) "
                      "DO UPDATE SET w=excluded.w, n=n+1",
                      (ctx, head, k, nw))
        c.execute("INSERT INTO rprs_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{ctx}:{head}",))

    def _gate(self, owner, order_ok, pair_id, indep):
        if owner:
            return "owner"
        if not order_ok:
            return "order"
        if pair_id is None and not indep:
            return "unidentifiable"
        return None

    # ---------- main episodes ----------
    def predict(self, ctx, base_logit, llr, sim_dev=0.0, causal=0.5,
                n_samp=None, mods=None, owner_p=None):
        bench = base_logit + llr
        phi = self._phi(base_logit, llr, sim_dev, causal, n_samp, mods)
        with self._lock, self._db() as c:
            resid = self._score(self._weights(c, ctx, 0), phi)
            n = self._head_n(c, ctx, 0)
        pred_logit = bench + resid
        pred_p = 1.0 / (1.0 + math.exp(-_clip(pred_logit, -30, 30)))
        return {"benchmark_logit": bench, "residual": resid,
                "predicted_logit": pred_logit, "predicted_p": pred_p,
                "final_p": owner_p if owner_p is not None else pred_p,
                "owner_gate": owner_p is not None, "trained_n": n,
                "felt": False, "descriptive_only": True}

    def base_sensitivity(self, ctx, llr=0.0, sim_dev=0.0, causal=0.5,
                         n_samp=None, mods=None):
        hi = self.predict(ctx, 2.0, llr, sim_dev, causal, n_samp, mods)
        lo = self.predict(ctx, -2.0, llr, sim_dev, causal, n_samp, mods)
        return {"predicted_delta": hi["predicted_logit"] - lo["predicted_logit"],
                "benchmark_delta": 4.0, "causal": causal,
                "descriptive_only": True}

    def open_episode(self, ctx, cat_id, seq, base_logit=None, base_counts=None,
                     llr=None, evidence_counts=None, sim_focal=0.0,
                     sim_complement=0.0, causal=0.5, n_samp=None, mods=None,
                     pair_id=None, indep=0, owner_directive=0):
        if base_logit is None and base_counts is not None:
            base_logit = self._counts_logit(*base_counts)
        if llr is None and evidence_counts is not None:
            (h1, n1), (h0, n0) = evidence_counts
            llr = (math.log((h1 / n1) / (h0 / n0))
                   if 0 < h1 < n1 and 0 < h0 < n0 else None)
        if base_logit is None or llr is None:
            raise ValueError("boundary counts: benchmark undefined, "
                             "no smoothing seeded")
        sim_dev = float(sim_focal) - float(sim_complement)
        phi = self._phi(base_logit, llr, sim_dev, causal, n_samp, mods)
        with self._lock, self._db() as c:
            pred = self._score(self._weights(c, ctx, 0), phi)
            cur = c.execute(
                "INSERT INTO rprs_ep(ctx_id,cat_id,pair_id,indep,seq_open,"
                "base_logit,llr,sim_dev,causal,n_samp,mods_json,phi_json,"
                "pred_resid,owner_directive) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ctx, cat_id, pair_id, int(indep), int(seq), base_logit,
                 llr, sim_dev, float(causal), n_samp,
                 json.dumps(mods or {}), json.dumps(phi), pred,
                 int(owner_directive)))
            return {"ep_id": cur.lastrowid,
                    "benchmark_logit": base_logit + llr}

    def close_episode(self, ep_id, stated_logit, seq, owner_value=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM rprs_ep WHERE id=?",
                           (ep_id,)).fetchone()
            refuse = self._gate(
                ep["owner_directive"] or owner_value is not None,
                int(seq) > ep["seq_open"], ep["pair_id"], ep["indep"])
            trained = False
            if refuse is None:
                phi = json.loads(ep["phi_json"])
                target = float(stated_logit) - (ep["base_logit"] + ep["llr"])
                self._train(c, ep["ctx_id"], 0, phi, target, ep["pred_resid"])
                trained = True
            c.execute("UPDATE rprs_ep SET stated_logit=?, seq_close=?, "
                      "trained_desc=?, refuse_code=? WHERE id=?",
                      (float(stated_logit), int(seq), int(trained), refuse,
                       ep_id))
        return {"ep_id": ep_id, "trained": trained, "refuse_code": refuse,
                "final_logit": owner_value if owner_value is not None
                else float(stated_logit),
                "owner_gate": owner_value is not None}

    def resolve_truth(self, ep_id, hits, denom):
        truth_logit = self._counts_logit(hits, denom)
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM rprs_ep WHERE id=?",
                           (ep_id,)).fetchone()
            trained = False
            if (truth_logit is not None and ep["stated_logit"] is not None
                    and ep["refuse_code"] is None):
                phi = json.loads(ep["phi_json"])
                err_pred = self._score(self._weights(c, ep["ctx_id"], 1), phi)
                self._train(c, ep["ctx_id"], 1, phi,
                            ep["stated_logit"] - truth_logit, err_pred)
                sim_phi = {k: v for k, v in phi.items()
                           if k.startswith("sim")}
                diag_pred = self._score(
                    self._weights(c, ep["ctx_id"], 2), sim_phi)
                self._train(c, ep["ctx_id"], 2, sim_phi,
                            truth_logit - (ep["base_logit"] + ep["llr"]),
                            diag_pred)
                trained = True
            c.execute("UPDATE rprs_ep SET truth_logit=?, trained_err=? "
                      "WHERE id=?", (truth_logit, int(trained), ep_id))
        return {"ep_id": ep_id, "truth_logit": truth_logit,
                "trained": trained}

    # ---------- conjunction ----------
    def _conj_phi(self, sim_gain, mods=None):
        phi = {"sim_gain": float(sim_gain)}
        for mid, val in (mods or {}).items():
            phi[f"sim_gain_x_mod{mid}"] = float(sim_gain) * float(val)
        return phi

    def predict_conjunction(self, ctx, bench_p, sim_gain, mods=None):
        bench_logit = _logit(bench_p)
        phi = self._conj_phi(sim_gain, mods)
        with self._lock, self._db() as c:
            resid = self._score(self._weights(c, ctx, 3), phi)
        pred_logit = bench_logit + resid
        return {"bench_p": bench_p, "residual": resid,
                "predicted_p": 1.0 / (1.0 + math.exp(
                    -_clip(pred_logit, -30, 30))),
                "felt": False, "descriptive_only": True}

    def open_conjunction(self, ctx, seq, bench_p, sim_conj, sim_a, p_a,
                         p_b=None, mods=None, pair_id=None, indep=0,
                         owner_directive=0):
        sim_gain = float(sim_conj) - float(sim_a)
        phi = self._conj_phi(sim_gain, mods)
        with self._lock, self._db() as c:
            pred = self._score(self._weights(c, ctx, 3), phi)
            cur = c.execute(
                "INSERT INTO rprs_conj(ctx_id,pair_id,indep,seq_open,"
                "bench_logit,sim_gain,p_a,p_b,phi_json,pred_resid,"
                "owner_directive) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ctx, pair_id, int(indep), int(seq), _logit(bench_p),
                 sim_gain, float(p_a), p_b, json.dumps(phi), pred,
                 int(owner_directive)))
            return {"conj_id": cur.lastrowid}

    def close_conjunction(self, conj_id, stated_p, seq, owner_value=None):
        stated_logit = _logit(stated_p)
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM rprs_conj WHERE id=?",
                           (conj_id,)).fetchone()
            refuse = self._gate(
                ep["owner_directive"] or owner_value is not None,
                int(seq) > ep["seq_open"], ep["pair_id"], ep["indep"])
            trained = False
            if refuse is None:
                phi = json.loads(ep["phi_json"])
                self._train(c, ep["ctx_id"], 3, phi,
                            stated_logit - ep["bench_logit"],
                            ep["pred_resid"])
                trained = True
            violation = stated_p - min(ep["p_a"], ep["p_b"] or ep["p_a"])
            c.execute("UPDATE rprs_conj SET stated_logit=?, seq_close=?, "
                      "violation=?, trained=?, refuse_code=? WHERE id=?",
                      (stated_logit, int(seq), violation, int(trained),
                       refuse, conj_id))
        return {"conj_id": conj_id, "trained": trained,
                "refuse_code": refuse, "violation": violation,
                "final_p": owner_value if owner_value is not None
                else float(stated_p)}

    # ---------- regression to the mean ----------
    def _regr_phi(self, mu, rho, x, scale, mods=None):
        amount = (1.0 - rho) * (x - mu) / scale
        phi = {"regress_amount": amount}
        for mid, val in (mods or {}).items():
            phi[f"regress_amount_x_mod{mid}"] = amount * float(val)
        return phi

    def predict_regression(self, ctx, mu, rho, x, scale=1.0, mods=None):
        bench = mu + rho * (x - mu)
        phi = self._regr_phi(mu, rho, x, scale, mods)
        with self._lock, self._db() as c:
            resid = self._score(self._weights(c, ctx, 4), phi)
        return {"benchmark_y": bench, "residual_scaled": resid,
                "predicted_y": bench + scale * resid,
                "felt": False, "descriptive_only": True}

    def open_regression(self, ctx, seq, mu, rho, x, scale=1.0, mods=None,
                        pair_id=None, indep=0, owner_directive=0):
        phi = self._regr_phi(mu, rho, x, scale, mods)
        with self._lock, self._db() as c:
            pred = self._score(self._weights(c, ctx, 4), phi)
            cur = c.execute(
                "INSERT INTO rprs_regr(ctx_id,pair_id,indep,seq_open,mu,rho,"
                "x,scale,phi_json,pred_resid,owner_directive) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ctx, pair_id, int(indep), int(seq), float(mu), float(rho),
                 float(x), float(scale), json.dumps(phi), pred,
                 int(owner_directive)))
            return {"regr_id": cur.lastrowid,
                    "benchmark_y": mu + rho * (x - mu)}

    def close_regression(self, regr_id, stated_y, seq, owner_value=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM rprs_regr WHERE id=?",
                           (regr_id,)).fetchone()
            refuse = self._gate(
                ep["owner_directive"] or owner_value is not None,
                int(seq) > ep["seq_open"], ep["pair_id"], ep["indep"])
            trained = False
            if refuse is None:
                phi = json.loads(ep["phi_json"])
                bench = ep["mu"] + ep["rho"] * (ep["x"] - ep["mu"])
                self._train(c, ep["ctx_id"], 4, phi,
                            (float(stated_y) - bench) / ep["scale"],
                            ep["pred_resid"])
                trained = True
            c.execute("UPDATE rprs_regr SET stated_y=?, seq_close=?, "
                      "trained=?, refuse_code=? WHERE id=?",
                      (float(stated_y), int(seq), int(trained), refuse,
                       regr_id))
        return {"regr_id": regr_id, "trained": trained,
                "refuse_code": refuse,
                "final_y": owner_value if owner_value is not None
                else float(stated_y)}

    def stats(self):
        with self._lock, self._db() as c:
            heads = {}
            for head, name in HEAD_NAMES.items():
                w = {}
                for r in c.execute("SELECT feat, w FROM rprs_w WHERE head=?",
                                   (head,)):
                    w[r["feat"]] = w.get(r["feat"], 0.0) + r["w"]
                heads[name] = {
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                    "weights": {k: round(v, 4) for k, v in w.items()}}
            counts = {}
            for tbl in ("rprs_ep", "rprs_conj", "rprs_regr"):
                counts[tbl] = c.execute(
                    f"SELECT COUNT(*) n FROM {tbl}").fetchone()["n"]
            viol = c.execute("SELECT AVG(violation) v FROM rprs_conj "
                             "WHERE violation IS NOT NULL").fetchone()["v"]
        return {"episodes": counts, "heads": heads,
                "mean_conjunction_violation": viol,
                "caveats": "descriptive pull is not error; similarity may "
                           "be diagnostic (head 2); benchmark valid only "
                           "for the stated reference class",
                "felt": False, "descriptive_only": True}
