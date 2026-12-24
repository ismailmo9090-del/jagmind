"""Emotional granularity / affect differentiation (round 81).

Concepts are discovered numeric prototypes, never words.
Pattern identity separated from intensity (normalised vector).
Negative/positive granularity separate. Split only when outcome
prediction improves (over-granularity guard), threshold learned
from split-gain history. Labeling dampens intensity both
valences, coefficient learned per sign. best_action granularity
benefit vs coarse valence baseline. Differentiation deficit
numeric analogue. Functional analogue only, no felt emotion.
"""
import json, math, sqlite3, threading, time


class GranularityMind:
    def __init__(self, db_path, dim=8):
        self.db_path = db_path
        self.dim = dim
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS gran_proto(
              id INTEGER PRIMARY KEY AUTOINCREMENT, centroid TEXT,
              var TEXT, n INT, sign INT, last REAL);
            CREATE TABLE IF NOT EXISTS gran_episode(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, vec TEXT,
              intensity REAL, proto INT, posterior TEXT, action INT,
              outcome REAL);
            CREATE TABLE IF NOT EXISTS gran_action(
              proto INT, action INT, n INT, mean REAL,
              PRIMARY KEY(proto,action));
            CREATE TABLE IF NOT EXISTS gran_meta(
              k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS gran_split_log(
              ts REAL, parent INT, gain REAL, kept INT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k, default):
        r = db.execute("SELECT v FROM gran_meta WHERE k=?",
                       (k,)).fetchone()
        return r["v"] if r else default

    def _set(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO gran_meta VALUES(?,?)", (k, v))

    @staticmethod
    def _split_vec(vec):
        intensity = math.sqrt(sum(x * x for x in vec)) or 1e-9
        return [x / intensity for x in vec], intensity

    def _protos(self, db, sign=None):
        q = "SELECT id,centroid,var,n,sign FROM gran_proto"
        rows = db.execute(q + (" WHERE sign=?" if sign is not None else ""),
                          (() if sign is None else (sign,))).fetchall()
        return [(r["id"], json.loads(r["centroid"]),
                 json.loads(r["var"]), r["n"], r["sign"]) for r in rows]

    def _posterior(self, db, pattern, sign):
        scored = []
        for pid, cen, var, n, s in self._protos(db, sign):
            d = sum((pattern[j] - cen[j]) ** 2 / (var[j] + 1e-6)
                    for j in range(self.dim))
            scored.append((pid, -0.5 * d + math.log(n + 1), d))
        if not scored:
            return [], 1.0
        m = max(x[1] for x in scored)
        ex = [(p, math.exp(v - m)) for p, v, d in scored]
        tot = sum(v for _, v in ex)
        post = sorted(((p, v / tot) for p, v in ex),
                      key=lambda x: (-x[1], x[0]))
        min_d = min(d for _, _, d in scored)
        return post, 0.5 * min_d - math.log(post[0][1] + 1e-12)

    def observe(self, vec, action=None, outcome=None):
        with self.lock, self._db() as db:
            pattern, intensity = self._split_vec(vec)
            sign = 1 if vec[0] >= 0 else -1
            post, surprise = self._posterior(db, pattern, sign)
            novelty = self._meta(db, "novelty_mean", 1.0)
            if not post or surprise > novelty + self._meta(
                    db, "novelty_sd", 1.0):
                cur = db.execute(
                    "INSERT INTO gran_proto(centroid,var,n,sign,last) "
                    "VALUES(?,?,1,?,?)",
                    (json.dumps(pattern),
                     json.dumps([0.05] * self.dim), sign, time.time()))
                pid = cur.lastrowid
                post = [(pid, 1.0)]
            else:
                pid = post[0][0]
                r = db.execute("SELECT centroid,var,n FROM gran_proto "
                               "WHERE id=?", (pid,)).fetchone()
                cen, var, n = (json.loads(r["centroid"]),
                               json.loads(r["var"]), r["n"])
                lr = min(0.5, (0.2 + surprise) / (n + 1))
                cen = [c + lr * (p - c) for c, p in zip(cen, pattern)]
                var = [v + lr * ((p - c) ** 2 - v)
                       for v, c, p in zip(var, cen, pattern)]
                db.execute("UPDATE gran_proto SET centroid=?,var=?,"
                           "n=n+1,last=? WHERE id=?",
                           (json.dumps(cen), json.dumps(var),
                            time.time(), pid))
            mu = novelty + 0.05 * (surprise - novelty)
            self._set(db, "novelty_mean", mu)
            sd = self._meta(db, "novelty_sd", 1.0)
            self._set(db, "novelty_sd", sd + 0.05 * (abs(surprise - mu)
                                                     - sd))
            db.execute("INSERT INTO gran_episode(ts,vec,intensity,proto,"
                       "posterior,action,outcome) VALUES(?,?,?,?,?,?,?)",
                       (time.time(), json.dumps(pattern), intensity, pid,
                        json.dumps(post), action, outcome))
            if action is not None and outcome is not None:
                self._record_outcome(db, pid, action, outcome)
                self._maybe_split(db, pid)
            return dict(proto=pid, posterior=post, intensity=intensity,
                        surprise=surprise,
                        granularity=self._granularity(db, sign))

    def _record_outcome(self, db, pid, action, outcome):
        r = db.execute("SELECT n,mean FROM gran_action WHERE proto=? "
                       "AND action=?", (pid, action)).fetchone()
        if r:
            n, mean = r["n"] + 1, r["mean"] + (outcome - r["mean"]) / (
                r["n"] + 1)
        else:
            n, mean = 1, outcome
        db.execute("INSERT OR REPLACE INTO gran_action VALUES(?,?,?,?)",
                   (pid, action, n, mean))

    def _maybe_split(self, db, pid):
        eps = db.execute("SELECT vec,action,outcome FROM gran_episode "
                         "WHERE proto=? AND outcome IS NOT NULL",
                         (pid,)).fetchall()
        if len(eps) < 12:
            return
        pts = [(json.loads(r["vec"]), r["action"], r["outcome"])
               for r in eps]
        a0 = pts[0][0]
        b0 = max(pts, key=lambda p: sum((x - y) ** 2
                                        for x, y in zip(p[0], a0)))[0]
        groups = cents = None
        for _ in range(20):
            groups = [[], []]
            for p in pts:
                da = sum((x - y) ** 2 for x, y in zip(p[0], a0))
                dbd = sum((x - y) ** 2 for x, y in zip(p[0], b0))
                groups[0 if da <= dbd else 1].append(p)
            if not all(groups):
                return
            cents = [[sum(p[0][j] for p in g) / len(g)
                      for j in range(self.dim)] for g in groups]
            if cents == [a0, b0]:
                break
            a0, b0 = cents

        def err(grps):
            e = 0.0
            for g in grps:
                by_act = {}
                for _, a, o in g:
                    by_act.setdefault(a, []).append(o)
                best = max(by_act.values(),
                           key=lambda os: sum(os) / len(os))
                mu = sum(best) / len(best)
                e += sum((o - mu) ** 2 for _, a, o in g)
            return e / len(pts)

        gain = err([pts]) - err(groups)
        past = [r["gain"] for r in db.execute(
            "SELECT gain FROM gran_split_log")]
        thresh = (sum(past) / len(past)) if past else 0.0
        kept = int(gain > thresh and gain > 0)
        db.execute("INSERT INTO gran_split_log VALUES(?,?,?,?)",
                   (time.time(), pid, gain, kept))
        if kept:
            sign = db.execute("SELECT sign FROM gran_proto WHERE id=?",
                              (pid,)).fetchone()["sign"]
            for cen, g in zip(cents, groups):
                var = [sum((p[0][j] - cen[j]) ** 2 for p in g) / len(g)
                       for j in range(self.dim)]
                cur = db.execute(
                    "INSERT INTO gran_proto(centroid,var,n,sign,last) "
                    "VALUES(?,?,?,?,?)",
                    (json.dumps(cen), json.dumps(var), len(g), sign,
                     time.time()))
                for _, a, o in g:
                    self._record_outcome(db, cur.lastrowid, a, o)
            db.execute("DELETE FROM gran_proto WHERE id=?", (pid,))
            db.execute("DELETE FROM gran_action WHERE proto=?", (pid,))

    def _granularity(self, db, sign):
        rows = db.execute(
            "SELECT e.posterior FROM gran_episode e JOIN gran_proto p "
            "ON e.proto=p.id WHERE p.sign=? ORDER BY e.id DESC LIMIT 200",
            (sign,)).fetchall()
        if not rows:
            return 0.0
        usage, conf, entropy = {}, 0.0, 0.0
        for r in rows:
            post = json.loads(r["posterior"])
            conf += post[0][1]
            entropy += -sum(p * math.log(p + 1e-12) for _, p in post)
            usage[post[0][0]] = usage.get(post[0][0], 0) + 1
        tot = sum(usage.values())
        eff = math.exp(-sum((c / tot) * math.log(c / tot)
                            for c in usage.values()))
        return eff * (conf / len(rows)) - (entropy / len(rows))

    def granularity(self, sign):
        with self._db() as db:
            return self._granularity(db, sign)

    def commit(self, vec):
        with self._db() as db:
            pattern, intensity = self._split_vec(vec)
            sign = 1 if vec[0] >= 0 else -1
            post, _ = self._posterior(db, pattern, sign)
            if not post:
                return dict(proto=None, intensity=intensity,
                            confidence=0.0)
            k = self._meta(db, f"label_k_{sign}", 0.0)
            return dict(proto=post[0][0], confidence=post[0][1],
                        intensity=intensity * (1 - k * post[0][1]))

    def learn_label_effect(self, sign, pre, post_intensity, confidence):
        if pre <= 0 or confidence <= 0:
            return
        with self.lock, self._db() as db:
            observed_k = max(0.0, (1 - post_intensity / pre) / confidence)
            k = self._meta(db, f"label_k_{sign}", 0.0)
            self._set(db, f"label_k_{sign}", k + 0.1 * (observed_k - k))

    def best_action(self, vec):
        with self._db() as db:
            pattern, _ = self._split_vec(vec)
            sign = 1 if vec[0] >= 0 else -1
            post, _ = self._posterior(db, pattern, sign)
            if not post:
                return None
            pid = post[0][0]
            specific = db.execute(
                "SELECT action,mean FROM gran_action WHERE proto=? "
                "ORDER BY mean DESC LIMIT 1", (pid,)).fetchone()
            coarse = db.execute(
                "SELECT AVG(a.mean) FROM gran_action a JOIN gran_proto p "
                "ON a.proto=p.id WHERE p.sign=?", (sign,)).fetchone()[0]
            if not specific:
                return None
            return dict(action=specific["action"],
                        expected=specific["mean"],
                        granularity_benefit=specific["mean"]
                        - (coarse or 0.0))

    def differentiation_deficit(self):
        with self._db() as db:
            protos = self._protos(db)
            if not protos:
                return 1.0
            mean_var = (sum(sum(v) / self.dim
                            for _, _, v, _, _ in protos) / len(protos))
            return ((1.0 / (1.0 + len(protos))) + mean_var
                    - 0.1 * (self._granularity(db, -1)
                             + self._granularity(db, 1)))

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(episodes=q("SELECT COUNT(*) FROM gran_episode"),
                        prototypes=len(self._protos(db)),
                        granularity_neg=round(self._granularity(db, -1), 3),
                        granularity_pos=round(self._granularity(db, 1), 3),
                        label_k_neg=round(
                            self._meta(db, "label_k_-1", 0.0), 3),
                        label_k_pos=round(
                            self._meta(db, "label_k_1", 0.0), 3),
                        deficit=round(self.differentiation_deficit(), 3),
                        splits_kept=q("SELECT COUNT(*) FROM "
                                      "gran_split_log WHERE kept=1"),
                        felt_emotion=False)
