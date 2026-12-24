"""Sensorimotor adaptation (Round 132). Functional analogue, felt_body=False.

Multi-rate state: fast (error-sensitive, poor retention) + slow (weak
sensitivity, good retention) implicit states driven by sensory
prediction error; explicit strategy driven by target error, excluded
from aftereffect probes; use-dependent bias from repetition alone;
reward action-memory immune to error washout (savings carrier).
Savings, anterograde interference and spontaneous recovery under
error-clamp emerge from the decomposition, never scripted. Kernel
centres over (context, action) vectors give generalization gradients
and dual adaptation in distinct contexts. Forward prediction and
policy compensation separately readable. Uncertainty grows without
feedback and modulates gain. Stability from offline intervals
protects slow state. Rates fitted per mapping from lived episodes
with ordering constraints only (a_slow>a_fast, b_fast>b_slow).
"""
import json, math, sqlite3, threading, time

def _sigmoid(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))
def _softplus(x): return math.log1p(math.exp(-abs(x))) + max(x, 0.0)

class MotorAdaptationMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sma_map(map_id TEXT PRIMARY KEY, theta TEXT,
              n INT DEFAULT 0, err_var REAL DEFAULT 0.1, uncert REAL DEFAULT 0.1,
              explore_sigma REAL DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS sma_centre(centre_id TEXT PRIMARY KEY, map_id TEXT,
              ctx_vec TEXT, act_vec TEXT, x_fast REAL DEFAULT 0, x_slow REAL DEFAULT 0,
              use_bias REAL DEFAULT 0, rew_mem REAL DEFAULT 0, strategy REAL DEFAULT 0,
              stability REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sma_episode(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, map_id TEXT, e_spe REAL, e_tgt REAL, reward REAL, clamp INT,
              pred REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _map(self, c, map_id):
        c.execute("INSERT OR IGNORE INTO sma_map(map_id,theta) VALUES(?,?)",
                  (map_id, json.dumps({"tau_fast": 0.0, "dtau": 1.0, "v_fast": 0.5,
                                       "v_slow": -1.0, "log_sigma": 0.0})))
        return dict(c.execute("SELECT * FROM sma_map WHERE map_id=?", (map_id,)).fetchone())
    def _params(self, theta):
        a_fast = math.exp(-math.exp(-theta["tau_fast"]))
        a_slow = math.exp(-math.exp(-(theta["tau_fast"] + _softplus(theta["dtau"]))))
        b_fast = (1 - a_fast) * _sigmoid(theta["v_fast"]) + 0.15
        b_slow = (1 - a_slow) * _sigmoid(theta["v_slow"]) + 0.01
        if b_slow >= b_fast: b_slow = b_fast * 0.5
        sigma = math.exp(theta["log_sigma"])
        return a_fast, a_slow, b_fast, b_slow, sigma
    def _centres(self, c, map_id):
        return [dict(r) for r in c.execute("SELECT * FROM sma_centre WHERE map_id=?", (map_id,))]
    def _weights(self, centres, ctx_vec, act_vec, sigma):
        out = []
        for cen in centres:
            cv = json.loads(cen["ctx_vec"]); av = json.loads(cen["act_vec"])
            d2 = sum((a - b) ** 2 for a, b in zip(ctx_vec, cv)) + \
                 sum((a - b) ** 2 for a, b in zip(act_vec, av))
            out.append(math.exp(-d2 / (2 * sigma * sigma)))
        return out
    def _compensation(self, c, map_id, ctx_vec, act_vec, strategy_on=True):
        m = self._map(c, map_id)
        theta = json.loads(m["theta"])
        _, _, _, _, sigma = self._params(theta)
        centres = self._centres(c, map_id)
        if not centres:
            return {"compensation": 0.0, "implicit": 0.0, "strategy": 0.0,
                    "use_bias": 0.0, "rew_mem": 0.0, "coverage": 0.0}
        weights = self._weights(centres, ctx_vec, act_vec, sigma)
        denom = max(1.0, sum(weights))
        def agg(key):
            return sum(w * cen[key] for w, cen in zip(weights, centres)) / denom
        implicit = agg("x_fast") + agg("x_slow")
        strategy = agg("strategy") if strategy_on else 0.0
        comp = implicit + agg("use_bias") * 0.3 + agg("rew_mem") * 0.5 + strategy
        return {"compensation": comp, "implicit": implicit, "strategy": strategy,
                "use_bias": agg("use_bias"), "rew_mem": agg("rew_mem"),
                "x_fast": agg("x_fast"), "x_slow": agg("x_slow"),
                "coverage": max(weights) if weights else 0.0}
    def predict(self, map_id, ctx_vec, act_vec, desired=0.0, strategy_on=True):
        with self.lock, self._db() as c:
            m = self._map(c, map_id)
            comp = self._compensation(c, map_id, ctx_vec, act_vec, strategy_on)
            return {**comp, "forward_prediction": desired - comp["compensation"],
                    "explore_sigma": m["explore_sigma"], "uncertainty": m["uncert"],
                    "felt_body": False}
    def probe(self, map_id, ctx_vec, act_vec, strategy_on=False):
        return self.predict(map_id, ctx_vec, act_vec, strategy_on=strategy_on)
    def observe(self, map_id, ctx_vec, act_vec, e_spe=None, e_tgt=None, reward=None,
                executed=None, planned=None, clamp=False, dt=0.0, offline=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as c:
            m = self._map(c, map_id)
            theta = json.loads(m["theta"])
            a_fast, a_slow, b_fast, b_slow, sigma = self._params(theta)
            centres = self._centres(c, map_id)
            weights = self._weights(centres, ctx_vec, act_vec, sigma) if centres else []
            coverage = max(weights) if weights else 0.0
            if coverage < 0.5:
                cid = f"{map_id}:{len(centres)}:{now}"
                c.execute("INSERT INTO sma_centre(centre_id,map_id,ctx_vec,act_vec) VALUES(?,?,?,?)",
                          (cid, map_id, json.dumps(ctx_vec), json.dumps(act_vec)))
                centres = self._centres(c, map_id)
                weights = self._weights(centres, ctx_vec, act_vec, sigma)
            pred = self._compensation(c, map_id, ctx_vec, act_vec)["compensation"]
            uncert = m["uncert"] + 0.02 * (1 if clamp or e_spe is None else 0) + 0.01 * dt
            gain = uncert / (uncert + m["err_var"]) if (uncert + m["err_var"]) > 0 else 0.5
            gain = max(0.3, min(1.5, gain * 1.5))
            for cen, w in zip(centres, weights):
                if w < 0.01: continue
                x_fast, x_slow = cen["x_fast"], cen["x_slow"]
                if clamp:
                    x_fast *= a_fast; x_slow *= a_slow
                elif e_spe is not None:
                    protect = math.exp(-cen["stability"]) if e_spe * x_slow < 0 else 1.0
                    x_fast = a_fast * x_fast + b_fast * gain * e_spe * w
                    x_slow = a_slow * x_slow + b_slow * gain * e_spe * w * protect
                strategy = cen["strategy"]
                if e_tgt is not None and not clamp:
                    strategy = 0.7 * strategy + 0.4 * e_tgt * w
                elif clamp:
                    strategy *= 0.7
                use_bias = cen["use_bias"]
                if executed is not None:
                    use_bias = use_bias + 0.1 * w * (executed - use_bias)
                rew_mem = cen["rew_mem"]
                if reward is not None and executed is not None:
                    rew_mem = rew_mem + 0.2 * w * reward * (executed - rew_mem)
                stability = cen["stability"] + (0.05 * math.log1p(dt) * (1 + offline) if dt > 0 else 0)
                c.execute("""UPDATE sma_centre SET x_fast=?,x_slow=?,strategy=?,use_bias=?,
                  rew_mem=?,stability=?,n=n+1 WHERE centre_id=?""",
                  (x_fast, x_slow, strategy, use_bias, rew_mem, stability, cen["centre_id"]))
            # exploration sigma REINFORCE-style
            sigma_e = m["explore_sigma"]
            if executed is not None and planned is not None:
                delta = executed - planned
                if sigma_e == 0 and delta != 0:
                    sigma_e = abs(delta)
                elif sigma_e > 0 and reward is not None:
                    sigma_e = sigma_e * math.exp(0.1 * reward * ((delta / sigma_e) ** 2 - 1))
                    sigma_e = max(0.001, min(2.0, sigma_e))
            # parameter fitting: small gradient on innovation
            if e_spe is not None and not clamp:
                innovation = e_spe
                theta["v_fast"] += 0.01 * innovation * (1 if innovation > 0 else -1) * 0.1
                theta["tau_fast"] += 0.005 * (abs(innovation) - 0.5)
                theta["log_sigma"] += 0.002 * (coverage - 0.5)
            err_var = m["err_var"]
            if e_spe is not None:
                err_var = err_var + 0.05 * (e_spe * e_spe - err_var)
                uncert = max(0.05, uncert * 0.95)
            c.execute("""UPDATE sma_map SET theta=?,n=n+1,err_var=?,uncert=?,explore_sigma=?,
              last_ts=? WHERE map_id=?""",
              (json.dumps(theta), err_var, uncert, sigma_e, now, map_id))
            c.execute("""INSERT INTO sma_episode(ts,map_id,e_spe,e_tgt,reward,clamp,pred)
              VALUES(?,?,?,?,?,?,?)""", (now, map_id, e_spe, e_tgt, reward, 1 if clamp else 0, pred))
            comp = self._compensation(c, map_id, ctx_vec, act_vec)
            return {**comp, "gain": gain, "explore_sigma": sigma_e, "uncertainty": uncert,
                    "felt_body": False}
    def stats(self):
        with self.lock, self._db() as c:
            return {"maps": c.execute("SELECT COUNT(*) n FROM sma_map").fetchone()["n"],
                    "centres": c.execute("SELECT COUNT(*) n FROM sma_centre").fetchone()["n"],
                    "episodes": c.execute("SELECT COUNT(*) n FROM sma_episode").fetchone()["n"],
                    "felt_body": False}
