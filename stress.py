"""Stress + resilience (round 34).

Stress is a transaction, not a stimulus (Lazarus): primary appraisal
(threat vs challenge) times secondary appraisal (can I cope with the
resources I actually have). Damage is allostatic load -- the cost of
adaptation when activation is too frequent, fails to habituate, or
fails to shut off after the stressor ends (McEwen). Recovery is
completing the off-cycle, not mere relaxation. Moderate manageable
adversity steels; overwhelming uncontrollable adversity sensitises.
Growth after disruption needs deliberate reflection, never intrusive
loops. All inputs/outputs numeric; source keys are graph concepts.
"""
import math, sqlite3, threading, time

def _clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

class StressMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS stress_state(
              id INTEGER PRIMARY KEY CHECK(id=1), activation REAL DEFAULT 0,
              load REAL DEFAULT 0, capacity REAL DEFAULT 0.5,
              breadth REAL DEFAULT 0.7, growth REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS stress_sources(
              source TEXT PRIMARY KEY, sensitivity REAL DEFAULT 1.0,
              episodes INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS stress_efficacy(
              domain TEXT PRIMARY KEY, alpha REAL DEFAULT 2, beta REAL DEFAULT 2);
            CREATE TABLE IF NOT EXISTS stress_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT,
              domain TEXT, demand REAL, resources REAL, control REAL,
              peak REAL, resolved INTEGER DEFAULT 0, closed INTEGER DEFAULT 0);
            INSERT OR IGNORE INTO stress_state(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _state(self, db):
        return dict(db.execute("SELECT * FROM stress_state WHERE id=1").fetchone())

    def efficacy(self, domain):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta FROM stress_efficacy WHERE domain=?",
                           (domain,)).fetchone()
        return round(r[0] / (r[0] + r[1]), 3) if r else 0.5

    def appraise(self, source, domain, demand, control=0.5, expected_loss=0.5,
                 expected_gain=0.5, relevance=0.7, reserve=0.7, support=0.0,
                 regulation_value=0.0):
        """One stressor arrives. Returns appraisal + episode id."""
        with self.lock, self._db() as db:
            s = self._state(db)
            r = db.execute("SELECT sensitivity FROM stress_sources WHERE source=?",
                           (source,)).fetchone()
            sens = r[0] if r else 1.0
            eff = self.efficacy(domain)
            resources = _clip(0.35 * reserve * (1 - s["load"]) + 0.3 * eff
                              + 0.25 * _clip(support) + 0.2 * _clip(regulation_value)
                              + 0.15 * s["capacity"])
            threat = relevance * expected_loss * (1 - control)
            challenge = relevance * expected_gain * control * eff
            ratio = demand / max(0.05, resources)
            stress = 1 / (1 + math.exp(-2.5 * (demand - resources))) \
                * _clip((threat - challenge + 1) / 2)
            peak = _clip(stress * sens * (0.7 + 0.6 * s["load"]))
            activation = _clip(max(s["activation"] * 0.7, peak))
            # allostatic accumulation: frequent/high activation, worse
            # when uncontrollable; recovery rate slows at high load
            d_load = 0.06 * max(0.0, activation - 0.25) ** 1.5 \
                * (1 + (1 - control)) * 4
            load = _clip(s["load"] + d_load)
            db.execute("UPDATE stress_state SET activation=?,load=? WHERE id=1",
                       (activation, load))
            db.execute("INSERT INTO stress_sources(source,sensitivity,episodes) "
                       "VALUES(?,?,1) ON CONFLICT(source) DO UPDATE SET "
                       "episodes=episodes+1", (source, sens))
            cur = db.execute(
                "INSERT INTO stress_episodes(ts,source,domain,demand,resources,"
                "control,peak) VALUES(?,?,?,?,?,?,?)",
                (time.time(), source, domain, demand, resources, control, peak))
            ep_id = cur.lastrowid
        return {"episode": ep_id, "resources": round(resources, 3),
                "threat": round(threat, 3), "challenge": round(challenge, 3),
                "dominant": "challenge" if challenge > threat else "threat",
                "stress": round(stress, 3), "peak_activation": round(peak, 3),
                "activation": round(activation, 3), "load": round(load, 3),
                "demand_resource_ratio": round(ratio, 3),
                "coping_route": "problem_focused" if control > 0.5
                                else "emotion_focused",
                "overloaded": load > 0.55}

    def recover(self, resolved=False, co_regulated=False, rested=False,
                rumination=None, disruption=0.0, secure_disclosure=False):
        """Complete (or fail) the off-cycle. Intrusive rumination
        rekindles activation; deliberate reflection lets it decay and,
        after real disruption, can grow capacity (PTG gate)."""
        with self.lock, self._db() as db:
            s = self._state(db)
            activation, load = s["activation"], s["load"]
            capacity, breadth, growth = s["capacity"], s["breadth"], s["growth"]
            if rumination == "intrusive":
                activation = _clip(activation * 0.95 + 0.05)
                load = _clip(load + 0.01)
                gate = 0.0
            else:
                gate = 1.0 if (resolved or co_regulated or rested) else 0.15
                decay = 0.45 if rumination == "deliberate" else 0.65
                activation = _clip(activation * decay)
                # load only truly falls when the off-cycle completes;
                # recovery itself is slower under high load
                rate = 0.18 * gate * (1 - 0.5 * load)
                load = _clip(load - rate * max(load, 0.2))
                if (disruption > 0.7 and rumination == "deliberate"
                        and secure_disclosure):
                    capacity = _clip(capacity + 0.05)
                    breadth = _clip(breadth + 0.06)
                    growth = _clip(growth + 0.1)
            db.execute("UPDATE stress_state SET activation=?,load=?,capacity=?,"
                       "breadth=?,growth=? WHERE id=1",
                       (activation, load, capacity, breadth, growth))
        return {"activation": round(activation, 3), "load": round(load, 3),
                "capacity": round(capacity, 3), "breadth": round(breadth, 3),
                "growth": round(growth, 3), "recovery_gate": gate}

    def close_episode(self, episode_id, resolved=True, recovery_completed=True):
        """Steeling vs sensitisation from the demand/resources ratio."""
        with self.lock, self._db() as db:
            ep = db.execute("SELECT * FROM stress_episodes WHERE id=?",
                            (episode_id,)).fetchone()
            if not ep:
                return {"ok": False}
            ratio = ep["demand"] / max(0.05, ep["resources"])
            s = self._state(db)
            capacity = s["capacity"]
            if resolved and recovery_completed and 0.6 <= ratio <= 1.6:
                effect, d_sens, d_cap = "steeling", -0.12, 0.03
                da, dbeta = 1.0, 0.2
            elif ratio > 2.2 or not resolved or not recovery_completed:
                effect, d_sens, d_cap = "sensitisation", 0.15, -0.03
                da, dbeta = 0.2, 1.0
            else:
                effect, d_sens, d_cap = "neutral", -0.02, 0.0
                da, dbeta = 0.6, 0.4
            db.execute("UPDATE stress_sources SET sensitivity="
                       "MIN(2.0,MAX(0.3,sensitivity+?)) WHERE source=?",
                       (d_sens, ep["source"]))
            db.execute("INSERT INTO stress_efficacy(domain,alpha,beta) "
                       "VALUES(?,?,?) ON CONFLICT(domain) DO UPDATE SET "
                       "alpha=alpha+?, beta=beta+?",
                       (ep["domain"], 2 + da, 2 + dbeta, da, dbeta))
            db.execute("UPDATE stress_state SET capacity=? WHERE id=1",
                       (_clip(capacity + d_cap),))
            db.execute("UPDATE stress_episodes SET resolved=?,closed=1 WHERE id=?",
                       (1 if resolved else 0, episode_id))
            sens = db.execute("SELECT sensitivity FROM stress_sources "
                              "WHERE source=?", (ep["source"],)).fetchone()[0]
        return {"ok": True, "effect": effect, "ratio": round(ratio, 3),
                "sensitivity": round(sens, 3),
                "efficacy": self.efficacy(ep["domain"])}

    def steering(self):
        with self._db() as db:
            s = self._state(db)
        load = s["load"]
        return {"activation": round(s["activation"], 3),
                "allostatic_load": round(load, 3),
                "capacity": round(s["capacity"], 3),
                "exploration_breadth": round(s["breadth"] * (1 - 0.6 * load), 3),
                "threat_bias": round(0.5 * load, 3),
                "needs_recovery": load > 0.55 or s["activation"] > 0.8}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM stress_episodes").fetchone()[0]
            s = self._state(db)
        out = self.steering()
        out.update({"episodes": n, "growth": round(s["growth"], 3)})
        return out
