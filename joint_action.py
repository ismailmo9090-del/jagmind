"""Joint action and interpersonal coordination (Round 125).

Co-representation interference is a learned cost, not assumed: the
partner's assigned action primes/conflicts only if lived episodes say
so, dissociated from solo incongruence. Relative-phase dynamics:
anti-phase-ness x rate^2 predicts joint success with learned slope --
no preset critical frequency; circular stats learn attractor
positions. Leader/follower is emergent adaptation-gain asymmetry per
dyad/context, flippable, never a trait. Complementary vs imitative
value learned per context. Credit/binding are attribution analogues;
felt_agency=False always. Partner signals are information, never
orders; owner instruction overrides any recommendation verbatim.
"""
import math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _cos(a, b):
    na = math.sqrt(sum(x*x for x in a)); nb = math.sqrt(sum(x*x for x in b))
    if not na or not nb: return 0.0
    return sum(x*y for x, y in zip(a, b)) / (na * nb)

class JointActionMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS ja_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              partner TEXT, ctx TEXT, rel_phase REAL, rate REAL, success REAL,
              effort REAL, latency_cost REAL, breakdown REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS ja_w(partner TEXT, ctx TEXT, head TEXT, feat TEXT,
              w REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(partner,ctx,head,feat));
            CREATE TABLE IF NOT EXISTS ja_phase(partner TEXT, ctx TEXT, n INT DEFAULT 0,
              sum_cos REAL DEFAULT 0, sum_sin REAL DEFAULT 0,
              sum_cos2 REAL DEFAULT 0, sum_sin2 REAL DEFAULT 0, PRIMARY KEY(partner,ctx));
            CREATE TABLE IF NOT EXISTS ja_adapt(partner TEXT, ctx TEXT, n INT DEFAULT 0,
              see REAL DEFAULT 0, se_self REAL DEFAULT 0, se_partner REAL DEFAULT 0,
              PRIMARY KEY(partner,ctx));
            CREATE TABLE IF NOT EXISTS ja_timing(partner TEXT, ctx TEXT, n INT DEFAULT 0,
              mean REAL DEFAULT 0, m2 REAL DEFAULT 0, last REAL, PRIMARY KEY(partner,ctx));
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _head(self, c, partner, ctx, head, feats, target=None, lo=-2.0, hi=2.0):
        pred = 0.0; weights = {}
        for f, x in feats.items():
            r = c.execute("SELECT w FROM ja_w WHERE partner=? AND ctx=? AND head=? AND feat=?",
                          (partner, ctx, head, f)).fetchone()
            weights[f] = r["w"] if r else 0.0
            pred += weights[f] * x
        if target is not None:
            err = target - pred
            norm = sum(x*x for x in feats.values())
            for f, x in feats.items():
                if x == 0: continue
                w = _clip(weights[f] + 0.25 * err * x / (1 + 0.1 * norm), -4, 4)
                c.execute("""INSERT INTO ja_w(partner,ctx,head,feat,w,n) VALUES(?,?,?,?,?,1)
                  ON CONFLICT(partner,ctx,head,feat) DO UPDATE SET w=excluded.w,n=n+1""",
                  (partner, ctx, head, f, w))
        return _clip(pred, lo, hi)
    def _feats(self, rel_phase, rate, my_vec, partner_vec, target_vec, incong, present):
        sim = _cos(my_vec, partner_vec)
        denom = (math.sqrt(sum(x*x for x in my_vec)) + math.sqrt(sum(x*x for x in partner_vec))
                 + math.sqrt(sum(x*x for x in target_vec)))
        comp = 1 - math.sqrt(sum((m + p - t) ** 2 for m, p, t in zip(my_vec, partner_vec, target_vec))) / denom if denom else 0.0
        return {
            "interfere": {"incong_present": incong * present, "incong_solo": incong * (1 - present),
                          "sim_present": sim * present, "present": present},
            "phase_success": {"bias": 1.0, "anti_rate2": ((1 - math.cos(rel_phase)) / 2) * rate * rate},
            "coord_mode": {"bias": 1.0, "sim": sim, "comp": comp},
        }
    def observe(self, partner, ctx, phase_self=0.0, phase_partner=0.0, rate=1.0,
                my_vec=(1, 0), partner_vec=(0, 1), target_vec=(1, 1), incong=0.0,
                present=1.0, success=1.0, effort=0.5, latency_cost=0.0,
                my_contrib=0.5, partner_contrib=0.5, initiator=0.0,
                partner_predictability=0.5, breakdown=0.0, ts=None):
        rel = phase_partner - phase_self
        with self.lock, self._db() as c:
            feats = self._feats(rel, rate, list(my_vec), list(partner_vec), list(target_vec), incong, present)
            pred = {
                "interference": self._head(c, partner, ctx, "interfere", feats["interfere"], latency_cost),
                "phase_success": self._head(c, partner, ctx, "phase_success", feats["phase_success"], success, 0, 1),
                "coord_success": self._head(c, partner, ctx, "coord_mode", feats["coord_mode"], success, 0, 1),
            }
            c.execute("""INSERT INTO ja_ep(partner,ctx,rel_phase,rate,success,effort,latency_cost,breakdown,ts)
              VALUES(?,?,?,?,?,?,?,?,?)""",
              (partner, ctx, rel, rate, success, effort, latency_cost, breakdown,
               time.time() if ts is None else ts))
            c.execute("""INSERT INTO ja_phase(partner,ctx,n,sum_cos,sum_sin,sum_cos2,sum_sin2)
              VALUES(?,?,1,?,?,?,?) ON CONFLICT(partner,ctx) DO UPDATE SET n=n+1,
              sum_cos=sum_cos+?,sum_sin=sum_sin+?,sum_cos2=sum_cos2+?,sum_sin2=sum_sin2+?""",
              (partner, ctx, math.cos(rel), math.sin(rel), math.cos(2*rel), math.sin(2*rel),
               math.cos(rel), math.sin(rel), math.cos(2*rel), math.sin(2*rel)))
            return {**pred, "felt_agency": False}
    def observe_step(self, partner, ctx, timing_error, my_shift, partner_shift, partner_interval=None):
        with self.lock, self._db() as c:
            c.execute("""INSERT INTO ja_adapt(partner,ctx,n,see,se_self,se_partner) VALUES(?,?,1,?,?,?)
              ON CONFLICT(partner,ctx) DO UPDATE SET n=n+1,see=see+?,se_self=se_self+?,se_partner=se_partner+?""",
              (partner, ctx, timing_error**2, timing_error*my_shift, timing_error*partner_shift,
               timing_error**2, timing_error*my_shift, timing_error*partner_shift))
            if partner_interval is not None:
                r = c.execute("SELECT * FROM ja_timing WHERE partner=? AND ctx=?", (partner, ctx)).fetchone()
                if r:
                    n = r["n"] + 1; delta = partner_interval - r["mean"]
                    mean = r["mean"] + delta / n; m2 = r["m2"] + delta * (partner_interval - mean)
                    c.execute("UPDATE ja_timing SET n=?,mean=?,m2=?,last=? WHERE partner=? AND ctx=?",
                              (n, mean, m2, partner_interval, partner, ctx))
                else:
                    c.execute("INSERT INTO ja_timing(partner,ctx,n,mean,m2,last) VALUES(?,?,1,?,0,?)",
                              (partner, ctx, partner_interval, partner_interval))
            return self._adaptation(c, partner, ctx)
    def observe_outcome(self, partner, ctx, credit_self=None, actual_interval=None,
                        perceived_interval=None, slowing=None, correction=None,
                        breakdown_mag=0.0, my_contrib=0.5, partner_contrib=0.5,
                        initiator=0.0, present=1.0, partner_predictability=0.5):
        with self.lock, self._db() as c:
            out = {"felt_agency": False}
            if credit_self is not None:
                feats = {"bias": 1.0, "my_contrib": my_contrib, "partner_contrib": partner_contrib,
                         "initiator": initiator, "partner_predictability": partner_predictability}
                out["credit_pred"] = self._head(c, partner, ctx, "credit", feats, credit_self, 0, 1)
            if actual_interval is not None and perceived_interval is not None:
                feats = {"bias": 1.0, "initiator": initiator, "present": present, "my_contrib": my_contrib}
                out["binding_pred"] = self._head(c, partner, ctx, "binding", feats,
                                                 actual_interval - perceived_interval)
            adapt = self._adaptation(c, partner, ctx)
            feats = {"breakdown": breakdown_mag, "breakdown_g": breakdown_mag * adapt["g_self"]}
            if slowing is not None:
                out["slowing_pred"] = self._head(c, partner, ctx, "repair_slow", feats, slowing, 0, 2)
            if correction is not None:
                out["correction_pred"] = self._head(c, partner, ctx, "repair_correct", feats, correction, 0, 2)
            return out
    def predict(self, partner, ctx, rate=1.0, rel_phase=0.0, my_vec=(1, 0), partner_vec=(0, 1),
                target_vec=(1, 1), incong=0.0, present=1.0, my_contrib=0.5,
                partner_contrib=0.5, initiator=0.0, partner_predictability=0.5):
        with self.lock, self._db() as c:
            feats = self._feats(rel_phase, rate, list(my_vec), list(partner_vec), list(target_vec), incong, present)
            credit_feats = {"bias": 1.0, "my_contrib": my_contrib, "partner_contrib": partner_contrib,
                            "initiator": initiator, "partner_predictability": partner_predictability}
            binding_feats = {"bias": 1.0, "initiator": initiator, "present": present, "my_contrib": my_contrib}
            n = c.execute("SELECT COUNT(*) n FROM ja_ep WHERE partner=? AND ctx=?", (partner, ctx)).fetchone()["n"]
            return {"interference": self._head(c, partner, ctx, "interfere", feats["interfere"]),
                    "phase_success": self._head(c, partner, ctx, "phase_success", feats["phase_success"], None, 0, 1),
                    "coord_success": self._head(c, partner, ctx, "coord_mode", feats["coord_mode"], None, 0, 1),
                    "credit_self": self._head(c, partner, ctx, "credit", credit_feats, None, 0, 1),
                    "binding_analogue": self._head(c, partner, ctx, "binding", binding_feats),
                    "n": n, "felt_agency": False}
    def phase_state(self, partner, ctx):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM ja_phase WHERE partner=? AND ctx=?", (partner, ctx)).fetchone()
            if not r or r["n"] == 0:
                return {"n": 0, "mean_dir": None, "R1": 0.0, "R2": 0.0}
            n = r["n"]
            return {"n": n, "mean_dir": math.atan2(r["sum_sin"] / n, r["sum_cos"] / n),
                    "R1": math.hypot(r["sum_cos"] / n, r["sum_sin"] / n),
                    "R2": math.hypot(r["sum_cos2"] / n, r["sum_sin2"] / n)}
    def _adaptation(self, c, partner, ctx):
        r = c.execute("SELECT * FROM ja_adapt WHERE partner=? AND ctx=?", (partner, ctx)).fetchone()
        if not r or r["see"] == 0:
            return {"n": 0, "g_self": 0.0, "g_partner": 0.0, "asymmetry": 0.0}
        g_self = _clip(-r["se_self"] / r["see"], -1, 2)
        g_partner = _clip(-r["se_partner"] / r["see"], -1, 2)
        return {"n": r["n"], "g_self": g_self, "g_partner": g_partner,
                "asymmetry": g_partner - g_self}
    def adaptation(self, partner, ctx):
        with self.lock, self._db() as c: return self._adaptation(c, partner, ctx)
    def predict_partner_timing(self, partner, ctx):
        with self.lock, self._db() as c:
            r = c.execute("SELECT * FROM ja_timing WHERE partner=? AND ctx=?", (partner, ctx)).fetchone()
            if not r or r["n"] == 0:
                return {"predicted_interval": None, "uncertainty": None, "n": 0}
            var = r["m2"] / r["n"] if r["n"] else 0.0
            return {"predicted_interval": r["mean"], "uncertainty": math.sqrt(max(0.0, var)), "n": r["n"]}
    def predict_repair(self, partner, ctx, breakdown_mag):
        with self.lock, self._db() as c:
            adapt = self._adaptation(c, partner, ctx)
            feats = {"breakdown": breakdown_mag, "breakdown_g": breakdown_mag * adapt["g_self"]}
            return {"slowing": self._head(c, partner, ctx, "repair_slow", feats, None, 0, 2),
                    "correction": self._head(c, partner, ctx, "repair_correct", feats, None, 0, 2),
                    "felt_agency": False}
    def recommend(self, partner, ctx, timing_error, owner_instruction=None):
        if owner_instruction is not None:
            return owner_instruction
        adapt = self.adaptation(partner, ctx)
        return -adapt["g_self"] * timing_error
    def stats(self):
        with self.lock, self._db() as c:
            return {"episodes": c.execute("SELECT COUNT(*) n FROM ja_ep").fetchone()["n"],
                    "dyads": c.execute("SELECT COUNT(DISTINCT partner) n FROM ja_ep").fetchone()["n"],
                    "contexts": c.execute("SELECT COUNT(DISTINCT ctx) n FROM ja_ep").fetchone()["n"],
                    "felt_agency": False}
