"""Change blindness + inattentional blindness: one noticing head.

Two failures, shared bottleneck: failing to detect a difference across
a disruption (flicker/mudsplash masking the transient, gradual change
hiding by rate) and failing to notice an unexpected event while engaged
elsewhere (attentional set: similarity to attended minus ignored;
perceptual vs cognitive load as separate learned features so lived data
arbitrates load theory). Expertise enters only as a learned interaction
free to stay ~0 (radiologists miss gorillas; fixation != noticing --
dwell is an input, never proof). Occurrence expectancy per context and
noticing forecast bias (change-blindness blindness) are learned;
post-find suppression (satisfaction of search) is its own term. A miss
does not prove the pre-change representation was absent. Untrained,
p_notice = 0.5 for every input: blindness is earned from lived misses,
lab effect sizes are never seeded. No visual experience claimed.
"""
import json
import math
import sqlite3
import threading
import time

GROUPS = {
    "masking": ("masked", "competing_ratio", "log_gap", "rate"),
    "set": ("set_sim", "delta_x_set"),
    "load": ("perceptual_load", "cognitive_load", "load_x_setsize",
             "relevance_x_load"),
    "expectancy": ("expectancy", "expectancy_x_delta", "ctx_known"),
    "post_find": ("post_find_dissim", "post_find_sim", "log_since_find"),
    "dwell": ("dwell_share", "priority_share", "delta_x_dwell"),
    "signal": ("log_delta", "delta", "relevance", "expertise",
               "expertise_x_load"),
}


def _cos(a, b):
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(v * v for v in a))
    nb = math.sqrt(sum(v * v for v in b))
    return dot / (na * nb) if na and nb else 0.0


def _norm_diff(a, b):
    n = max(len(a or []), len(b or []))
    return math.sqrt(sum(((a[i] if a and i < len(a) else 0.0)
                          - (b[i] if b and i < len(b) else 0.0)) ** 2
                         for i in range(n)))


class NoticingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS ntc_w(
              head TEXT, k TEXT, v REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, k));
            CREATE TABLE IF NOT EXISTS ntc_event(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ctx_id TEXT,
              feats_json TEXT, p_notice REAL, noticed INTEGER,
              alternations INTEGER, forecast REAL,
              resolved INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ntc_ctx(
              ctx_id TEXT PRIMARY KEY, opportunities INTEGER DEFAULT 0,
              occurrences INTEGER DEFAULT 0, episodes INTEGER DEFAULT 0,
              forecast_bias REAL DEFAULT 0, forecast_n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ntc_meta(
              k TEXT PRIMARY KEY, v REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _ctx(self, c, ctx_id):
        r = c.execute("SELECT * FROM ntc_ctx WHERE ctx_id=?",
                      (ctx_id,)).fetchone()
        if r is None:
            c.execute("INSERT INTO ntc_ctx(ctx_id) VALUES(?)", (ctx_id,))
            r = c.execute("SELECT * FROM ntc_ctx WHERE ctx_id=?",
                          (ctx_id,)).fetchone()
        return r

    def observe_opportunity(self, ctx_id, occurred):
        with self._lock, self._db() as c:
            self._ctx(c, ctx_id)
            c.execute("UPDATE ntc_ctx SET opportunities=opportunities+1, "
                      "occurrences=occurrences+? WHERE ctx_id=?",
                      (1 if occurred else 0, ctx_id))
            r = self._ctx(c, ctx_id)
            return {"ctx_id": ctx_id,
                    "rate": r["occurrences"] / r["opportunities"]}

    def _features(self, c, ctx_id, kw):
        ctx = self._ctx(c, ctx_id)
        pre, post = kw.get("pre_vec") or [], kw.get("post_vec") or []
        if not post and kw.get("event_vec"):
            post = kw["event_vec"]
            pre = [0.0] * len(post)
        delta = _norm_diff(post, pre)
        duration = max(1e-6, kw.get("duration_s", 1.0))
        set_sim = _cos(kw.get("event_vec") or post,
                       kw.get("attended_vec") or []) \
            - _cos(kw.get("event_vec") or post, kw.get("ignored_vec") or [])
        known = 1.0 if ctx["opportunities"] > 0 else 0.0
        expectancy = (ctx["occurrences"] / ctx["opportunities"]
                      if known else 0.0)
        post_find = 1.0 if kw.get("since_find_s") is not None else 0.0
        found_sim = kw.get("found_similarity") or 0.0
        expertise = math.log1p(ctx["episodes"])
        pl = kw.get("perceptual_load", 0.0)
        return {
            "delta": delta,
            "log_delta": math.log1p(delta),
            "rate": math.log1p(delta / duration),
            "masked": kw.get("disruption", 0.0) * delta,
            "competing_ratio": kw.get("competing_transient", 0.0)
            / (1.0 + delta),
            "log_gap": math.log1p(kw.get("gap_s", 0.0)),
            "set_sim": set_sim,
            "delta_x_set": delta * set_sim,
            "dwell_share": kw.get("dwell_share", 0.0),
            "priority_share": kw.get("priority_share", 0.0),
            "delta_x_dwell": delta * kw.get("dwell_share", 0.0),
            "perceptual_load": pl,
            "cognitive_load": kw.get("cognitive_load", 0.0),
            "load_x_setsize": math.log1p(kw.get("set_size", 1)) * pl,
            "relevance": kw.get("relevance", 0.0),
            "relevance_x_load": kw.get("relevance", 0.0) * pl,
            "expectancy": expectancy,
            "expectancy_x_delta": expectancy * delta,
            "ctx_known": known,
            "expertise": expertise,
            "expertise_x_load": expertise * pl,
            "post_find_dissim": post_find * (1.0 - found_sim),
            "post_find_sim": post_find * found_sim,
            "log_since_find": math.log1p(kw["since_find_s"])
            if kw.get("since_find_s") is not None else 0.0,
        }

    def _weights(self, c, head):
        return {r["k"]: r["v"] for r in c.execute(
            "SELECT k,v FROM ntc_w WHERE head=?", (head,))}

    def predict(self, ctx_id, forecast=None, ts=None, **kw):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            feats = self._features(c, ctx_id, kw)
            w = self._weights(c, "notice")
            logit = sum(w.get(k, 0.0) * v for k, v in feats.items())
            p = 1.0 / (1.0 + math.exp(-max(-30, min(30, logit))))
            wl = self._weights(c, "latency")
            lat = sum(wl.get(k, 0.0) * v for k, v in feats.items())
            decomposition = {
                g: sum(w.get(k, 0.0) * feats[k] for k in ks)
                for g, ks in GROUPS.items()}
            ctx = self._ctx(c, ctx_id)
            cur = c.execute(
                "INSERT INTO ntc_event(ts,ctx_id,feats_json,p_notice,"
                "forecast) VALUES(?,?,?,?,?)",
                (ts, ctx_id, json.dumps(feats), p, forecast))
            out = {"event_id": cur.lastrowid, "p_notice": p,
                   "predicted_alternations": math.expm1(max(0.0, lat)),
                   "decomposition": decomposition,
                   "visual_experience_claimed": False}
            if forecast is not None:
                out["calibrated_forecast"] = forecast - ctx["forecast_bias"]
                out["forecast_bias"] = ctx["forecast_bias"]
            return out

    def resolve(self, event_id, noticed, alternations=None):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM ntc_event WHERE id=?",
                          (event_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats_json"])
            n = c.execute("SELECT COUNT(*) n FROM ntc_event WHERE "
                          "resolved=1").fetchone()["n"]
            lr = 0.5 / (1.0 + 0.01 * n)
            denom = 1.0 + sum(v * v for v in feats.values())
            w = self._weights(c, "notice")
            logit = sum(w.get(k, 0.0) * v for k, v in feats.items())
            p = 1.0 / (1.0 + math.exp(-max(-30, min(30, logit))))
            err = (1.0 if noticed else 0.0) - p
            for k, v in feats.items():
                if v == 0.0:
                    continue
                nw = max(-6.0, min(6.0, w.get(k, 0.0)
                                   + lr * err * v / denom * 4.0))
                c.execute("INSERT INTO ntc_w(head,k,v,n) "
                          "VALUES('notice',?,?,1) ON CONFLICT(head,k) "
                          "DO UPDATE SET v=excluded.v, n=n+1", (k, nw))
            if noticed and alternations is not None:
                wl = self._weights(c, "latency")
                pred = sum(wl.get(k, 0.0) * v for k, v in feats.items())
                lerr = math.log1p(alternations) - pred
                for k, v in feats.items():
                    if v == 0.0:
                        continue
                    nw = max(-6.0, min(6.0, wl.get(k, 0.0)
                                       + lr * lerr * v / denom * 4.0))
                    c.execute("INSERT INTO ntc_w(head,k,v,n) "
                              "VALUES('latency',?,?,1) "
                              "ON CONFLICT(head,k) DO UPDATE SET "
                              "v=excluded.v, n=n+1", (k, nw))
            ctx = self._ctx(c, e["ctx_id"])
            if e["forecast"] is not None:
                fn = ctx["forecast_n"] + 1
                bias = ctx["forecast_bias"] + (
                    (e["forecast"] - (1.0 if noticed else 0.0))
                    - ctx["forecast_bias"]) / fn
                c.execute("UPDATE ntc_ctx SET forecast_bias=?, "
                          "forecast_n=? WHERE ctx_id=?",
                          (bias, fn, e["ctx_id"]))
            c.execute("UPDATE ntc_ctx SET episodes=episodes+1 "
                      "WHERE ctx_id=?", (e["ctx_id"],))
            c.execute("UPDATE ntc_event SET noticed=?, alternations=?, "
                      "resolved=1 WHERE id=?",
                      (1 if noticed else 0, alternations, event_id))
            return {"trained": True, "p_before": p,
                    "noticed": bool(noticed)}

    def choose(self, ctx_id, base_kwargs, candidates):
        """Rank numeric feature-override arrangements by p_notice gain."""
        base_p = self.predict(ctx_id, **base_kwargs)["p_notice"]
        scored = []
        for cid, overrides in candidates:
            kw = dict(base_kwargs)
            kw.update(overrides)
            p = self.predict(ctx_id, **kw)["p_notice"]
            scored.append((cid, p - base_p, p))
        return sorted(scored, key=lambda t: -t[1])

    def stats(self):
        with self._lock, self._db() as c:
            e = c.execute("SELECT COUNT(*) n, SUM(resolved) r, "
                          "SUM(noticed) seen FROM ntc_event").fetchone()
            w = self._weights(c, "notice")
            top = sorted(w.items(), key=lambda kv: -abs(kv[1]))[:6]
            resolved = e["r"] or 0
            return {"events": e["n"], "resolved": resolved,
                    "miss_rate": (1 - (e["seen"] or 0) / resolved)
                    if resolved else None,
                    "top_weights": {k: round(v, 4) for k, v in top},
                    "visual_experience_claimed": False,
                    "fixation_equals_noticing": False}
