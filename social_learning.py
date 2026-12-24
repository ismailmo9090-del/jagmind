"""Social learning, imitation, prestige bias (round 69).

Learned when/who/how-faithfully to copy; all weights zero-start,
moved only by lived payoff advantage over own individual-learning
baseline per domain. Prestige (freely conferred deference cues)
and dominance (coerced compliance cues) are separate features
with separately learned weights -- attention alone distinguishes
neither. Overimitation emerges: untested demonstrated steps
retained under stakes, pruned only on lived ablation evidence
weighed against measured cost. Fidelity is a continuous
per-domain learned parameter; variant lineage recorded so
ratchet/slippage is measurable and best-so-far stays retrievable.
Copy arm always compared against individual arm with UCB;
negative copy advantage triggers critical-learner fallback.
Demonstrator shown-vs-lived calibration and staleness tracked.
Functional analogue only.
"""
import math, sqlite3, threading, time

FEATURES = ["uncertainty", "dissatisfaction", "success_gap", "similarity",
            "experience_gap", "prestige", "dominance", "staleness"]


class SocialLearningMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sl_weights(
              domain TEXT, feature TEXT, w REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(domain,feature));
            CREATE TABLE IF NOT EXISTS sl_arms(
              domain TEXT, arm TEXT, mean REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(domain,arm));
            CREATE TABLE IF NOT EXISTS sl_fidelity(
              domain TEXT PRIMARY KEY, logit REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sl_models(
              model_id TEXT, domain TEXT, shown REAL DEFAULT 0,
              lived REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(model_id,domain));
            CREATE TABLE IF NOT EXISTS sl_steps(
              domain TEXT, step_id TEXT, alpha REAL DEFAULT 1,
              beta REAL DEFAULT 1, cost REAL DEFAULT 0,
              PRIMARY KEY(domain,step_id));
            CREATE TABLE IF NOT EXISTS sl_variants(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT,
              parent INT, generation INT, edit REAL, payoff REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS sl_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT,
              model_id TEXT, arm TEXT, payoff REAL, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _w(self, db, domain):
        rows = dict(db.execute("SELECT feature,w FROM sl_weights "
                               "WHERE domain=?", (domain,)))
        return {f: rows.get(f, 0.0) for f in FEATURES}

    def _arm(self, db, domain, arm):
        r = db.execute("SELECT mean,n FROM sl_arms WHERE domain=? AND arm=?",
                       (domain, arm)).fetchone()
        return (r["mean"], r["n"]) if r else (0.0, 0)

    def calibration(self, model_id, domain):
        with self._db() as db:
            r = db.execute("SELECT shown,lived,n FROM sl_models "
                           "WHERE model_id=? AND domain=?",
                           (model_id, domain)).fetchone()
            return (r["lived"] - r["shown"]) if r and r["n"] else 0.0

    def copy_score(self, domain, x):
        with self._db() as db:
            w = self._w(db, domain)
        return sum(w[f] * x.get(f, 0.0) for f in FEATURES)

    def decide(self, domain, candidates):
        with self._db() as db:
            total = sum(self._arm(db, domain, a)[1]
                        for a in ("copy", "individual")) + 1

            def ucb(arm):
                mean, n = self._arm(db, domain, arm)
                return mean + math.sqrt(math.log(total + 1) / (n + 1))

            w = self._w(db, domain)
            score = lambda c: sum(w[f] * c["features"].get(f, 0.0)
                                  for f in FEATURES)
            best = max(candidates, key=score, default=None)
            if best is None:
                return ("individual", None)
            copy_val = ucb("copy") + score(best)
            return (("copy", best) if copy_val >= ucb("individual")
                    else ("individual", None))

    def record_outcome(self, domain, arm, payoff, model_id=None,
                       features=None, shown_payoff=None, fidelity_used=None):
        with self.lock, self._db() as db:
            adv = payoff - self._arm(db, domain, "individual")[0]
            db.execute("INSERT INTO sl_arms VALUES(?,?,?,1) "
                       "ON CONFLICT(domain,arm) DO UPDATE SET "
                       "mean=mean+(?-mean)/(n+1),n=n+1",
                       (domain, arm, payoff, payoff))
            if arm == "copy" and features:
                for f in FEATURES:
                    cur = db.execute("SELECT w,n FROM sl_weights "
                                     "WHERE domain=? AND feature=?",
                                     (domain, f)).fetchone()
                    w0, n0 = (cur["w"], cur["n"]) if cur else (0.0, 0)
                    eta = 1.0 / (1 + n0)
                    new = w0 + eta * adv * features.get(f, 0.0)
                    db.execute("INSERT INTO sl_weights VALUES(?,?,?,1) "
                               "ON CONFLICT(domain,feature) DO UPDATE SET "
                               "w=?,n=n+1", (domain, f, new, new))
                if model_id is not None and shown_payoff is not None:
                    db.execute("INSERT INTO sl_models VALUES(?,?,?,?,1) "
                               "ON CONFLICT(model_id,domain) DO UPDATE SET "
                               "shown=shown+(?-shown)/(n+1),"
                               "lived=lived+(?-lived)/(n+1),n=n+1",
                               (model_id, domain, shown_payoff, payoff,
                                shown_payoff, payoff))
                if fidelity_used is not None:
                    r = db.execute("SELECT logit,n FROM sl_fidelity "
                                   "WHERE domain=?", (domain,)).fetchone()
                    logit, n0 = (r["logit"], r["n"]) if r else (0.0, 0)
                    f_now = 1 / (1 + math.exp(-logit))
                    step = adv * (fidelity_used - f_now) / (1 + n0)
                    db.execute("INSERT INTO sl_fidelity VALUES(?,?,1) "
                               "ON CONFLICT(domain) DO UPDATE SET "
                               "logit=logit+?,n=n+1",
                               (domain, logit + step, step))
            db.execute("INSERT INTO sl_events(domain,model_id,arm,payoff,ts) "
                       "VALUES(?,?,?,?,?)",
                       (domain, model_id, arm, payoff, time.time()))
            return adv

    def fidelity(self, domain):
        with self._db() as db:
            r = db.execute("SELECT logit FROM sl_fidelity WHERE domain=?",
                           (domain,)).fetchone()
            return 1 / (1 + math.exp(-(r["logit"] if r else 0.0)))

    def encode_sequence(self, domain, step_ids, costs=None):
        with self.lock, self._db() as db:
            for s in step_ids:
                db.execute("INSERT OR IGNORE INTO sl_steps VALUES"
                           "(?,?,1,1,?)",
                           (domain, s, (costs or {}).get(s, 0.0)))

    def retain_step(self, domain, step_id, stakes):
        with self._db() as db:
            r = db.execute("SELECT alpha,beta,cost FROM sl_steps "
                           "WHERE domain=? AND step_id=?",
                           (domain, step_id)).fetchone()
            if not r:
                return True
            return (r["alpha"] / (r["alpha"] + r["beta"])) * stakes > r["cost"]

    def record_ablation(self, domain, step_id, omitted, succeeded,
                        cost=0.0):
        col = "beta" if (omitted and succeeded) else "alpha"
        with self.lock, self._db() as db:
            db.execute(f"UPDATE sl_steps SET {col}={col}+1,cost=? "
                       "WHERE domain=? AND step_id=?",
                       (cost, domain, step_id))

    def register_variant(self, domain, payoff, parent=None, edit=0.0):
        with self.lock, self._db() as db:
            gen = 0
            if parent is not None:
                r = db.execute("SELECT generation FROM sl_variants "
                               "WHERE id=?", (parent,)).fetchone()
                gen = (r["generation"] + 1) if r else 0
            cur = db.execute("INSERT INTO sl_variants(domain,parent,"
                             "generation,edit,payoff,ts) VALUES(?,?,?,?,?,?)",
                             (domain, parent, gen, edit, payoff, time.time()))
            return cur.lastrowid

    def ratchet_baseline(self, domain):
        with self._db() as db:
            r = db.execute("SELECT id,payoff FROM sl_variants "
                           "WHERE domain=? ORDER BY payoff DESC LIMIT 1",
                           (domain,)).fetchone()
            return (r["id"], r["payoff"]) if r else None

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            domains = [r[0] for r in db.execute(
                "SELECT DISTINCT domain FROM sl_events")]
            events = q("SELECT COUNT(*) FROM sl_events")
            return {"events": events,
                    "copy_rate": round(q(
                        "SELECT COUNT(*) FROM sl_events WHERE arm='copy'")
                        / max(1, events), 3),
                    "weights": {d: {k: round(v, 3) for k, v in
                                    self._w(db, d).items()}
                                for d in domains},
                    "fidelity": {d: round(self.fidelity(d), 3)
                                 for d in domains},
                    "steps_tracked": q("SELECT COUNT(*) FROM sl_steps"),
                    "variants": q("SELECT COUNT(*) FROM sl_variants"),
                    "max_chain_generation": q(
                        "SELECT COALESCE(MAX(generation),0) "
                        "FROM sl_variants")}
