"""Autobiographical memory organisation (round 83).

Hierarchy periods -> general events -> specific, emergent from
feature similarity (no age band; bump from novelty/identity/
rehearsal). Generative vs direct involuntary retrieval.
Specificity truncation overgeneral via capture/avoidance/
executive. Self-defining score. Directive/social/self function
utilities learned. Fading affect bias rates learned, sharing/
resolution moderation, unresolved brake. valence_then immutable.
Functional analogue only.
"""
import json, math, sqlite3, threading


class AutobiographicalMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS abm_params(
              k TEXT PRIMARY KEY, v REAL, n INT);
            CREATE TABLE IF NOT EXISTS abm_periods(
              id INTEGER PRIMARY KEY AUTOINCREMENT, centroid TEXT,
              n INT, t_first REAL, t_last REAL);
            CREATE TABLE IF NOT EXISTS abm_general(
              id INTEGER PRIMARY KEY AUTOINCREMENT, period_id INT,
              centroid TEXT, n INT, visits INT DEFAULT 0,
              stops INT DEFAULT 0, avoidance REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS abm_specific(
              id INTEGER PRIMARY KEY AUTOINCREMENT, episode_ref TEXT,
              period_id INT, general_id INT, t REAL, features TEXT,
              valence_then REAL, affect_now REAL, vivid REAL,
              novelty REAL, identity_change REAL,
              distinctiveness REAL, goal_relevance REAL,
              unresolved REAL, rehearsals INT DEFAULT 0,
              sharing REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS abm_links(a INT, b INT, w REAL);
            CREATE TABLE IF NOT EXISTS abm_functions(
              specific_id INT, purpose INT, utility REAL DEFAULT 0,
              n INT DEFAULT 0, PRIMARY KEY(specific_id,purpose));
            CREATE TABLE IF NOT EXISTS abm_retrievals(
              id INTEGER PRIMARY KEY AUTOINCREMENT, specific_id INT,
              general_id INT, mode TEXT, specificity REAL, t REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, k, d=0.5):
        r = db.execute("SELECT v FROM abm_params WHERE k=?",
                       (k,)).fetchone()
        return r["v"] if r else d

    def _learn(self, db, k, target, eta=0.2, d=0.5):
        v = self._p(db, k, d) + eta * (target - self._p(db, k, d))
        db.execute("INSERT INTO abm_params VALUES(?,?,1) "
                   "ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1",
                   (k, v))
        return v

    @staticmethod
    def _cos(a, b):
        dot = sum(a.get(k, 0) * b.get(k, 0) for k in a)
        na = math.sqrt(sum(v * v for v in a.values())) or 1
        nb = math.sqrt(sum(v * v for v in b.values())) or 1
        return dot / (na * nb)

    def _assign(self, db, table, vec, t, period_id=None):
        q = f"SELECT * FROM {table}" + (" WHERE period_id=?"
                                        if period_id else "")
        rows = db.execute(q, (period_id,) if period_id else ()).fetchall()
        best, bs = None, -1
        for r in rows:
            s = self._cos(vec, json.loads(r["centroid"]))
            if s > bs:
                best, bs = r, s
        if best is None or bs < self._p(db, "theta_" + table, 0.35):
            if table == "abm_periods":
                cur = db.execute("INSERT INTO abm_periods(centroid,n,"
                                 "t_first,t_last) VALUES(?,1,?,?)",
                                 (json.dumps(vec), t, t))
            else:
                cur = db.execute("INSERT INTO abm_general(period_id,"
                                 "centroid,n) VALUES(?,?,1)",
                                 (period_id, json.dumps(vec)))
            return cur.lastrowid
        c = json.loads(best["centroid"])
        n = best["n"]
        for k, v in vec.items():
            c[k] = c.get(k, 0) + (v - c.get(k, 0)) / (n + 1)
        db.execute(f"UPDATE {table} SET centroid=?,n=n+1 WHERE id=?",
                   (json.dumps(c), best["id"]))
        if table == "abm_periods":
            db.execute("UPDATE abm_periods SET t_last=MAX(t_last,?) "
                       "WHERE id=?", (t, best["id"]))
        return best["id"]

    def observe(self, episode_ref, t, features, valence,
                goal_relevance=0.0, identity_change=0.0,
                unresolved=0.0):
        with self.lock, self._db() as db:
            priors = db.execute("SELECT id,features FROM abm_specific"
                                ).fetchall()
            sims = [(self._cos(features, json.loads(p["features"])),
                     p["id"]) for p in priors]
            novelty = 1 - max([s for s, _ in sims], default=0.0)
            freq = {}
            for p in priors:
                for k in json.loads(p["features"]):
                    freq[k] = freq.get(k, 0) + 1
            distinct = (sum(1 / (1 + freq.get(k, 0)) for k in features)
                        / len(features) if features else 0)
            pid = self._assign(db, "abm_periods", features, t)
            gid = self._assign(db, "abm_general", features, t, pid)
            vivid = min(1.0, math.sqrt(sum(v * v
                                           for v in features.values())))
            cur = db.execute(
                "INSERT INTO abm_specific(episode_ref,period_id,"
                "general_id,t,features,valence_then,affect_now,vivid,"
                "novelty,identity_change,distinctiveness,goal_relevance,"
                "unresolved) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(episode_ref), pid, gid, t, json.dumps(features),
                 valence, valence, vivid, novelty, identity_change,
                 distinct, goal_relevance, unresolved))
            sid = cur.lastrowid
            for s, oid in sorted(sims, reverse=True)[:3]:
                if s > 0:
                    db.execute("INSERT INTO abm_links VALUES(?,?,?)",
                               (sid, oid, s))
            for purpose in range(3):
                db.execute("INSERT OR IGNORE INTO abm_functions"
                           "(specific_id,purpose) VALUES(?,?)",
                           (sid, purpose))
            return sid

    def _accessibility(self, db, sid, now):
        r = db.execute("SELECT * FROM abm_specific WHERE id=?",
                       (sid,)).fetchone()
        feats = dict(
            novelty=r["novelty"], identity=r["identity_change"],
            distinct=r["distinctiveness"],
            rehearsal=math.log1p(r["rehearsals"] + r["sharing"]),
            concern=r["unresolved"] * r["goal_relevance"],
            recency=math.exp(-max(0, now - r["t"])
                             / self._p(db, "tau", 1000.0)))
        return (sum(self._p(db, "w_" + k, 0.2) * v
                    for k, v in feats.items()), feats)

    def accessibility(self, sid, now):
        with self._db() as db:
            return self._accessibility(db, sid, now)

    def _record(self, db, sid, gid, mode, spec, t):
        db.execute("INSERT INTO abm_retrievals(specific_id,general_id,"
                   "mode,specificity,t) VALUES(?,?,?,?,?)",
                   (sid, gid, mode, spec, t))

    def recall_generative(self, cue, now, purpose=None, executive=1.0):
        with self.lock, self._db() as db:
            gens = db.execute("SELECT * FROM abm_general").fetchall()
            if not gens:
                return None
            g = max(gens, key=lambda r: self._cos(
                cue, json.loads(r["centroid"])))
            capture = g["stops"] / (g["visits"] + 1)
            descend = executive * (1 - capture) * (1 - g["avoidance"])
            db.execute("UPDATE abm_general SET visits=visits+1 WHERE id=?",
                       (g["id"],))
            if descend < self._p(db, "theta_descend", 0.35):
                db.execute("UPDATE abm_general SET stops=stops+1 "
                           "WHERE id=?", (g["id"],))
                self._record(db, None, g["id"], "generative", 0.5, now)
                return dict(level="general", general_id=g["id"],
                            specificity=0.5)
            specs = db.execute("SELECT * FROM abm_specific "
                               "WHERE general_id=?", (g["id"],)).fetchall()

            def score(r):
                s = (self._cos(cue, json.loads(r["features"]))
                     + self._accessibility(db, r["id"], now)[0])
                if purpose is not None:
                    u = db.execute(
                        "SELECT utility FROM abm_functions WHERE "
                        "specific_id=? AND purpose=?",
                        (r["id"], purpose)).fetchone()
                    s += self._p(db, "w_function", 0.5) * (
                        u["utility"] if u else 0)
                return s

            best = max(specs, key=score)
            self._record(db, best["id"], g["id"], "generative", 1.0, now)
            return dict(level="specific", specific_id=best["id"],
                        specificity=1.0)

    def recall_direct(self, cue, now, mood=0.0, diffuse=1.0):
        with self.lock, self._db() as db:
            best, bs = None, -1
            for r in db.execute("SELECT * FROM abm_specific").fetchall():
                overlap = self._cos(cue, json.loads(r["features"]))
                mood_cong = 0.5 + 0.5 * (
                    1 if (mood >= 0) == (r["valence_then"] >= 0) else -1
                ) * min(1, abs(mood))
                recency = math.exp(-max(0, now - r["t"])
                                   / self._p(db, "tau", 1000.0))
                s = (overlap * (0.5 + r["distinctiveness"]) * mood_cong
                     * (0.5 + 0.5 * recency))
                if s > bs:
                    best, bs = r, s
            if best is None or bs * diffuse < self._p(
                    db, "theta_direct", 0.3):
                return None
            self._record(db, best["id"], best["general_id"], "direct",
                         1.0, now)
            return dict(level="specific", specific_id=best["id"],
                        specificity=1.0, activation=bs)

    def report(self, sid, purpose=None, reward=0.0, distress=0.0,
               sharing=0.0, resolution=0.0, affect_now=None, dt=None):
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM abm_specific WHERE id=?",
                           (sid,)).fetchone()
            db.execute("UPDATE abm_specific SET rehearsals=rehearsals+1,"
                       "sharing=sharing+? WHERE id=?", (sharing, sid))
            if purpose is not None:
                u = db.execute("SELECT utility FROM abm_functions WHERE "
                               "specific_id=? AND purpose=?",
                               (sid, purpose)).fetchone()["utility"]
                db.execute("UPDATE abm_functions SET utility=?,n=n+1 "
                           "WHERE specific_id=? AND purpose=?",
                           (u + 0.3 * (reward - u), sid, purpose))
            g = db.execute("SELECT avoidance FROM abm_general WHERE id=?",
                           (r["general_id"],)).fetchone()
            db.execute("UPDATE abm_general SET avoidance=? WHERE id=?",
                       (g["avoidance"] + 0.3 * (distress
                                                - g["avoidance"]),
                        r["general_id"]))
            _, feats = self._accessibility(db, sid, r["t"])
            for k, v in feats.items():
                self._learn(db, "w_" + k,
                            max(-1, min(1, self._p(db, "w_" + k, 0.2)
                                        + 0.05 * (reward - 0.5) * v)),
                            eta=1.0, d=0.2)
            if affect_now is not None and dt:
                ratio = (max(1e-6, abs(affect_now / r["valence_then"]))
                         if r["valence_then"] else 1)
                rate = -math.log(ratio) / dt
                self._learn(db, "fade_pos" if r["valence_then"] > 0
                            else "fade_neg", rate, eta=0.4, d=0.01)
                db.execute("UPDATE abm_specific SET affect_now=? "
                           "WHERE id=?", (affect_now, sid))
            elif sharing or resolution:
                neg = r["valence_then"] < 0
                rate = self._p(db, "fade_neg" if neg else "fade_pos",
                               0.01)
                mod = ((1 + sharing + resolution)
                       * (1 - r["unresolved"] * r["goal_relevance"])
                       if neg else (1 - 0.5 * sharing))
                db.execute("UPDATE abm_specific SET affect_now="
                           "affect_now*? WHERE id=?",
                           (math.exp(-rate * max(0.0, mod)), sid))

    def affect_now(self, sid):
        with self._db() as db:
            return db.execute("SELECT affect_now FROM abm_specific "
                              "WHERE id=?", (sid,)).fetchone()["affect_now"]

    def self_defining(self, limit=10):
        with self._db() as db:
            out = []
            for r in db.execute("SELECT * FROM abm_specific").fetchall():
                deg = db.execute(
                    "SELECT COALESCE(SUM(w),0) s FROM abm_links "
                    "WHERE a=? OR b=?",
                    (r["id"], r["id"])).fetchone()["s"]
                score = (r["vivid"] * abs(r["valence_then"])
                         * (1 + math.log1p(r["rehearsals"])) * (1 + deg)
                         * (0.1 + r["unresolved"] * r["goal_relevance"]))
                out.append((r["id"], score))
            return sorted(out, key=lambda x: -x[1])[:limit]

    def stats(self):
        with self._db() as db:
            c = lambda q: db.execute(q).fetchone()[0] or 0
            og = c("SELECT COUNT(*) FROM abm_retrievals "
                   "WHERE specificity<1")
            tot = c("SELECT COUNT(*) FROM abm_retrievals")
            return dict(periods=c("SELECT COUNT(*) FROM abm_periods"),
                        general_events=c("SELECT COUNT(*) FROM "
                                         "abm_general"),
                        specific=c("SELECT COUNT(*) FROM abm_specific"),
                        retrievals=tot,
                        overgeneral_rate=round(og / tot, 3) if tot else 0,
                        fade_rates_learned=dict(
                            pos=round(self._p(db, "fade_pos", 0.01), 4),
                            neg=round(self._p(db, "fade_neg", 0.01), 4)),
                        top_self_defining=self.self_defining(3))
