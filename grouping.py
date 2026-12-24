"""Perceptual grouping and object perception (round 84).

Learned Gestalt cue weights, figureness posterior, object files
with occlusion existence decay learned, resource competition
precision, detection (change/inattentional) learned, constancy
nuisance correction, ensemble channel. Numeric only.
Functional analogue only.
"""
import json, math, sqlite3, threading, time


def _sig(z):
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))


def _dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


class GroupingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS grp_cue(
              cue_idx INTEGER PRIMARY KEY, weight REAL, log_scale REAL,
              n INTEGER, pos INTEGER, neg INTEGER);
            CREATE TABLE IF NOT EXISTS grp_figcue(
              cue_idx INTEGER PRIMARY KEY, weight REAL, n INTEGER);
            CREATE TABLE IF NOT EXISTS grp_file(
              id INTEGER PRIMARY KEY AUTOINCREMENT, x REAL, y REAL,
              vx REAL, vy REAL, feat_json TEXT, existence REAL,
              uncertainty REAL, strength REAL, last_t REAL,
              occluded_steps INTEGER);
            CREATE TABLE IF NOT EXISTS grp_const(
              channel INTEGER PRIMARY KEY, coeff_json TEXT,
              resid_var REAL, n INTEGER);
            CREATE TABLE IF NOT EXISTS grp_ensemble(
              channel INTEGER PRIMARY KEY, mean REAL, var REAL,
              hist_json TEXT, n INTEGER, precision REAL);
            CREATE TABLE IF NOT EXISTS grp_event(
              id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL,
              kind_code INTEGER, magnitude REAL, attention_share REAL,
              detected INTEGER, outcome INTEGER);
            CREATE TABLE IF NOT EXISTS grp_meta(k TEXT PRIMARY KEY, v REAL);
            """)
            for i in range(7):
                db.execute("INSERT OR IGNORE INTO grp_cue VALUES"
                           "(?,0,0,0,0,0)", (i,))
            for i in range(6):
                db.execute("INSERT OR IGNORE INTO grp_figcue VALUES"
                           "(?,0,0)", (i,))
            for k, v in [("resource", 1.0), ("detect0", 0.0),
                         ("detect_att", 0.0), ("detect_mag", 0.0),
                         ("occ_decay", 0.0), ("vanish_decay", 0.0),
                         ("scenes", 0.0), ("group_correct", 0.0),
                         ("group_total", 0.0)]:
                db.execute("INSERT OR IGNORE INTO grp_meta VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _meta(self, db, k):
        return db.execute("SELECT v FROM grp_meta WHERE k=?",
                          (k,)).fetchone()["v"]

    def _setmeta(self, db, k, v):
        db.execute("UPDATE grp_meta SET v=? WHERE k=?", (v, k))

    @staticmethod
    def _cues(a, b):
        d = _dist(a[:2], b[:2])
        fd = _dist(a[4:10], b[4:10])
        vd = _dist(a[2:4], b[2:4])
        align = abs(a[2] * b[2] + a[3] * b[3]) / (
            math.hypot(a[2], a[3]) * math.hypot(b[2], b[3]) + 1e-9)
        return [math.exp(-d), math.exp(-fd), math.exp(-vd), align,
                min(a[11], b[11]), min(a[15], b[15]),
                math.exp(-abs(a[10] - b[10]))]

    def _affinity(self, db, a, b):
        cues = self._cues(a, b)
        z = 0.0
        rows = db.execute("SELECT * FROM grp_cue ORDER BY cue_idx"
                          ).fetchall()
        for cue, row in zip(cues, rows):
            z += row["weight"] * (cue * math.exp(row["log_scale"]) - 0.5)
        return _sig(z), cues

    def affinity(self, a, b):
        with self._db() as db:
            return self._affinity(db, a, b)[0]

    def learn_pair(self, a, b, same_object, lr=0.3):
        with self.lock, self._db() as db:
            p, cues = self._affinity(db, a, b)
            err = float(same_object) - p
            for i, cue in enumerate(cues):
                db.execute("UPDATE grp_cue SET weight=weight+?,n=n+1,"
                           "pos=pos+?,neg=neg+? WHERE cue_idx=?",
                           (lr * err * (cue - 0.5), int(same_object),
                            int(not same_object), i))
            self._setmeta(db, "group_total",
                          self._meta(db, "group_total") + 1)
            self._setmeta(db, "group_correct",
                          self._meta(db, "group_correct")
                          + float((p > 0.5) == bool(same_object)))
            return p

    def group(self, elements):
        n = len(elements)
        parent = list(range(n))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        with self._db() as db:
            for i in range(n):
                for j in range(i + 1, n):
                    if self._affinity(db, elements[i],
                                      elements[j])[0] > 0.5:
                        parent[find(j)] = find(i)
        out = {}
        for i in range(n):
            out.setdefault(find(i), []).append(i)
        return list(out.values())

    @staticmethod
    def _figcues(e):
        return [1.0 / (1.0 + e[10]), e[11], e[12], e[13], e[14], e[15]]

    def _figureness(self, db, e):
        rows = db.execute("SELECT weight FROM grp_figcue ORDER BY cue_idx"
                          ).fetchall()
        return _sig(sum(r["weight"] * (c - 0.5)
                        for r, c in zip(rows, self._figcues(e))))

    def figureness(self, e):
        with self._db() as db:
            return self._figureness(db, e)

    def learn_figure(self, e, is_figure, lr=0.3):
        with self.lock, self._db() as db:
            err = float(is_figure) - self._figureness(db, e)
            for i, c in enumerate(self._figcues(e)):
                db.execute("UPDATE grp_figcue SET weight=weight+?,n=n+1 "
                           "WHERE cue_idx=?", (lr * err * (c - 0.5), i))

    def _distal(self, db, feat, nuisance):
        out = []
        for ch, x in enumerate(feat):
            row = db.execute("SELECT coeff_json FROM grp_const "
                             "WHERE channel=?", (ch,)).fetchone()
            coeff = (json.loads(row["coeff_json"]) if row
                     else [0.0] * len(nuisance))
            out.append(x - sum(c * n for c, n in zip(coeff, nuisance)))
        return out

    def distal(self, feat, nuisance):
        with self._db() as db:
            return self._distal(db, feat, nuisance)

    def learn_constancy(self, feat_a, nuis_a, feat_b, nuis_b, lr=0.05):
        with self.lock, self._db() as db:
            da = self._distal(db, feat_a, nuis_a)
            dbv = self._distal(db, feat_b, nuis_b)
            for ch, (x, y) in enumerate(zip(da, dbv)):
                row = db.execute("SELECT coeff_json,n FROM grp_const "
                                 "WHERE channel=?", (ch,)).fetchone()
                coeff = (json.loads(row["coeff_json"]) if row
                         else [0.0] * len(nuis_a))
                dn = [u - v for u, v in zip(nuis_a, nuis_b)]
                coeff = [c + lr * (x - y) * d for c, d in zip(coeff, dn)]
                db.execute("INSERT OR REPLACE INTO grp_const VALUES"
                           "(?,?,?,?)",
                           (ch, json.dumps(coeff), (x - y) ** 2,
                            (row["n"] + 1 if row else 1)))

    def observe(self, elements, nuisance, attention_mask, load):
        groups = self.group(elements)
        with self.lock, self._db() as db:
            if elements:
                att = sum(attention_mask) / max(1, len(elements))
                for ch in range(6):
                    vals = [e[4 + ch] for e in elements]
                    mean = sum(vals) / len(vals)
                    var = sum((v - mean) ** 2 for v in vals) / len(vals)
                    hist = [0] * 10
                    for v in vals:
                        hist[max(0, min(9, int(v * 10)))] += 1
                    db.execute("INSERT OR REPLACE INTO grp_ensemble "
                               "VALUES(?,?,?,?,?,?)",
                               (ch, mean, var, json.dumps(hist),
                                len(vals), att))
            shares = [max(0.0, m) for m in attention_mask]
            total = sum(shares) + 1e-9
            resource = self._meta(db, "resource")
            files = []
            for idx, e in enumerate(elements):
                share = shares[idx] / total if idx < len(shares) else 0.0
                precision = resource * share / (1.0 + load)
                feat = self._distal(db, e[4:10], nuisance)
                fig = self._figureness(db, e)
                cur = db.execute(
                    "INSERT INTO grp_file(x,y,vx,vy,feat_json,existence,"
                    "uncertainty,strength,last_t,occluded_steps) "
                    "VALUES(?,?,?,?,?,?,?,?,?,0)",
                    (e[0], e[1], e[2], e[3], json.dumps(feat), fig,
                     1.0 / (precision + 1e-9), precision, time.time()))
                files.append(dict(id=cur.lastrowid, figureness=fig,
                                  precision=precision, distal=feat,
                                  attention_share=share))
            self._setmeta(db, "scenes", self._meta(db, "scenes") + 1)
            ens = [dict(r) for r in db.execute(
                "SELECT * FROM grp_ensemble")]
            return dict(groups=groups, files=files, ensemble=ens)

    def occlude_step(self, file_id, occlusion_consistency, dt=1.0):
        with self.lock, self._db() as db:
            row = db.execute("SELECT * FROM grp_file WHERE id=?",
                             (file_id,)).fetchone()
            rate = (occlusion_consistency
                    * _sig(self._meta(db, "occ_decay"))
                    + (1 - occlusion_consistency)
                    * _sig(self._meta(db, "vanish_decay")))
            existence = row["existence"] * math.exp(-rate * dt)
            x, y = row["x"] + row["vx"] * dt, row["y"] + row["vy"] * dt
            unc = row["uncertainty"] + dt * (1.0 + abs(row["vx"])
                                             + abs(row["vy"]))
            db.execute("UPDATE grp_file SET x=?,y=?,existence=?,"
                       "uncertainty=?,occluded_steps=occluded_steps+1 "
                       "WHERE id=?", (x, y, existence, unc, file_id))
            return dict(existence=existence, predicted=[x, y],
                        uncertainty=unc)

    def learn_occlusion(self, occlusion_consistency, reappeared, lr=0.3):
        with self.lock, self._db() as db:
            key = ("occ_decay" if occlusion_consistency > 0.5
                   else "vanish_decay")
            self._setmeta(db, key, self._meta(db, key)
                          + lr * (0.5 - float(reappeared)))

    def detection_probability(self, magnitude, attention_share, load):
        with self._db() as db:
            return _sig(self._meta(db, "detect0")
                        + self._meta(db, "detect_att") * attention_share
                        + self._meta(db, "detect_mag") * magnitude - load)

    def learn_detection(self, magnitude, attention_share, load,
                        detected, lr=0.3):
        with self.lock, self._db() as db:
            p = _sig(self._meta(db, "detect0")
                     + self._meta(db, "detect_att") * attention_share
                     + self._meta(db, "detect_mag") * magnitude - load)
            err = float(detected) - p
            self._setmeta(db, "detect0",
                          self._meta(db, "detect0") + lr * err)
            self._setmeta(db, "detect_att",
                          self._meta(db, "detect_att")
                          + lr * err * attention_share)
            self._setmeta(db, "detect_mag",
                          self._meta(db, "detect_mag")
                          + lr * err * magnitude)
            db.execute("INSERT INTO grp_event(t,kind_code,magnitude,"
                       "attention_share,detected,outcome) "
                       "VALUES(?,?,?,?,?,?)",
                       (time.time(), 0, magnitude, attention_share,
                        int(p > 0.5), int(detected)))
            return p

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            total = self._meta(db, "group_total")
            return dict(
                scenes=int(self._meta(db, "scenes")),
                files=q("SELECT COUNT(*) FROM grp_file"),
                mean_existence=round(q(
                    "SELECT COALESCE(AVG(existence),0) FROM grp_file"), 3),
                group_accuracy=round(
                    self._meta(db, "group_correct") / total, 3)
                if total else 0.0,
                cue_weights=[round(r["weight"], 3) for r in db.execute(
                    "SELECT weight FROM grp_cue ORDER BY cue_idx")],
                resource=round(self._meta(db, "resource"), 3),
                ensemble_channels=q("SELECT COUNT(*) FROM grp_ensemble"),
                events=q("SELECT COUNT(*) FROM grp_event"))
