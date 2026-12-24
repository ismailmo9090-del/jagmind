"""Expectation effects: prior mu+precision over signals, conditioning
separate from expectancy, honesty gate hard.

Functional analogue only: modulates numeric signals and effort allocation;
claims no felt symptoms. Expectation is a Bayesian prior and confidence is
its precision, learned from lived squared error, never asserted.
Conditioning (cue-outcome pairing) and expectancy (suggestion) are separate
channels: verbal suggestion cannot move the unconscious ('auto') channel,
conditioning can. Expectancy weight is capped small (percept <= 0.45,
performance <= 0.15, auto = 0), mirroring self-report > objective effects.
Deceptive placebo is rejected outright; open-label (honest) ritual is
allowed but its claimed benefit is clamped to what lived outcomes support.
Risk disclosure always gives both frames. Group-label priors are banned:
priors key to individuals/contexts only, never group identity.
Expectation violation routes (ViolEx): immunisation for single violations,
assimilation (effort to make it true) for repeated context-bound ones,
accommodation for repeated cross-context ones. Pygmalion/Golem: expectation
of another shifts effort by at most +-15% with a floor so low expectations
cannot starve a target, and the shift decays with acquaintance as own
evidence accumulates; prophecy vs accuracy components are decomposed.
"""
import math, sqlite3, threading, time

CAP = {"percept": 0.45, "performance": 0.15, "auto": 0.0}

class ExpectationMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS expect_priors(
              ctx TEXT, channel TEXT, mu REAL DEFAULT 0.5, var REAL DEFAULT 0.25,
              cond_mu REAL DEFAULT 0.5, cond_n REAL DEFAULT 0,
              n REAL DEFAULT 0, viol_streak INTEGER DEFAULT 0,
              importance REAL DEFAULT 0.5, PRIMARY KEY(ctx,channel));
            CREATE TABLE IF NOT EXISTS expect_targets(
              target TEXT, domain TEXT, mu REAL DEFAULT 0.5, var REAL DEFAULT 0.25,
              acquaint REAL DEFAULT 0, yield_ REAL DEFAULT 0, yield_n REAL DEFAULT 0,
              PRIMARY KEY(target,domain));
            CREATE TABLE IF NOT EXISTS expect_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ctx TEXT, kind TEXT,
              amount REAL, route TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS expect_suggesters(
              name TEXT PRIMARY KEY, hits REAL DEFAULT 0, misses REAL DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _row(self, db, ctx, channel):
        db.execute("INSERT OR IGNORE INTO expect_priors(ctx,channel) VALUES(?,?)",
                   (ctx, channel))
        return db.execute("SELECT * FROM expect_priors WHERE ctx=? AND channel=?",
                          (ctx, channel)).fetchone()

    def propose(self, ctx, claimed, actual_known, disclosed_inert):
        if not disclosed_inert and claimed > actual_known + 1e-9:
            self._log(ctx, "gate_reject", claimed, "deceptive")
            return {"allowed": False, "reason": "deceptive_placebo"}
        with self._db() as db:
            r = self._row(db, ctx, "percept")
            lived = r["cond_mu"] if r["cond_n"] else 0.5
        honest = min(claimed, max(actual_known, lived)) \
            if disclosed_inert else claimed
        return {"allowed": True, "honest_claim": honest,
                "open_label": disclosed_inert}

    def disclose_risk(self, p_harm):
        p = min(1.0, max(0.0, p_harm))
        return {"p_harm": p, "p_no_harm": 1 - p, "nocebo_note": True}

    def set_group_expectation(self, *a, **k):
        return {"allowed": False, "reason": "group_priors_banned"}

    def suggest(self, ctx, channel, mu, suggester):
        with self.lock, self._db() as db:
            s = db.execute("SELECT * FROM expect_suggesters WHERE name=?",
                           (suggester,)).fetchone()
            trust = (s["hits"] + 1) / (s["hits"] + s["misses"] + 2) if s else 0.5
            r = self._row(db, ctx, channel)
            w = trust * 0.5 / (1 + r["n"] * 0.2)
            new = r["mu"] + w * (mu - r["mu"])
            db.execute("UPDATE expect_priors SET mu=? WHERE ctx=? AND channel=?",
                       (new, ctx, channel))
        return {"mu": new, "trust": trust, "weight": w}

    def modulate(self, ctx, channel, raw, signal_precision=1.0, cue=False):
        with self._db() as db:
            r = self._row(db, ctx, channel)
        pi_prior = 1.0 / (r["var"] + 0.01)
        if channel == "auto":
            prior, w = r["cond_mu"], (0.4 if cue and r["cond_n"] else 0.0)
        else:
            prior = r["mu"]
            w = min(CAP.get(channel, 0.15),
                    pi_prior / (pi_prior + signal_precision))
        return {"posterior": (1 - w) * raw + w * prior, "prior_weight": w,
                "prior": prior}

    def observe(self, ctx, channel, outcome, cue=False, suggester=None,
                contexts_seen=1):
        with self.lock, self._db() as db:
            r = self._row(db, ctx, channel)
            pe = outcome - r["mu"]
            viol = abs(pe) > 2 * math.sqrt(r["var"])
            streak = r["viol_streak"] + 1 if viol else 0
            imm = math.exp(-streak) if viol else 0.0
            if contexts_seen > 2: imm *= 0.3
            lr = (1 - imm) / (1 + r["n"] * 0.15) * (1 - 0.5 * r["importance"])
            mu = r["mu"] + lr * pe
            var = 0.85 * r["var"] + 0.15 * pe * pe
            cond_mu, cond_n = r["cond_mu"], r["cond_n"]
            if cue:
                cond_n += 1
                cond_mu += (outcome - cond_mu) / cond_n
            db.execute("UPDATE expect_priors SET mu=?,var=?,cond_mu=?,cond_n=?,"
                       "n=n+1,viol_streak=? WHERE ctx=? AND channel=?",
                       (mu, var, cond_mu, cond_n, streak, ctx, channel))
            if suggester:
                hit = 1 if abs(pe) < 0.25 else 0
                db.execute("INSERT INTO expect_suggesters VALUES(?,?,?) "
                           "ON CONFLICT(name) DO UPDATE SET hits=hits+?,"
                           "misses=misses+?",
                           (suggester, hit, 1 - hit, hit, 1 - hit))
        route = ("immunize" if imm > 0.5 else
                 "assimilate" if viol and contexts_seen <= 2 and streak >= 2
                 else "accommodate")
        self._log(ctx, "observe", pe, route)
        return {"mu": mu, "precision": 1 / (var + 0.01), "pe": pe,
                "route": route,
                "effort_boost": 0.1 if route == "assimilate" else 0.0}

    def expect_of(self, target, domain, mu):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO expect_targets(target,domain,mu) VALUES(?,?,?) "
                       "ON CONFLICT(target,domain) DO UPDATE SET mu=excluded.mu",
                       (target, domain, mu))

    def allocate(self, target, domain, base_effort):
        with self._db() as db:
            r = db.execute("SELECT * FROM expect_targets WHERE target=? AND domain=?",
                           (target, domain)).fetchone()
        if not r: return {"effort": base_effort, "shift": 0.0}
        decay = 1 / (1 + r["acquaint"] * 0.1)
        shift = max(-0.15, min(0.15, 0.3 * (r["mu"] - 0.5) * decay))
        effort = max(0.7 * base_effort, base_effort * (1 + shift))
        return {"effort": effort, "shift": shift}

    def record_target(self, target, domain, outcome, effort_given, base_effort):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM expect_targets WHERE target=? AND domain=?",
                           (target, domain)).fetchone()
            if not r: return {}
            y = r["yield_"] / r["yield_n"] if r["yield_n"] else 0.0
            prophecy = (effort_given - base_effort) * y
            db.execute("UPDATE expect_targets SET mu=mu+0.2*(?-mu),"
                       "acquaint=acquaint+1 WHERE target=? AND domain=?",
                       (outcome, target, domain))
        return {"prophecy_component": prophecy,
                "accuracy_component": outcome - 0.5 - prophecy}

    def _log(self, ctx, kind, amount, route):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO expect_events(ctx,kind,amount,route,ts) "
                       "VALUES(?,?,?,?,?)", (ctx, kind, amount, route, time.time()))

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM expect_priors").fetchone()[0]
            rej = db.execute("SELECT COUNT(*) FROM expect_events "
                             "WHERE kind='gate_reject'").fetchone()[0]
            routes = {r[0]: r[1] for r in db.execute(
                "SELECT route,COUNT(*) FROM expect_events GROUP BY route")}
        return {"priors": n, "gate_rejects": rej, "routes": routes,
                "deceptive_placebo": False, "group_priors": False}
