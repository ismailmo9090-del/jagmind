"""Cross-modal / multisensory integration (Round 122).

Cues from different modalities are fused by learned per-(modality x
dimension) reliability -- modality appropriateness emerges and flips
with training, never a fixed ranking. Binding is causal inference:
P(common cause) from disparity, temporal asynchrony inside a learned
asymmetric binding window, and learned correspondence congruence;
reported estimates model-average fused and segregated percepts, so
capture collapses at large disparity instead of forced fusion.
Recalibration shifts later unisensory probes; correspondence sign is
learned (anti-typical signs included); cross-activation is a learned
inducer->concurrent prediction with interference cost, no felt claim.
Learning happens only in resolve() from lived truth / common-cause
labels; integrate() never teaches itself.
"""
import json, math, sqlite3, threading, time

def _sig(x): return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))

class CrossModalMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS xmod_cue(mod TEXT, dim INT, n INT DEFAULT 0,
              sum_e REAL DEFAULT 0, sum_e2 REAL DEFAULT 0, PRIMARY KEY(mod,dim));
            CREATE TABLE IF NOT EXISTS xmod_pair(a TEXT, b TEXT, prior_logit REAL DEFAULT 0,
              pss REAL DEFAULT 0, var_l REAL DEFAULT 1, var_r REAL DEFAULT 1,
              n_l INT DEFAULT 0, n_r INT DEFAULT 0, offset_json TEXT DEFAULT '[]',
              n INT DEFAULT 0, common_n INT DEFAULT 0, PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS xmod_map(a TEXT, b TEXT, da INT, db INT, n INT DEFAULT 0,
              sx REAL DEFAULT 0, sy REAL DEFAULT 0, sxx REAL DEFAULT 0,
              sxy REAL DEFAULT 0, syy REAL DEFAULT 0, PRIMARY KEY(a,b,da,db));
            CREATE TABLE IF NOT EXISTS xmod_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS xmod_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, payload TEXT, pred TEXT, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS xmod_meta(k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _pair_key(self, a, b): return (a, b) if a < b else (b, a)
    def _pair(self, c, a, b):
        x, y = self._pair_key(a, b)
        c.execute("INSERT OR IGNORE INTO xmod_pair(a,b) VALUES(?,?)", (x, y))
        return dict(c.execute("SELECT * FROM xmod_pair WHERE a=? AND b=?", (x, y)).fetchone())
    def _cue_stats(self, c, mod, dim):
        r = c.execute("SELECT * FROM xmod_cue WHERE mod=? AND dim=?", (mod, dim)).fetchone()
        if not r or r["n"] == 0:
            return 0.0, 1.0, 0
        n = r["n"]; bias = r["sum_e"] / n
        var_raw = max(1e-6, r["sum_e2"] / n - bias * bias)
        var = (n * var_raw + 1.0) / (n + 1)
        return bias, var, n
    def _w(self, c, k):
        r = c.execute("SELECT w FROM xmod_w WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _map_pred(self, c, a, b, da, db, x):
        r = c.execute("SELECT * FROM xmod_map WHERE a=? AND b=? AND da=? AND db=?",
                      (a, b, da, db)).fetchone()
        if not r or r["n"] < 2 or r["sxx"] <= 1e-12:
            return None, 0.0, 0.0
        n = r["n"]; mx, my = r["sx"] / n, r["sy"] / n
        sxx = r["sxx"] - n * mx * mx; sxy = r["sxy"] - n * mx * my; syy = r["syy"] - n * my * my
        if sxx <= 1e-12: return None, 0.0, 0.0
        slope = sxy / sxx
        corr = sxy / math.sqrt(sxx * syy) if syy > 1e-12 else 0.0
        pred = slope * (n / (n + 2)) * (x - mx) + my
        return pred, slope, abs(corr) * n / (n + 2)

    def integrate(self, cues, candidates=None):
        """cues: {mod: {vec:[...], t:float, feat:[...]}}"""
        with self.lock, self._db() as c:
            mods = sorted(cues)
            dims = max((len(cues[m]["vec"]) for m in mods), default=0)
            corrected, variances = {}, {}
            for m in mods:
                corrected[m], variances[m] = [], []
                for d in range(dims):
                    bias, var, n = self._cue_stats(c, m, d)
                    x = cues[m]["vec"][d] if d < len(cues[m]["vec"]) else 0.0
                    corrected[m].append(x - bias * n / (n + 2))
                    variances[m].append(var)
            fused, var_fused, weights = [], [], {m: [] for m in mods}
            for d in range(dims):
                rel = {m: 1.0 / variances[m][d] for m in mods}
                tot = sum(rel.values())
                fused.append(sum(rel[m] * corrected[m][d] for m in mods) / tot)
                var_fused.append(1.0 / tot)
                for m in mods: weights[m].append(rel[m] / tot)
            # binding: pairwise causal inference, averaged
            p_list, match_list = [], []
            for i, a in enumerate(mods):
                for b in mods[i + 1:]:
                    pair = self._pair(c, a, b)
                    offset = json.loads(pair["offset_json"])
                    sign = 1.0 if (a, b) == self._pair_key(a, b) else -1.0
                    disp = []
                    for d in range(dims):
                        off = sign * (offset[d] if d < len(offset) else 0.0)
                        disp.append((corrected[b][d] - corrected[a][d] - off) ** 2
                                    / (variances[a][d] + variances[b][d]))
                    f_s = -math.sqrt(sum(disp) / max(1, dims))
                    dt = cues[b].get("t", 0.0) - cues[a].get("t", 0.0)
                    if sign < 0: dt = -dt
                    width = math.sqrt(pair["var_l"] if dt < pair["pss"] else pair["var_r"])
                    f_t = -min(abs(dt - pair["pss"]) / max(1e-6, width), 10.0)
                    match = 0.0
                    fa, fb = cues[a].get("feat") or [], cues[b].get("feat") or []
                    if fa and fb:
                        errs, norms = [], []
                        for da in range(len(fa)):
                            for db_ in range(len(fb)):
                                pred, slope, strength = self._map_pred(c, a, b, da, db_, fa[da])
                                if pred is not None and strength > 0:
                                    errs.append(abs(fb[db_] - pred) * strength)
                                    norms.append(abs(fb[db_]) + 1.0)
                        if errs:
                            match = -sum(errs) / max(1e-9, sum(norms))
                    match_list.append(match)
                    logit = (pair["prior_logit"] + self._w(c, "w_spatial") * f_s
                             + self._w(c, "w_temporal") * f_t + self._w(c, "w_corr") * match)
                    p_list.append(_sig(logit))
            p_common = sum(p_list) / len(p_list) if p_list else 1.0
            reported, capture = {}, {}
            for m in mods:
                reported[m] = [p_common * fused[d] + (1 - p_common) * corrected[m][d]
                               for d in range(dims)]
                capture[m] = [reported[m][d] - corrected[m][d] for d in range(dims)]
            cand_post = None
            if candidates:
                def softmax(scores):
                    mx = max(scores.values())
                    ex = {k: math.exp(v - mx) for k, v in scores.items()}
                    tot = sum(ex.values())
                    return {k: v / tot for k, v in ex.items()}
                common_scores = {cid: -0.5 * sum((fused[d] - cv[d]) ** 2 / var_fused[d]
                                 for d in range(dims)) for cid, cv in candidates.items()}
                post_common = softmax(common_scores)
                post_sep = {cid: 0.0 for cid in candidates}
                for m in mods:
                    sc = {cid: -0.5 * sum((corrected[m][d] - cv[d]) ** 2 / variances[m][d]
                          for d in range(dims)) for cid, cv in candidates.items()}
                    ps = softmax(sc)
                    for cid in candidates: post_sep[cid] += ps[cid] / len(mods)
                cand_post = {cid: p_common * post_common[cid] + (1 - p_common) * post_sep[cid]
                             for cid in candidates}
            benefit = [min(variances[m][d] for m in mods) - var_fused[d] for d in range(dims)] if mods else []
            pred = {"p_common": p_common, "fused": fused, "var_fused": var_fused,
                    "weights": weights, "reported": reported, "capture": capture,
                    "candidate_posterior": cand_post, "benefit": benefit,
                    "match": sum(match_list) / len(match_list) if match_list else 0.0}
            cur = c.execute("INSERT INTO xmod_ep(ts,payload,pred) VALUES(?,?,?)",
                            (time.time(), json.dumps(cues), json.dumps(pred)))
            return {"ep_id": cur.lastrowid, **pred,
                    "felt_experience": "not measured; not claimed"}

    def resolve(self, ep_id, truth=None, common=None):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM xmod_ep WHERE id=?", (ep_id,)).fetchone()
            if not ep or ep["resolved"]:
                return {"resolved": False, "note": "unknown or already resolved; no self-teaching"}
            if truth is None and common is None:
                return {"resolved": False, "note": "no outcome given; nothing learned"}
            cues = json.loads(ep["payload"]); pred = json.loads(ep["pred"])
            mods = sorted(cues)
            c.execute("UPDATE xmod_ep SET resolved=1 WHERE id=?", (ep_id,))
            if truth is not None:
                for m in mods:
                    for d, tv in enumerate(truth):
                        x = cues[m]["vec"][d] if d < len(cues[m]["vec"]) else 0.0
                        e = x - tv
                        c.execute("""INSERT INTO xmod_cue(mod,dim,n,sum_e,sum_e2) VALUES(?,?,1,?,?)
                          ON CONFLICT(mod,dim) DO UPDATE SET n=n+1,sum_e=sum_e+?,sum_e2=sum_e2+?""",
                          (m, d, e, e * e, e, e * e))
                sse = sum((pred["fused"][d] - truth[d]) ** 2 for d in range(len(truth)))
                for k, v in (("fused_sse", sse), ("fused_n", 1)):
                    c.execute("INSERT INTO xmod_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?", (k, v, v))
            if common is not None:
                y = 1.0 if common else 0.0
                err = y - pred["p_common"]
                for k, v in (("brier_sum", err * err), ("brier_n", 1)):
                    c.execute("INSERT INTO xmod_meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=v+?", (k, v, v))
                # binding weights by logistic gradient on the same features
                for i, a in enumerate(mods):
                    for b in mods[i + 1:]:
                        pair = self._pair(c, a, b)
                        sign = 1.0 if (a, b) == self._pair_key(a, b) else -1.0
                        dims = max(len(cues[a]["vec"]), len(cues[b]["vec"]))
                        disp = []
                        for d in range(dims):
                            _, va, _ = self._cue_stats(c, a, d); _, vb, _ = self._cue_stats(c, b, d)
                            disp.append((cues[b]["vec"][d] - cues[a]["vec"][d]) ** 2 / (va + vb))
                        f_s = -math.sqrt(sum(disp) / max(1, dims))
                        dt = cues[b].get("t", 0.0) - cues[a].get("t", 0.0)
                        if sign < 0: dt = -dt
                        width = math.sqrt(pair["var_l"] if dt < pair["pss"] else pair["var_r"])
                        f_t = -min(abs(dt - pair["pss"]) / max(1e-6, width), 10.0)
                        for k, f in (("w_spatial", f_s), ("w_temporal", f_t), ("w_corr", pred["match"])):
                            w = self._w(c, k)
                            # sign-constrained: disparity/asynchrony can only reduce
                            # binding; magnitude is learned, direction is structural
                            w = max(0.0, min(4.0, w + 0.5 * err * f))
                            c.execute("INSERT INTO xmod_w(k,w,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET w=excluded.w,n=n+1", (k, w))
                        prior = max(-4.0, min(4.0, pair["prior_logit"] + 0.3 * err))
                        x, yv = self._pair_key(a, b)
                        if common:
                            cn = pair["common_n"] + 1
                            offset = json.loads(pair["offset_json"])
                            while len(offset) < dims: offset.append(0.0)
                            for d in range(dims):
                                delta = sign * (cues[b]["vec"][d] - cues[a]["vec"][d])
                                offset[d] += (delta - offset[d]) / (cn + 1)
                            pss = pair["pss"] + (dt - pair["pss"]) / (cn + 1)
                            var_l, var_r, n_l, n_r = pair["var_l"], pair["var_r"], pair["n_l"], pair["n_r"]
                            resid = (dt - pss) ** 2
                            if dt < pss:
                                var_l = (var_l * n_l + resid + 0.05) / (n_l + 1); n_l += 1
                            else:
                                var_r = (var_r * n_r + resid + 0.05) / (n_r + 1); n_r += 1
                            c.execute("""UPDATE xmod_pair SET prior_logit=?,pss=?,var_l=?,var_r=?,
                              n_l=?,n_r=?,offset_json=?,n=n+1,common_n=? WHERE a=? AND b=?""",
                              (prior, pss, max(0.01, var_l), max(0.01, var_r), n_l, n_r,
                               json.dumps(offset), cn, x, yv))
                            # correspondence maps only from bound episodes
                            fa, fb = cues[a].get("feat") or [], cues[b].get("feat") or []
                            for da in range(len(fa)):
                                for db_ in range(len(fb)):
                                    self._map_add(c, a, b, da, db_, fa[da], fb[db_])
                            for d in range(dims):
                                for da in range(len(fa)):
                                    self._map_add(c, a, "", da, d, fa[da], cues[a]["vec"][d])
                                for db_ in range(len(fb)):
                                    self._map_add(c, b, "", db_, d, fb[db_], cues[b]["vec"][d])
                        else:
                            c.execute("UPDATE xmod_pair SET prior_logit=?,n=n+1 WHERE a=? AND b=?",
                                      (prior, x, yv))
            return {"resolved": True}
    def _map_add(self, c, a, b, da, db, x, y):
        c.execute("""INSERT INTO xmod_map(a,b,da,db,n,sx,sy,sxx,sxy,syy) VALUES(?,?,?,?,1,?,?,?,?,?)
          ON CONFLICT(a,b,da,db) DO UPDATE SET n=n+1,sx=sx+?,sy=sy+?,sxx=sxx+?,sxy=sxy+?,syy=syy+?""",
          (a, b, da, db, x, y, x * x, x * y, y * y, x, y, x * x, x * y, y * y))
    def unisensory(self, mod, vec, context_mod):
        with self.lock, self._db() as c:
            pair = self._pair(c, mod, context_mod)
            offset = json.loads(pair["offset_json"])
            sign = 1.0 if self._pair_key(mod, context_mod)[0] == mod else -1.0
            return [vec[d] + sign * (offset[d] if d < len(offset) else 0.0)
                    for d in range(len(vec))]
    def cross_activate(self, a, feat, b):
        with self.lock, self._db() as c:
            preds, strengths = [], []
            fb_len = 0
            rows = c.execute("SELECT DISTINCT db FROM xmod_map WHERE a=? AND b=?", (a, b)).fetchall()
            fb_len = max([r["db"] + 1 for r in rows], default=0)
            for db_ in range(fb_len):
                vals = []
                for da in range(len(feat)):
                    pred, slope, strength = self._map_pred(c, a, b, da, db_, feat[da])
                    if pred is not None: vals.append((pred, strength))
                if vals:
                    preds.append(sum(p * s for p, s in vals) / max(1e-9, sum(s for _, s in vals)))
                    strengths.append(max(s for _, s in vals))
                else:
                    preds.append(0.0); strengths.append(0.0)
            return {"predicted_concurrent": preds, "strength": strengths,
                    "felt_experience": "not measured; not claimed"}
    def correspondence(self, a, b):
        with self.lock, self._db() as c:
            out = []
            for r in c.execute("SELECT * FROM xmod_map WHERE a=? AND b=?", (a, b)):
                pred, slope, strength = self._map_pred(c, a, b, r["da"], r["db"], 0.0)
                out.append({"da": r["da"], "db": r["db"], "slope": slope, "strength": strength, "n": r["n"]})
            return out
    def substitute(self, mod, feat, dims=1):
        with self.lock, self._db() as c:
            out = []
            for d in range(dims):
                vals = []
                for da in range(len(feat)):
                    pred, slope, strength = self._map_pred(c, mod, "", da, d, feat[da])
                    if pred is not None: vals.append((pred, strength))
                out.append(sum(p * s for p, s in vals) / max(1e-9, sum(s for _, s in vals)) if vals else 0.0)
            return out
    def stats(self):
        with self.lock, self._db() as c:
            meta = {r["k"]: r["v"] for r in c.execute("SELECT * FROM xmod_meta")}
            pairs = [dict(r) for r in c.execute("SELECT a,b,prior_logit,pss,var_l,var_r,common_n FROM xmod_pair")]
            return {"episodes": c.execute("SELECT COUNT(*) n FROM xmod_ep").fetchone()["n"],
                    "weights": {k: round(self._w(c, k), 3) for k in ("w_spatial", "w_temporal", "w_corr")},
                    "pairs": pairs,
                    "brier_common": meta.get("brier_sum", 0) / meta["brier_n"] if meta.get("brier_n") else None,
                    "fused_mse": meta.get("fused_sse", 0) / meta["fused_n"] if meta.get("fused_n") else None,
                    "felt_experience": "not measured; not claimed"}
