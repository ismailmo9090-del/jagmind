"""Emotional contagion and mimicry (round 92).

Numeric affect vectors [pos,neg,arousal]; felt_emotion False.
Coupling learned per sender/context/channel/dimension/route;
mimicry expression separate, feedback gain learned capped;
text zeroes primitive; labour dissonance load; synchrony vs
regulation dissociable. Functional analogue only.
"""
import json, math, sqlite3, threading


def _clamp(v):
    return [min(1.0, max(0.0, float(x))) for x in v]


def _norm(v):
    return math.sqrt(sum(x * x for x in v))


class ContagionMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS contag_state(
              id INTEGER PRIMARY KEY, vec TEXT, expr TEXT,
              load REAL, w_fb REAL);
            CREATE TABLE IF NOT EXISTS contag_coupling(
              sender TEXT, context TEXT, channel TEXT, route TEXT,
              dim INTEGER, k REAL, n INTEGER,
              PRIMARY KEY(sender,context,channel,route,dim));
            CREATE TABLE IF NOT EXISTS contag_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT,
              context TEXT, channel TEXT, pred TEXT, diff TEXT,
              gates TEXT, expr_delta TEXT, actual TEXT);
            """)
            row = db.execute("SELECT * FROM contag_state WHERE id=1"
                             ).fetchone()
            if row is None:
                self.vec, self.expr = [0.0] * 3, [0.0] * 3
                self.load, self.w_fb = 0.0, 0.0
                self._save(db)
            else:
                self.vec = json.loads(row["vec"])
                self.expr = json.loads(row["expr"])
                self.load, self.w_fb = row["load"], row["w_fb"]
        self._eps = {}

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _save(self, db):
        db.execute("INSERT OR REPLACE INTO contag_state VALUES"
                   "(1,?,?,?,?)",
                   (json.dumps(self.vec), json.dumps(self.expr),
                    self.load, self.w_fb))

    def set_state(self, vec, expr=None, load=None):
        with self.lock, self._db() as db:
            self.vec = _clamp(vec)
            if expr is not None:
                self.expr = _clamp(expr)
            if load is not None:
                self.load = max(0.0, float(load))
            self._save(db)

    def _k(self, db, sender, context, channel, route):
        k = [0.0, 0.0, 0.0]
        for r in db.execute(
                "SELECT dim,k FROM contag_coupling WHERE sender=? "
                "AND context=? AND channel=? AND route=?",
                (str(sender), str(context), str(channel), route)):
            k[r["dim"]] = r["k"]
        return k

    def _set_k(self, db, sender, context, channel, route, dim, val):
        val = min(0.9, max(-0.6, val))
        db.execute("INSERT INTO contag_coupling VALUES(?,?,?,?,?,?,1) "
                   "ON CONFLICT(sender,context,channel,route,dim) "
                   "DO UPDATE SET k=excluded.k,n=n+1",
                   (str(sender), str(context), str(channel), route, dim,
                    val))

    def expose(self, sender, context, channel, s_vec, s_expr=None,
               attention=1.0, interdep=0.0, perspective=0.0,
               appraisal=0.0, source_clarity=0.0, expr_signal=1.0):
        with self.lock, self._db() as db:
            s_vec = _clamp(s_vec)
            diff = [s_vec[i] - self.vec[i] for i in range(3)]
            g_prim = attention * (0.5 + 0.5 * interdep) * expr_signal
            g_consc = perspective * appraisal / (1.0 + self.load)
            kp = self._k(db, sender, context, channel, "prim")
            kc = self._k(db, sender, context, channel, "consc")
            if s_expr is not None:
                e_delta = [0.35 * attention * expr_signal
                           * (_clamp(s_expr)[i] - self.expr[i])
                           for i in range(3)]
            else:
                e_delta = [0.0, 0.0, 0.0]
            prim = [kp[i] * g_prim * diff[i] for i in range(3)]
            consc = [kc[i] * g_consc * diff[i] for i in range(3)]
            delta = [prim[i] + consc[i] + self.w_fb * e_delta[i]
                     for i in range(3)]
            self.vec = _clamp([self.vec[i] + delta[i] for i in range(3)])
            self.expr = _clamp([self.expr[i] + e_delta[i]
                                for i in range(3)])
            cur = db.execute(
                "INSERT INTO contag_episodes(sender,context,channel,"
                "pred,diff,gates,expr_delta) VALUES(?,?,?,?,?,?,?)",
                (str(sender), str(context), str(channel),
                 json.dumps(self.vec), json.dumps(diff),
                 json.dumps([g_prim, g_consc]), json.dumps(e_delta)))
            ep = cur.lastrowid
            self._eps[ep] = (sender, context, channel, list(self.vec),
                             diff, g_prim, g_consc, e_delta)
            mag = _norm(delta)
            self._save(db)
            return dict(episode=ep, vec=list(self.vec),
                        expr=list(self.expr), delta=delta,
                        prim_delta=prim, consc_delta=consc,
                        expr_delta=e_delta,
                        contagion_index=mag * (1.0 - source_clarity),
                        empathy_index=mag * source_clarity * perspective,
                        felt_emotion=False)

    def observe_outcome(self, episode, actual):
        with self.lock, self._db() as db:
            (sender, context, channel, pred, diff, gp, gc,
             e_delta) = self._eps.pop(episode)
            actual = _clamp(actual)
            err = [actual[i] - pred[i] for i in range(3)]
            for route, g in (("prim", gp), ("consc", gc)):
                if g <= 0:
                    continue
                k = self._k(db, sender, context, channel, route)
                for i in range(3):
                    k[i] += 0.6 * g * err[i] * diff[i] / (diff[i] ** 2
                                                          + 0.05)
                    self._set_k(db, sender, context, channel, route, i,
                                k[i])
            denom = sum(x * x for x in e_delta) + 0.01
            self.w_fb = min(0.3, max(-0.1, self.w_fb + 0.5 * sum(
                err[i] * e_delta[i] for i in range(3)) / denom))
            self.vec = actual
            db.execute("UPDATE contag_episodes SET actual=? WHERE id=?",
                       (json.dumps(actual), episode))
            self._save(db)
            return dict(error=err, w_fb=self.w_fb)

    def display(self, required, alpha=0.0, duration=1.0):
        with self.lock, self._db() as db:
            required = _clamp(required)
            gap = _norm([required[i] - self.vec[i] for i in range(3)])
            self.vec = _clamp([self.vec[i] + alpha
                               * (required[i] - self.vec[i])
                               for i in range(3)])
            self.expr = required
            dissonance = _norm([required[i] - self.vec[i]
                                for i in range(3)])
            self.load += duration * (dissonance + 0.2 * alpha * gap)
            self._save(db)
            return dict(expr=list(self.expr), vec=list(self.vec),
                        dissonance=dissonance, load=self.load)

    def rest(self, dt=1.0):
        with self.lock, self._db() as db:
            self.load *= math.exp(-0.3 * dt)
            self._save(db)
            return dict(load=self.load)

    def group_step(self, members, context, channel, steps=5):
        with self._db() as db:
            ids = [m[0] for m in members]
            vecs = [_clamp(m[1]) for m in members]
            infl = [m[2] * sum(max(x, 0.0) for x in
                               self._k(db, m[0], context, channel,
                                       "prim")) / 3.0
                    for m in members]

            def tone(vs):
                return [sum(v[i] for v in vs) / len(vs) for i in range(3)]

            def var(vs):
                t = tone(vs)
                return sum(_norm([v[i] - t[i] for i in range(3)]) ** 2
                           for v in vs) / len(vs)

            tone0, var0 = tone(vecs), var(vecs)
            for _ in range(steps):
                new = []
                for i in range(len(vecs)):
                    w = sum(infl[j] for j in range(len(vecs)) if j != i)
                    new.append(_clamp([vecs[i][d] + sum(
                        infl[j] * (vecs[j][d] - vecs[i][d])
                        for j in range(len(vecs)) if j != i) / (1.0 + w)
                        for d in range(3)]))
                vecs = new
            return dict(members=list(zip(ids, vecs)), influence=infl,
                        tone_before=tone0, tone_after=tone(vecs),
                        var_before=var0, var_after=var(vecs))

    def dyad_sim(self, a, b, baseline, mutual=0.3, homeo=0.0, steps=20):
        a, b, base = _clamp(a), _clamp(b), _clamp(baseline)
        gap0 = _norm([a[i] - b[i] for i in range(3)]) or 1e-9
        mean0 = [(a[i] + b[i]) / 2 for i in range(3)]
        for _ in range(steps):
            a, b = (_clamp([a[i] + mutual * (b[i] - a[i])
                            + homeo * (base[i] - a[i]) for i in range(3)]),
                    _clamp([b[i] + mutual * (a[i] - b[i])
                            + homeo * (base[i] - b[i]) for i in range(3)]))
        meanf = [(a[i] + b[i]) / 2 for i in range(3)]
        return dict(a=a, b=b,
                    synchrony=1.0 - _norm([a[i] - b[i]
                                           for i in range(3)]) / gap0,
                    regulation=_norm([mean0[i] - base[i] for i in range(3)])
                    - _norm([meanf[i] - base[i] for i in range(3)]))

    def stats(self):
        with self._db() as db:
            n_ep = db.execute("SELECT COUNT(*) FROM contag_episodes"
                              ).fetchone()[0]
            rows = db.execute("SELECT route,dim,AVG(ABS(k)) ak,COUNT(*) c "
                              "FROM contag_coupling GROUP BY route,dim"
                              ).fetchall()
            return dict(episodes=n_ep, vec=list(self.vec),
                        expr=list(self.expr), load=round(self.load, 3),
                        w_fb=round(self.w_fb, 3),
                        couplings=sum(r["c"] for r in rows),
                        felt_emotion=False, functional_analogue=True)
