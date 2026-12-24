"""Prospective memory (round 86).

Event/time/activity triggers, focality geometry, monitoring
allocation with PAM cost, spontaneous vs monitored route,
prospective/retrospective dissociation, implementation binding
by simulation, intention superiority + deactivation/commission
risk, context expectancy learned, criterion learned.
Functional analogue only.
"""
import json, math, sqlite3, threading, uuid


def _cos(a, b):
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return (sum(a.get(k, 0) * v for k, v in b.items()) / (na * nb)
            if na and nb else 0.0)


class ProspectiveMind:
    F = ("bias cue focal distinct salience assoc activation "
         "monitoring context boundary load age").split()

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS pm_intentions(
              id TEXT PRIMARY KEY, action TEXT, kind TEXT, cue TEXT,
              ctx TEXT, activity TEXT, due REAL, value REAL, assoc REAL,
              specificity REAL, residual REAL, deact REAL, alloc REAL,
              status TEXT, created REAL, rehearsals INT, hits INT,
              misses INT, commissions INT, last_x TEXT, last_load REAL);
            CREATE TABLE IF NOT EXISTS pm_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, intention TEXT,
              t REAL, score REAL, outcome REAL);
            CREATE TABLE IF NOT EXISTS pm_contexts(
              centroid TEXT, expectancy REAL, n INT);
            CREATE TABLE IF NOT EXISTS pm_params(k TEXT PRIMARY KEY, v REAL);
            """)
            for k, v in dict(theta=.5, ceiling=1., resource=1.,
                             sal_mean=0., sal_n=0, timing_var=0.,
                             timing_n=0, learn_n=0).items():
                db.execute("INSERT OR IGNORE INTO pm_params VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _g(self, db, k, d=0.):
        r = db.execute("SELECT v FROM pm_params WHERE k=?", (k,)).fetchone()
        return r["v"] if r else d

    def _s(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO pm_params VALUES(?,?)", (k, v))

    def _rows(self, db, status=None):
        q = ("SELECT * FROM pm_intentions"
             + (" WHERE status=?" if status else ""))
        return [dict(r) for r in db.execute(
            q, (status,) if status else ())]

    def _upd(self, db, i, **kw):
        db.execute(f"UPDATE pm_intentions SET "
                   f"{','.join(k + '=?' for k in kw)} WHERE id=?",
                   (*kw.values(), i))

    def _one(self, db, i):
        return [x for x in self._rows(db) if x["id"] == i][0]

    def form(self, action, kind, cue, ctx=None, value=1., due=None,
             activity=None, now=0.):
        assert kind in ("event", "time", "activity")
        with self.lock, self._db() as db:
            cents = [json.loads(r["centroid"]) for r in db.execute(
                "SELECT centroid FROM pm_contexts")]
            spec = 1 - max([max(_cos(cue, c), 0) for c in cents],
                           default=0)
            i = uuid.uuid4().hex
            db.execute("INSERT INTO pm_intentions VALUES"
                       "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (i, str(action), kind, json.dumps(cue),
                        json.dumps(ctx or {}),
                        json.dumps(activity or {}), due, value, 0., spec,
                        0., 0., 0., "active", now, 0, 0, 0, 0, "{}", 0.))
            return i

    def bind_simulate(self, i, cue_sim, action_vec, action_sim):
        with self.lock, self._db() as db:
            r = self._one(db, i)
            gain = (max(_cos(json.loads(r["cue"]), cue_sim), 0)
                    * max(_cos(action_vec, action_sim), 0))
            self._upd(db, i,
                      assoc=r["assoc"] + (1 - r["assoc"]) * gain
                      / math.sqrt(r["rehearsals"] + 1),
                      rehearsals=r["rehearsals"] + 1)

    def _context(self, db, ctx):
        rows = [(json.loads(r["centroid"]), r["expectancy"], r["n"])
                for r in db.execute("SELECT * FROM pm_contexts")]
        agg = db.execute("SELECT COALESCE(SUM(hits),0) h,"
                         "COALESCE(SUM(misses),0) m FROM pm_intentions"
                         ).fetchone()
        base = agg["h"] / (agg["h"] + agg["m"]) if agg["h"] + agg["m"] else .5
        if not rows or not ctx:
            return 0.0, base
        match = max(max(_cos(ctx, c), 0) for c, e, n in rows)
        w = [(max(_cos(ctx, c), 0) * n, e) for c, e, n in rows]
        exp = (sum(a * e for a, e in w) / sum(a for a, e in w)
               if sum(a for a, e in w) else base)
        return match, base * (1 - match) + exp * match

    def _learn_context(self, db, ctx, hit):
        rows = list(db.execute("SELECT rowid,centroid,expectancy,n "
                               "FROM pm_contexts"))
        best = max(rows, key=lambda r: _cos(ctx, json.loads(r["centroid"])),
                   default=None)
        if best and _cos(ctx, json.loads(best["centroid"])) > 0:
            c = json.loads(best["centroid"])
            n = best["n"]
            for k, v in ctx.items():
                c[k] = c.get(k, 0) + (v - c.get(k, 0)) / (n + 1)
            db.execute("UPDATE pm_contexts SET centroid=?,expectancy=?,"
                       "n=? WHERE rowid=?",
                       (json.dumps(c),
                        (best["expectancy"] * n + hit) / (n + 1), n + 1,
                        best["rowid"]))
        else:
            db.execute("INSERT INTO pm_contexts VALUES(?,?,1)",
                       (json.dumps(ctx), float(hit)))

    @staticmethod
    def _activation(r, now):
        age = max(now - r["created"], 0)
        return r["value"] * math.exp(
            -math.log1p(age) / (1 + r["hits"] + r["rehearsals"]))

    def _gate(self, db, r, now, boundary, activity_vec):
        if r["kind"] == "event":
            return 1.0
        if r["kind"] == "activity":
            return (boundary * max(_cos(json.loads(r["activity"]),
                                        activity_vec or {}), 0)
                    if r["activity"] != "{}" else boundary)
        sigma = (math.sqrt(self._g(db, "timing_var"))
                 if self._g(db, "timing_n")
                 else max(abs((r["due"] or now) - r["created"]), 1e-9))
        return math.exp(-((now - (r["due"] or now)) ** 2)
                        / (2 * sigma * sigma))

    def allocate(self, now=0., ctx=None, ongoing=None, load=0.,
                 boundary=0., activity_vec=None):
        with self.lock, self._db() as db:
            return self._allocate(db, now, ctx, ongoing, load, boundary,
                                  activity_vec)

    def _allocate(self, db, now, ctx, ongoing, load, boundary,
                  activity_vec):
        _, expectancy = self._context(db, ctx or {})
        raw = {}
        for r in self._rows(db, "active"):
            focal = max(_cos(json.loads(r["cue"]), ongoing or {}), 0)
            expected = expectancy * self._gate(db, r, now, boundary,
                                               activity_vec)
            raw[r["id"]] = (r["value"] * expected * (1 - focal)
                            * (1 - r["assoc"]))
        total, budget = sum(raw.values()), self._g(db, "resource")
        scale = budget / total if total > budget else 1.0
        out = {}
        for i, v in raw.items():
            self._upd(db, i, alloc=v * scale)
            out[i] = dict(alloc=v * scale, cost=v * scale * (1 + load))
        return out

    def observe(self, features, ongoing=None, ctx=None, now=0., load=0.,
                boundary=0., activity_vec=None):
        with self.lock, self._db() as db:
            allocs = self._allocate(db, now, ctx, ongoing, load,
                                    boundary, activity_vec)
            norm = math.sqrt(sum(v * v for v in features.values()))
            sal = math.log1p(norm / (self._g(db, "sal_mean") or norm or 1))
            cents = [json.loads(r["centroid"]) for r in db.execute(
                "SELECT centroid FROM pm_contexts")]
            distinct = 1 - max([max(_cos(features, c), 0) for c in cents],
                               default=0)
            match, _ = self._context(db, ctx or {})
            theta = self._g(db, "theta")
            out = []
            for r in self._rows(db):
                cue = json.loads(r["cue"])
                act = self._activation(r, now)
                x = dict(bias=1., cue=max(_cos(features, cue), 0),
                         focal=max(_cos(cue, ongoing or {}), 0),
                         distinct=distinct, salience=sal,
                         assoc=r["assoc"] * r["specificity"],
                         activation=act,
                         monitoring=allocs.get(r["id"], {}).get("alloc", 0.),
                         context=match, boundary=boundary, load=-load,
                         age=-math.log1p(max(now - r["created"], 0)))
                p = 1 / (1 + math.exp(-sum(self._g(db, "w_" + f) * x[f]
                                           for f in self.F)))
                score = p * self._gate(db, r, now, boundary, activity_vec)
                mon = self._g(db, "w_monitoring") * x["monitoring"]
                spon = sum(self._g(db, "w_" + f) * x[f]
                           for f in ("cue", "focal", "distinct", "salience"))
                risk = (score * r["residual"] * math.exp(-r["deact"])
                        if r["status"] != "active" else 0.)
                self._upd(db, r["id"], last_x=json.dumps(x),
                          last_load=load)
                out.append(dict(
                    id=r["id"], action=r["action"], status=r["status"],
                    p=p, score=score,
                    retrieved=r["status"] == "active" and score > theta,
                    route="monitored" if mon > spon else "spontaneous",
                    action_recall=r["assoc"] * act,
                    commission_risk=risk,
                    commission_flag=risk > theta,
                    cost=allocs.get(r["id"], {}).get("cost", 0.)))
            n = self._g(db, "sal_n")
            self._s(db, "sal_mean",
                    (self._g(db, "sal_mean") * n + norm) / (n + 1))
            self._s(db, "sal_n", n + 1)
            return sorted(out, key=lambda d: -max(d["score"],
                                                  d["commission_risk"]))

    def feedback(self, i, hit, now=0., ctx=None, x=None,
                 false_alarm=False, timing_error=None):
        with self.lock, self._db() as db:
            r = self._one(db, i)
            x = x if x is not None else json.loads(r["last_x"] or "{}")
            p = 1 / (1 + math.exp(-sum(self._g(db, "w_" + f)
                                       * x.get(f, 0) for f in self.F)))
            step = 1 / math.sqrt(self._g(db, "learn_n") + 1)
            self._s(db, "learn_n", self._g(db, "learn_n") + 1)
            for f in self.F:
                self._s(db, "w_" + f, self._g(db, "w_" + f)
                        + step * ((1. if hit else 0.) - p) * x.get(f, 0))
            theta = self._g(db, "theta")
            if false_alarm:
                self._s(db, "theta", theta + (1 - theta) * step * r["value"])
            elif not hit:
                self._s(db, "theta", theta - theta * step * r["value"])
            self._upd(db, i, hits=r["hits"] + bool(hit),
                      misses=r["misses"] + (not hit))
            if ctx:
                self._learn_context(db, ctx, bool(hit))
            if timing_error is not None:
                n = self._g(db, "timing_n")
                self._s(db, "timing_var",
                        (self._g(db, "timing_var") * n + timing_error ** 2)
                        / (n + 1))
                self._s(db, "timing_n", n + 1)
            if r["alloc"] > 0:
                d = r["alloc"] * step * (1 if hit else -r["last_load"])
                self._s(db, "ceiling", max(self._g(db, "ceiling") + d, 0.))
            db.execute("INSERT INTO pm_events(intention,t,score,outcome) "
                       "VALUES(?,?,?,?)",
                       (i, now, p, 1. if hit else 0.))

    def complete(self, i, now=0.):
        with self.lock, self._db() as db:
            r = self._one(db, i)
            res = self._activation(r, now)
            self._upd(db, i, status="done", residual=res,
                      deact=res + r["value"] / (1 + r["commissions"]),
                      alloc=0.)

    def cancel(self, i, now=0.):
        with self.lock, self._db() as db:
            r = self._one(db, i)
            res = self._activation(r, now)
            self._upd(db, i, status="cancelled", residual=res,
                      deact=res * r["assoc"], alloc=0.)

    def withhold(self, i):
        with self.lock, self._db() as db:
            r = self._one(db, i)
            self._upd(db, i, deact=r["deact"]
                      + 1 / math.sqrt(r["commissions"] + 1))

    def accessibility(self, features, now=0.):
        with self._db() as db:
            tot = 0.
            for r in self._rows(db):
                ov = max(_cos(features, json.loads(r["cue"])), 0)
                tot += ((self._activation(r, now)
                         if r["status"] == "active"
                         else r["residual"] - r["deact"]) * ov)
            return tot

    def next_check(self, i, now=0.):
        with self._db() as db:
            r = self._one(db, i)
            if r["due"] is None or now >= r["due"]:
                return 0.
            sigma = (math.sqrt(self._g(db, "timing_var"))
                     if self._g(db, "timing_n")
                     else abs(r["due"] - r["created"]))
            return min(sigma, r["due"] - now) / (1 + r["value"]
                                                 + r["alloc"])

    def stats(self):
        with self._db() as db:
            rows = self._rows(db)
            h = sum(r["hits"] for r in rows)
            m = sum(r["misses"] for r in rows)
            return dict(
                intentions=len(rows),
                active=sum(r["status"] == "active" for r in rows),
                done=sum(r["status"] == "done" for r in rows),
                by_kind={k: sum(r["kind"] == k for r in rows)
                         for k in ("event", "time", "activity")},
                hits=h, misses=m,
                hit_rate=round(h / (h + m), 3) if h + m else None,
                commissions=sum(r["commissions"] for r in rows),
                theta=round(self._g(db, "theta"), 3),
                contexts=db.execute("SELECT COUNT(*) FROM pm_contexts"
                                    ).fetchone()[0],
                weights={f: round(self._g(db, "w_" + f), 3)
                         for f in self.F})
