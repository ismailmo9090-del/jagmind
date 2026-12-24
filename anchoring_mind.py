"""Anchoring and adjustment (Round 190).

Standard comparative-then-absolute anchoring is among the most robust
effects in the field (Many Labs 1; 50-year meta g~0.82 with I^2=94% —
heterogeneity is the story, not a constant); incidental/basic anchoring
is not robust (bias-corrected pooled effect near 0), so the incidental
head must be allowed to stay exactly zero. Mechanisms dissociate and
none is sufficient: insufficient adjustment (best for self-generated
anchors; incentives/forewarning help there, not for external anchors),
selective accessibility (applicability/overlap/contrast predictions),
numeric priming (weakest record), scale distortion (same-scale
transfer predictions). Expertise and incentives are mixed in the
literature, hence sign-free learned moderators. Normative caveat: pull
toward an informative anchor can be rational updating — assimilation is
descriptive, so pull and error-delta are separate heads and only error
conditional on informativeness licenses calling it bias.

Protocol is structural and sequence-enforced: own unanchored estimate u
recorded before anchor exposure, anchor a, first final estimate e
trains pull, truth y trains error. Anchor known before u is
contaminated (counterfactual unidentifiable), stored never trained;
revisions recorded never train. Owner value is final exactly and never
trains. Cold start: predicted estimate equals u exactly for every
anchor/kind/moderator, predicted assimilation index 0; a=u implies
estimate=u at any training level (phi=0). No API recommends an anchor;
audit returns all arms plus no-anchor. Routing: one writer per
estimation episode — must not also train bias.py anchor feature,
number_sense seeded anchor blend (flagged: seeded signs, never learned,
violates zero-start), negotiation anchor_ema, or planning-fallacy heads
for the same estimate. felt=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

MODS = ("expertise", "incentive", "consider_opp", "load", "applicability",
        "overlap", "same_scale", "informativeness")
# kind: 0 external+comparative, 1 self-generated, 2 incidental


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class AnchoringMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS anchr_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                  kind INTEGER, link_id INTEGER, arm INTEGER, u REAL,
                  s REAL, q_lo REAL, q_hi REAL, seq_u INTEGER, a REAL,
                  seq_a INTEGER, comparative_resp REAL, mods_json TEXT,
                  phi_json TEXT, pred_pull REAL, pred_e REAL, e REAL,
                  seq_e INTEGER, y REAL, err_delta REAL, pred_err REAL,
                  owner_directive INTEGER DEFAULT 0, owner_value REAL,
                  order_ok INTEGER DEFAULT 1, trained_pull INTEGER DEFAULT 0,
                  trained_err INTEGER DEFAULT 0,
                  contaminated INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS anchr_rev(
                  ep_id INTEGER, seq INTEGER, e REAL);
                CREATE TABLE IF NOT EXISTS anchr_w(
                  ctx INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS anchr_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- features ----------
    def _phi(self, u, s, a, mods, q_lo=None, q_hi=None):
        mods = mods or {}
        d = (a - u) / s
        td = math.tanh(d)
        if q_lo is not None and q_hi is not None:
            plaus_out = max(q_lo - a, a - q_hi, 0.0) / s
            plaus_sat = plaus_out / (1.0 + plaus_out)
            plaus_missing = 0.0
        else:
            plaus_sat, plaus_missing = 0.0, 1.0
        def bounded(x):
            return x / (1.0 + abs(x))
        phi = {"tanh_d": td, "gauss_d": d * math.exp(-d * d / 2.0),
               "tanh2_d": td * td}
        inter = {k: float(mods.get(k, 0.0)) for k in MODS}
        inter["plaus_sat"] = plaus_sat
        inter["plaus_missing"] = plaus_missing
        inter["delay_b"] = bounded(float(mods.get("delay", 0.0)))
        inter["access_b"] = bounded(float(mods.get("access", 0.0)))
        for k, v in inter.items():
            phi[f"tanh_d_x_{k}"] = td * v
        err_phi = {"abs_tanh": abs(td), "tanh2_d": td * td}
        for k in ("informativeness", "expertise", "incentive",
                  "applicability"):
            err_phi[f"abs_tanh_x_{k}"] = abs(td) * float(mods.get(k, 0.0))
        return d, phi, err_phi

    # ---------- heads ----------
    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM anchr_w WHERE ctx=? AND head=?", (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM anchr_meta WHERE k=?",
                      (f"n:{ctx}:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _train(self, c, ctx, head, phi, target, pred):
        if all(v == 0.0 for v in phi.values()):
            return
        n = self._head_n(c, ctx, head)
        lr = 0.5 / (1.0 + 0.01 * n)
        norm = 1.0 + sum(v * v for v in phi.values())
        err = target - pred
        w = self._weights(c, ctx, head)
        for k, v in phi.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + lr * err * v / norm * 4.0, -6.0, 6.0)
            c.execute("INSERT INTO anchr_w(ctx,head,feat,w,n) VALUES (?,?,?,?,1) "
                      "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=excluded.w, "
                      "n=n+1", (ctx, head, k, nw))
        c.execute("INSERT INTO anchr_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{ctx}:{head}",))

    def predict(self, ctx, kind, u, s, a, mods=None, q_lo=None, q_hi=None):
        d, phi, err_phi = self._phi(u, s, a, mods, q_lo, q_hi)
        with self._lock, self._db() as c:
            pull = self._score(self._weights(c, ctx, kind), phi)
            pred_err = self._score(self._weights(c, ctx, kind + 3), err_phi)
            n = self._head_n(c, ctx, kind)
            w = self._weights(c, ctx, kind)
        est = u + s * pull
        return {"estimate": est, "unanchored": u, "pull": pull, "d": d,
                "pred_ratio": (pull / d if d != 0 else None),
                "pred_err_delta": pred_err, "trained_n": n,
                "uncertainty": 1.0 / math.sqrt(1 + n),
                "grouped_contributions": {
                    k: round(w.get(k, 0.0) * v, 4)
                    for k, v in phi.items() if v != 0.0},
                "felt": False, "descriptive_only": True}

    def assimilation_audit(self, ctx, kind, u, s, a_low, a_high, mods=None,
                           q_lo=None, q_hi=None):
        """All arms plus no-anchor; no ranking, no recommended anchor."""
        lo = self.predict(ctx, kind, u, s, a_low, mods, q_lo, q_hi)
        hi = self.predict(ctx, kind, u, s, a_high, mods, q_lo, q_hi)
        ai = ((hi["estimate"] - lo["estimate"]) / (a_high - a_low)
              if a_high != a_low else None)
        return {"e_none": u, "e_low": lo["estimate"],
                "e_high": hi["estimate"], "ai_pred": ai,
                "felt": False, "descriptive_only": True}

    # ---------- episode protocol ----------
    def open_episode(self, ctx, kind, u, s, seq, q_lo=None, q_hi=None,
                     link_id=None, arm=None, owner_directive=0,
                     owner_value=None):
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO anchr_ep(ctx,kind,link_id,arm,u,s,q_lo,q_hi,"
                "seq_u,owner_directive,owner_value) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ctx, int(kind), link_id, arm, float(u), float(s), q_lo,
                 q_hi, int(seq), int(owner_directive), owner_value))
            return {"ep_id": cur.lastrowid}

    def expose_anchor(self, ep_id, a, seq, mods=None, comparative_resp=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM anchr_ep WHERE id=?",
                           (ep_id,)).fetchone()
            d, phi, err_phi = self._phi(ep["u"], ep["s"], a, mods,
                                        ep["q_lo"], ep["q_hi"])
            pull = self._score(self._weights(c, ep["ctx"], ep["kind"]), phi)
            pred_err = self._score(
                self._weights(c, ep["ctx"], ep["kind"] + 3), err_phi)
            order_ok = int(seq) > ep["seq_u"]
            c.execute("UPDATE anchr_ep SET a=?, seq_a=?, comparative_resp=?, "
                      "mods_json=?, phi_json=?, pred_pull=?, pred_e=?, "
                      "pred_err=?, order_ok=?, contaminated=? WHERE id=?",
                      (float(a), int(seq), comparative_resp,
                       json.dumps(mods or {}),
                       json.dumps({"phi": phi, "err_phi": err_phi}),
                       pull, ep["u"] + ep["s"] * pull, pred_err,
                       int(order_ok), int(not order_ok), ep_id))
        return {"ep_id": ep_id, "order_ok": bool(order_ok),
                "pred_e": ep["u"] + ep["s"] * pull}

    def close_episode(self, ep_id, e, seq):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM anchr_ep WHERE id=?",
                           (ep_id,)).fetchone()
            order_ok = bool(ep["order_ok"]) and ep["seq_a"] is not None \
                and int(seq) > ep["seq_a"]
            trained = False
            if order_ok and not ep["owner_directive"] and ep["e"] is None:
                phi = json.loads(ep["phi_json"])["phi"]
                target = (float(e) - ep["u"]) / ep["s"]
                self._train(c, ep["ctx"], ep["kind"], phi, target,
                            ep["pred_pull"])
                trained = True
            elif ep["e"] is not None:
                c.execute("INSERT INTO anchr_rev VALUES (?,?,?)",
                          (ep_id, int(seq), float(e)))
                return {"ep_id": ep_id, "revision": True, "trained": False,
                        "final": ep["owner_value"]
                        if ep["owner_value"] is not None else float(e)}
            c.execute("UPDATE anchr_ep SET e=?, seq_e=?, trained_pull=?, "
                      "contaminated=? WHERE id=?",
                      (float(e), int(seq), int(trained),
                       int(ep["contaminated"] or not order_ok), ep_id))
        final = ep["owner_value"] if ep["owner_value"] is not None else float(e)
        return {"ep_id": ep_id, "trained": trained, "order_ok": order_ok,
                "final": final,
                "owner_gate": ep["owner_value"] is not None}

    def resolve_truth(self, ep_id, y, seq):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM anchr_ep WHERE id=?",
                           (ep_id,)).fetchone()
            trained = False
            err_delta = None
            if ep["e"] is not None:
                err_delta = (abs(ep["e"] - y) - abs(ep["u"] - y)) / ep["s"]
                if ep["order_ok"] and not ep["owner_directive"]:
                    err_phi = json.loads(ep["phi_json"])["err_phi"]
                    self._train(c, ep["ctx"], ep["kind"] + 3, err_phi,
                                err_delta, ep["pred_err"])
                    trained = True
            c.execute("UPDATE anchr_ep SET y=?, err_delta=?, trained_err=? "
                      "WHERE id=?", (float(y), err_delta, int(trained), ep_id))
        return {"ep_id": ep_id, "err_delta": err_delta, "trained": trained}

    def observed_ai(self, link_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT arm, a, e FROM anchr_ep WHERE link_id=? AND e IS NOT "
                "NULL AND owner_directive=0 AND contaminated=0",
                (link_id,)).fetchall()
        arms = {}
        for r in rows:
            arms.setdefault(r["arm"], []).append(r)
        med = {}
        for arm, rs in arms.items():
            es = sorted(r["e"] for r in rs)
            med[arm] = {"median_e": es[len(es) // 2], "a": rs[0]["a"],
                        "n": len(rs)}
        ai = None
        if len(med) >= 2:
            lo = min(med.values(), key=lambda x: x["a"])
            hi = max(med.values(), key=lambda x: x["a"])
            if hi["a"] != lo["a"]:
                ai = (hi["median_e"] - lo["median_e"]) / (hi["a"] - lo["a"])
        return {"arms": med, "ai_observed": ai}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute(
                "SELECT kind, COUNT(*) n, SUM(trained_pull) tp, "
                "SUM(contaminated) cont, SUM(owner_directive) own, "
                "AVG(ABS((e-u)/s)) mean_abs_pull, AVG(err_delta) mean_err "
                "FROM anchr_ep GROUP BY kind").fetchall()
            heads = {}
            for kind in (0, 1, 2):
                for head, label in ((kind, f"pull{kind}"),
                                    (kind + 3, f"err{kind}")):
                    w = {}
                    for r in c.execute(
                            "SELECT feat, w FROM anchr_w WHERE head=?", (head,)):
                        w[r["feat"]] = w.get(r["feat"], 0.0) + r["w"]
                    heads[label] = {
                        "n": sum(self._head_n(c, r["ctx"], head)
                                 for r in c.execute(
                                     "SELECT DISTINCT ctx FROM anchr_ep")),
                        "norm": round(math.sqrt(
                            sum(v * v for v in w.values())), 4)}
        return {"by_kind": {int(r["kind"]): {
                    "episodes": r["n"], "trained_pull": r["tp"] or 0,
                    "contaminated": r["cont"] or 0,
                    "owner": r["own"] or 0,
                    "mean_abs_pull": r["mean_abs_pull"],
                    "mean_err_delta": r["mean_err"]} for r in eps},
                "heads": heads, "felt": False, "descriptive_only": True}
