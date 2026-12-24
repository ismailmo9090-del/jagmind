"""Availability heuristic: ease vs amount retrieved (Round 192).

Schwarz et al. separated ease of retrieval from amount retrieved: more
content recalled with difficulty produced a weaker conclusion. But the
ease effect is contested — meta-analytic mediation is partial,
publication bias shrinks it, and preregistered replications of the
crossover have failed — so the ease weight here is free to stay exactly
zero, never seeded. Media skew replicates while judgment distortion may
not (Pachur); vividness is elusive and separate. Honesty constraint:
retrieved count from an unbiased sample with a known frame is
legitimately informative, ease is diagnostic when memory tracks
frequency and suspect when driven by vividness/recency/media/quota.
Count, ease, exposure source, and true base rate are therefore four
separate ledgers; descriptive pull is not error, and only the error
head licenses the word bias. In natural data ease and count are
collinear (harder quota, more retrieved, more difficulty), so
descriptive training is gated to matched pairs or independent-variation
episodes; unpaired episodes are stored unidentifiable, never trained.
Audit: processing_fluency has ease without count/base rate;
risk_perception conflates volume/recency as availability with seeded
decay (flagged); bias.py features are caller-invented. Single-writer
routing: one episode trains exactly one of avbl head 0, bias.py
vividness/recency, riskp availability, pflu generation-ease. Cold
predicted estimate equals the pre-estimate (base-rate-only when pre is
the base logit) for every count/ease/vividness/source; owner value
exact, never trains. No API recommends making anything vivid or easy.
felt=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

HEAD_NAMES = {0: "descriptive_residual", 1: "error_residual",
              2: "ease_diagnosticity"}


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _logit(p):
    p = _clip(p, 1e-9, 1 - 1e-9)
    return math.log(p / (1 - p))


class AvailabilityMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS avbl_class(
                  class_id INTEGER, ctx_id INTEGER, hits REAL, denom REAL,
                  seq INTEGER, owner_directive INTEGER DEFAULT 0,
                  PRIMARY KEY(class_id, ctx_id));
                CREATE TABLE IF NOT EXISTS avbl_exposure(
                  class_id INTEGER, source_id INTEGER, n REAL,
                  vivid_sum REAL DEFAULT 0, last_seq INTEGER,
                  PRIMARY KEY(class_id, source_id));
                CREATE TABLE IF NOT EXISTS avbl_ctx(
                  ctx_id INTEGER PRIMARY KEY, n INTEGER DEFAULT 0,
                  mean_ease REAL DEFAULT 0, mean_vivid REAL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS avbl_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  kind_id INTEGER, class_id INTEGER, pair_id INTEGER,
                  indep INTEGER DEFAULT 0, seq_pre INTEGER,
                  seq_trace INTEGER, seq_judge INTEGER, pre_logit REAL,
                  base_logit REAL, k REAL, k_comp REAL, quota REAL,
                  failures REAL, attempts REAL, ease_raw REAL, vivid REAL,
                  dir REAL, phi_json TEXT, pred_resid REAL,
                  stated_logit REAL, truth_logit REAL,
                  trained_desc INTEGER DEFAULT 0,
                  trained_err INTEGER DEFAULT 0, refuse_code TEXT,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS avbl_w(
                  ctx_id INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx_id, head, feat));
                CREATE TABLE IF NOT EXISTS avbl_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- ledgers ----------
    def register_base_rate(self, class_id, ctx_id, hits, denom, seq=0,
                           owner_directive=0):
        """True frequency, insert-only, independent of exposure/judgment."""
        with self._lock, self._db() as c:
            row = c.execute("SELECT hits, denom FROM avbl_class WHERE "
                            "class_id=? AND ctx_id=?",
                            (class_id, ctx_id)).fetchone()
            if row is not None:
                return {"class_id": class_id, "hits": row["hits"],
                        "denom": row["denom"], "idempotent": True}
            c.execute("INSERT INTO avbl_class VALUES (?,?,?,?,?,?)",
                      (class_id, ctx_id, float(hits), float(denom),
                       int(seq), int(owner_directive)))
        return {"class_id": class_id, "hits": float(hits),
                "denom": float(denom), "idempotent": False}

    def record_exposure(self, class_id, source_id, n, vivid=0.0, seq=0):
        with self._lock, self._db() as c:
            c.execute("INSERT INTO avbl_exposure VALUES (?,?,?,?,?) "
                      "ON CONFLICT(class_id,source_id) DO UPDATE SET "
                      "n=n+excluded.n, vivid_sum=vivid_sum+excluded.vivid_sum, "
                      "last_seq=excluded.last_seq",
                      (class_id, source_id, float(n), float(vivid) * float(n),
                       int(seq)))
        return {"class_id": class_id, "source_id": source_id}

    def _base(self, c, class_id, ctx_id):
        row = c.execute("SELECT hits, denom FROM avbl_class WHERE class_id=? "
                        "AND ctx_id=?", (class_id, ctx_id)).fetchone()
        if row is None or not row["denom"]:
            return None, None
        hits, denom = row["hits"], row["denom"]
        if hits <= 0 or hits >= denom:
            return hits / denom, None  # boundary: no seeded smoothing
        return hits / denom, math.log(hits / (denom - hits))

    # ---------- features ----------
    def _phi(self, p0, k, k_comp, quota, failures, attempts, ease_res,
             vivid_res, dir_, misattrib=0.0, source_shares=None,
             ctx_shares=None, mods=None):
        if k is not None and k_comp is not None and (k + k_comp) > 0:
            prop = k / (k + k_comp)
            if p0 is not None and 0 < p0 < 1:
                d_count = (prop - p0) / (p0 * (1 - p0))
            else:
                d_count = (k - k_comp) / (k + k_comp)
        else:
            d_count = 0.0
        shortfall = (max(0.0, quota - k) / quota
                     if quota and k is not None else 0.0)
        fail_rate = failures / attempts if attempts else 0.0
        phi = {"d_count": d_count,
               "ease_x_dir": ease_res * dir_,
               "shortfall_x_dir": shortfall * dir_,
               "fail_x_dir": fail_rate * dir_,
               "vivid_x_dir": vivid_res * dir_,
               "misattrib_x_ease_x_dir": misattrib * ease_res * dir_}
        for sid, share in (source_shares or {}).items():
            base_share = (ctx_shares or {}).get(sid, share)
            phi[f"src{sid}_share_dev"] = share - base_share
        for mid, val in (mods or {}).items():
            phi[f"ease_x_dir_x_mod{mid}"] = ease_res * dir_ * float(val)
        return phi

    # ---------- heads ----------
    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM avbl_w WHERE ctx_id=? AND head=?",
            (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM avbl_meta WHERE k=?",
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
            c.execute("INSERT INTO avbl_w(ctx_id,head,feat,w,n) "
                      "VALUES (?,?,?,?,1) ON CONFLICT(ctx_id,head,feat) "
                      "DO UPDATE SET w=excluded.w, n=n+1",
                      (ctx, head, k, nw))
        c.execute("INSERT INTO avbl_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{ctx}:{head}",))

    def predict(self, ctx, class_id, pre_logit, k=None, k_comp=None,
                ease_res=0.0, vivid_res=0.0, dir_=1.0, quota=None,
                failures=0.0, attempts=0.0, misattrib=0.0,
                source_shares=None, mods=None):
        with self._lock, self._db() as c:
            p0, base_logit = self._base(c, class_id, ctx)
            phi = self._phi(p0, k, k_comp, quota, failures, attempts,
                            ease_res, vivid_res, dir_, misattrib,
                            source_shares, None, mods)
            resid = self._score(self._weights(c, ctx, 0), phi)
            n = self._head_n(c, ctx, 0)
        pred_logit = pre_logit + resid
        return {"base_only_p": p0, "base_logit": base_logit,
                "pre_logit": pre_logit, "residual": resid,
                "predicted_logit": pred_logit,
                "predicted_p": 1.0 / (1.0 + math.exp(-_clip(pred_logit, -30, 30))),
                "trained_n": n, "felt": False, "descriptive_only": True}

    def contrast(self, ctx, class_id, pre_logit, trace_a, trace_b):
        a = self.predict(ctx, class_id, pre_logit, **trace_a)
        b = self.predict(ctx, class_id, pre_logit, **trace_b)
        return {"a": a, "b": b,
                "logit_difference": a["predicted_logit"] - b["predicted_logit"],
                "felt": False, "descriptive_only": True}

    # ---------- episode protocol ----------
    def open_episode(self, ctx, kind_id, class_id, pre_logit, seq,
                     pair_id=None, indep=0, owner_directive=0):
        with self._lock, self._db() as c:
            p0, base_logit = self._base(c, class_id, ctx)
            cur = c.execute(
                "INSERT INTO avbl_ep(ctx_id,kind_id,class_id,pair_id,indep,"
                "seq_pre,pre_logit,base_logit,owner_directive) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (ctx, kind_id, class_id, pair_id, int(indep), int(seq),
                 float(pre_logit), base_logit, int(owner_directive)))
            return {"ep_id": cur.lastrowid, "base_logit": base_logit}

    def record_trace(self, ep_id, seq, k, k_comp, quota=None, failures=0.0,
                     attempts=0.0, ease_raw=0.0, vivid=0.0, dir_=1.0,
                     misattrib=0.0, source_shares=None, mods=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM avbl_ep WHERE id=?",
                           (ep_id,)).fetchone()
            ctx_row = c.execute("SELECT * FROM avbl_ctx WHERE ctx_id=?",
                                (ep["ctx_id"],)).fetchone()
            mean_ease = ctx_row["mean_ease"] if ctx_row else 0.0
            mean_vivid = ctx_row["mean_vivid"] if ctx_row else 0.0
            p0, _ = self._base(c, ep["class_id"], ep["ctx_id"])
            phi = self._phi(p0, k, k_comp, quota, failures, attempts,
                            ease_raw - mean_ease, vivid - mean_vivid, dir_,
                            misattrib, source_shares, None, mods)
            pred = self._score(self._weights(c, ep["ctx_id"], 0), phi)
            c.execute("UPDATE avbl_ep SET seq_trace=?, k=?, k_comp=?, quota=?, "
                      "failures=?, attempts=?, ease_raw=?, vivid=?, dir=?, "
                      "phi_json=?, pred_resid=? WHERE id=?",
                      (int(seq), float(k), float(k_comp), quota,
                       float(failures), float(attempts), float(ease_raw),
                       float(vivid), float(dir_), json.dumps(phi), pred,
                       ep_id))
            # lived centring updated after residual computed: no leakage
            n = (ctx_row["n"] if ctx_row else 0) + 1
            c.execute("INSERT INTO avbl_ctx VALUES (?,?,?,?) "
                      "ON CONFLICT(ctx_id) DO UPDATE SET n=excluded.n, "
                      "mean_ease=excluded.mean_ease, "
                      "mean_vivid=excluded.mean_vivid",
                      (ep["ctx_id"], n,
                       mean_ease + (ease_raw - mean_ease) / n,
                       mean_vivid + (vivid - mean_vivid) / n))
        return {"ep_id": ep_id, "pred_resid": pred, "phi": phi}

    def close_episode(self, ep_id, stated_logit, seq, owner_value=None):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM avbl_ep WHERE id=?",
                           (ep_id,)).fetchone()
            order_ok = (ep["seq_trace"] is not None
                        and ep["seq_pre"] < ep["seq_trace"] < int(seq))
            refuse = None
            if ep["owner_directive"] or owner_value is not None:
                refuse = "owner"
            elif not order_ok:
                refuse = "order"
            elif ep["pair_id"] is None and not ep["indep"]:
                refuse = "unidentifiable"
            trained = False
            if refuse is None:
                phi = json.loads(ep["phi_json"])
                target = float(stated_logit) - ep["pre_logit"]
                self._train(c, ep["ctx_id"], 0, phi, target, ep["pred_resid"])
                trained = True
            c.execute("UPDATE avbl_ep SET stated_logit=?, seq_judge=?, "
                      "trained_desc=?, refuse_code=? WHERE id=?",
                      (float(stated_logit), int(seq), int(trained), refuse,
                       ep_id))
        final = owner_value if owner_value is not None else float(stated_logit)
        return {"ep_id": ep_id, "trained": trained, "refuse_code": refuse,
                "final_logit": final, "owner_gate": owner_value is not None}

    def resolve_truth(self, ep_id, hits, denom):
        with self._lock, self._db() as c:
            ep = c.execute("SELECT * FROM avbl_ep WHERE id=?",
                           (ep_id,)).fetchone()
            truth_logit = (math.log(hits / (denom - hits))
                           if 0 < hits < denom else None)
            trained = False
            if (truth_logit is not None and ep["stated_logit"] is not None
                    and not ep["owner_directive"]
                    and ep["refuse_code"] is None):
                phi = json.loads(ep["phi_json"])
                err_target = ep["stated_logit"] - truth_logit
                err_pred = self._score(
                    self._weights(c, ep["ctx_id"], 1), phi)
                self._train(c, ep["ctx_id"], 1, phi, err_target, err_pred)
                if ep["base_logit"] is not None:
                    ease_phi = {k: v for k, v in phi.items()
                                if k.startswith(("ease", "vivid",
                                                 "misattrib"))}
                    diag_target = truth_logit - ep["base_logit"]
                    diag_pred = self._score(
                        self._weights(c, ep["ctx_id"], 2), ease_phi)
                    self._train(c, ep["ctx_id"], 2, ease_phi, diag_target,
                                diag_pred)
                trained = True
            c.execute("UPDATE avbl_ep SET truth_logit=?, trained_err=? "
                      "WHERE id=?", (truth_logit, int(trained), ep_id))
        return {"ep_id": ep_id, "truth_logit": truth_logit,
                "trained": trained}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute(
                "SELECT COUNT(*) n, SUM(trained_desc) td, SUM(trained_err) te "
                "FROM avbl_ep").fetchone()
            refuse = {r["refuse_code"]: r["n"] for r in c.execute(
                "SELECT refuse_code, COUNT(*) n FROM avbl_ep WHERE "
                "refuse_code IS NOT NULL GROUP BY refuse_code")}
            heads = {}
            for head, name in HEAD_NAMES.items():
                w = {}
                for r in c.execute("SELECT feat, w FROM avbl_w WHERE head=?",
                                   (head,)):
                    w[r["feat"]] = w.get(r["feat"], 0.0) + r["w"]
                heads[name] = {
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                    "weights": {k: round(v, 4) for k, v in w.items()}}
            # ease/count correlation in trained episodes (numeric only)
            phis = [json.loads(r["phi_json"]) for r in c.execute(
                "SELECT phi_json FROM avbl_ep WHERE trained_desc=1 "
                "AND phi_json IS NOT NULL")]
        corr = None
        if len(phis) > 2:
            xs = [p.get("d_count", 0.0) for p in phis]
            ys = [p.get("ease_x_dir", 0.0) for p in phis]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            den = math.sqrt(sum((x - mx) ** 2 for x in xs)
                            * sum((y - my) ** 2 for y in ys))
            corr = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
                    if den else None)
        return {"episodes": eps["n"], "trained_desc": eps["td"] or 0,
                "trained_err": eps["te"] or 0, "refuse_codes": refuse,
                "heads": heads, "ease_count_corr_trained": corr,
                "caveats": "descriptive is not error; count informative "
                           "only under known sampling frame; ease effect "
                           "contested and may remain zero",
                "felt": False, "descriptive_only": True}
