"""Retrieval-induced forgetting & memory inhibition: rival accounts learned.

Selective retrieval can impair related non-retrieved items (Rp- < Nrp).
Three rival accounts are separate learned feature families, none assumed:
inhibition/suppression deposits on competitors (four channels --
retrieval, restudy, suppression/TNT, part-set cue exposure -- so
retrieval-specificity is learned, not built in), cue-strength blocking
from strengthened practiced items, and practice-context rebinding cost.
Deposits use effort, not success (attempt suffices in the literature),
with a success channel so success-dependence is also learnable; strong
competitors (cue overlap x base strength) receive larger deposits.
Release routes fall out of the feature structure: discriminatory /
independent cues zero blocking and context cost but leave inhibition
(partial release), context reinstatement zeroes context cost, time
decay is a learned channel. Output interference within a session is a
separate transient term. Every weight zero-start, unrestricted sign,
learned only from observed recall outcomes; a fresh mind predicts no
forgetting at all. Suppression channel is not repression or trauma;
the human TNT effect is small and contested. stats() reports ablation
log-loss per family instead of declaring a winning account.
"""
import json
import math
import sqlite3
import threading


def _cos(a, b):
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(v * v for v in a))
    nb = math.sqrt(sum(v * v for v in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


FEATURES = ("gain_retr", "gain_restudy", "inh_retr", "inh_restudy",
            "inh_suppress", "inh_partset", "inh_success", "block",
            "ctxcost", "out", "inh_x_dt")
FAMILIES = {
    "inhibition": ("inh_retr", "inh_restudy", "inh_suppress",
                   "inh_partset", "inh_success", "inh_x_dt"),
    "blocking": ("block",),
    "context": ("ctxcost",),
    "gain": ("gain_retr", "gain_restudy"),
    "output": ("out",),
}


class RetrievalInhibitionMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS rif_item(
              item TEXT PRIMARY KEY, cue TEXT, vec TEXT, ctx TEXT,
              base REAL DEFAULT 0, gain_retr REAL DEFAULT 0,
              gain_restudy REAL DEFAULT 0, inh_retr REAL DEFAULT 0,
              inh_restudy REAL DEFAULT 0, inh_suppress REAL DEFAULT 0,
              inh_partset REAL DEFAULT 0, inh_success REAL DEFAULT 0,
              inhib_t REAL, ctx_shift REAL DEFAULT 0, practice_ctx TEXT);
            CREATE TABLE IF NOT EXISTS rif_cue(
              cue TEXT PRIMARY KEY, strength REAL DEFAULT 0,
              n_practice INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rif_w(
              feat TEXT PRIMARY KEY, w REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rif_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT, phi TEXT,
              y REAL, p REAL, t REAL);
            CREATE TABLE IF NOT EXISTS rif_out(
              session TEXT, item TEXT, pos INTEGER, strength REAL,
              vec TEXT, PRIMARY KEY(session, item));
            CREATE TABLE IF NOT EXISTS rif_state(
              id INTEGER PRIMARY KEY CHECK(id=1), n INTEGER DEFAULT 0,
              brier REAL DEFAULT 0);
            INSERT OR IGNORE INTO rif_state(id) VALUES(1);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def encode(self, item, cue, vec, ctx=(), base=0.0, t=0.0):
        with self._lock, self._db() as c:
            c.execute("INSERT INTO rif_item(item,cue,vec,ctx,base) "
                      "VALUES(?,?,?,?,?) ON CONFLICT(item) DO UPDATE SET "
                      "cue=excluded.cue, vec=excluded.vec, "
                      "ctx=excluded.ctx, base=excluded.base",
                      (item, cue, json.dumps(list(vec)),
                       json.dumps(list(ctx)), base))
            c.execute("INSERT OR IGNORE INTO rif_cue(cue) VALUES(?)", (cue,))
            return {"item": item, "cue": cue}

    def practice(self, cue, cue_vec, targets, loadings=(1, 0, 0, 0),
                 effort=1.0, success=1.0, ctx=(), t=0.0):
        """loadings = (retrieval, restudy, suppression, cue_exposure)."""
        l_retr, l_rest, l_supp, l_part = loadings
        targets = list(targets)
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO rif_cue(cue) VALUES(?)", (cue,))
            gain_total = 0.0
            for item in targets:
                r = c.execute("SELECT * FROM rif_item WHERE item=?",
                              (item,)).fetchone()
                if r is None:
                    continue
                vec = json.loads(r["vec"])
                comp = max(0.0, _cos(vec, cue_vec)) \
                    * math.exp(max(-2.0, min(2.0, r["base"])))
                g_r = effort * success * l_retr
                g_s = effort * success * l_rest
                gain_total += g_r + g_s
                c.execute(
                    "UPDATE rif_item SET gain_retr=gain_retr+?, "
                    "gain_restudy=gain_restudy+?, "
                    "inh_suppress=inh_suppress+?, inhib_t=? WHERE item=?",
                    (g_r, g_s, comp * effort * l_supp, t, item))
            competitors = c.execute(
                "SELECT * FROM rif_item WHERE cue=?", (cue,)).fetchall()
            n_comp = 0
            for r in competitors:
                if r["item"] in targets:
                    continue
                n_comp += 1
                vec = json.loads(r["vec"])
                comp = max(0.0, _cos(vec, cue_vec)) \
                    * math.exp(max(-2.0, min(2.0, r["base"])))
                enc_ctx = json.loads(r["ctx"])
                shift = 1.0 - _cos(enc_ctx, list(ctx)) if ctx else 0.0
                c.execute(
                    "UPDATE rif_item SET inh_retr=inh_retr+?, "
                    "inh_restudy=inh_restudy+?, "
                    "inh_partset=inh_partset+?, "
                    "inh_success=inh_success+?, inhib_t=?, ctx_shift=?, "
                    "practice_ctx=? WHERE item=?",
                    (comp * effort * l_retr, comp * effort * l_rest,
                     comp * effort * l_part,
                     comp * effort * l_retr * success, t,
                     max(r["ctx_shift"], shift) if l_retr else r["ctx_shift"],
                     json.dumps(list(ctx)) if l_retr else r["practice_ctx"],
                     r["item"]))
            c.execute("UPDATE rif_cue SET strength=strength+?, "
                      "n_practice=n_practice+1 WHERE cue=?",
                      (gain_total, cue))
            return {"cue": cue, "targets": targets, "competitors": n_comp}

    def _phi(self, c, item, cue_vec, ctx, discriminatory, session, t,
             zero_inhib=False):
        r = c.execute("SELECT * FROM rif_item WHERE item=?",
                      (item,)).fetchone()
        if r is None:
            return None, None
        vec = json.loads(r["vec"])
        cue_match = max(0.0, _cos(vec, cue_vec)) if cue_vec else 1.0
        comp = cue_match * math.exp(max(-2.0, min(2.0, r["base"])))
        cue_row = c.execute("SELECT strength FROM rif_cue WHERE cue=?",
                            (r["cue"],)).fetchone()
        cue_strength = cue_row["strength"] if cue_row else 0.0
        # blocking only from other items' practice: subtract own gain share
        block_raw = max(0.0, cue_strength - r["gain_retr"]
                        - r["gain_restudy"])
        practice_ctx = json.loads(r["practice_ctx"]) \
            if r["practice_ctx"] else []
        ctx_match = max(0.0, _cos(list(ctx), practice_ctx)) \
            if ctx and practice_ctx else 0.0
        out_raw = 0.0
        if session is not None:
            for o in c.execute("SELECT strength, vec FROM rif_out "
                               "WHERE session=? AND item!=?",
                               (session, item)):
                out_raw += o["strength"] * max(
                    0.0, _cos(vec, json.loads(o["vec"])))
        inh = {k: (0.0 if zero_inhib else r[k]) for k in
               ("inh_retr", "inh_restudy", "inh_suppress", "inh_partset",
                "inh_success")}
        dt = max(0.0, t - r["inhib_t"]) if r["inhib_t"] is not None else 0.0
        phi = {
            "base": r["base"],
            "gain_retr": r["gain_retr"],
            "gain_restudy": r["gain_restudy"],
            "inh_retr": -inh["inh_retr"],
            "inh_restudy": -inh["inh_restudy"],
            "inh_suppress": -inh["inh_suppress"],
            "inh_partset": -inh["inh_partset"],
            "inh_success": -inh["inh_success"],
            "block": -(1 - discriminatory) * cue_match * block_raw * comp,
            "ctxcost": -(1 - discriminatory) * r["ctx_shift"] * ctx_match,
            "out": -out_raw,
            "inh_x_dt": -sum(inh.values()) * math.log1p(dt),
        }
        return phi, r

    def _weights(self, c):
        return {r["feat"]: r["w"] for r in
                c.execute("SELECT feat,w FROM rif_w")}

    def _p_from_phi(self, w, phi, only=None):
        z = phi["base"]
        for f in FEATURES:
            if only is not None and f not in only:
                continue
            z += w.get(f, 0.0) * phi[f]
        return _sigmoid(z)

    def predict(self, item, cue_vec=(), ctx=(), discriminatory=0.0,
                session=None, t=0.0):
        with self._lock, self._db() as c:
            phi, r = self._phi(c, item, cue_vec, ctx, discriminatory,
                               session, t)
            if phi is None:
                return {"item": item, "p": None, "reason": "unknown_item"}
            w = self._weights(c)
            return {"item": item, "p": self._p_from_phi(w, phi),
                    "phi": phi, "weights": w}

    def observe(self, item, y, cue_vec=(), ctx=(), discriminatory=0.0,
                session=None, t=0.0):
        with self._lock, self._db() as c:
            phi, r = self._phi(c, item, cue_vec, ctx, discriminatory,
                               session, t)
            if phi is None:
                return {"item": item, "trained": False}
            w = self._weights(c)
            p = self._p_from_phi(w, phi)
            state = c.execute("SELECT n,brier FROM rif_state WHERE id=1") \
                .fetchone()
            n = state["n"] + 1
            eta = 1.0 / (1.0 + math.log1p(n))
            for f in FEATURES:
                nw = w.get(f, 0.0) + eta * (y - p) * phi[f]
                c.execute("INSERT INTO rif_w(feat,w) VALUES(?,?) "
                          "ON CONFLICT(feat) DO UPDATE SET w=excluded.w",
                          (f, max(-6.0, min(6.0, nw))))
            brier = state["brier"] + ((y - p) ** 2 - state["brier"]) / n
            c.execute("UPDATE rif_state SET n=?, brier=? WHERE id=1",
                      (n, brier))
            c.execute("INSERT INTO rif_ep(item,phi,y,p,t) VALUES(?,?,?,?,?)",
                      (item, json.dumps(phi), y, p, t))
            return {"item": item, "trained": True, "p_before": p, "y": y}

    def record_output(self, session, item, strength=1.0):
        with self._lock, self._db() as c:
            r = c.execute("SELECT vec FROM rif_item WHERE item=?",
                          (item,)).fetchone()
            if r is None:
                return None
            pos = c.execute("SELECT COUNT(*) n FROM rif_out WHERE session=?",
                            (session,)).fetchone()["n"] + 1
            c.execute("INSERT OR REPLACE INTO rif_out VALUES(?,?,?,?,?)",
                      (session, item, pos, strength, r["vec"]))
            return {"session": session, "item": item, "pos": pos}

    def selection_benefit(self, cue, target, competitors, cost_weight=0.0,
                          cue_vec=(), ctx=(), t=0.0):
        with self._lock, self._db() as c:
            w = self._weights(c)
            phi_t, _ = self._phi(c, target, cue_vec, ctx, 0.0, None, t)
            p_t = self._p_from_phi(w, phi_t)
            losses, scores_as, scores_cf = [], [], []
            for comp_item in competitors:
                phi_a, _ = self._phi(c, comp_item, cue_vec, ctx, 0.0,
                                     None, t)
                phi_c, _ = self._phi(c, comp_item, cue_vec, ctx, 0.0,
                                     None, t, zero_inhib=True)
                p_a = self._p_from_phi(w, phi_a)
                p_c = self._p_from_phi(w, phi_c)
                losses.append(p_c - p_a)
                scores_as.append(p_t - p_a)
                scores_cf.append(p_t - p_c)
            if not competitors:
                return {"benefit": 0.0}
            benefit = (sum(scores_as) - sum(scores_cf)) / len(competitors) \
                - cost_weight * sum(losses) / len(losses)
            return {"benefit": benefit,
                    "mean_competitor_loss": sum(losses) / len(losses),
                    "p_target": p_t}

    def stats(self):
        with self._lock, self._db() as c:
            w = self._weights(c)
            state = c.execute("SELECT n,brier FROM rif_state WHERE id=1") \
                .fetchone()
            items = c.execute("SELECT COUNT(*) n FROM rif_item") \
                .fetchone()["n"]
            eps = c.execute("SELECT phi,y FROM rif_ep").fetchall()
            ablation = {}
            for fam, feats in FAMILIES.items():
                if not eps:
                    ablation[fam] = None
                    continue
                ll = 0.0
                for e in eps:
                    phi = json.loads(e["phi"])
                    p = min(1 - 1e-9, max(1e-9,
                                          self._p_from_phi(w, phi,
                                                           only=set(feats))))
                    ll += -(e["y"] * math.log(p)
                            + (1 - e["y"]) * math.log(1 - p))
                ablation[fam] = round(ll / len(eps), 4)
            if eps:
                ll = 0.0
                for e in eps:
                    phi = json.loads(e["phi"])
                    p = min(1 - 1e-9, max(1e-9, self._p_from_phi(w, phi)))
                    ll += -(e["y"] * math.log(p)
                            + (1 - e["y"]) * math.log(1 - p))
                ablation["full"] = round(ll / len(eps), 4)
            return {"items": items, "observations": state["n"],
                    "brier": round(state["brier"], 4),
                    "weights": {k: round(v, 4) for k, v in w.items()},
                    "ablation_logloss": ablation,
                    "suppression_is_repression": False}
