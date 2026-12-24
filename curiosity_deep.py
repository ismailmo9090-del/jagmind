"""Curiosity deeper: deprivation vs interest, learned information pricing.

Two separable drive traces per opaque topic (Litman I/D): deprivation
(gap-specific, urgent, satiates on closure, tension grows while unresolved)
and interest (novelty/complexity/coping, appetitive, generative -- spawned
sub-gaps sustain it). Information price is learned from realised outcomes
(relief, pleasure, downstream value, realised valence, costs actually
paid), never assumed equal to instrumental utility, so threat information
can outweigh expected negative valence (morbid curiosity) until lived
harm teaches otherwise. A memory-encoding window tag is stored at
encoding time (target + discounted incidental); its benefit coefficient
is adjusted by lived recall outcomes. Directed (uncertainty) value scales
with horizon; novelty value does not. Numeric inputs, opaque topic IDs.
No felt curiosity is claimed.
"""
import math
import sqlite3
import threading
import time


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


class CuriosityDeepMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS cur_topic(
              tid TEXT PRIMARY KEY, visits INTEGER DEFAULT 0,
              dep REAL DEFAULT 0, intr REAL DEFAULT 0,
              tension_ema REAL DEFAULT 0, pleasure_ema REAL DEFAULT 0,
              relief_ema REAL DEFAULT 0, downstream_ema REAL DEFAULT 0,
              spawns INTEGER DEFAULT 0, open_since REAL, last_ts REAL,
              confidence REAL DEFAULT 0, reducible REAL DEFAULT 0,
              complexity REAL DEFAULT 0, coping REAL DEFAULT 0,
              exp_valence REAL DEFAULT 0, threat REAL DEFAULT 0,
              safety REAL DEFAULT 0, instrumental REAL DEFAULT 0,
              horizon REAL DEFAULT 30);
            CREATE TABLE IF NOT EXISTS cur_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, tid TEXT,
              dep_before REAL, intr_before REAL, price REAL,
              cost_paid REAL, relief REAL, pleasure REAL,
              downstream REAL, valence REAL, spawned INTEGER, ts REAL);
            CREATE TABLE IF NOT EXISTS cur_mem(
              item TEXT PRIMARY KEY, tid TEXT, tag REAL,
              incidental INTEGER, recalled INTEGER, ts REAL);
            CREATE TABLE IF NOT EXISTS cur_w(
              k TEXT PRIMARY KEY, v REAL, n INTEGER DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _w(self, c, k, default=0.0):
        r = c.execute("SELECT v FROM cur_w WHERE k=?", (k,)).fetchone()
        return r["v"] if r else default

    def _set_w(self, c, k, v):
        c.execute("INSERT INTO cur_w(k,v,n) VALUES(?,?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=excluded.v, n=n+1",
                  (k, _clip(v, -3.0, 3.0)))

    def _topic(self, c, tid):
        r = c.execute("SELECT * FROM cur_topic WHERE tid=?", (tid,)).fetchone()
        if r is None:
            c.execute("INSERT INTO cur_topic(tid) VALUES(?)", (tid,))
            r = c.execute("SELECT * FROM cur_topic WHERE tid=?",
                          (tid,)).fetchone()
        return r

    # -- observation: appraisal into two drive traces --------------------
    def observe(self, tid, confidence=0.5, reducible=0.5, complexity=0.5,
                coping=0.5, exp_valence=0.0, threat=0.0, safety=0.0,
                instrumental=0.0, horizon=30.0, now=None):
        now = time.time() if now is None else now
        conf = _clip(confidence, 0.0, 1.0)
        red = _clip(reducible, 0.0, 1.0)
        with self._lock, self._db() as c:
            t = self._topic(c, tid)
            novelty = 1.0 / math.sqrt(1.0 + t["visits"])
            # gap peaks at intermediate confidence (near-knowing)
            near = 4.0 * conf * (1.0 - conf)
            gap = red * (0.25 + 0.75 * near)
            w_dt = self._w(c, "w_dep_threat")
            dep_inc = gap * (1.0 + w_dt * _clip(threat, 0, 1))
            w_ip = self._w(c, "w_int_pleasure")
            intr_inc = (novelty * _clip(complexity, 0, 1)
                        * _clip(coping, 0, 1)
                        * (1.0 + w_ip * max(0.0, t["pleasure_ema"])))
            dep = t["dep"] + dep_inc * max(0.0, 1.0 - t["dep"] / 2.0)
            intr = t["intr"] + intr_inc * max(0.0, 1.0 - t["intr"] / 4.0)
            open_since = t["open_since"]
            if open_since is None and dep > 0.05:
                open_since = now
            c.execute(
                "UPDATE cur_topic SET visits=visits+1, dep=?, intr=?, "
                "open_since=?, last_ts=?, confidence=?, reducible=?, "
                "complexity=?, coping=?, exp_valence=?, threat=?, "
                "safety=?, instrumental=?, horizon=? WHERE tid=?",
                (dep, intr, open_since, now, conf, red,
                 _clip(complexity, 0, 1), _clip(coping, 0, 1),
                 _clip(exp_valence, -1, 1), _clip(threat, 0, 1),
                 _clip(safety, 0, 1), instrumental, max(0.0, horizon), tid))
            confusion = gap * (1.0 - _clip(coping, 0, 1))
            return {"tid": tid, "dep": dep, "intr": intr, "gap": gap,
                    "novelty": novelty, "urgency": dep,
                    "confusion": confusion,
                    "appraisal": {"info_amount": 1.0 - gap,
                                  "expectancy_violation": near,
                                  "coping": _clip(coping, 0, 1),
                                  "valence": -dep / (dep + intr + 1e-9)}}

    def tick(self, now=None):
        """Unresolved deprivation tension grows; interest decays."""
        now = time.time() if now is None else now
        with self._lock, self._db() as c:
            rows = c.execute("SELECT * FROM cur_topic").fetchall()
            for t in rows:
                if t["last_ts"] is None:
                    continue
                dt = max(0.0, now - t["last_ts"])
                if dt == 0:
                    continue
                grow = 1.0 - math.exp(-dt / 86400.0)
                dep = t["dep"]
                if t["open_since"] is not None and dep > 0:
                    dep = dep + 0.6 * grow * (0.2 + dep) \
                        * max(0.0, 1.0 - dep / 2.0)
                intr = t["intr"] * math.exp(-dt / 172800.0)
                tension = 0.8 * t["tension_ema"] + 0.2 * dep
                c.execute("UPDATE cur_topic SET dep=?, intr=?, "
                          "tension_ema=?, last_ts=? WHERE tid=?",
                          (dep, intr, tension, now, t["tid"]))
            return {"topics": len(rows)}

    # -- learned information pricing -------------------------------------
    def _features(self, c, t, horizon=None):
        h = t["horizon"] if horizon is None else max(0.0, horizon)
        hf = h / (h + 30.0)
        novelty = 1.0 / math.sqrt(1.0 + t["visits"])
        return {
            "instrumental": t["instrumental"],
            "dep_h": t["dep"] * (0.4 + 0.6 * hf),
            "intr": t["intr"],
            "novelty": novelty,
            "unc_h": t["reducible"] * hf,
            "threat_info": t["threat"] * t["reducible"] * t["safety"],
            "exp_valence": t["exp_valence"],
            "relief_ema": t["relief_ema"],
            "pleasure_ema": t["pleasure_ema"],
            "downstream_ema": t["downstream_ema"],
        }

    _LEARNED = {"novelty": "w_nov", "unc_h": "w_unc",
                "threat_info": "w_threat", "exp_valence": "w_val",
                "relief_ema": "w_relief", "pleasure_ema": "w_pleasure",
                "downstream_ema": "w_down"}

    def _price_from(self, c, feats):
        p = feats["instrumental"] + feats["dep_h"] + feats["intr"]
        for f, wk in self._LEARNED.items():
            p += self._w(c, wk) * feats[f]
        return p

    def price(self, tid, horizon=None):
        with self._lock, self._db() as c:
            t = self._topic(c, tid)
            return self._price_from(c, self._features(c, t, horizon))

    def choose(self, candidates):
        """candidates: iterable of (tid, cost) or {'tid','cost'} dicts."""
        best, best_net = None, 0.0
        for cand in candidates:
            if isinstance(cand, dict):
                tid, cost = cand["tid"], cand.get("cost", 0.0)
            else:
                tid, cost = cand[0], cand[1]
            net = self.price(tid) - cost
            if net > best_net:
                best, best_net = tid, net
        return best

    # -- resolution: satiation vs generativity, price learning -----------
    def resolve(self, tid, actual_update, pleasure=0.0, downstream=0.0,
                valence_realised=0.0, spawned=0, cost_paid=0.0, now=None):
        now = time.time() if now is None else now
        upd = _clip(actual_update, 0.0, 1.0)
        with self._lock, self._db() as c:
            t = self._topic(c, tid)
            feats = self._features(c, t)
            price_before = self._price_from(c, feats)
            dep_before, intr_before = t["dep"], t["intr"]
            dep_after = dep_before * (1.0 - 0.85 * upd)
            relief = dep_before - dep_after
            intr_after = (intr_before * (1.0 - 0.08 * upd)
                          + 0.20 * max(0, spawned)
                          + 0.10 * max(0.0, pleasure))
            intr_after = min(4.0, intr_after)
            realised = relief + pleasure + downstream + valence_realised
            err = realised - price_before
            denom = 1.0 + sum(feats[f] ** 2 for f in self._LEARNED)
            for f, wk in self._LEARNED.items():
                self._set_w(c, wk, self._w(c, wk)
                            + 0.35 * err * feats[f] / denom)
            self._set_w(c, "w_dep_threat",
                        self._w(c, "w_dep_threat")
                        + 0.05 * t["threat"] * (relief - 0.2))
            self._set_w(c, "w_int_pleasure",
                        self._w(c, "w_int_pleasure")
                        + 0.05 * (pleasure - 0.2) * (1 + max(0, spawned)))
            open_since = None if dep_after < 0.05 else t["open_since"]
            c.execute(
                "UPDATE cur_topic SET dep=?, intr=?, relief_ema=?, "
                "pleasure_ema=?, downstream_ema=?, spawns=spawns+?, "
                "open_since=?, last_ts=? WHERE tid=?",
                (dep_after, intr_after,
                 0.7 * t["relief_ema"] + 0.3 * relief,
                 0.7 * t["pleasure_ema"] + 0.3 * pleasure,
                 0.7 * t["downstream_ema"] + 0.3 * downstream,
                 max(0, spawned), open_since, now, tid))
            c.execute(
                "INSERT INTO cur_ep(tid,dep_before,intr_before,price,"
                "cost_paid,relief,pleasure,downstream,valence,spawned,ts) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (tid, dep_before, intr_before, price_before, cost_paid,
                 relief, pleasure, downstream, valence_realised,
                 max(0, spawned), now))
            return {"tid": tid, "relief": relief, "dep": dep_after,
                    "intr": intr_after, "price_before": price_before,
                    "realised": realised, "net": realised - cost_paid}

    # -- memory window ----------------------------------------------------
    def _tag(self, item, tid, incidental, now):
        now = time.time() if now is None else now
        with self._lock, self._db() as c:
            t = self._topic(c, tid)
            tag = (t["dep"] + t["intr"]) * (0.5 if incidental else 1.0)
            c.execute("INSERT INTO cur_mem(item,tid,tag,incidental,ts) "
                      "VALUES(?,?,?,?,?) ON CONFLICT(item) DO UPDATE SET "
                      "tid=excluded.tid, tag=excluded.tag, "
                      "incidental=excluded.incidental, ts=excluded.ts",
                      (item, tid, tag, 1 if incidental else 0, now))
            return tag

    def tag_target(self, item, tid, now=None):
        return self._tag(item, tid, False, now)

    def tag_incidental(self, item, tid, now=None):
        return self._tag(item, tid, True, now)

    def encoding_gain(self, tid):
        with self._lock, self._db() as c:
            t = self._topic(c, tid)
            w = 0.15 + self._w(c, "w_mem")
            s = t["dep"] + t["intr"]
            return 1.0 + w * s / (1.0 + s)

    def item_gain(self, item):
        with self._lock, self._db() as c:
            r = c.execute("SELECT tag FROM cur_mem WHERE item=?",
                          (item,)).fetchone()
            if r is None:
                return 1.0
            w = 0.15 + self._w(c, "w_mem")
            return 1.0 + w * r["tag"] / (1.0 + r["tag"])

    def recall_outcome(self, item, success):
        with self._lock, self._db() as c:
            r = c.execute("SELECT tag FROM cur_mem WHERE item=?",
                          (item,)).fetchone()
            if r is None:
                return None
            c.execute("UPDATE cur_mem SET recalled=? WHERE item=?",
                      (1 if success else 0, item))
            delta = 0.06 * r["tag"] * (1.0 if success else -1.0)
            self._set_w(c, "w_mem", self._w(c, "w_mem") + delta)
            return self._w(c, "w_mem")

    def stats(self):
        with self._lock, self._db() as c:
            n = c.execute("SELECT COUNT(*) n FROM cur_topic").fetchone()["n"]
            eps = c.execute("SELECT COUNT(*) n FROM cur_ep").fetchone()["n"]
            mem = c.execute("SELECT COUNT(*) n FROM cur_mem").fetchone()["n"]
            agg = c.execute("SELECT AVG(dep) d, AVG(intr) i, "
                            "SUM(spawns) s FROM cur_topic").fetchone()
            weights = {r["k"]: round(r["v"], 4) for r in
                       c.execute("SELECT k,v FROM cur_w")}
            return {"topics": n, "episodes": eps, "mem_tags": mem,
                    "mean_dep": round(agg["d"] or 0.0, 4),
                    "mean_intr": round(agg["i"] or 0.0, 4),
                    "spawns": agg["s"] or 0, "weights": weights,
                    "felt_curiosity": False}
