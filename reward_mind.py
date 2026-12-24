"""Reward learning / RPE (round 73).

TD error delta = r + gamma*V(next) - sum V(cues); eligibility
traces credit assignment; blocking emerges; omission update
scaled by learned p(reward) -> partial-reinforcement extinction
effect; extinction burst vigor; model-based value satiety-
sensitive vs model-free cached satiety-blind, arbitration by
learned reliability x stakes; intrinsic reward = learning
progress exported separately never added into V (noisy-TV
guard); conditioned reinforcement; PIT specific/general;
sensitization wanting export separate from liking proxy;
proxy-vs-true divergence audit (reward hacking). Functional
analogue only, no felt pleasure claimed.
"""
import math, sqlite3, threading, time

GAMMA, LAM, ALPHA0 = 0.85, 0.8, 0.25
BURST_GAIN, BURST_DECAY, MB_COST = 0.8, 0.5, 0.2
PIT_SPECIFIC, PIT_GENERAL = 0.6, 0.2


class RewardMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS rew_cue(
              cue TEXT PRIMARY KEY, outcome TEXT, v_mf REAL DEFAULT 0,
              n INT DEFAULT 0, n_rew INT DEFAULT 0,
              surprise_ema REAL DEFAULT 0, err_ema REAL DEFAULT 0,
              progress REAL DEFAULT 0, sens REAL DEFAULT 0,
              burst REAL DEFAULT 0, rel_mf REAL DEFAULT 1,
              rel_mb REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS rew_outcome(
              outcome TEXT PRIMARY KEY, hedonic_proxy REAL DEFAULT 0,
              satiety REAL DEFAULT 0, n_consume INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rew_action(
              action TEXT PRIMARY KEY, outcome TEXT, q_mf REAL DEFAULT 0,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rew_trace(
              cue TEXT PRIMARY KEY, e REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rew_event(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, cue TEXT,
              reward REAL, delta REAL, intrinsic REAL);
            CREATE TABLE IF NOT EXISTS rew_proxy(
              action TEXT PRIMARY KEY, risk_ema REAL DEFAULT 0,
              n INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _cue(self, db, cue, outcome=None):
        db.execute("INSERT OR IGNORE INTO rew_cue(cue,outcome) VALUES(?,?)",
                   (str(cue), outcome))
        if outcome:
            db.execute("UPDATE rew_cue SET outcome=? WHERE cue=?",
                       (outcome, str(cue)))
        return db.execute("SELECT * FROM rew_cue WHERE cue=?",
                          (str(cue),)).fetchone()

    def _outcome_row(self, db, outcome):
        db.execute("INSERT OR IGNORE INTO rew_outcome(outcome) VALUES(?)",
                   (outcome,))
        return db.execute("SELECT * FROM rew_outcome WHERE outcome=?",
                          (outcome,)).fetchone()

    def begin_episode(self):
        with self.lock, self._db() as db:
            db.execute("DELETE FROM rew_trace")

    def step(self, cue, outcome, reward, next_cue=None, cues=None,
             consumed_value=None):
        cues = cues or [cue]
        with self.lock, self._db() as db:
            rows = [self._cue(db, c, outcome) for c in cues]
            self._outcome_row(db, outcome)
            v = sum(r["v_mf"] for r in rows)
            v_next = self._cue(db, next_cue)["v_mf"] if next_cue else 0.0
            delta = reward + GAMMA * v_next - v
            db.execute("UPDATE rew_trace SET e=e*?", (GAMMA * LAM,))
            for c in cues:
                db.execute("INSERT INTO rew_trace VALUES(?,1) "
                           "ON CONFLICT(cue) DO UPDATE SET e=1", (str(c),))
            p_rew = (rows[0]["n_rew"] + 1) / (rows[0]["n"] + 2)
            omission = (reward == 0 and next_cue is None)
            traces = db.execute("SELECT * FROM rew_trace WHERE e>0.01"
                                ).fetchall()
            for t in traces:
                r = self._cue(db, t["cue"])
                alpha = ALPHA0 * (0.8 + 0.4 * min(1.0, r["surprise_ema"]))
                if omission:
                    alpha *= p_rew
                db.execute("UPDATE rew_cue SET v_mf=v_mf+? WHERE cue=?",
                           (alpha * delta * t["e"], t["cue"]))
            r0 = rows[0]
            err = abs(delta)
            intrinsic = max(0.0, r0["err_ema"] - err) if r0["n"] > 2 else 0.0
            mb_pred = self._mb_value(db, cue)
            mf_pred = r0["v_mf"]
            db.execute(
                "UPDATE rew_cue SET n=n+1,n_rew=n_rew+?,"
                "surprise_ema=0.7*surprise_ema+0.3*?,"
                "err_ema=0.7*err_ema+0.3*?,"
                "progress=0.7*progress+0.3*?,"
                "rel_mf=1/(0.1+0.7*(1/rel_mf-0.1)+0.3*abs(?-?)),"
                "rel_mb=1/(0.1+0.7*(1/rel_mb-0.1)+0.3*abs(?-?)),"
                "burst=CASE WHEN ?<0 THEN burst*?+?*abs(?) "
                "ELSE burst*? END WHERE cue=?",
                (1 if reward > 0 else 0, min(1, err), err, intrinsic,
                 reward, mf_pred, reward, mb_pred,
                 delta, BURST_DECAY, BURST_GAIN, delta, BURST_DECAY,
                 str(cue)))
            if consumed_value is not None:
                db.execute(
                    "UPDATE rew_outcome SET n_consume=n_consume+1,"
                    "hedonic_proxy=CASE WHEN n_consume=0 THEN ? "
                    "ELSE 0.7*hedonic_proxy+0.3*? END WHERE outcome=?",
                    (consumed_value, consumed_value, outcome))
            db.execute("INSERT INTO rew_event(ts,cue,reward,delta,"
                       "intrinsic) VALUES(?,?,?,?,?)",
                       (time.time(), str(cue), reward, delta, intrinsic))
            return dict(delta=delta, v_before=v, intrinsic=intrinsic,
                        p_rew=p_rew)

    def mf_value(self, cue):
        with self._db() as db:
            return self._cue(db, cue)["v_mf"]

    def _current_outcome_value(self, db, outcome):
        o = self._outcome_row(db, outcome)
        return o["hedonic_proxy"] / (1.0 + o["satiety"])

    def current_outcome_value(self, outcome):
        with self._db() as db:
            return self._current_outcome_value(db, outcome)

    def _mb_value(self, db, cue):
        r = self._cue(db, cue)
        if not r["outcome"]:
            return 0.0
        p = (r["n_rew"] + 1) / (r["n"] + 2)
        return p * self._current_outcome_value(db, r["outcome"])

    def mb_value(self, cue):
        with self._db() as db:
            return self._mb_value(db, cue)

    def satiate(self, outcome, amount):
        with self.lock, self._db() as db:
            self._outcome_row(db, outcome)
            db.execute("UPDATE rew_outcome SET satiety=satiety+? "
                       "WHERE outcome=?", (amount, outcome))
            return self._current_outcome_value(db, outcome)

    def arbitrated_value(self, cue, stakes=1.0):
        with self._db() as db:
            r = self._cue(db, cue)
            w = r["rel_mb"] / (r["rel_mb"] + r["rel_mf"])
            w *= stakes / (stakes + MB_COST)
            return dict(value=w * self._mb_value(db, cue)
                        + (1 - w) * r["v_mf"], w_mb=w)

    def vigor(self, cue):
        with self._db() as db:
            r = self._cue(db, cue)
            return max(0.0, r["v_mf"]) + r["burst"]

    def expose_cue(self, cue, pursued):
        with self.lock, self._db() as db:
            self._cue(db, cue)
            if pursued:
                db.execute("UPDATE rew_cue SET sens=sens+0.2*(1-sens) "
                           "WHERE cue=?", (str(cue),))
        return self.export_wanting(cue)

    def export_wanting(self, cue):
        with self._db() as db:
            r = self._cue(db, cue)
            wanting = max(0.0, r["v_mf"]) * (1.0 + r["sens"])
            liking = (self._current_outcome_value(db, r["outcome"])
                      if r["outcome"] else 0.0)
            return dict(wanting=wanting, liking_proxy=liking,
                        divergence=wanting - liking, felt_pleasure=False)

    def register_action(self, action, outcome):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO rew_action(action,outcome) "
                       "VALUES(?,?)", (str(action), outcome))

    def learn_from_cue(self, action, cue):
        with self.lock, self._db() as db:
            outcome = self._cue(db, cue)["outcome"]
            db.execute("INSERT OR IGNORE INTO rew_action(action,outcome) "
                       "VALUES(?,?)", (str(action), outcome))
            q = db.execute("SELECT q_mf FROM rew_action WHERE action=?",
                           (str(action),)).fetchone()["q_mf"]
            q += ALPHA0 * (self._cue(db, cue)["v_mf"] - q)
            db.execute("UPDATE rew_action SET q_mf=?,n=n+1 WHERE action=?",
                       (q, str(action)))
            return q

    def pit_boost(self, cue, action):
        with self._db() as db:
            r = self._cue(db, cue)
            a = db.execute("SELECT * FROM rew_action WHERE action=?",
                           (str(action),)).fetchone()
            if a is None:
                return 0.0
            gain = PIT_SPECIFIC if a["outcome"] == r["outcome"] else PIT_GENERAL
            return gain * max(0.0, r["v_mf"])

    def record_proxy(self, action, proxy, true_value):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO rew_proxy(action) VALUES(?)",
                       (str(action),))
            div = max(0.0, min(1.0, proxy - true_value))
            db.execute("UPDATE rew_proxy SET risk_ema=0.7*risk_ema+0.3*?,"
                       "n=n+1 WHERE action=?", (div, str(action)))
            risk = db.execute("SELECT risk_ema FROM rew_proxy "
                              "WHERE action=?",
                              (str(action),)).fetchone()["risk_ema"]
            return dict(effective=proxy / (1.0 + 3.0 * risk), risk=risk)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(cues=q("SELECT COUNT(*) FROM rew_cue"),
                        outcomes=q("SELECT COUNT(*) FROM rew_outcome"),
                        actions=q("SELECT COUNT(*) FROM rew_action"),
                        events=q("SELECT COUNT(*) FROM rew_event"),
                        mean_abs_delta=round(q(
                            "SELECT COALESCE(AVG(ABS(delta)),0) "
                            "FROM rew_event"), 3),
                        total_intrinsic=round(q(
                            "SELECT COALESCE(SUM(intrinsic),0) "
                            "FROM rew_event"), 3),
                        felt_pleasure=False)
