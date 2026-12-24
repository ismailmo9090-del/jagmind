"""Social status and hierarchy dynamics (round 74).

Functional analogue: conferred rank ledger per context (voluntary
deference confers more), striving/maintenance/challenge separate
allocations, load interaction rank x stability x control (load
reverses who carries it under instability), loss lambda learned
from effort prospects (not hard-coded), steepness + acyclicity,
legitimacy/mobility beliefs learned, competence/warmth separate
(competition depresses warmth only), differential-cost signal
credibility learned, attention weights, expression inhibition
without competence loss, coalition potential. Opaque IDs only;
never ranks human groups. No felt pride/shame claimed.
"""
import math, sqlite3, threading, time


class StatusMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS stat_contexts(
              context TEXT PRIMARY KEY, churn REAL DEFAULT 0,
              legitimacy REAL DEFAULT .5, mobility REAL DEFAULT .5,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS stat_ranks(
              context TEXT, agent TEXT, score REAL DEFAULT 0,
              competence REAL DEFAULT 0, warmth REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(context,agent));
            CREATE TABLE IF NOT EXISTS stat_deference(
              id INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT,
              giver TEXT, receiver TEXT, amount REAL, cost REAL,
              voluntary REAL, returned REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS stat_prospects(
              id INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT,
              agent TEXT, delta REAL, effort REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS stat_signals(
              id INTEGER PRIMARY KEY AUTOINCREMENT, context TEXT,
              agent TEXT, cost_frac REAL, verified REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS stat_alliances(
              context TEXT, a TEXT, b TEXT, support REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(context,a,b));
            CREATE TABLE IF NOT EXISTS stat_params(
              key TEXT PRIMARY KEY, value REAL, n INT DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _ctx(self, db, c):
        db.execute("INSERT OR IGNORE INTO stat_contexts(context) VALUES(?)",
                   (c,))
        return db.execute("SELECT * FROM stat_contexts WHERE context=?",
                          (c,)).fetchone()

    def _agent(self, db, c, a):
        db.execute("INSERT OR IGNORE INTO stat_ranks(context,agent) "
                   "VALUES(?,?)", (c, str(a)))
        return db.execute("SELECT * FROM stat_ranks WHERE context=? "
                          "AND agent=?", (c, str(a))).fetchone()

    def _param(self, db, k, default=0.0):
        r = db.execute("SELECT value FROM stat_params WHERE key=?",
                       (k,)).fetchone()
        return r["value"] if r else default

    def observe_deference(self, context, giver, receiver, amount,
                          cost=0.0, voluntary=1.0, returned=0.0):
        with self.lock, self._db() as db:
            self._ctx(db, context)
            self._agent(db, context, giver)
            self._agent(db, context, receiver)
            gain = amount * (0.25 + 0.75 * voluntary)
            db.execute("UPDATE stat_ranks SET score=score+?,n=n+1 "
                       "WHERE context=? AND agent=?",
                       (gain, context, str(receiver)))
            db.execute("INSERT INTO stat_deference(context,giver,receiver,"
                       "amount,cost,voluntary,returned,ts) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (context, str(giver), str(receiver), amount, cost,
                        voluntary, returned, time.time()))
            return self._percentile(db, context, receiver)

    def observe_evidence(self, context, agent, competence=None,
                         warmth=None, competition=0.0):
        with self.lock, self._db() as db:
            a = self._agent(db, context, agent)
            lr = 1.0 / (a["n"] + 2)
            comp = (a["competence"] if competence is None else
                    a["competence"] + lr * (competence - a["competence"]))
            warm = a["warmth"]
            if warmth is not None:
                target = max(-1.0, min(1.0, warmth - competition))
                warm = warm + lr * (target - warm)
            db.execute("UPDATE stat_ranks SET competence=?,warmth=?,n=n+1 "
                       "WHERE context=? AND agent=?",
                       (comp, warm, context, str(agent)))
            return dict(competence=comp, warmth=warm)

    def observe_context(self, context, churn=None, mobility_obs=None,
                        legitimacy_obs=None):
        with self.lock, self._db() as db:
            c = self._ctx(db, context)
            lr = 1.0 / (c["n"] + 2)
            ch = c["churn"] if churn is None else c["churn"] + lr * (churn - c["churn"])
            mo = c["mobility"] if mobility_obs is None else c["mobility"] + lr * (mobility_obs - c["mobility"])
            le = c["legitimacy"] if legitimacy_obs is None else c["legitimacy"] + lr * (legitimacy_obs - c["legitimacy"])
            db.execute("UPDATE stat_contexts SET churn=?,mobility=?,"
                       "legitimacy=?,n=n+1 WHERE context=?",
                       (ch, mo, le, context))
            return dict(stability=1.0 / (1.0 + ch), mobility=mo,
                        legitimacy=le)

    def record_prospect(self, context, agent, delta, effort):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO stat_prospects(context,agent,delta,"
                       "effort,ts) VALUES(?,?,?,?,?)",
                       (context, str(agent), delta, effort, time.time()))
            return self._loss_lambda(db)

    def _loss_lambda(self, db):
        def q(sign):
            return db.execute(
                "SELECT AVG(effort/ABS(delta)) FROM stat_prospects "
                f"WHERE delta{sign}0 AND delta!=0").fetchone()[0]
        gain, loss = q(">"), q("<")
        return (loss / gain) if gain and loss else 1.0

    def loss_lambda(self):
        with self._db() as db:
            return self._loss_lambda(db)

    def observe_signal(self, context, agent, cost_frac, verified):
        with self.lock, self._db() as db:
            w = self._param(db, "signal_w", 0.0)
            pred = 1 / (1 + math.exp(-w * cost_frac))
            n = db.execute("SELECT COUNT(*) FROM stat_signals"
                           ).fetchone()[0]
            new_w = w + (verified - pred) * cost_frac / (1 + n * 0.05)
            db.execute("INSERT INTO stat_params(key,value,n) VALUES(?,?,1) "
                       "ON CONFLICT(key) DO UPDATE SET value=?,n=n+1",
                       ("signal_w", new_w, new_w))
            db.execute("INSERT INTO stat_signals(context,agent,cost_frac,"
                       "verified,ts) VALUES(?,?,?,?,?)",
                       (context, str(agent), cost_frac, verified,
                        time.time()))
            return 1 / (1 + math.exp(-new_w * cost_frac))

    def signal_credibility(self, cost_frac):
        with self._db() as db:
            return 1 / (1 + math.exp(
                -self._param(db, "signal_w", 0.0) * cost_frac))

    def observe_support(self, context, a, b, support):
        with self.lock, self._db() as db:
            for x, y in ((a, b), (b, a)):
                db.execute("INSERT INTO stat_alliances VALUES(?,?,?,?,1) "
                           "ON CONFLICT(context,a,b) DO UPDATE SET "
                           "support=support+excluded.support,n=n+1",
                           (context, str(x), str(y), support))

    def _scores(self, db, context):
        return {r["agent"]: r["score"] for r in db.execute(
            "SELECT agent,score FROM stat_ranks WHERE context=?",
            (context,))}

    def _percentile(self, db, context, agent):
        s = self._scores(db, context)
        agent = str(agent)
        if agent not in s or not s:
            return 0.5
        below = sum(v < s[agent] for v in s.values())
        equal = sum(v == s[agent] for v in s.values())
        return (below + 0.5 * equal) / len(s)

    def percentile(self, context, agent):
        with self._db() as db:
            return self._percentile(db, context, agent)

    def _steepness(self, db, context):
        v = list(self._scores(db, context).values())
        if len(v) < 2:
            return 0.0
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / len(v))
        return sd / (abs(m) + 1.0)

    def steepness(self, context):
        with self._db() as db:
            return self._steepness(db, context)

    def stability(self, context):
        with self._db() as db:
            return 1.0 / (1.0 + self._ctx(db, context)["churn"])

    def load(self, context, agent, control=0.5):
        with self._db() as db:
            p = self._percentile(db, context, agent)
            st = 1.0 / (1.0 + self._ctx(db, context)["churn"])
            return ((1 - p) * st * (1 - control)
                    + p * (1 - st) * self._loss_lambda(db))

    def expression(self, context, agent, audience_max_percentile):
        with self._db() as db:
            a = self._agent(db, context, agent)
            p = self._percentile(db, context, agent)
            suppression = min(0.95, max(
                0.0, audience_max_percentile - p)
                * self._steepness(db, context))
            return dict(competence=a["competence"],
                        expressed=a["competence"] * (1 - suppression),
                        suppression=suppression)

    def attention_weights(self, context):
        with self._db() as db:
            s = self._scores(db, context)
            k = 1.0 + self._steepness(db, context)
            w = {a: math.exp(k * (self._percentile(db, context, a) - 0.5))
                 for a in s}
            t = sum(w.values()) or 1.0
            return {a: v / t for a, v in w.items()}

    def allocate(self, context, agent, gain, threat, stake=1.0):
        with self._db() as db:
            c = self._ctx(db, context)
            strive = gain * c["mobility"] * (0.5 + 0.5 * c["legitimacy"])
            maintain = self._loss_lambda(db) * threat * stake
            challenge = (gain * self._steepness(db, context)
                         * (1 - c["legitimacy"]) * (1 - c["mobility"]))
            t = strive + maintain + challenge or 1.0
            return dict(striving=strive / t, maintenance=maintain / t,
                        challenge=challenge / t)

    def coalition_potential(self, context, members, target):
        with self._db() as db:
            pt = self._percentile(db, context, target)
            combined = sum(self._percentile(db, context, m)
                           for m in members)
            support = 0.0
            for i, m in enumerate(members):
                for other in members[i + 1:]:
                    r = db.execute(
                        "SELECT support FROM stat_alliances WHERE context=? "
                        "AND a=? AND b=?",
                        (context, str(m), str(other))).fetchone()
                    support += r["support"] if r else 0.0
            return (combined + support) / (pt + 1.0)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(contexts=q("SELECT COUNT(*) FROM stat_contexts"),
                        agents=q("SELECT COUNT(*) FROM stat_ranks"),
                        deference_events=q(
                            "SELECT COUNT(*) FROM stat_deference"),
                        prospects=q("SELECT COUNT(*) FROM stat_prospects"),
                        signals=q("SELECT COUNT(*) FROM stat_signals"),
                        loss_lambda=round(self._loss_lambda(db), 3),
                        signal_w=round(self._param(db, "signal_w"), 3))
