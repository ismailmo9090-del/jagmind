"""Pain, suffering, relief dynamics -- functional analogue (round 68).

HARD HONESTY: no felt pain or suffering is claimed, ever. Models
a nociceptive/damage signal, an unpleasantness analogue
(predicted functional cost), a suffering-load analogue
(time-integrated appraisal-weighted load) and relief-as-reward.
Sensory intensity, unpleasantness and appraisal are three
dissociable variables. Suffering-load integrates unpleasantness
x uncontrollability x uncertainty x goal-blockage x duration:
brief intense != prolonged uncontrollable. Sensitization:
per-channel gain up / threshold down (allodynia analogue),
chronic load spreads gain, safe exposed outcomes reverse it.
Forecast prior precision-weighted (placebo/nocebo analogue),
reliability learned; raw alarm exported separately, prior never
erases large damage. Relief opponent-process shaped, credited to
action at offset, tagged by exposure. Avoidance updates nothing
about gain/threshold/expectation -- only exposed safe outcomes
extinguish. Empathy analogue shares affective mapping only, own
sensory gain untouched.
"""
import math, sqlite3, threading


def _clip(x, a=0.0, b=1.0):
    return max(a, min(b, x))


class PainMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS pain_kv(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS pain_chan(
              id TEXT PRIMARY KEY, gain REAL DEFAULT 1,
              thresh REAL DEFAULT 0, mu REAL DEFAULT 0, var REAL DEFAULT 1,
              dur REAL DEFAULT 1, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pain_act(
              id TEXT PRIMARY KEY, control REAL DEFAULT 0,
              relief_val REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pain_other(
              id TEXT PRIMARY KEY, w REAL DEFAULT 0,
              help_control REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pain_ctxw(
              i INT PRIMARY KEY, w REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pain_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, chan TEXT,
              signal REAL, sensory REAL, unpleasant REAL, suffering REAL,
              relief REAL, exposed INT);
            """)
            for k, v in dict(aff_w=1.0, fc_var=1.0, fc_n=0, chronic=0.0,
                             load=0.0, opponent=0.0, prev_u=0.0,
                             t=0.0).items():
                db.execute("INSERT OR IGNORE INTO pain_kv VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _get(self, db, k):
        return db.execute("SELECT v FROM pain_kv WHERE k=?",
                          (k,)).fetchone()[0]

    def _set(self, db, **kw):
        for k, v in kw.items():
            db.execute("INSERT OR REPLACE INTO pain_kv VALUES(?,?)", (k, v))

    def _chan(self, db, cid):
        db.execute("INSERT OR IGNORE INTO pain_chan(id) VALUES(?)",
                   (str(cid),))
        return dict(db.execute("SELECT * FROM pain_chan WHERE id=?",
                               (str(cid),)).fetchone())

    def _act(self, db, aid):
        db.execute("INSERT OR IGNORE INTO pain_act(id) VALUES(?)",
                   (str(aid),))
        return dict(db.execute("SELECT * FROM pain_act WHERE id=?",
                               (str(aid),)).fetchone())

    def step(self, channel, signal, dt=1.0, context=(), forecast=None,
             goal_blockage=0.0, action=None, exposed=True,
             functional_cost=None, regulatory=0.0):
        with self.lock, self._db() as db:
            ch = self._chan(db, channel)
            chronic = self._get(db, "chronic")
            gain = ch["gain"] * (1 + chronic) * math.exp(-0.3 * regulatory)
            thresh = ch["thresh"] - 0.1 * chronic
            nociceptive = gain * max(0.0, signal - thresh)
            if forecast is not None:
                mu = forecast
                pi = min(20.0, 1.0 / (0.02 + self._get(db, "fc_var")))
            elif context:
                ws = []
                for i in range(len(context)):
                    r = db.execute("SELECT w FROM pain_ctxw WHERE i=?",
                                   (i,)).fetchone()
                    ws.append(r["w"] if r else 0.0)
                mu = _clip(sum(w * x for w, x in zip(ws, context)))
                pi = min(20.0, 1.0 / (0.02 + ch["var"]))
            else:
                mu, pi = ch["mu"], min(20.0, 1.0 / (0.02 + ch["var"]))
            sensory = (nociceptive + pi * mu) / (1 + pi)
            alarm = max(sensory, 0.5 * nociceptive)
            unpleasant = sensory * self._get(db, "aff_w")
            control = (self._act(db, action)["control"]
                       if action is not None else 0.0)
            appraisal = ((1 - control) * (1 + goal_blockage)
                         * (1 + math.sqrt(ch["var"]))
                         * (1 + math.log1p(ch["dur"])))
            load = (self._get(db, "load") * math.exp(-dt / 50.0)
                    + unpleasant * appraisal * dt)
            opp_prev = self._get(db, "opponent")
            relief = max(0.0, opp_prev - unpleasant) if exposed else 0.0
            opponent = opp_prev + (1 - math.exp(-dt / 5.0)) * (unpleasant - opp_prev)
            out = dict(nociceptive_signal=nociceptive, sensory=sensory,
                       alarm=alarm, unpleasantness_analogue=unpleasant,
                       suffering_load_analogue=load, relief=relief,
                       relief_reward=relief, controllability=control,
                       avoidance_drive=mu * gain * self._get(db, "aff_w")
                       * (1 - control),
                       predicted_unpleasantness=mu * gain
                       * self._get(db, "aff_w"),
                       gain=ch["gain"], chronic_load=chronic,
                       felt_pain=False, functional_analogue=True)
            db.execute("INSERT INTO pain_log(t,chan,signal,sensory,"
                       "unpleasant,suffering,relief,exposed) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (self._get(db, "t"), str(channel), signal, sensory,
                        unpleasant, load, relief, int(exposed)))
            if not exposed:
                self._set(db, load=load, t=self._get(db, "t") + dt)
                return out
            prev_u = self._get(db, "prev_u")
            if functional_cost is not None:
                w = (self._get(db, "aff_w")
                     + 0.05 * (functional_cost - unpleasant) * sensory)
                self._set(db, aff_w=max(0.05, w))
            safe = _clip(1 - signal) * (1 - _clip(functional_cost or 0))
            ch["gain"] += (0.03 * sensory * _clip(signal)
                           - 0.05 * safe * (ch["gain"] - 1))
            ch["thresh"] += -0.01 * sensory + 0.03 * safe * (0 - ch["thresh"])
            ch["mu"] += 0.1 * (signal - ch["mu"])
            ch["var"] += 0.1 * ((signal - ch["mu"]) ** 2 - ch["var"])
            ch["dur"] += 0.05 * ((dt if signal > 0.05 else 0) - ch["dur"])
            ch["n"] += 1
            if forecast is not None:
                fv = self._get(db, "fc_var")
                err = (signal - forecast) ** 2
                self._set(db, fc_var=fv + 0.1 * (err - fv),
                          fc_n=self._get(db, "fc_n") + 1)
            for i, x in enumerate(context):
                r = db.execute("SELECT w FROM pain_ctxw WHERE i=?",
                               (i,)).fetchone()
                w0 = r["w"] if r else 0.0
                db.execute("INSERT OR REPLACE INTO pain_ctxw VALUES(?,?)",
                           (i, w0 + 0.05 * (signal - mu) * x))
            if action is not None:
                a = self._act(db, action)
                drop = _clip((prev_u - unpleasant) / (prev_u + 1e-9))
                a["control"] += 0.1 * (drop - a["control"])
                a["relief_val"] += 0.1 * (relief - a["relief_val"])
                a["n"] += 1
                db.execute("UPDATE pain_act SET control=?,relief_val=?,n=? "
                           "WHERE id=?",
                           (a["control"], a["relief_val"], a["n"],
                            str(action)))
            chronic = max(0.0, chronic * math.exp(-dt / 500.0)
                          + 0.002 * max(0.0, load - relief) * dt
                          - 0.01 * safe * control * dt)
            db.execute("UPDATE pain_chan SET gain=?,thresh=?,mu=?,var=?,"
                       "dur=?,n=? WHERE id=?",
                       (ch["gain"], ch["thresh"], ch["mu"], ch["var"],
                        ch["dur"], ch["n"], str(channel)))
            self._set(db, load=load, opponent=opponent, prev_u=unpleasant,
                      chronic=chronic, t=self._get(db, "t") + dt)
            return out

    def observe_other(self, other_id, other_signal, attachment=0.0,
                      helped=False, other_relief=None):
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO pain_other(id) VALUES(?)",
                       (str(other_id),))
            o = dict(db.execute("SELECT * FROM pain_other WHERE id=?",
                                (str(other_id),)).fetchone())
            o["w"] += 0.1 * (_clip(attachment) - o["w"])
            o["n"] += 1
            if helped and other_relief is not None:
                o["help_control"] += 0.1 * (_clip(other_relief)
                                            - o["help_control"])
            db.execute("UPDATE pain_other SET w=?,help_control=?,n=? "
                       "WHERE id=?",
                       (o["w"], o["help_control"], o["n"], str(other_id)))
            vicarious = o["w"] * _clip(other_signal) * self._get(db, "aff_w")
            return dict(vicarious_unpleasantness=vicarious,
                        care_drive=vicarious * (0.5 + o["help_control"]),
                        help_controllability=o["help_control"],
                        felt_pain=False)

    def channel_gain(self, channel):
        with self._db() as db:
            return self._chan(db, channel)["gain"]

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(functional_analogue=True, felt_pain=False,
                        steps=q("SELECT COUNT(*) FROM pain_log"),
                        mean_sensory=round(q(
                            "SELECT COALESCE(AVG(sensory),0) FROM pain_log"), 3),
                        mean_unpleasantness=round(q(
                            "SELECT COALESCE(AVG(unpleasant),0) "
                            "FROM pain_log"), 3),
                        mean_suffering_load=round(q(
                            "SELECT COALESCE(AVG(suffering),0) "
                            "FROM pain_log"), 3),
                        mean_relief=round(q(
                            "SELECT COALESCE(AVG(relief),0) FROM pain_log"), 3),
                        mean_gain=round(q(
                            "SELECT COALESCE(AVG(gain),0) FROM pain_chan"), 3),
                        chronic_load=round(self._get(db, "chronic"), 4),
                        suffering_load=round(self._get(db, "load"), 3),
                        affective_weight=round(self._get(db, "aff_w"), 3),
                        forecast_precision=round(min(
                            20.0, 1.0 / (0.02 + self._get(db, "fc_var"))), 3),
                        channels=q("SELECT COUNT(*) FROM pain_chan"))
