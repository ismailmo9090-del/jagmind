"""Self-worth contingency and stability (Round 118).

Worth moves with outcomes only where worth is staked: the slope of
worth delta on outcome valence, per opaque domain, is the missing
quantity. Level, volatility, contingency, defence and disengagement
are separate ledgers, never one score. Compassion damping of the
slope is learned from lived episodes, never assumed. No labels, no
diagnosis; dynamics only.
"""
import sqlite3, threading, time, math

def _clip(x, lo, hi): return max(lo, min(hi, x))

class WorthMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS swc_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              domain TEXT, valence REAL, delta REAL, state REAL, external REAL, audience REAL,
              control REAL, compassion REAL, defense REAL, promotion REAL, devalue REAL,
              discount REAL, importance REAL, validity REAL, explicit REAL, implicit_proxy REAL, ts REAL)""")
            c.execute("CREATE TABLE IF NOT EXISTS swc_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, g REAL DEFAULT 0, n INT DEFAULT 0)")
    def _db(self):
        c = sqlite3.connect(self.db_path); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _w(self, c, k):
        r = c.execute("SELECT w FROM swc_w WHERE k=?", (k,)).fetchone()
        return r["w"] if r else 0.0
    def _learn(self, c, k, grad, lr=0.3):
        r = c.execute("SELECT w,g,n FROM swc_w WHERE k=?", (k,)).fetchone()
        w, g, n = (r["w"], r["g"], r["n"]) if r else (0.0, 0.0, 0)
        g += grad * grad
        w = _clip(w + lr * grad / (math.sqrt(g) + 1e-9), -3.0, 3.0)
        c.execute("INSERT INTO swc_w(k,w,g,n) VALUES(?,?,?,?) ON CONFLICT(k) DO UPDATE SET w=excluded.w,g=excluded.g,n=excluded.n",
                  (k, w, g, n + 1))
        return w
    def _eps(self, c, domain=None):
        if domain is None:
            return [dict(r) for r in c.execute("SELECT * FROM swc_ep ORDER BY id")]
        return [dict(r) for r in c.execute("SELECT * FROM swc_ep WHERE domain=? ORDER BY id", (domain,))]
    @staticmethod
    def _slope(eps, weight=None):
        xs, ys, ws = [], [], []
        for e in eps:
            w = weight(e) if weight else 1.0
            if w <= 1e-9: continue
            xs.append(e["valence"]); ys.append(e["delta"]); ws.append(w)
        n = len(xs)
        if n < 3: return 0.0
        sw = sum(ws); mx = sum(w*x for w, x in zip(ws, xs)) / sw; my = sum(w*y for w, y in zip(ws, ys)) / sw
        var = sum(w*(x-mx)**2 for w, x in zip(ws, xs))
        if var <= 1e-12: return 0.0
        cov = sum(w*(x-mx)*(y-my) for w, x, y in zip(ws, xs, ys))
        return cov / var * n / (n + 2)
    def _profile(self, c, domain):
        eps = self._eps(c, domain)
        slope = self._slope(eps)
        sp = self._slope([e for e in eps if e["valence"] > 0])
        sn = self._slope([e for e in eps if e["valence"] < 0])
        se = self._slope(eps, lambda e: e["external"])
        si = self._slope(eps, lambda e: 1.0 - e["external"])
        imp = [e["importance"] for e in eps if e["importance"] is not None]
        engagement = 1.0
        if imp:
            engagement = imp[0]
            for v in imp[1:]: engagement += 0.3 * (v - engagement)
        def ema(key):
            vals = [e[key] for e in eps if e[key] is not None]
            if not vals: return 0.0
            out = vals[0]
            for v in vals[1:]: out += 0.3 * (v - out)
            return out
        dev_ema, disc_ema = ema("devalue"), ema("discount")
        eff = slope * engagement * (1.0 - _clip(disc_ema, 0, 1))
        dm = [e["defense"] for e in eps if e["defense"] is not None]
        pm = [e["promotion"] for e in eps if e["promotion"] is not None]
        return {"domain": domain, "n": len(eps), "slope": slope, "slope_pos": sp, "slope_neg": sn,
                "asymmetry": abs(sn) - abs(sp), "slope_external": se, "slope_internal": si,
                "sociometer_slope": se, "engagement": engagement, "devalue_ema": dev_ema,
                "discount_ema": disc_ema, "effective_slope": eff,
                "defense_mean": sum(dm)/len(dm) if dm else 0.0,
                "promotion_mean": sum(pm)/len(pm) if pm else 0.0, "felt": False}
    def _predict(self, c, domain, valence, compassion=0.0):
        p = self._profile(c, domain)
        s = p["slope_neg"] if valence < 0 and p["slope_neg"] else (p["slope_pos"] if valence > 0 and p["slope_pos"] else p["slope"])
        base = s * valence * p["engagement"] * (1.0 - _clip(p["discount_ema"], 0, 1))
        return base * (1.0 - _clip(self._w(c, "comp_damp"), 0, 0.9) * compassion)
    def _stability(self, c):
        eps = self._eps(c)
        states = [e["state"] for e in eps if e["state"] is not None]
        level = sum(states)/len(states) if states else 0.0
        vol = math.sqrt(sum((s-level)**2 for s in states)/len(states)) if states else 0.0
        deltas = [abs(e["delta"]) for e in eps]
        domains = sorted({e["domain"] for e in eps})
        slopes = [abs(self._profile(c, d)["slope"]) for d in domains]
        gaps = [e["explicit"] - e["implicit_proxy"] for e in eps
                if e["explicit"] is not None and e["implicit_proxy"] is not None]
        dm = [e["defense"] for e in eps if e["defense"] is not None]
        def_mean = sum(dm)/len(dm) if dm else 0.0
        mean_slope = sum(slopes)/len(slopes) if slopes else 0.0
        return {"level": level, "state_sd": vol, "volatility": vol,
                "mean_abs_delta": sum(deltas)/len(deltas) if deltas else 0.0,
                "mean_abs_slope": mean_slope,
                "explicit_implicit_gap": sum(gaps)/len(gaps) if gaps else 0.0,
                "defense_mean": def_mean,
                "fragility_dynamics": level * vol * mean_slope * def_mean, "felt": False}
    def observe(self, domain, valence, worth_delta, worth_state=None, external=0.0, audience=0.0,
                control=0.5, compassion=0.0, defense=None, promotion=None, devalue=0.0,
                discount=0.0, importance=None, validity=None, explicit=None, implicit_proxy=None, ts=None):
        with self.lock, self._db() as c:
            # learn before inserting: prior-slope prediction, no leakage
            pred = self._predict(c, domain, valence, compassion)
            base = self._predict(c, domain, valence, 0.0)
            if compassion > 0 and abs(base) > 1e-9:
                err = worth_delta - pred
                self._learn(c, "comp_damp", err * (-compassion * base))
            if defense is not None:
                p = self._profile(c, domain); st = self._stability(c)
                feats = {"def_slope": abs(p["effective_slope"] * valence),
                         "def_level": st["level"], "def_gap": st["explicit_implicit_gap"],
                         "def_vol": st["volatility"]}
                pred_def = sum(self._w(c, k) * v for k, v in feats.items())
                err = defense - pred_def
                for k, v in feats.items():
                    if abs(v) > 1e-9: self._learn(c, k, err * v)
            disc = discount if validity is None else max(discount, 1.0 - validity)
            c.execute("""INSERT INTO swc_ep(domain,valence,delta,state,external,audience,control,
              compassion,defense,promotion,devalue,discount,importance,validity,explicit,implicit_proxy,ts)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (domain, valence, worth_delta, worth_state, external, audience, control, compassion,
               defense, promotion, devalue, disc, importance, validity, explicit, implicit_proxy,
               time.time() if ts is None else ts))
            return self._profile(c, domain)
    def profile(self, domain):
        with self.lock, self._db() as c: return self._profile(c, domain)
    def predict(self, domain, valence, compassion=0.0):
        with self.lock, self._db() as c: return self._predict(c, domain, valence, compassion)
    def defense_risk(self, domain, valence):
        with self.lock, self._db() as c:
            p = self._profile(c, domain); st = self._stability(c)
            feats = {"def_slope": abs(p["effective_slope"] * valence), "def_level": st["level"],
                     "def_gap": st["explicit_implicit_gap"], "def_vol": st["volatility"]}
            return sum(self._w(c, k) * v for k, v in feats.items())
    def stability(self):
        with self.lock, self._db() as c: return self._stability(c)
    def disengagement(self, domain):
        with self.lock, self._db() as c:
            p = self._profile(c, domain); eps = self._eps(c, domain)
            imp = [(i, e["importance"]) for i, e in enumerate(eps) if e["importance"] is not None]
            trend = 0.0
            if len(imp) >= 2:
                mx = sum(i for i, _ in imp)/len(imp); my = sum(v for _, v in imp)/len(imp)
                var = sum((i-mx)**2 for i, _ in imp)
                if var > 0: trend = sum((i-mx)*(v-my) for i, v in imp) / var
            return {"devalue_ema": p["devalue_ema"], "discount_ema": p["discount_ema"],
                    "engagement": p["engagement"], "importance_trend": trend,
                    "attenuation": p["effective_slope"] / p["slope"] if p["slope"] else 1.0,
                    "raw_slope": p["slope"], "effective_slope": p["effective_slope"], "felt": False}
    def stats(self):
        with self.lock, self._db() as c:
            eps = self._eps(c)
            return {"episodes": len(eps), "domains": len({e["domain"] for e in eps}),
                    "comp_damp": self._w(c, "comp_damp"), "stability": self._stability(c)}
