"""Source monitoring and reality monitoring (round 87).

Subjective attribution from feature evidence (criteria learned),
immutable provenance ledger the attribution layer cannot read;
may_assert_real from ledger only. Imagination inflation measured,
familiarity outlives source recollection, post-event blending,
warning/systematic mode, raw vs calibrated confidence.
Functional analogue only.
"""
import math, sqlite3, threading, time

FEATS = ("perceptual", "contextual", "affective", "semantic",
         "cog_ops", "familiarity", "source_recol")


class SourceMonitorMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS srcm_items(
              id TEXT PRIMARY KEY, true_source TEXT, is_external INTEGER,
              parent_id TEXT, perceptual REAL, contextual REAL,
              affective REAL, semantic REAL, cog_ops REAL,
              familiarity REAL, source_recol REAL,
              imaginings INTEGER DEFAULT 0, exposures INTEGER DEFAULT 0,
              raw_conf REAL DEFAULT 0.5, age REAL DEFAULT 0,
              created REAL);
            CREATE TABLE IF NOT EXISTS srcm_weights(
              source TEXT, feature TEXT, w REAL DEFAULT 0,
              PRIMARY KEY(source, feature));
            CREATE TABLE IF NOT EXISTS srcm_sources(
              source TEXT PRIMARY KEY, hits REAL DEFAULT 1,
              misses REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS srcm_params(
              k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS srcm_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT,
              item_id TEXT, value REAL, ts REAL);
            """)
            for k, v in dict(fam_rate=0.0, src_rate=0.0, warn_gain=0.0,
                             calib_a=1.0, calib_b=0.0,
                             n_learn=0.0).items():
                db.execute("INSERT OR IGNORE INTO srcm_params VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, k):
        return db.execute("SELECT v FROM srcm_params WHERE k=?",
                          (k,)).fetchone()["v"]

    def _setp(self, db, k, v):
        db.execute("UPDATE srcm_params SET v=? WHERE k=?", (v, k))

    def _item(self, db, item_id):
        return db.execute("SELECT * FROM srcm_items WHERE id=?",
                          (str(item_id),)).fetchone()

    def register(self, item_id, true_source, is_external, features,
                 parent_id=None):
        f = {k: float(features.get(k, 0.0)) for k in FEATS}
        with self.lock, self._db() as db:
            db.execute(
                "INSERT INTO srcm_items(id,true_source,is_external,"
                "parent_id,perceptual,contextual,affective,semantic,"
                "cog_ops,familiarity,source_recol,created) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(item_id), str(true_source), int(is_external),
                 parent_id, *[f[k] for k in FEATS], time.time()))
            db.execute("INSERT OR IGNORE INTO srcm_sources(source) "
                       "VALUES(?)", (str(true_source),))
            return str(item_id)

    def add_post_event(self, detail_id, parent_id, supplier, features):
        return self.register(detail_id, supplier, 0, features, parent_id)

    def rehearse_imagined(self, item_id, vividness):
        with self.lock, self._db() as db:
            db.execute("UPDATE srcm_items SET imaginings=imaginings+1,"
                       "perceptual=perceptual+?*(1-perceptual),"
                       "familiarity=familiarity+?*(1-familiarity) "
                       "WHERE id=?",
                       (vividness, vividness, str(item_id)))

    def tick(self, dt, load=0.0):
        with self.lock, self._db() as db:
            fam = math.exp(-dt * self._p(db, "fam_rate"))
            src = math.exp(-dt * self._p(db, "src_rate") * (1.0 + load))
            db.execute("UPDATE srcm_items SET familiarity=familiarity*?,"
                       "source_recol=source_recol*?,age=age+?",
                       (fam, src, dt))

    def _trust(self, db, source):
        r = db.execute("SELECT hits,misses FROM srcm_sources "
                       "WHERE source=?", (str(source),)).fetchone()
        return 0.5 if r is None else r["hits"] / (r["hits"] + r["misses"])

    def feedback(self, item_id, signed_delta, source):
        with self.lock, self._db() as db:
            r = self._item(db, item_id)
            new = min(1.0, max(0.0, r["raw_conf"]
                               + signed_delta * self._trust(db, source)))
            db.execute("UPDATE srcm_items SET raw_conf=? WHERE id=?",
                       (new, str(item_id)))
            return new

    def _attribute(self, db, item_id, candidates, effort=0.0,
                   warned=False):
        r = self._item(db, item_id)
        sys_boost = 1.0 + effort + (self._p(db, "warn_gain")
                                    if warned else 0.0)
        attn = {f: 1.0 for f in FEATS}
        for f in ("cog_ops",):
            attn[f] = sys_boost
        attn["familiarity"] = 1.0 / sys_boost
        scores = {}
        for src in candidates:
            w = {row["feature"]: row["w"] for row in db.execute(
                "SELECT feature,w FROM srcm_weights WHERE source=?",
                (src,))}
            scores[src] = sum(w.get(f, 0.0) * r[f] * attn[f] for f in FEATS)
        m = max(scores.values())
        ex = {s: math.exp(v - m) for s, v in scores.items()}
        z = sum(ex.values())
        return {s: v / z for s, v in ex.items()}

    def attribute(self, item_id, candidates, effort=0.0, warned=False):
        with self._db() as db:
            return self._attribute(db, item_id, candidates, effort, warned)

    def subjective_real(self, item_id, candidates, **kw):
        p = self.attribute(item_id, candidates, **kw)
        return sum(v for s, v in p.items() if candidates[s])

    def report(self, item_id, candidates, **kw):
        with self._db() as db:
            r = self._item(db, item_id)
            subj = sum(v for s, v in self._attribute(
                db, item_id, candidates, **kw).items() if candidates[s])
            c = min(0.999, max(0.001, r["raw_conf"]))
            logit = math.log(c / (1 - c))
            calib = 1 / (1 + math.exp(-(self._p(db, "calib_a") * logit
                                        + self._p(db, "calib_b"))))
            return dict(subjective_p_real=subj,
                        ledger_source=r["true_source"],
                        may_assert_real=bool(r["is_external"]),
                        inflation_risk=subj - (1.0 if r["is_external"]
                                               else 0.0),
                        raw_conf=r["raw_conf"], calibrated_conf=calib)

    def learn(self, item_id, candidates, warned=False):
        with self.lock, self._db() as db:
            r = self._item(db, item_id)
            true = r["true_source"]
            p = self._attribute(db, item_id, candidates, warned=warned)
            n = self._p(db, "n_learn") + 1
            lr = 1.0 / (1.0 + n)
            for src in candidates:
                grad = (1.0 if src == true else 0.0) - p.get(src, 0.0)
                for f in FEATS:
                    db.execute(
                        "INSERT INTO srcm_weights(source,feature,w) "
                        "VALUES(?,?,?) ON CONFLICT(source,feature) "
                        "DO UPDATE SET w=w+excluded.w",
                        (src, f, lr * grad * r[f]))
            correct = 1.0 if max(p, key=p.get) == true else 0.0
            err = r["raw_conf"] - correct
            self._setp(db, "calib_a",
                       max(0.0, self._p(db, "calib_a") - lr * err))
            self._setp(db, "calib_b", self._p(db, "calib_b") - lr * err)
            if not correct and r["age"] > 0:
                self._setp(db, "src_rate", self._p(db, "src_rate")
                           + lr * r["familiarity"])
            self._setp(db, "fam_rate",
                       min(self._p(db, "fam_rate"),
                           self._p(db, "src_rate")))
            if warned and correct:
                self._setp(db, "warn_gain", self._p(db, "warn_gain") + lr)
            self._setp(db, "n_learn", n)
            db.execute("UPDATE srcm_sources SET hits=hits+?,"
                       "misses=misses+? WHERE source=?",
                       (correct, 1 - correct, true))
            return dict(p_true=p.get(true, 0.0), correct=bool(correct))

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(
                items=q("SELECT COUNT(*) FROM srcm_items"),
                external=q("SELECT COUNT(*) FROM srcm_items "
                           "WHERE is_external=1"),
                post_event_details=q("SELECT COUNT(*) FROM srcm_items "
                                     "WHERE parent_id IS NOT NULL"),
                imaginings=q("SELECT COALESCE(SUM(imaginings),0) "
                             "FROM srcm_items"),
                learned_outcomes=int(self._p(db, "n_learn")),
                fam_rate=round(self._p(db, "fam_rate"), 4),
                src_rate=round(self._p(db, "src_rate"), 4),
                warn_gain=round(self._p(db, "warn_gain"), 3),
                mean_raw_conf=round(q(
                    "SELECT COALESCE(AVG(raw_conf),0) FROM srcm_items"), 3))
