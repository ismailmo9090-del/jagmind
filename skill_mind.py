"""Skill acquisition and procedural learning (round 76).

Persistent competence vs transient performance: competence moves
full weight only on retention/transfer probes, weakly on practice
(acquisition != learning). Guidance dependency grows with frequent
immediate feedback, taxed when absent; optimal feedback/difficulty
learned per skill. Procedural chunking adjacent-step strength,
weakest step, plateau detection + de-automatise plan. Transfer
width learned from variability history (specificity default).
Warm-up set decays over gap. Dual channels signed-error vs reward
exploration gated by error reliability. Functional analogue.
"""
import json, math, sqlite3, threading, time


class SkillMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS skill_programs(
              skill_id TEXT PRIMARY KEY, steps TEXT, n INT DEFAULT 0,
              competence REAL DEFAULT 0, asymptote REAL, exponent REAL,
              set_level REAL DEFAULT 0, dependency REAL DEFAULT 0,
              transfer_width REAL, explore_sigma REAL,
              opt_feedback REAL, opt_difficulty REAL,
              err_reliability REAL, last_ts REAL,
              plateau_len INT DEFAULT 0, slope REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS skill_chunks(
              skill_id TEXT, a TEXT, b TEXT, strength REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(skill_id,a,b));
            CREATE TABLE IF NOT EXISTS skill_trials(
              id INTEGER PRIMARY KEY AUTOINCREMENT, skill_id TEXT,
              ts REAL, kind TEXT, context TEXT, difficulty REAL,
              interleave REAL, variability REAL, feedback_freq REAL,
              feedback_delay REAL, signed_error REAL, reward REAL,
              score REAL, duration REAL, dual_load REAL, gap REAL,
              gain REAL);
            CREATE TABLE IF NOT EXISTS skill_steps(
              skill_id TEXT, step TEXT, err_ema REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(skill_id,step));
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _get(self, db, sid):
        r = db.execute("SELECT * FROM skill_programs WHERE skill_id=?",
                       (str(sid),)).fetchone()
        return dict(r) if r else None

    @staticmethod
    def _ema(old, x, n):
        return x if old is None else old + (x - old) / (1.0 + math.log1p(n))

    def register(self, skill_id, steps):
        with self.lock, self._db() as db:
            if self._get(db, skill_id):
                return self._get(db, skill_id)
            db.execute("INSERT INTO skill_programs(skill_id,steps,last_ts) "
                       "VALUES(?,?,?)",
                       (str(skill_id), json.dumps(list(steps)), None))
            for a, b in zip(steps, steps[1:]):
                db.execute("INSERT OR IGNORE INTO skill_chunks "
                           "VALUES(?,?,?,0,0)",
                           (str(skill_id), str(a), str(b)))
            for s in steps:
                db.execute("INSERT OR IGNORE INTO skill_steps "
                           "VALUES(?,?,0,0)", (str(skill_id), str(s)))
            return self._get(db, skill_id)

    def practice(self, skill_id, score, context=(), difficulty=0.0,
                 interleave=0.0, variability=0.0, feedback_freq=0.0,
                 feedback_delay=0.0, signed_error=None, reward=None,
                 duration=None, dual_load=0.0, step_errors=None,
                 kind="practice", now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            p = self._get(db, skill_id)
            gap = max(0.0, now - p["last_ts"]) if p["last_ts"] else 0.0
            p["n"] += 1
            n = p["n"]
            warm = (p["set_level"] * math.exp(
                -gap / (1.0 + abs(p["set_level"]) * n))
                if gap else p["set_level"])
            warmup_cost = max(0.0, p["competence"] - warm) if gap > 0 else 0.0
            p["dependency"] += (feedback_freq * math.exp(-feedback_delay)
                                - p["dependency"]) / (1 + math.log1p(n))
            guidance_boost = 0.25 * p["dependency"] * feedback_freq
            guidance_tax = 0.25 * p["dependency"] * (1.0 - feedback_freq)
            honest = score + warmup_cost + guidance_tax - guidance_boost
            w = 1.0 if kind in ("retention", "transfer") else 1.0 / (
                1.0 + math.log1p(n))
            prev = p["competence"]
            p["competence"] += w * (honest - prev) / (1.0 + math.log1p(n))
            gain = p["competence"] - prev
            p["slope"] = self._ema(p["slope"], gain * math.sqrt(n), n)
            p["plateau_len"] = (p["plateau_len"] + 1
                                if abs(p["slope"]) < abs(prev) * 0.01 + 1e-9
                                and n > 3 else 0)
            p["asymptote"] = self._ema(p["asymptote"], max(honest, prev), n)
            if duration and n > 1:
                p["exponent"] = self._ema(
                    p["exponent"],
                    max(0.0, gain) * n / max(duration, 1e-9), n)
            if signed_error is not None:
                helped = 1.0 if (prev - honest) * signed_error < 0 or gain > 0 else 0.0
                p["err_reliability"] = self._ema(p["err_reliability"],
                                                 helped, n)
            if reward is not None:
                base = (p["explore_sigma"] if p["explore_sigma"] is not None
                        else variability)
                p["explore_sigma"] = max(
                    0.0, base + (variability - base) * reward
                    / (1 + math.log1p(n)))
            tw = (p["transfer_width"] if p["transfer_width"] is not None
                  else variability)
            p["transfer_width"] = max(
                0.0, tw + (variability - tw) / (1 + math.log1p(n)))
            if gain > 0:
                p["opt_feedback"] = self._ema(p["opt_feedback"],
                                              feedback_freq, n)
                p["opt_difficulty"] = self._ema(p["opt_difficulty"],
                                                difficulty, n)
            p["set_level"] = honest
            p["last_ts"] = now
            cols = [k for k in p if k != "skill_id"]
            db.execute("UPDATE skill_programs SET "
                       + ",".join(f"{k}=?" for k in cols)
                       + " WHERE skill_id=?",
                       [p[k] for k in cols] + [str(skill_id)])
            steps = json.loads(p["steps"])
            se = step_errors or {}
            for a, b in zip(steps, steps[1:]):
                clean = 1.0 - min(1.0, abs(se.get(a, 0)) + abs(se.get(b, 0)))
                r = db.execute("SELECT strength,n FROM skill_chunks "
                               "WHERE skill_id=? AND a=? AND b=?",
                               (str(skill_id), str(a), str(b))).fetchone()
                if r:
                    new = r["strength"] + (clean - r["strength"]) / (
                        1 + math.log1p(r["n"] + 1))
                    db.execute("UPDATE skill_chunks SET n=n+1,strength=? "
                               "WHERE skill_id=? AND a=? AND b=?",
                               (new, str(skill_id), str(a), str(b)))
            for s, e in se.items():
                r = db.execute("SELECT err_ema,n FROM skill_steps "
                               "WHERE skill_id=? AND step=?",
                               (str(skill_id), str(s))).fetchone()
                if r:
                    new = r["err_ema"] + (abs(e) - r["err_ema"]) / (
                        1 + math.log1p(r["n"] + 1))
                    db.execute("UPDATE skill_steps SET n=n+1,err_ema=? "
                               "WHERE skill_id=? AND step=?",
                               (new, str(skill_id), str(s)))
            db.execute("INSERT INTO skill_trials(skill_id,ts,kind,context,"
                       "difficulty,interleave,variability,feedback_freq,"
                       "feedback_delay,signed_error,reward,score,duration,"
                       "dual_load,gap,gain) VALUES(?,?,?,?,?,?,?,?,?,"
                       "?,?,?,?,?,?,?)",
                       (str(skill_id), now, kind,
                        json.dumps(list(context)), difficulty, interleave,
                        variability, feedback_freq, feedback_delay,
                        signed_error, reward, score, duration, dual_load,
                        gap, gain))
            return dict(competence=p["competence"], honest=honest,
                        gain=gain, warmup_cost=warmup_cost,
                        dependency=p["dependency"],
                        plateau_len=p["plateau_len"], slope=p["slope"])

    def predict(self, skill_id, context=(), train_context=(),
                feedback_freq=0.0, dual_load=0.0, gap=0.0,
                monitoring=0.0):
        with self._db() as db:
            p = self._get(db, skill_id)
            dist = (math.sqrt(sum((a - b) ** 2 for a, b in
                                  zip(context, train_context)))
                    if context else 0.0)
            width = p["transfer_width"] or 0.0
            transfer = (math.exp(-dist * dist / (width * width))
                        if width > 0 else (1.0 if dist == 0 else 0.0))
            chunks = db.execute(
                "SELECT COALESCE(AVG(strength),0) s FROM skill_chunks "
                "WHERE skill_id=?", (str(skill_id),)).fetchone()["s"]
            attention = dual_load * (1.0 - chunks) * (1.0 + monitoring)
            warm = (max(0.0, p["competence"] - p["set_level"])
                    * math.exp(-gap) if gap else 0.0)
            return dict(expected=p["competence"] * transfer - attention
                        - warm - 0.25 * p["dependency"] * (1 - feedback_freq)
                        + 0.25 * p["dependency"] * feedback_freq,
                        transfer_factor=transfer, chunk_strength=chunks,
                        attention_cost=attention, warmup_cost=warm)

    def plan_next(self, skill_id):
        with self._db() as db:
            p = self._get(db, skill_id)
            weak = db.execute("SELECT step,err_ema FROM skill_steps "
                              "WHERE skill_id=? ORDER BY err_ema DESC "
                              "LIMIT 1", (str(skill_id),)).fetchone()
            plateau = p["plateau_len"] > 0 and p["n"] > 3
            return dict(focus_step=weak["step"] if weak else None,
                        difficulty=p["opt_difficulty"],
                        feedback_freq=(p["opt_feedback"] or 0.0)
                        * (0.5 if plateau else 1.0),
                        variability=(p["explore_sigma"] or 0.0)
                        * (2.0 if plateau else 1.0),
                        interleave=plateau, de_automatise=plateau,
                        channel="error" if (p["err_reliability"] or 0) > 0.5
                        else "reward")

    def get(self, skill_id):
        with self._db() as db:
            return self._get(db, skill_id)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(skills=q("SELECT COUNT(*) FROM skill_programs"),
                        trials=q("SELECT COUNT(*) FROM skill_trials"),
                        retention_probes=q(
                            "SELECT COUNT(*) FROM skill_trials "
                            "WHERE kind!='practice'"),
                        chunks=q("SELECT COUNT(*) FROM skill_chunks"),
                        mean_competence=round(q(
                            "SELECT COALESCE(AVG(competence),0) "
                            "FROM skill_programs"), 3),
                        mean_dependency=round(q(
                            "SELECT COALESCE(AVG(dependency),0) "
                            "FROM skill_programs"), 3),
                        plateaued=q("SELECT COUNT(*) FROM skill_programs "
                                    "WHERE plateau_len>0"))
