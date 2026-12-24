"""Fleet mind: learned reliability, calibration, routing, consensus
discount, trajectory scoring, escalation value for controlled agents.
Hard gates (owner provenance/scope/irreversible/tool-hash) sit above
every learned score; agent/internet content is data, never orders.

Multi-agent work is a purchase, not a default (large token multiples);
spawning/routing must be justified by owner-priced value vs cost.
pass@k (capability ceiling) and pass^k (production reliability) are
different quantities, estimated unbiasedly from repeated trials.
Stated confidence is not a probability: recalibration is fitted from
(confidence, verified outcome) pairs on own tasks. Consensus is not
independent evidence: learned pairwise error correlation discounts
clone majorities via effective voter count. Tool descriptions are
untrusted input: description hashes are pinned and a change (rug pull)
blocks until the owner re-approves. Claimed vs verified completion are
separate; false-claim rate is measured per agent x kind. All weights
zero-start / uniform Beta(1,1); every price (value, cost weight,
stakes, verify cost) is supplied by the caller/owner per decision,
never a preset band. Complements agent_control.authorize and
group_mind ballots; does not replace them.
"""
import math, sqlite3, threading, time
from math import comb, exp, log, sqrt

def _sig(x):
    return 1.0 / (1.0 + exp(-max(-30.0, min(30.0, x))))

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class FleetMind:
    def __init__(self, db_path, traj_dim=8):
        self.db_path, self.traj_dim = db_path, traj_dim
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS fleet_ak(
              agent TEXT, kind TEXT, alpha REAL DEFAULT 1, beta REAL DEFAULT 1,
              n INT DEFAULT 0, cost REAL DEFAULT 0, lat REAL DEFAULT 0,
              qual REAL DEFAULT 0, qn INT DEFAULT 0,
              cn INT DEFAULT 0, sc REAL DEFAULT 0, sy REAL DEFAULT 0,
              scc REAL DEFAULT 0, scy REAL DEFAULT 0, brier REAL DEFAULT 0,
              gap_n INT DEFAULT 0, gap INT DEFAULT 0,
              PRIMARY KEY(agent, kind));
            CREATE TABLE IF NOT EXISTS fleet_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT, kind TEXT,
              verified INT, cost REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS fleet_trials(
              agent TEXT, kind TEXT, fp TEXT, n INT DEFAULT 0,
              c INT DEFAULT 0, PRIMARY KEY(agent, kind, fp));
            CREATE TABLE IF NOT EXISTS fleet_pairs(
              a TEXT, b TEXT, kind TEXT, ok_ok INT DEFAULT 0,
              ok_bad INT DEFAULT 0, bad_ok INT DEFAULT 0,
              bad_bad INT DEFAULT 0, PRIMARY KEY(a, b, kind));
            CREATE TABLE IF NOT EXISTS fleet_w(
              idx INT PRIMARY KEY, w REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS fleet_tools(
              agent TEXT, tool TEXT, desc_hash TEXT, approved_hash TEXT,
              calls INT DEFAULT 0, valid INT DEFAULT 0,
              grounded INT DEFAULT 0, errors INT DEFAULT 0,
              success INT DEFAULT 0, PRIMARY KEY(agent, tool));
            CREATE TABLE IF NOT EXISTS fleet_esc(
              kind TEXT, target TEXT, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 1, cost REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(kind, target));
            CREATE TABLE IF NOT EXISTS fleet_ctx(
              agent TEXT PRIMARY KEY, n INT DEFAULT 0, sx REAL DEFAULT 0,
              sy REAL DEFAULT 0, sxx REAL DEFAULT 0, sxy REAL DEFAULT 0,
              calpha REAL DEFAULT 1, cbeta REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS fleet_meta(k TEXT PRIMARY KEY, v REAL);
            """)
            for i in range(traj_dim):
                db.execute("INSERT OR IGNORE INTO fleet_w VALUES(?,0,0)", (i,))
            db.execute("INSERT OR IGNORE INTO fleet_meta VALUES('total',0)")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def record_episode(self, agent, kind, verified, claimed=0, conf=None,
                       cost=0.0, latency=0.0, quality=None, fingerprint=None):
        v, cn = int(bool(verified)), 1 if conf is not None else 0
        c = float(conf) if cn else 0.0
        with self.lock, self._db() as db:
            db.execute("INSERT INTO fleet_ak(agent,kind) VALUES(?,?) "
                       "ON CONFLICT(agent,kind) DO NOTHING", (agent, kind))
            db.execute("""UPDATE fleet_ak SET alpha=alpha+?, beta=beta+?,
              n=n+1, cost=cost+?, lat=lat+?, qual=qual+?, qn=qn+?,
              cn=cn+?, sc=sc+?, sy=sy+?, scc=scc+?, scy=scy+?,
              brier=brier+?, gap_n=gap_n+?, gap=gap+?
              WHERE agent=? AND kind=?""",
              (v, 1-v, cost, latency, quality or 0,
               int(quality is not None), cn, c, v*cn, c*c, c*v,
               cn*(c-v)**2, int(bool(claimed)),
               int(bool(claimed) and not v), agent, kind))
            db.execute("INSERT INTO fleet_episodes(agent,kind,verified,cost,ts)"
                       " VALUES(?,?,?,?,?)",
                       (agent, kind, v, cost, time.time()))
            if fingerprint is not None:
                db.execute("INSERT INTO fleet_trials VALUES(?,?,?,1,?) "
                           "ON CONFLICT(agent,kind,fp) DO UPDATE SET "
                           "n=n+1, c=c+?",
                           (agent, kind, str(fingerprint), v, v))
            db.execute("UPDATE fleet_meta SET v=v+1 WHERE k='total'")
        return self.reliability(agent, kind)

    def _row(self, db, agent, kind):
        r = db.execute("SELECT * FROM fleet_ak WHERE agent=? AND kind=?",
                       (agent, kind)).fetchone()
        return dict(r) if r else {"alpha": 1, "beta": 1, "n": 0, "cost": 0,
            "lat": 0, "qual": 0, "qn": 0, "cn": 0, "sc": 0, "sy": 0,
            "scc": 0, "scy": 0, "brier": 0, "gap_n": 0, "gap": 0}

    def _calib(self, r):
        if r["cn"] < 2:
            return 0.0, 1.0
        mc, my = r["sc"]/r["cn"], r["sy"]/r["cn"]
        var = r["scc"]/r["cn"] - mc*mc
        if var <= 1e-9:
            return my, 0.0
        b = _clip((r["scy"]/r["cn"] - mc*my) / var, 0.0, 2.0)
        return my - b*mc, b

    def reliability(self, agent, kind):
        with self._db() as db:
            r = self._row(db, agent, kind)
        a, b = self._calib(r)
        n = max(1, r["n"])
        return {"agent": agent, "kind": kind, "n": r["n"],
                "p_success": round(r["alpha"]/(r["alpha"]+r["beta"]), 4),
                "mean_cost": round(r["cost"]/n, 4),
                "mean_latency": round(r["lat"]/n, 4),
                "mean_quality": (round(r["qual"]/r["qn"], 4)
                                 if r["qn"] else None),
                "brier": round(r["brier"]/r["cn"], 4) if r["cn"] else None,
                "conf_bias": (round((r["sc"]-r["sy"])/r["cn"], 4)
                              if r["cn"] else None),
                "false_claim_rate": (round(r["gap"]/r["gap_n"], 4)
                                     if r["gap_n"] else None),
                "calib_a": round(a, 4), "calib_b": round(b, 4)}

    def calibrated(self, agent, kind, conf):
        with self._db() as db:
            a, b = self._calib(self._row(db, agent, kind))
        return _clip(a + b*float(conf))

    def pass_k(self, agent, kind, fingerprint, k):
        with self._db() as db:
            r = db.execute("SELECT n,c FROM fleet_trials WHERE agent=? AND "
                           "kind=? AND fp=?",
                           (agent, kind, str(fingerprint))).fetchone()
        if not r or r[0] < k:
            return {"n": r[0] if r else 0, "pass_at": None, "pass_pow": None}
        n, c = r
        return {"n": n, "c": c,
                "pass_at": 1 - comb(n-c, k)/comb(n, k) if n-c >= k else 1.0,
                "pass_pow": comb(c, k)/comb(n, k) if c >= k else 0.0}

    def drift(self, agent, kind):
        with self._db() as db:
            ys = [r[0] for r in db.execute(
                "SELECT verified FROM fleet_episodes WHERE agent=? AND kind=?"
                " ORDER BY id", (agent, kind))]
        m = int(sqrt(len(ys)))
        if m < 2 or len(ys) < 2*m:
            return None
        return sum(ys[-m:])/m - sum(ys[-2*m:-m])/m

    def route(self, kind, candidates, value, cost_w=0.0, lat_w=0.0,
              explore_w=0.0):
        with self._db() as db:
            total = db.execute("SELECT v FROM fleet_meta WHERE k='total'"
                               ).fetchone()[0]
        scored = []
        for ag in candidates:
            r = self.reliability(ag, kind)
            bonus = explore_w * sqrt(log(1+total) / (1+r["n"]))
            u = (value*r["p_success"] - cost_w*r["mean_cost"]
                 - lat_w*r["mean_latency"] + bonus)
            scored.append({"agent": ag, "utility": round(u, 4), **r})
        scored.sort(key=lambda s: (-s["utility"], str(s["agent"])))
        top = scored[0] if scored else None
        return {"chosen": top["agent"] if top else None,
                "worth_it": bool(top and top["utility"] > 0),
                "ranked": scored}

    def should_escalate(self, kind, current_p, next_agent, value, cost_w=1.0):
        r = self.reliability(next_agent, kind)
        gain = (r["p_success"] - current_p)*value - cost_w*r["mean_cost"]
        return {"escalate": gain > 0, "expected_gain": round(gain, 4),
                "next": r}

    def record_ensemble(self, kind, ballots, correct_choice):
        res = {}
        for ag, ch, cf in ballots:
            res[ag] = int(ch == correct_choice)
            self.record_episode(ag, kind, res[ag], claimed=1, conf=cf)
        with self.lock, self._db() as db:
            bs = sorted(ballots, key=lambda x: str(x[0]))
            for i in range(len(bs)):
                for j in range(i+1, len(bs)):
                    a, b = bs[i][0], bs[j][0]
                    col = {(1, 1): "ok_ok", (1, 0): "ok_bad",
                           (0, 1): "bad_ok", (0, 0): "bad_bad"}[(res[a], res[b])]
                    db.execute(f"INSERT INTO fleet_pairs(a,b,kind,{col}) "
                               f"VALUES(?,?,?,1) ON CONFLICT(a,b,kind) "
                               f"DO UPDATE SET {col}={col}+1", (a, b, kind))
        return res

    def _rho(self, db, a, b, kind):
        if str(a) > str(b):
            a, b = b, a
        r = db.execute("SELECT * FROM fleet_pairs WHERE a=? AND b=? AND kind=?",
                       (a, b, kind)).fetchone()
        if not r:
            return 0.0
        w, x, y, z = r["ok_ok"], r["ok_bad"], r["bad_ok"], r["bad_bad"]
        den = sqrt(max(1, (w+x)*(y+z)*(w+y)*(x+z)))
        return _clip((w*z - x*y)/den, -1.0, 1.0) if (x+y) else 1.0

    def consensus(self, kind, ballots, stakes=0.0, verify_cost=None):
        scores, agents = {}, [b[0] for b in ballots]
        for ag, ch, cf in ballots:
            p = _clip(self.calibrated(ag, kind, cf), 0.01, 0.99)
            scores[ch] = scores.get(ch, 0.0) + log(p/(1-p))
        with self._db() as db:
            rhos = [self._rho(db, agents[i], agents[j], kind)
                    for i in range(len(agents))
                    for j in range(i+1, len(agents))]
        rho = sum(rhos)/len(rhos) if rhos else 0.0
        n = len(agents)
        n_eff = n / (1 + (n-1)*max(0.0, rho)) if n else 0.0
        ranked = sorted(scores.values(), reverse=True)
        margin = ranked[0] - (ranked[1] if len(ranked) > 1 else 0.0)
        conf = _sig(margin * (n_eff/n if n else 0.0))
        disagreement = 1 - conf
        return {"winner": max(scores, key=scores.get) if scores else None,
                "confidence": round(conf, 4), "rho_bar": round(rho, 4),
                "n_eff": round(n_eff, 4),
                "verify": bool(verify_cost is not None
                               and disagreement*stakes > verify_cost)}

    def trajectory_score(self, features):
        with self._db() as db:
            w = [r[0] for r in db.execute(
                "SELECT w FROM fleet_w ORDER BY idx")]
        return _sig(sum(wi*float(x) for wi, x in zip(w, features)))

    def record_trajectory(self, features, verified, lr):
        pred, y = self.trajectory_score(features), int(bool(verified))
        with self.lock, self._db() as db:
            for i, x in enumerate(features):
                db.execute("UPDATE fleet_w SET w=w+?, n=n+1 WHERE idx=?",
                           (lr*(y-pred)*float(x), i))
        return {"score_before": round(pred, 4),
                "score_after": round(self.trajectory_score(features), 4)}

    def register_tool(self, agent, tool, desc_hash):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO fleet_tools(agent,tool,desc_hash) "
                       "VALUES(?,?,?) ON CONFLICT(agent,tool) "
                       "DO UPDATE SET desc_hash=excluded.desc_hash",
                       (agent, tool, str(desc_hash)))
            r = db.execute("SELECT desc_hash,approved_hash FROM fleet_tools "
                           "WHERE agent=? AND tool=?", (agent, tool)).fetchone()
        return {"hash_ok": r[0] == r[1],
                "needs_owner_approval": r[0] != r[1]}

    def approve_tool(self, agent, tool, owner):
        if not owner:
            return {"approved": False, "reason": "owner only"}
        with self.lock, self._db() as db:
            db.execute("UPDATE fleet_tools SET approved_hash=desc_hash "
                       "WHERE agent=? AND tool=?", (agent, tool))
        return {"approved": True}

    def record_tool_call(self, agent, tool, valid, grounded, error, success):
        with self.lock, self._db() as db:
            db.execute("UPDATE fleet_tools SET calls=calls+1, valid=valid+?, "
                       "grounded=grounded+?, errors=errors+?, "
                       "success=success+? WHERE agent=? AND tool=?",
                       (int(valid), int(grounded), int(error), int(success),
                        agent, tool))

    def tool_reliability(self, agent, tool):
        with self._db() as db:
            r = db.execute("SELECT * FROM fleet_tools WHERE agent=? AND tool=?",
                           (agent, tool)).fetchone()
        if not r or not r["calls"]:
            return {"calls": 0,
                    "hash_ok": bool(r and r["desc_hash"] == r["approved_hash"])}
        n = r["calls"]
        return {"calls": n, "valid_rate": round(r["valid"]/n, 4),
                "grounded_rate": round(r["grounded"]/n, 4),
                "error_rate": round(r["errors"]/n, 4),
                "success_rate": round(r["success"]/n, 4),
                "hash_ok": r["desc_hash"] == r["approved_hash"]}

    def record_context(self, agent, load, verified, compacted=False,
                       rescued=None):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO fleet_ctx(agent) VALUES(?)",
                       (agent,))
            db.execute("UPDATE fleet_ctx SET n=n+1, sx=sx+?, sy=sy+?, "
                       "sxx=sxx+?, sxy=sxy+? WHERE agent=?",
                       (load, int(verified), load*load,
                        load*int(verified), agent))
            if compacted and rescued is not None:
                db.execute("UPDATE fleet_ctx SET calpha=calpha+?, "
                           "cbeta=cbeta+? WHERE agent=?",
                           (int(rescued), 1-int(rescued), agent))

    def context_advice(self, agent, load, value, compact_cost):
        with self._db() as db:
            r = db.execute("SELECT * FROM fleet_ctx WHERE agent=?",
                           (agent,)).fetchone()
        if not r or r["n"] < 2:
            return {"compact": False, "slope": None}
        mx, my = r["sx"]/r["n"], r["sy"]/r["n"]
        var = r["sxx"]/r["n"] - mx*mx
        slope = (r["sxy"]/r["n"] - mx*my)/var if var > 1e-9 else 0.0
        rescue_p = r["calpha"]/(r["calpha"]+r["cbeta"])
        benefit = max(0.0, -slope*load)*value*rescue_p - compact_cost
        return {"compact": benefit > 0, "slope": round(slope, 4),
                "rescue_p": round(rescue_p, 4),
                "expected_benefit": round(benefit, 4)}

    def record_escalation(self, kind, target, rescued, cost=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO fleet_esc(kind,target) VALUES(?,?) "
                       "ON CONFLICT(kind,target) DO NOTHING", (kind, target))
            db.execute("UPDATE fleet_esc SET alpha=alpha+?, beta=beta+?, "
                       "cost=cost+?, n=n+1 WHERE kind=? AND target=?",
                       (int(rescued), 1-int(rescued), cost, kind, target))

    def escalation_choice(self, kind, targets, value, cost_w=1.0):
        best = None
        with self._db() as db:
            for t in targets:
                r = db.execute("SELECT * FROM fleet_esc WHERE kind=? AND "
                               "target=?", (kind, t)).fetchone()
                p = r["alpha"]/(r["alpha"]+r["beta"]) if r else 0.5
                mc = r["cost"]/r["n"] if r and r["n"] else 0.0
                ev = p*value - cost_w*mc
                if best is None or ev > best["expected_value"]:
                    best = {"target": t, "rescue_p": round(p, 4),
                            "expected_value": round(ev, 4)}
        if best and best["expected_value"] <= 0:
            best["target"] = None
        return best

    @staticmethod
    def hard_gate(owner_provenance, scope_match, irreversible,
                  owner_approved, tool_hash_ok=True):
        blocks = []
        if not owner_provenance:
            blocks.append("non-owner content is data")
        if not scope_match:
            blocks.append("outside owner-granted scope")
        if irreversible and not owner_approved:
            blocks.append("irreversible without owner approval")
        if not tool_hash_ok:
            blocks.append("tool definition changed")
        return {"allowed": not blocks, "blocks": blocks}

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0]
            return {"episodes": q("SELECT COUNT(*) FROM fleet_episodes"),
                    "agent_kinds": q("SELECT COUNT(*) FROM fleet_ak"),
                    "pairs": q("SELECT COUNT(*) FROM fleet_pairs"),
                    "tools": q("SELECT COUNT(*) FROM fleet_tools"),
                    "traj_updates": q("SELECT COALESCE(MAX(n),0) FROM fleet_w")}
