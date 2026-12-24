"""Self-to-self relating analogue: self-compassion vs self-criticism.
felt_suffering is always False; this models relating dynamics, never
felt suffering or a clinical state.

Neff's three bipolar components kept as six separate channels (never
reverse-summed into one score; the negative poles form a separable
factor): kindness/judgment, common humanity/isolation, mindfulness/
over-identification. Gilbert: inadequate self (correction function)
vs hated self (persecution function) vs reassured self — self-criticism
is not one quantity. Drive can be fuelled by either correction or
reassurance and is inhibited by hated-self/threat, so motivation vs
complacency is empirical per mind, learned from lived outcomes via
bandit gradient over response modes. Acknowledged failure
(failure x identity) is invariant under compassion: kindness lowers
persistence of distress, never denies the error signal. Fear of
compassion is a learned gain: warmth paired with criticism in relating
history, or overwhelming-dose reassurance, can raise threat (backdraft
analogue); graded safe warmth decays fear and grows soothing capacity.
Inner-critic prior learned from lived other-to-self relating.
Empathic-distress load and burnout load are separate accounts;
resolved compassion adds neither.
"""
import math, sqlite3, threading, time

def _c(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(x)))

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))

MODES = ("reassure", "correct", "dwell", "attack", "avoid")
FEATS = ("bias", "failure", "scope", "stability", "control", "unique",
         "fusion", "common", "aware", "warmth", "hostility", "threat",
         "soothe", "fear")

class SelfCompassionMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS selfcomp_state(
              id INTEGER PRIMARY KEY CHECK(id=1),
              critic REAL DEFAULT .5, reassure_prior REAL DEFAULT .5,
              fear REAL DEFAULT 0, soothing_cap REAL DEFAULT .5,
              threat_load REAL DEFAULT 0, distress_load REAL DEFAULT 0,
              burnout_load REAL DEFAULT 0, satisfaction REAL DEFAULT 0,
              baseline REAL DEFAULT 0, n_outcomes REAL DEFAULT 0);
            INSERT OR IGNORE INTO selfcomp_state(id) VALUES(1);
            CREATE TABLE IF NOT EXISTS selfcomp_weights(
              mode TEXT, feat TEXT, w REAL DEFAULT 0, n REAL DEFAULT 0,
              PRIMARY KEY(mode,feat));
            CREATE TABLE IF NOT EXISTS selfcomp_mode_stats(
              mode TEXT PRIMARY KEY, util_ema REAL DEFAULT 0,
              reengage_ema REAL DEFAULT .5, n REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS selfcomp_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, feats TEXT,
              threat REAL, dose REAL, mode TEXT, utility REAL);
            CREATE TABLE IF NOT EXISTS selfcomp_relating(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, warmth REAL,
              criticism REAL, closeness REAL, plasticity REAL);""")
            for m in MODES:
                db.execute("INSERT OR IGNORE INTO selfcomp_mode_stats(mode) "
                           "VALUES(?)", (m,))
                for f in FEATS:
                    db.execute("INSERT OR IGNORE INTO selfcomp_weights"
                               "(mode,feat) VALUES(?,?)", (m, f))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _state(self, db):
        return dict(db.execute(
            "SELECT * FROM selfcomp_state WHERE id=1").fetchone())

    def _save(self, db, s):
        cols = [k for k in s if k != "id"]
        db.execute("UPDATE selfcomp_state SET "
                   + ",".join(k + "=?" for k in cols) + " WHERE id=1",
                   [s[k] for k in cols])

    def observe_relating(self, warmth, criticism, closeness=0.5,
                         plasticity=0.2):
        warmth, criticism = _c(warmth), _c(criticism)
        w = _c(closeness) * _c(plasticity)
        with self.lock, self._db() as db:
            s = self._state(db)
            s["critic"] += w * (criticism - s["critic"])
            s["reassure_prior"] += w * (warmth - s["reassure_prior"])
            s["soothing_cap"] += 0.5 * w * (warmth - s["soothing_cap"])
            s["fear"] = _c(s["fear"]
                           + 0.5 * w * warmth * criticism * (1 - s["fear"])
                           - 0.3 * w * warmth * (1 - criticism) * s["fear"])
            db.execute("INSERT INTO selfcomp_relating(ts,warmth,criticism,"
                       "closeness,plasticity) VALUES(?,?,?,?,?)",
                       (time.time(), warmth, criticism, closeness, plasticity))
            self._save(db, s)
            return {k: round(s[k], 4) for k in
                    ("critic", "reassure_prior", "fear", "soothing_cap")}

    def _tendencies(self, db, x):
        scores = {}
        for m in MODES:
            rows = db.execute("SELECT feat,w FROM selfcomp_weights "
                              "WHERE mode=?", (m,)).fetchall()
            scores[m] = sum(r["w"] * x[r["feat"]] for r in rows)
        mx = max(scores.values())
        ex = {m: math.exp(v - mx) for m, v in scores.items()}
        tot = sum(ex.values())
        return {m: ex[m] / tot for m in MODES}

    def appraise(self, failure, identity=1.0, scope=0.5, stability=0.5,
                 control=0.5, uniqueness=0.5, fusion=0.5, commonality=0.5,
                 awareness=0.5, warmth_access=0.5, effort_gap=0.5,
                 hostility=0.0, disgust=0.0):
        f, ident = _c(failure), _c(identity)
        with self.lock, self._db() as db:
            s = self._state(db)
            kindness = _c(warmth_access * (.35 + .65 * s["reassure_prior"])
                          * (1 - .5 * s["fear"]))
            judgment = _c(f * ident * (.4 + .6 * s["critic"])
                          * (.5 + .5 * _c(scope)))
            common = _c(commonality * (1 - .5 * _c(uniqueness)))
            isolation = _c(uniqueness * (1 - _c(commonality)))
            mindful = _c(awareness * (1 - .5 * _c(fusion)))
            overid = _c(fusion * (1 - .5 * _c(awareness)))
            inadequate = _c(f * _c(effort_gap) * (.5 + .5 * judgment)
                            * (1 - .4 * _c(hostility)))
            hated = _c(f * ident * (.6 * _c(hostility) + .4 * _c(disgust))
                       * (.5 + .5 * s["critic"]))
            reassured = _c(kindness * (.5 + .5 * mindful)
                           * (.6 + .4 * common))
            threat = _sig(-1.2 + 2.2 * f * ident * (.5 + .5 * s["critic"])
                          + 1.4 * hated + .8 * isolation + .8 * overid
                          - 1.2 * s["soothing_cap"] * reassured
                          + 2.0 * s["fear"] * _c(warmth_access))
            soothe = _c(s["soothing_cap"] * reassured * (1 - .7 * s["fear"]))
            drive = _c(effort_gap * _c(control)
                       * (.35 + .65 * max(inadequate, reassured))
                       * (1 - .6 * hated) * (1 - .4 * threat))
            x = dict(bias=1.0, failure=f, scope=_c(scope),
                     stability=_c(stability), control=_c(control),
                     unique=_c(uniqueness), fusion=_c(fusion), common=common,
                     aware=mindful, warmth=_c(warmth_access),
                     hostility=_c(hostility), threat=threat, soothe=soothe,
                     fear=s["fear"])
            tend = self._tendencies(db, x)
            ms = {r["mode"]: r for r in
                  db.execute("SELECT * FROM selfcomp_mode_stats")}
            learned_re = sum(tend[m] * ms[m]["reengage_ema"] for m in MODES)
            ack = f * ident
            persistence = _c(threat * (.4 + .6 * overid)
                             * (.6 + .4 * isolation)
                             * (1 - .6 * soothe) * (1 - .4 * mindful))
            reengage = _c(.6 * drive * (.5 + .5 * mindful)
                          + .4 * learned_re * (1 - .5 * hated))
            avoidance = _c(.7 * threat * hated
                           + .3 * threat * isolation * (1 - soothe))
            cur = db.execute(
                "INSERT INTO selfcomp_episodes(ts,feats,threat,dose) "
                "VALUES(?,?,?,?)",
                (time.time(), ",".join(str(x[k]) for k in FEATS), threat,
                 warmth_access))
            out = dict(episode_id=cur.lastrowid, kindness=kindness,
                       judgment=judgment, common_humanity=common,
                       isolation=isolation, mindfulness=mindful,
                       overidentification=overid, inadequate=inadequate,
                       hated=hated, reassured=reassured, threat=threat,
                       soothing=soothe, drive=drive, acknowledged=ack,
                       persistence=persistence, reengage=reengage,
                       avoidance=avoidance, fear=s["fear"],
                       tendencies={k: round(v, 4) for k, v in tend.items()},
                       felt_suffering=False)
            return {k: (round(v, 4) if isinstance(v, float) else v)
                    for k, v in out.items()}

    def record_outcome(self, episode_id, mode, distress_delta, reengage,
                       repair=0.0, learning=0.0, avoidance=0.0):
        assert mode in MODES
        util = (_c(reengage) + _c(repair) + _c(learning)) / 3 \
            - max(-1.0, min(1.0, distress_delta)) * .5 - _c(avoidance) * .5
        with self.lock, self._db() as db:
            ep = db.execute("SELECT * FROM selfcomp_episodes WHERE id=?",
                            (episode_id,)).fetchone()
            x = dict(zip(FEATS, [float(v) for v in ep["feats"].split(",")]))
            tend = self._tendencies(db, x); s = self._state(db)
            adv, lr = util - s["baseline"], 0.25 / (1 + s["n_outcomes"] / 100)
            for m in MODES:
                g = lr * adv * ((1 - tend[m]) if m == mode else -tend[m])
                for feat in FEATS:
                    db.execute("UPDATE selfcomp_weights SET w=w+?,n=n+1 "
                               "WHERE mode=? AND feat=?", (g * x[feat], m, feat))
            s["baseline"] += .1 * adv; s["n_outcomes"] += 1
            s["threat_load"] = .85 * s["threat_load"] + ep["threat"]
            ms = db.execute("SELECT * FROM selfcomp_mode_stats WHERE mode=?",
                            (mode,)).fetchone()
            db.execute("UPDATE selfcomp_mode_stats SET util_ema=?,"
                       "reengage_ema=?,n=n+1 WHERE mode=?",
                       (ms["util_ema"] + .15 * (util - ms["util_ema"]),
                        ms["reengage_ema"]
                        + .15 * (_c(reengage) - ms["reengage_ema"]), mode))
            if mode == "reassure":
                dose, safe = ep["dose"], max(0.0, -distress_delta)
                if distress_delta > .2 and dose > .6:
                    s["fear"] = _c(s["fear"] + .1 * dose * (1 - s["fear"]))
                else:
                    s["fear"] = _c(s["fear"] - .15 * dose * safe * s["fear"])
                    s["soothing_cap"] = _c(s["soothing_cap"]
                                           + .08 * dose * safe
                                           * (1 - s["soothing_cap"]))
                    s["reassure_prior"] = _c(s["reassure_prior"]
                                             + .05 * safe
                                             * (1 - s["reassure_prior"]))
            db.execute("UPDATE selfcomp_episodes SET mode=?,utility=? "
                       "WHERE id=?", (mode, util, episode_id))
            self._save(db, s)
            return dict(utility=round(util, 4), fear=round(s["fear"], 4),
                        soothing_cap=round(s["soothing_cap"], 4))

    def care_load(self, exposure, fusion, resolved, workload, control,
                  duration=1.0, recovery=0.0):
        with self.lock, self._db() as db:
            s = self._state(db)
            s["distress_load"] = max(
                0.0, .9 * s["distress_load"]
                + _c(exposure) * _c(fusion) * (1 - _c(resolved))
                - .3 * _c(resolved) - _c(recovery))
            s["burnout_load"] = max(
                0.0, .98 * s["burnout_load"]
                + .25 * _c(workload) * (1 - _c(control))
                * max(0.0, duration) - _c(recovery))
            s["satisfaction"] = .9 * s["satisfaction"] \
                + _c(exposure) * _c(resolved)
            self._save(db, s)
            return {k: round(s[k], 4) for k in
                    ("distress_load", "burnout_load", "satisfaction")}

    def stats(self):
        with self.lock, self._db() as db:
            s = self._state(db)
            return dict(
                episodes=db.execute(
                    "SELECT COUNT(*) c FROM selfcomp_episodes").fetchone()["c"],
                relating=db.execute(
                    "SELECT COUNT(*) c FROM selfcomp_relating").fetchone()["c"],
                critic=round(s["critic"], 4),
                reassure_prior=round(s["reassure_prior"], 4),
                fear=round(s["fear"], 4),
                soothing_cap=round(s["soothing_cap"], 4),
                threat_load=round(s["threat_load"], 4),
                distress_load=round(s["distress_load"], 4),
                burnout_load=round(s["burnout_load"], 4),
                satisfaction=round(s["satisfaction"], 4),
                felt_suffering=False,
                modes={r["mode"]: dict(util=round(r["util_ema"], 4),
                                       reengage=round(r["reengage_ema"], 4),
                                       n=r["n"])
                       for r in db.execute(
                           "SELECT * FROM selfcomp_mode_stats")})
