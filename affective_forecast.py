"""Affective forecasting & hedonic adaptation (Round 135).

Forecast error decomposed from resolved forecast-vs-experienced pairs:
focalism, dilution by other load, projection bias (current state
contamination), immune neglect (expected reframe added back from
lived domain mean), surrogation. Sign-split heads; negative durability
bias exceeds positive only if lived data says so. Hedonic adaptation
per domain x sign: deviation(t)=asym+(peak-asym)exp(-lambda_eff t),
asymptote fitted not forced to baseline, gain/loss lambda separate,
variety/appreciation/aspiration/recurrence moderator weights learned
from zero. Multiple drifting baselines. Untrained: raw forecast
returned, components None. felt_happiness=False.
"""
import json, math, sqlite3, threading, time

class AffectiveForecastMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS afc_pair(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, domain TEXT, pred_peak REAL, pred_dur REAL, focal REAL,
              other_load REAL, cur_state REAL, exp_state REAL, surrogate REAL,
              is_other INT, state_gap REAL, exp_peak REAL, exp_dur REAL,
              reframe REAL, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS afc_w(domain TEXT, sign INT, head TEXT, name TEXT,
              w REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(domain,sign,head,name));
            CREATE TABLE IF NOT EXISTS afc_adapt(domain TEXT, sign INT,
              log_lambda REAL DEFAULT -1, asym_frac REAL DEFAULT 0, baseline REAL DEFAULT 0,
              base_n INT DEFAULT 0, n_probes INT DEFAULT 0, PRIMARY KEY(domain,sign));
            CREATE TABLE IF NOT EXISTS afc_probe(id INTEGER PRIMARY KEY AUTOINCREMENT,
              domain TEXT, sign INT, peak_dev REAL, t REAL, deviation REAL,
              variety REAL, appreciation REAL, aspiration REAL, recurrence REAL);
            CREATE TABLE IF NOT EXISTS afc_reframe(domain TEXT, sign INT, mean REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(domain,sign));
            CREATE TABLE IF NOT EXISTS afc_mod(k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _sign(self, x): return 1 if x >= 0 else -1
    def _weights(self, c, domain, sign, head):
        return {r["name"]: r["w"] for r in c.execute(
            "SELECT name,w FROM afc_w WHERE domain=? AND sign=? AND head=?",
            (domain, sign, head))}
    def _train(self, c, domain, sign, head, feats, y):
        w = self._weights(c, domain, sign, head)
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        err = y - pred
        for name, x in feats.items():
            if x == 0: continue
            r = c.execute("""SELECT w,n FROM afc_w WHERE domain=? AND sign=? AND head=? AND name=?""",
                          (domain, sign, head, name)).fetchone()
            cur, n = (r["w"], r["n"]) if r else (0.0, 0)
            cur = cur + (4.0 / (10 + n)) * err * x / (1 + x * x)
            c.execute("""INSERT INTO afc_w(domain,sign,head,name,w,n) VALUES(?,?,?,?,?,1)
              ON CONFLICT(domain,sign,head,name) DO UPDATE SET w=excluded.w,n=n+1""",
              (domain, sign, head, name, cur))
        return pred
    def _peak_feats(self, pred, focal, other_load, cur_state, exp_state, surrogate,
                    is_other, state_gap):
        return {"const": 1.0, "pred": pred, "pred_focal": pred * focal,
                "pred_other": pred * other_load, "cur_state": cur_state,
                "state_diff": cur_state - exp_state,
                "surrogate": surrogate if surrogate is not None else 0.0,
                "has_sur": 1.0 if surrogate is not None else 0.0,
                "is_other": float(is_other), "state_gap": state_gap}
    def _dur_feats(self, pred_dur, focal, other_load, reframe, sign, cur_state, exp_state):
        return {"const": 1.0, "log_pred_dur": math.log1p(max(0.0, pred_dur)),
                "focal": focal, "other_load": other_load, "reframe": reframe,
                "reframe_neg": reframe if sign < 0 else 0.0,
                "state_diff": cur_state - exp_state}
    def forecast(self, domain, pred_peak, pred_dur=10.0, focal=0.5, other_load=0.5,
                 cur_state=0.0, exp_state=0.0, surrogate=None, is_other=0, state_gap=0.0):
        with self.lock, self._db() as c:
            sign = self._sign(pred_peak)
            n_pairs = c.execute("""SELECT COUNT(*) n FROM afc_pair WHERE domain=? AND resolved=1""",
                                (domain,)).fetchone()["n"]
            cur = c.execute("""INSERT INTO afc_pair(ts,domain,pred_peak,pred_dur,focal,
              other_load,cur_state,exp_state,surrogate,is_other,state_gap)
              VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (time.time(), domain, pred_peak, pred_dur, focal, other_load, cur_state,
               exp_state, surrogate, is_other, state_gap))
            pair_id = cur.lastrowid
            if n_pairs == 0:
                return {"pair_id": pair_id, "corrected_peak": pred_peak,
                        "corrected_dur": pred_dur, "components": None,
                        "uncertainty": 1.0, "trained": False}
            w = self._weights(c, domain, sign, "peak")
            feats = self._peak_feats(pred_peak, focal, other_load, cur_state, exp_state,
                                     surrogate, is_other, state_gap)
            corrected = sum(w.get(k, 0.0) * v for k, v in feats.items())
            reframe_row = c.execute("SELECT mean FROM afc_reframe WHERE domain=? AND sign=?",
                                    (domain, sign)).fetchone()
            reframe_mean = reframe_row["mean"] if reframe_row else 0.0
            wd = self._weights(c, domain, sign, "dur")
            dfeats = self._dur_feats(pred_dur, focal, other_load, reframe_mean, sign,
                                     cur_state, exp_state)
            corrected_dur = max(0.0, math.expm1(
                sum(wd.get(k, 0.0) * v for k, v in dfeats.items())))
            components = {
                "raw_impact": w.get("const", 0.0) + w.get("pred", 0.0) * pred_peak,
                "focal_term": w.get("pred_focal", 0.0) * pred_peak * focal,
                "dilution_term": w.get("pred_other", 0.0) * pred_peak * other_load,
                "projection_term": w.get("cur_state", 0.0) * cur_state
                + w.get("state_diff", 0.0) * (cur_state - exp_state),
                "surrogate_term": w.get("surrogate", 0.0) * (surrogate or 0.0),
                "immune_reframe_mean": reframe_mean}
            return {"pair_id": pair_id, "corrected_peak": corrected,
                    "corrected_dur": corrected_dur, "components": components,
                    "uncertainty": 1.0 / math.sqrt(1 + n_pairs), "trained": True}
    def resolve(self, pair_id, exp_peak, exp_dur, reframe=0.0):
        with self.lock, self._db() as c:
            p = c.execute("SELECT * FROM afc_pair WHERE id=?", (pair_id,)).fetchone()
            if not p: return {"error": "unknown pair"}
            sign = self._sign(p["pred_peak"])
            feats = self._peak_feats(p["pred_peak"], p["focal"], p["other_load"],
                                     p["cur_state"], p["exp_state"], p["surrogate"],
                                     p["is_other"], p["state_gap"])
            self._train(c, p["domain"], sign, "peak", feats, exp_peak)
            dfeats = self._dur_feats(p["pred_dur"], p["focal"], p["other_load"],
                                     reframe, sign, p["cur_state"], p["exp_state"])
            self._train(c, p["domain"], sign, "dur", dfeats, math.log1p(max(0.0, exp_dur)))
            r = c.execute("SELECT mean,n FROM afc_reframe WHERE domain=? AND sign=?",
                          (p["domain"], sign)).fetchone()
            mean, n = (r["mean"], r["n"]) if r else (0.0, 0)
            mean = mean + (reframe - mean) / (n + 1)
            c.execute("""INSERT INTO afc_reframe(domain,sign,mean,n) VALUES(?,?,?,1)
              ON CONFLICT(domain,sign) DO UPDATE SET mean=excluded.mean,n=n+1""",
              (p["domain"], sign, mean))
            c.execute("""UPDATE afc_pair SET exp_peak=?,exp_dur=?,reframe=?,resolved=1
              WHERE id=?""", (exp_peak, exp_dur, reframe, pair_id))
            return {"resolved": pair_id, "reframe_mean": mean}
    def observe_neutral(self, domain, value):
        with self.lock, self._db() as c:
            for sign in (1, -1):
                self._adapt_row(c, domain, sign)
                r = c.execute("SELECT baseline,base_n FROM afc_adapt WHERE domain=? AND sign=?",
                              (domain, sign)).fetchone()
                base = r["baseline"] + (value - r["baseline"]) / (r["base_n"] + 1)
                c.execute("""UPDATE afc_adapt SET baseline=?,base_n=base_n+1
                  WHERE domain=? AND sign=?""", (base, domain, sign))
            return {"baseline": value}
    def _adapt_row(self, c, domain, sign):
        c.execute("INSERT OR IGNORE INTO afc_adapt(domain,sign) VALUES(?,?)", (domain, sign))
        return dict(c.execute("SELECT * FROM afc_adapt WHERE domain=? AND sign=?",
                              (domain, sign)).fetchone())
    def _mod(self, c, k):
        r = c.execute("SELECT v FROM afc_mod WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0
    def _lambda_eff(self, c, row, variety, appreciation, aspiration, recurrence):
        log_lam = (row["log_lambda"] - self._mod(c, "variety") * variety
                   - self._mod(c, "appreciation") * appreciation
                   + self._mod(c, "aspiration") * aspiration
                   + self._mod(c, "recurrence") * recurrence)
        return math.exp(max(-6, min(2, log_lam)))
    def observe_probe(self, domain, peak_dev, t, deviation, variety=0.0, appreciation=0.0,
                      aspiration=0.0, recurrence=0.0):
        with self.lock, self._db() as c:
            sign = self._sign(peak_dev)
            row = self._adapt_row(c, domain, sign)
            c.execute("""INSERT INTO afc_probe(domain,sign,peak_dev,t,deviation,variety,
              appreciation,aspiration,recurrence) VALUES(?,?,?,?,?,?,?,?,?)""",
              (domain, sign, peak_dev, t, deviation, variety, appreciation, aspiration,
               recurrence))
            # gradient steps on log_lambda, asym_frac, moderators
            log_lambda, asym_frac = row["log_lambda"], row["asym_frac"]
            mods = {k: self._mod(c, k) for k in
                    ("variety", "appreciation", "aspiration", "recurrence")}
            probes = [dict(r) for r in c.execute(
                "SELECT * FROM afc_probe WHERE domain=? AND sign=?", (domain, sign))]
            for _ in range(30):
                g_ll = g_asym = 0.0
                g_mods = {k: 0.0 for k in mods}
                for pr in probes:
                    log_lam_eff = (log_lambda - mods["variety"] * pr["variety"]
                                   - mods["appreciation"] * pr["appreciation"]
                                   + mods["aspiration"] * pr["aspiration"]
                                   + mods["recurrence"] * pr["recurrence"])
                    lam = math.exp(max(-6, min(2, log_lam_eff)))
                    asym = asym_frac * pr["peak_dev"]
                    decay = math.exp(-lam * pr["t"])
                    pred = asym + (pr["peak_dev"] - asym) * decay
                    err = pr["deviation"] - pred
                    d_pred_d_lam = -(pr["peak_dev"] - asym) * decay * pr["t"] * lam
                    g_ll += err * d_pred_d_lam
                    g_asym += err * pr["peak_dev"] * (1 - decay)
                    g_mods["variety"] += err * d_pred_d_lam * (-pr["variety"])
                    g_mods["appreciation"] += err * d_pred_d_lam * (-pr["appreciation"])
                    g_mods["aspiration"] += err * d_pred_d_lam * pr["aspiration"]
                    g_mods["recurrence"] += err * d_pred_d_lam * pr["recurrence"]
                n = max(1, len(probes))
                log_lambda += 0.05 * g_ll / n
                asym_frac = max(-0.5, min(1.0, asym_frac + 0.05 * g_asym / n))
                for k in mods:
                    mods[k] += 0.05 * g_mods[k] / n
            c.execute("""UPDATE afc_adapt SET log_lambda=?,asym_frac=?,n_probes=n_probes+1
              WHERE domain=? AND sign=?""", (log_lambda, asym_frac, domain, sign))
            for k, v in mods.items():
                c.execute("""INSERT INTO afc_mod(k,v,n) VALUES(?,?,1)
                  ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1""", (k, v))
            return {"lambda": math.exp(log_lambda), "asym_frac": asym_frac}
    def predict_at(self, domain, peak_dev, t, variety=0.0, appreciation=0.0,
                   aspiration=0.0, recurrence=0.0):
        with self.lock, self._db() as c:
            sign = self._sign(peak_dev)
            row = self._adapt_row(c, domain, sign)
            lam = self._lambda_eff(c, row, variety, appreciation, aspiration, recurrence)
            asym = row["asym_frac"] * peak_dev
            deviation = asym + (peak_dev - asym) * math.exp(-lam * t)
            return {"predicted": row["baseline"] + deviation, "deviation": deviation,
                    "lambda": lam, "asym_frac": row["asym_frac"],
                    "baseline": row["baseline"]}
    def stats(self):
        with self.lock, self._db() as c:
            return {"pairs": c.execute("SELECT COUNT(*) n FROM afc_pair").fetchone()["n"],
                    "resolved": c.execute(
                        "SELECT COUNT(*) n FROM afc_pair WHERE resolved=1").fetchone()["n"],
                    "probes": c.execute("SELECT COUNT(*) n FROM afc_probe").fetchone()["n"],
                    "moderators": {r["k"]: round(r["v"], 3)
                                   for r in c.execute("SELECT * FROM afc_mod")},
                    "felt_happiness": False}
