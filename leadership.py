"""Leadership emergence and followership (round 88).

Emergence vs effectiveness separate learned heads, divergence
selection-bias signal, charisma attribution vs evidence credit,
identity acts separate trust/identification paths, LMX dyads +
differentiation harmony cost, followership axes, power decay/
repair, derailment quadratic, honesty gate above leader.
Functional analogue only; never ranks human groups.
"""
import math, sqlite3, threading, time


def _sig(x):
    return 1 / (1 + math.exp(-max(-30, min(30, x))))


def _clip(x, a=-1., b=1.):
    return max(a, min(b, float(x)))


class LeadershipMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS lead_proto(
              context TEXT, head TEXT, feature TEXT, w REAL DEFAULT 0,
              w2 REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(context,head,feature));
            CREATE TABLE IF NOT EXISTS lead_agents(
              context TEXT, agent TEXT, comp_a REAL DEFAULT 1,
              comp_b REAL DEFAULT 1, warm_a REAL DEFAULT 1,
              warm_b REAL DEFAULT 1, charisma REAL DEFAULT 0,
              credit REAL DEFAULT 0, self_rate REAL DEFAULT 0,
              obs_rate REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(context,agent));
            CREATE TABLE IF NOT EXISTS lead_dyads(
              context TEXT, leader TEXT, member TEXT,
              quality REAL DEFAULT 0, crit REAL DEFAULT 0,
              engage REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(context,leader,member));
            CREATE TABLE IF NOT EXISTS lead_identity(
              context TEXT, act TEXT, w_trust REAL DEFAULT 0,
              w_ident REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(context,act));
            CREATE TABLE IF NOT EXISTS lead_power(
              context TEXT, holder TEXT, power REAL DEFAULT 0,
              approach REAL DEFAULT 0, persp REAL DEFAULT 1,
              fb_discount REAL DEFAULT 0, ticks INT DEFAULT 0,
              PRIMARY KEY(context,holder));
            CREATE TABLE IF NOT EXISTS lead_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT,
              agent TEXT, kind TEXT, outcome REAL, extremity REAL,
              behaviour REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS lead_params(
              key TEXT PRIMARY KEY, value REAL, n INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _weights(self, db, ctx, head):
        return {r["feature"]: (r["w"], r["w2"]) for r in db.execute(
            "SELECT * FROM lead_proto WHERE context=? AND head=?",
            (str(ctx), head))}

    def _score(self, db, ctx, head, feats):
        w = self._weights(db, ctx, head)
        return _sig(sum(w.get(f, (0, 0))[0] * v
                        + w.get(f, (0, 0))[1] * v * v
                        for f, v in feats.items()))

    def _learn(self, db, ctx, head, feats, target):
        err = target - self._score(db, ctx, head, feats)
        for f, v in feats.items():
            db.execute("INSERT OR IGNORE INTO lead_proto VALUES"
                       "(?,?,?,0,0,0)", (str(ctx), head, str(f)))
            r = db.execute("SELECT * FROM lead_proto WHERE context=? "
                           "AND head=? AND feature=?",
                           (str(ctx), head, str(f))).fetchone()
            lr = 0.5 / (1 + 0.05 * r["n"])
            db.execute("UPDATE lead_proto SET w=w+?,w2=w2+?,n=n+1 "
                       "WHERE context=? AND head=? AND feature=?",
                       (lr * err * v, lr * err * v * v * 0.5,
                        str(ctx), head, str(f)))
        return err

    def _param(self, db, key, default):
        r = db.execute("SELECT value FROM lead_params WHERE key=?",
                       (key,)).fetchone()
        return r["value"] if r else default

    def _set_param(self, db, key, val):
        db.execute("INSERT INTO lead_params VALUES(?,?,1) "
                   "ON CONFLICT(key) DO UPDATE SET value=?,n=n+1",
                   (key, val, val))

    def observe_conferral(self, ctx, agent, feats, conferred):
        with self.lock, self._db() as db:
            self._learn(db, ctx, "emerge", feats,
                        1.0 if conferred else 0.0)
            db.execute("INSERT INTO lead_episodes(context,agent,kind,"
                       "outcome,extremity,behaviour,ts) "
                       "VALUES(?,?,'confer',?,0,0,?)",
                       (str(ctx), str(agent), float(conferred),
                        time.time()))

    def observe_outcome(self, ctx, agent, feats, outcome_delta,
                        behaviour_evidence, self_rating=None):
        with self.lock, self._db() as db:
            self._learn(db, ctx, "effect", feats,
                        _sig(2 * outcome_delta))
            db.execute("INSERT OR IGNORE INTO lead_agents(context,agent) "
                       "VALUES(?,?)", (str(ctx), str(agent)))
            romance = self._param(db, "romance", 0.5)
            raw = romance * abs(outcome_delta)
            credit = outcome_delta * _clip(behaviour_evidence, 0, 1)
            db.execute("UPDATE lead_agents SET charisma=charisma+?,"
                       "credit=credit+?,obs_rate=obs_rate+?,n=n+1,"
                       "self_rate=self_rate+? WHERE context=? AND agent=?",
                       (raw, credit, outcome_delta, self_rating or 0,
                        str(ctx), str(agent)))
            db.execute("INSERT INTO lead_episodes(context,agent,kind,"
                       "outcome,extremity,behaviour,ts) "
                       "VALUES(?,?,'outcome',?,?,?,?)",
                       (str(ctx), str(agent), outcome_delta,
                        abs(outcome_delta), behaviour_evidence,
                        time.time()))
            self._set_param(db, "romance",
                            _clip(romance + 0.05
                                  * (behaviour_evidence - romance), 0, 1))

    def emergence(self, ctx, feats):
        with self._db() as db:
            return self._score(db, ctx, "emerge", feats)

    def effectiveness(self, ctx, feats):
        with self._db() as db:
            return self._score(db, ctx, "effect", feats)

    def divergence(self, ctx, feats):
        return self.emergence(ctx, feats) - self.effectiveness(ctx, feats)

    def agent_state(self, ctx, agent):
        with self._db() as db:
            r = db.execute("SELECT * FROM lead_agents WHERE context=? "
                           "AND agent=?", (str(ctx), str(agent))).fetchone()
            return dict(r) if r else None

    def identity_act(self, ctx, act, amount, trust_delta, ident_delta):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO lead_identity VALUES"
                       "(?,?,0,0,0)", (str(ctx), str(act)))
            r = db.execute("SELECT * FROM lead_identity WHERE context=? "
                           "AND act=?", (str(ctx), str(act))).fetchone()
            lr = 0.5 / (1 + 0.05 * r["n"])
            db.execute("UPDATE lead_identity SET w_trust=w_trust+?,"
                       "w_ident=w_ident+?,n=n+1 WHERE context=? AND act=?",
                       (lr * amount * (trust_delta - r["w_trust"] * amount),
                        lr * amount * (ident_delta - r["w_ident"] * amount),
                        str(ctx), str(act)))

    def identity_paths(self, ctx):
        with self._db() as db:
            return {r["act"]: (r["w_trust"], r["w_ident"])
                    for r in db.execute(
                        "SELECT * FROM lead_identity WHERE context=?",
                        (str(ctx),))}

    def follow_act(self, ctx, leader, member, crit_thinking, engagement,
                   exchange_quality):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO lead_dyads VALUES"
                       "(?,?,?,0,0,0,0)",
                       (str(ctx), str(leader), str(member)))
            r = db.execute("SELECT * FROM lead_dyads WHERE context=? "
                           "AND leader=? AND member=?",
                           (str(ctx), str(leader), str(member))).fetchone()
            n = r["n"] + 1
            db.execute("UPDATE lead_dyads SET quality=quality+?,"
                       "crit=crit+?,engage=engage+?,n=? WHERE context=? "
                       "AND leader=? AND member=?",
                       ((exchange_quality - r["quality"]) / n,
                        (crit_thinking - r["crit"]) / n,
                        (engagement - r["engage"]) / n, n,
                        str(ctx), str(leader), str(member)))

    def dyad(self, ctx, leader, member):
        with self._db() as db:
            r = db.execute("SELECT * FROM lead_dyads WHERE context=? "
                           "AND leader=? AND member=?",
                           (str(ctx), str(leader), str(member))).fetchone()
            return dict(r) if r else None

    def differentiation(self, ctx, leader):
        with self._db() as db:
            qs = [r["quality"] for r in db.execute(
                "SELECT quality FROM lead_dyads WHERE context=? "
                "AND leader=?", (str(ctx), str(leader)))]
        if not qs:
            return dict(mean=0, var=0, harmony=0.5, n=0)
        m = sum(qs) / len(qs)
        var = sum((q - m) ** 2 for q in qs) / len(qs)
        return dict(mean=m, var=var, n=len(qs), harmony=_sig(2 * m - 3 * var))

    def power_tick(self, ctx, holder, power, feedback_received=0.0,
                   pressure=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO lead_power VALUES"
                       "(?,?,0,0,1,0,0)", (str(ctx), str(holder)))
            r = db.execute("SELECT * FROM lead_power WHERE context=? "
                           "AND holder=?",
                           (str(ctx), str(holder))).fetchone()
            decay = 0.03 * power * (1 + pressure)
            persp = _clip(r["persp"] - decay + 0.2 * feedback_received,
                          0, 1)
            approach = _clip(r["approach"] + 0.05 * power
                             - 0.1 * feedback_received, 0, 1)
            fb = _clip(r["fb_discount"] + decay
                       - 0.2 * feedback_received, 0, 1)
            db.execute("UPDATE lead_power SET power=?,approach=?,persp=?,"
                       "fb_discount=?,ticks=ticks+1 WHERE context=? "
                       "AND holder=?",
                       (power, approach, persp, fb,
                        str(ctx), str(holder)))
            return dict(approach=approach, persp=persp, fb_discount=fb)

    def hubris_gap(self, ctx, agent):
        with self._db() as db:
            r = db.execute("SELECT * FROM lead_agents WHERE context=? "
                           "AND agent=?", (str(ctx), str(agent))).fetchone()
            if not r or not r["n"]:
                return 0.0
            return r["self_rate"] / r["n"] - r["obs_rate"] / r["n"]

    def derailment_risk(self, ctx, agent, feats, pressure=0.0,
                        scale_change=0.0):
        with self._db() as db:
            w = self._weights(db, ctx, "effect")
            over = sum(max(0., -w.get(f, (0, 0))[1]) * v * v
                       for f, v in feats.items())
            p = db.execute("SELECT fb_discount FROM lead_power "
                           "WHERE context=? AND holder=?",
                           (str(ctx), str(agent))).fetchone()
            starve = p["fb_discount"] if p else 0.0
        return _sig(over * (1 + pressure + scale_change + starve)
                    + max(0., self.hubris_gap(ctx, agent)) - 0.5)

    def decide_follow(self, ctx, leader, instruction_strength=1.0,
                      truth_conflict=0.0, harm=0.0, delegated_scope=0.0):
        if truth_conflict > 0 or harm > 0:
            return dict(follow=0.0, reason="honesty_gate")
        d = self.differentiation(ctx, leader)
        return dict(follow=_clip(instruction_strength * delegated_scope
                                 * (0.5 + 0.5 * d["mean"]), 0, 1),
                    reason="scoped")

    def stats(self):
        with self._db() as db:
            c = lambda q: db.execute(q).fetchone()[0] or 0
            return dict(episodes=c("SELECT COUNT(*) FROM lead_episodes"),
                        agents=c("SELECT COUNT(*) FROM lead_agents"),
                        dyads=c("SELECT COUNT(*) FROM lead_dyads"),
                        proto_features=c("SELECT COUNT(*) FROM lead_proto"),
                        romance_prior=round(self._param(db, "romance", 0.5), 3),
                        felt_leadership=False)
