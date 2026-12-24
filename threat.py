"""Fear, anxiety, threat learning (round 56).

Fear vs anxiety split by threat imminence, continuously: phasic
(expected x imminence, proximal, reactive) vs sustained
(expected x (1-imminence) x IU interface, distal, vigilance and
planning). Extinction is new context-bound inhibitory learning
layered over preserved excitation -- renewal, spontaneous
recovery, reinstatement and rapid reacquisition fall out of the
dual memory. Safety cues learned only on surprising omission,
which emits relief. Avoidance blocks its own correction: omission
under avoidance gives no extinction credit to the cue, credit
goes to the action relief value, forgone reward is accounted.
Interoceptive coupling w_body starts at zero, learned from lived
covariation. Functional analogue only.
"""
import math, sqlite3, threading


class ThreatMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS threat_cues(
              cue TEXT PRIMARY KEY, excit REAL DEFAULT 0,
              n_exp INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS threat_inhib(
              cue TEXT, context TEXT, inhib REAL DEFAULT 0,
              n_omit INT DEFAULT 0, last_tick INT DEFAULT 0,
              PRIMARY KEY(cue,context));
            CREATE TABLE IF NOT EXISTS threat_safety(
              sid TEXT PRIMARY KEY, strength REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS threat_actions(
              action TEXT, cue TEXT, relief REAL DEFAULT 0,
              mean_cost REAL DEFAULT 0, forgone REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(action,cue));
            CREATE TABLE IF NOT EXISTS threat_meta(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k):
        r = db.execute("SELECT v FROM threat_meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else 0.0

    def assess(self, cue, context, imminence=0.0, uncertainty=0.0,
               iu_gain=0.0, body_pe=0.0, safety=None,
               controllability=0.5, tick=0):
        with self._db() as db:
            row = db.execute("SELECT excit FROM threat_cues WHERE cue=?",
                             (cue,)).fetchone()
            excit = row[0] if row else 0.0
            r = db.execute("SELECT inhib,n_omit,last_tick FROM threat_inhib "
                           "WHERE cue=? AND context=?",
                           (cue, context)).fetchone()
            inhib_eff = 0.0
            if r:
                tau = 10.0 * (r[1] + 1)
                inhib_eff = r[0] * math.exp(-max(0, tick - r[2]) / tau)
            s = 0.0
            if safety:
                r = db.execute("SELECT strength FROM threat_safety "
                               "WHERE sid=?", (safety,)).fetchone()
                s = r[0] if r else 0.0
            w_body = self._meta(db, "w_body")
        expected = max(0.0, excit - inhib_eff - s + w_body * body_pe)
        phasic = expected * imminence
        sustained = (expected * (1 - imminence)
                     * (1 + iu_gain * uncertainty))
        return {"expected_harm": expected, "excitatory": excit,
                "inhibition": inhib_eff, "safety_strength": s,
                "phasic": phasic, "sustained": sustained,
                "vigilance_bid": sustained, "interrupt_bid": phasic,
                "planning_weight": sustained * (1 - imminence),
                "reactive_weight": phasic,
                "escape_drive": phasic * controllability,
                "freeze_drive": phasic * (1 - controllability)}

    def observe(self, cue, context, harm=0.0, action=None, safety=None,
                body_pe=0.0, tick=0, action_cost=0.0, reward_forgone=0.0,
                **assess_kw):
        with self.lock:
            pre = self.assess(cue, context, safety=safety, body_pe=body_pe,
                              tick=tick, **assess_kw)
            exp_before = pre["expected_harm"]
            pe = harm - exp_before
            with self._db() as db:
                db.execute("INSERT OR IGNORE INTO threat_cues(cue) "
                           "VALUES(?)", (cue,))
                excit, n_exp = db.execute(
                    "SELECT excit,n_exp FROM threat_cues WHERE cue=?",
                    (cue,)).fetchone()
                events = self._meta(db, "events")
                w = self._meta(db, "w_body") + body_pe * pe / (events + 2)
                db.execute("INSERT OR REPLACE INTO threat_meta VALUES"
                           "('w_body',?)", (max(-1.0, min(1.0, w)),))
                db.execute("INSERT OR REPLACE INTO threat_meta VALUES"
                           "('events',?)", (events + 1,))
                relief = 0.0
                if harm > 0:
                    excit += (harm - excit) / (n_exp + 2)
                    db.execute("UPDATE threat_cues SET excit=?,"
                               "n_exp=n_exp+1 WHERE cue=?", (excit, cue))
                elif action is not None:
                    relief = exp_before
                    db.execute("INSERT OR IGNORE INTO threat_actions"
                               "(action,cue) VALUES(?,?)", (action, cue))
                    rel, mc, fg, n = db.execute(
                        "SELECT relief,mean_cost,forgone,n FROM "
                        "threat_actions WHERE action=? AND cue=?",
                        (action, cue)).fetchone()
                    rel += (exp_before - rel) / (n + 2)
                    mc += (action_cost - mc) / (n + 1)
                    db.execute("UPDATE threat_actions SET relief=?,"
                               "mean_cost=?,forgone=?,n=n+1 "
                               "WHERE action=? AND cue=?",
                               (rel, mc, fg + reward_forgone, action, cue))
                    db.execute("UPDATE threat_cues SET n_exp=n_exp+1 "
                               "WHERE cue=?", (cue,))
                else:
                    relief = exp_before
                    db.execute("INSERT OR IGNORE INTO threat_inhib"
                               "(cue,context) VALUES(?,?)", (cue, context))
                    inh, n_omit = db.execute(
                        "SELECT inhib,n_omit FROM threat_inhib "
                        "WHERE cue=? AND context=?",
                        (cue, context)).fetchone()
                    inh += (excit - inh) / (n_omit + 2)
                    db.execute("UPDATE threat_inhib SET inhib=?,"
                               "n_omit=n_omit+1,last_tick=? "
                               "WHERE cue=? AND context=?",
                               (inh, tick, cue, context))
                    if safety:
                        db.execute("INSERT OR IGNORE INTO threat_safety"
                                   "(sid) VALUES(?)", (safety,))
                        st, n = db.execute(
                            "SELECT strength,n FROM threat_safety "
                            "WHERE sid=?", (safety,)).fetchone()
                        st += (exp_before - st) / (n + 2)
                        db.execute("UPDATE threat_safety SET strength=?,"
                                   "n=n+1 WHERE sid=?", (st, safety))
                    db.execute("UPDATE threat_cues SET n_exp=n_exp+1 "
                               "WHERE cue=?", (cue,))
            return {"expected_before": exp_before,
                    "prediction_error": pe, "relief": relief}

    def reinstate(self, severity):
        with self.lock, self._db() as db:
            db.execute("UPDATE threat_inhib SET inhib=inhib/(1+?)",
                       (severity,))

    def action_scores(self, cue, context, reward, candidates, **kw):
        exp = self.assess(cue, context, **kw)["expected_harm"]
        scores = {"approach": reward - exp}
        with self._db() as db:
            for action, cost in candidates:
                r = db.execute("SELECT relief FROM threat_actions "
                               "WHERE action=? AND cue=?",
                               (action, cue)).fetchone()
                scores[action] = (r[0] if r else 0.0) - cost
        return scores

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0]
            return {"cues": q("SELECT COUNT(*) FROM threat_cues"),
                    "mean_excitatory": round(q(
                        "SELECT COALESCE(AVG(excit),0) FROM threat_cues"), 3),
                    "inhibited_contexts": q(
                        "SELECT COUNT(*) FROM threat_inhib"),
                    "safety_cues": q("SELECT COUNT(*) FROM threat_safety"),
                    "avoidance_actions": q(
                        "SELECT COUNT(*) FROM threat_actions"),
                    "total_reward_forgone": round(q(
                        "SELECT COALESCE(SUM(forgone),0) "
                        "FROM threat_actions"), 3),
                    "w_body": round(self._meta(db, "w_body"), 3),
                    "events": int(self._meta(db, "events"))}
