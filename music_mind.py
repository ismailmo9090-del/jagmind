"""Music, rhythm, emotion cognition (round 72).

Functional analogue only: predicts behavioural/affective
consequences from numeric event streams (onset, log_pitch,
duration, loudness, roughness); no felt pleasure/chills claimed,
no genre labels. Two statistical learners (pitch-interval,
timing-ratio; long+short term Markov) emit surprisal IC and
entropy H; tension leaky integrator precision-weighted,
resolution discharge. Entrainment oscillator phase coherence,
syncopation vs inferred meter. BRECVEMA channels separate:
brain-stem suddenness, entrainment, conditioning valence EMA,
contagion/preference learned regression zero-initialised
(quadratic basis fitted, peak earned not preset), episodic
MEAM links novelty-weighted at encoding (no age band),
synchrony bonding coefficient learned from social outcomes.
"""
import hashlib, json, math, sqlite3, threading


class MusicMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS mus_trans(
              scope TEXT, kind TEXT, ctx TEXT, nxt TEXT, n REAL,
              PRIMARY KEY(scope,kind,ctx,nxt));
            CREATE TABLE IF NOT EXISTS mus_piece(
              fp TEXT PRIMARY KEY, exposures INT, valence REAL,
              arousal REAL);
            CREATE TABLE IF NOT EXISTS mus_ngram(
              fp TEXT, gram TEXT, n INT, PRIMARY KEY(fp,gram));
            CREATE TABLE IF NOT EXISTS mus_ep_link(
              fp TEXT, episode TEXT, strength REAL, valence REAL,
              PRIMARY KEY(fp,episode));
            CREATE TABLE IF NOT EXISTS mus_partner(
              pid TEXT PRIMARY KEY, sync_total REAL, listens INT);
            CREATE TABLE IF NOT EXISTS mus_coef(
              model TEXT, idx INT, w REAL, n INT,
              PRIMARY KEY(model,idx));
            CREATE TABLE IF NOT EXISTS mus_state(
              k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS mus_listen(
              id INTEGER PRIMARY KEY AUTOINCREMENT, fp TEXT,
              feats TEXT, outcome REAL);
            """)
        self.tension = self._get("tension", 0.0)
        self.period = self._get("period", 0.5)
        self.phase_t = self._get("phase_t", 0.0)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _get(self, k, d):
        with self._db() as db:
            r = db.execute("SELECT v FROM mus_state WHERE k=?",
                           (k,)).fetchone()
            return r["v"] if r else d

    def _w(self, db, model, dim):
        w = [0.0] * dim
        for r in db.execute("SELECT idx,w FROM mus_coef WHERE model=?",
                            (model,)):
            if r["idx"] < dim:
                w[r["idx"]] = r["w"]
        return w

    def _learn(self, db, model, x, y, lr=0.5):
        w = self._w(db, model, len(x))
        pred = sum(a * b for a, b in zip(w, x))
        lr_eff = lr / (1.0 + sum(b * b for b in x))  # normalised LMS
        for i, (a, b) in enumerate(zip(w, x)):
            nw = a + lr_eff * ((y - pred) * b - 0.001 * a)
            db.execute("INSERT INTO mus_coef VALUES(?,?,?,1) "
                       "ON CONFLICT(model,idx) DO UPDATE SET w=?,n=n+1",
                       (model, i, nw, nw))
        return pred

    def _predict(self, db, kind, hist):
        best = None
        for order in (2, 1, 0):
            ctx = json.dumps(hist[-order:]) if order else "[]"
            for scope in ("long", "short"):
                rows = db.execute(
                    "SELECT nxt,n FROM mus_trans WHERE scope=? AND kind=? "
                    "AND ctx=?", (scope, kind, ctx)).fetchall()
                tot = sum(r["n"] for r in rows)
                if tot > 0 and (best is None or tot > best[1]):
                    best = ({r["nxt"]: r["n"] / tot for r in rows}, tot)
            if best and order < 2:
                break
        return best[0] if best else {}

    @staticmethod
    def _ic_h(dist, nxt):
        if not dist:
            return 0.0, 0.0
        p = max(dist.get(json.dumps(nxt), 0.0), 1e-6)
        ic = -math.log2(p)
        h = -sum(q * math.log2(q) for q in dist.values() if q > 0)
        return ic, h

    def observe(self, events, episode_id=None, episode_valence=0.0,
                novelty=0.0, partner_id=None, co_phase_err=None):
        with self.lock, self._db() as db:
            iv = [round(events[i + 1][1] - events[i][1], 2)
                  for i in range(len(events) - 1)]
            io = []
            for i in range(len(events) - 1):
                if i == 0:
                    io.append(0.0)
                else:
                    io.append(round(math.log(
                        max(events[i + 1][0] - events[i][0], 1e-3)
                        / max(events[i][0] - events[i - 1][0], 1e-3)), 2))
            fp = hashlib.sha1(json.dumps([iv, io]).encode()
                              ).hexdigest()[:16]
            ics, hs, coh = [], [], []
            for kind, seq in (("pitch", iv), ("time", io)):
                for i, x in enumerate(seq):
                    ic, h = self._ic_h(self._predict(db, kind, seq[:i]), x)
                    ics.append(ic); hs.append(h)
                    conf = 1.0 / (1.0 + h)
                    if ic < 0.5 and self.tension > 0:
                        self.tension *= 0.5
                    self.tension = self.tension * 0.92 + conf * ic
                    for scope in ("long", "short"):
                        for order in (0, 1, 2):
                            ctx = (json.dumps(seq[:i][-order:])
                                   if order else "[]")
                            db.execute(
                                "INSERT INTO mus_trans VALUES(?,?,?,?,1) "
                                "ON CONFLICT(scope,kind,ctx,nxt) DO UPDATE "
                                "SET n=n+1",
                                (scope, kind, ctx, json.dumps(x)))
            for i in range(1, len(events)):
                ioi = events[i][0] - events[i - 1][0]
                err = ((events[i][0] - self.phase_t)
                       % self.period) / self.period
                err = err - 1 if err > 0.5 else err
                coh.append(math.cos(2 * math.pi * err))
                if 0.2 < ioi < 2.0:
                    self.period += 0.05 * (ioi - self.period)
                self.phase_t = events[i][0] - err * self.period * 0.5
            coherence = sum(coh) / len(coh) if coh else 0.0
            weak = sum(1 for e in events
                       if abs(((e[0] - self.phase_t) % self.period)
                              / self.period - 0.5) < 0.15) / max(
                                  len(events), 1)
            sudden = max([abs(events[i + 1][3] - events[i][3])
                          + abs(events[i + 1][4] - events[i][4])
                          for i in range(len(events) - 1)] or [0])
            row = db.execute("SELECT exposures,valence FROM mus_piece "
                             "WHERE fp=?", (fp,)).fetchone()
            exposures, cond = (row["exposures"], row["valence"]) if row else (0, 0.0)
            db.execute("INSERT OR REPLACE INTO mus_piece VALUES(?,?,?,0)",
                       (fp, exposures + 1, cond))
            for i in range(len(iv) - 1):
                db.execute("INSERT INTO mus_ngram VALUES(?,?,1) "
                           "ON CONFLICT(fp,gram) DO UPDATE SET n=n+1",
                           (fp, json.dumps(iv[i:i + 2])))
            if episode_id is not None:
                db.execute("INSERT INTO mus_ep_link VALUES(?,?,?,?) "
                           "ON CONFLICT(fp,episode) DO UPDATE SET "
                           "strength=strength+excluded.strength,"
                           "valence=excluded.valence",
                           (fp, str(episode_id), 0.2 + novelty,
                            episode_valence))
            sync = 0.0
            if partner_id is not None and co_phase_err is not None:
                sync = math.cos(2 * math.pi * co_phase_err)
                db.execute("INSERT INTO mus_partner VALUES(?,?,1) "
                           "ON CONFLICT(pid) DO UPDATE SET "
                           "sync_total=sync_total+excluded.sync_total,"
                           "listens=listens+1", (str(partner_id), sync))
            mic = sum(ics) / len(ics) if ics else 0
            mh = sum(hs) / len(hs) if hs else 0
            feats = [1, mic, mic * mic, mh, mh * mh, mic * mh, coherence,
                     weak, math.log1p(exposures),
                     math.log1p(exposures) ** 2, cond, sudden, sync]
            cur = db.execute("INSERT INTO mus_listen(fp,feats) VALUES(?,?)",
                             (fp, json.dumps(feats)))
            for k, v in (("tension", self.tension),
                         ("period", self.period),
                         ("phase_t", self.phase_t)):
                db.execute("INSERT OR REPLACE INTO mus_state VALUES(?,?)",
                           (k, v))
            w = self._w(db, "pref", len(feats))
            recall = self._recall(db, fp)
            return dict(listen_id=cur.lastrowid, fp=fp, mean_ic=mic,
                        mean_h=mh, tension=self.tension,
                        coherence=coherence, syncopation=weak,
                        sudden=sudden, exposures=exposures,
                        predicted_outcome=sum(a * b for a, b in
                                              zip(w, feats)),
                        recall=recall, felt_pleasure=False)

    def _recall(self, db, fp):
        rows = db.execute(
            "SELECT l.episode AS ep, SUM(l.strength)*COUNT(*) AS act, "
            "l.valence AS val FROM mus_ep_link l "
            "JOIN mus_ngram a ON a.fp=l.fp "
            "JOIN mus_ngram b ON b.gram=a.gram AND b.fp=? "
            "GROUP BY l.episode ORDER BY act DESC LIMIT 5",
            (fp,)).fetchall()
        return [dict(episode=r["ep"], activation=r["act"],
                     past_valence=r["val"]) for r in rows]

    def outcome(self, listen_id, valence_delta, arousal_delta=0.0,
                chose_again=None, social_delta=None, move_reward=None):
        with self.lock, self._db() as db:
            r = db.execute("SELECT fp,feats FROM mus_listen WHERE id=?",
                           (listen_id,)).fetchone()
            x = json.loads(r["feats"])
            y = valence_delta + (0.5 if chose_again else
                                 -0.5 if chose_again is False else 0)
            self._learn(db, "pref", x, y)
            if move_reward is not None:
                self._learn(db, "groove", x, move_reward)
            if social_delta is not None:
                self._learn(db, "bond", [1, x[-1]], social_delta)
            db.execute("UPDATE mus_piece SET valence=valence+0.2*(?-valence),"
                       "arousal=arousal+0.2*(?-arousal) WHERE fp=?",
                       (valence_delta, arousal_delta, r["fp"]))
            db.execute("UPDATE mus_listen SET outcome=? WHERE id=?",
                       (y, listen_id))

    def bond_weights(self):
        with self._db() as db:
            return self._w(db, "bond", 2)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(transitions=q("SELECT COUNT(*) FROM mus_trans"),
                        pieces=q("SELECT COUNT(*) FROM mus_piece"),
                        listens=q("SELECT COUNT(*) FROM mus_listen"),
                        episode_links=q(
                            "SELECT COUNT(*) FROM mus_ep_link"),
                        partners=q("SELECT COUNT(*) FROM mus_partner"),
                        tension=round(self.tension, 3),
                        period=round(self.period, 3),
                        pref_weights=[round(v, 3) for v in
                                      self._w(db, "pref", 13)],
                        outcomes_seen=q(
                            "SELECT COUNT(*) FROM mus_listen "
                            "WHERE outcome IS NOT NULL"),
                        felt_pleasure=False)
